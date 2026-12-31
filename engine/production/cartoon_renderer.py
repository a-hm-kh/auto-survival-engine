"""Offline vector-style cartoon illustration renderer.

The renderer uses layered, path-based artwork and supersampling with Pillow only.
It keeps a stable visual identity per character name and preserves the existing
render_cartoon_scene API used by storyboard previews and video export.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any
import hashlib
import math
import re
import tempfile

from PIL import Image, ImageDraw, ImageFont

from .cartoon_style import LEGACY, CHARACTER_V2, resolve_style, styled_body, styled_eyes, rounded_head, studio_backdrop
from .cartoon_sets import draw_background, sky_palette, setting_kind
from .cartoon_metric import metric_stage, metric_projection, pixels_per_metre, street_axis, metric_room_projection, TABLE
from .cartoon_anatomy import anatomical_y, body_profile, body_x, stature_factors, gait, torso_dimensions, arm_pose, tapered_segments, hand_point, leg_pose, balance_shift
from .cartoon_volume import paint_polygon, paint_ellipse, paint_tube, soft_cast_shadow, glaze_polygon, cinematic_finish
from .cartoon_face import head_contour, facial_outline, eye_layout, nose_curve, mouth_expression, hairline_segments, feature_profile, face_turn, turned_eyes, view_yaw, projected_head, view_eyes
from .cartoon_cinema import (camera_name, camera_geometry, perspective_cast, apply_background_focus,
                              light_background, draw_cast_shadow, add_foreground_layer, light_direction)

INK = "#26313b"
PALETTE = ["#3f7898", "#bd624e", "#63866d", "#8b719e", "#c18a3d", "#477f7b"]
SKINS = ["#f1c5a2", "#dca27f", "#bd8061", "#efb894", "#9b654d", "#e7b18d"]
HAIRS = ["#302d2b", "#59392e", "#252a35", "#79543a", "#3d302b", "#a36a3c"]
OUTLINES = "#28333c"
# Bounds include hair, head animation, stroke width and blended contact shadow.
ACTOR_TOP = 412
ACTOR_BOTTOM = 11


def _font(size: int, bold: bool = False):
    names = (["DejaVuSans-Bold.ttf", "arialbd.ttf"] if bold
             else ["DejaVuSans.ttf", "arial.ttf"])
    for name in names:
        try:
            return ImageFont.truetype(name, max(10, size))
        except OSError:
            pass
    return ImageFont.load_default()


def _identity(name: str):
    digest = hashlib.sha256(name.encode("utf-8")).digest()
    return {
        "shirt": PALETTE[digest[0] % len(PALETTE)],
        "skin": SKINS[digest[1] % len(SKINS)],
        "hair": HAIRS[digest[2] % len(HAIRS)],
        "hair_style": digest[3] % 4,
        "face": digest[4] % 3,
        "accent": PALETTE[digest[5] % len(PALETTE)],
        "build": (.90, 1.0, 1.10)[digest[6] % 3],
        "garment": digest[7] % 3,
        "pants": ("#344957","#4e495c","#3a5152")[digest[8] % 3],
        "iris": ("#513b30","#38585c","#44523c")[digest[9] % 3],
        "brow": (.82, 1.0, 1.12)[digest[10] % 3],
        "nose": digest[11] % 3,
        "hair_length": digest[12] % 3,
        "glasses": digest[13] % 7 == 0,
        "outerwear": digest[14] % 4,
        "freckles": digest[15] % 5 == 0,
        "eye_shape": digest[16] % 3,
        "jaw_shape": digest[17] % 3,
        "mouth_width": (12,15,17)[digest[18] % 3],
    }


def _line(draw, points, fill=INK, width=4, joint="curve"):
    draw.line(points, fill=fill, width=max(1, int(width)), joint=joint)


def _bezier(p0, p1, p2, p3, steps=18):
    points = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x = u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0]
        y = u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]
        points.append((int(x), int(y)))
    return points


def _path(draw, segments, fill, outline=INK, width=5):
    points = []
    for segment in segments:
        curve = _bezier(*segment)
        points.extend(curve if not points else curve[1:])
    if fill:
        draw.polygon(points, fill=fill)
    if outline and len(points) > 1:
        draw.line(points + [points[0]], fill=outline, width=max(1, width), joint="curve")


def _gradient(image, top, bottom):
    w, h = image.size
    draw = ImageDraw.Draw(image)
    a = tuple(int(top[i:i+2], 16) for i in (1, 3, 5))
    b = tuple(int(bottom[i:i+2], 16) for i in (1, 3, 5))
    for y in range(h):
        t = y / max(1, h - 1)
        color = tuple(round(a[k]*(1-t) + b[k]*t) for k in range(3))
        draw.line((0, y, w, y), fill=color)


def _background(image, setting, visual_type, ground_ratio=None, visual_intent="", suggested_assets=(),
                street_mode="road",projection=None):
    return draw_background(image,setting,visual_type,ground_ratio,visual_intent,suggested_assets,
                           street_mode,projection)


def _shade(color, target, amount):
    a = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
    b = tuple(int(target[i:i+2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(x+(y-x)*amount):02x}" for x,y in zip(a,b))


def _walking_pose(phase):
    """Alternating steps with one foot planted throughout the cycle."""
    return gait(phase)


def _scene_performance(scene,names):
    """Pick the acting character without reordering the cast."""
    action=str(scene.get("action","")).casefold()
    motion=str(scene.get("motion","")).casefold()
    cues=action+" "+motion
    words=re.findall("[a-z]+",cues)
    def has(*stems):
        return any(word.startswith(stem) for word in words for stem in stems)
    # Match complete name tokens, not incidental substrings in other names.
    tokens=re.findall("[a-z0-9]+",action)
    matches=[]
    for i,name in enumerate(names):
        parts=re.findall("[a-z0-9]+",name.casefold())
        if parts:
            matches.extend((j,i) for j in range(len(tokens)-len(parts)+1)
                           if tokens[j:j+len(parts)]==parts)
    active=min(matches)[1] if matches else 0
    # Explicit emotional adjectives take priority over neutral story events.
    mood=("angry" if has("angry","furious","frustrat") else
          "sad" if has("sad","cry","regret","griev") else
          "worried" if has("worr","anxious","nervous","fear") else
          "happy" if has("smil","laugh","celebrat","happy","cheer","delight") else
          "surprised" if has("surpris","shock","startl","discover","realiz") else "neutral")
    gesture=("point" if has("point","indicat") or "reach toward" in cues else
             "wave" if has("wave","waving","greet","hello") or "raise a hand" in cues else
             "walk" if has("walk","strid","stroll","march") else
             "think" if has("think","ponder","consider") else
             "talk" if has("talk","speak","discuss","say","explain","present","show") else "rest")
    return active,mood,gesture


def scene_has_cartoon_motion(scene):
    """Shared animation cue policy for previews and the video exporter."""
    _,_,gesture=_scene_performance(scene,[])
    text=(str(scene.get("action",""))+" "+str(scene.get("motion",""))).casefold()
    return gesture in ("wave","walk","talk") or any(
        x in text for x in ("nod","agree","breath","inhale","exhale"))


def _lit_palette(identity,lighting):
    """Apply scene illumination without changing the persistent identity."""
    result=dict(identity)
    if lighting=="night":
        for key in ("skin","shirt","pants","accent","hair","iris"):
            result[key]=_shade(identity[key],"#34445e",.30 if key=="skin" else .34)
    elif lighting=="dusk":
        for key in ("skin","shirt","pants","accent","hair","iris"):
            result[key]=_shade(identity[key],"#e0a37c",.15 if key=="skin" else .10)
    return result


def _draw_character(draw, cx, floor, s, name, mood, gesture, phase, motion, index,
                    facing=1, held_phone=False, point_down=False, lighting="day", look_to=False, key_light=-1, surface_image=None, view=0., style_profile=LEGACY):
    """Draw a connected 390-unit silhouette, with a separate head and torso."""
    ident = _lit_palette(_identity(name),lighting)
    stylized=style_profile.name!=LEGACY.name
    edge_weight=style_profile.outline_weight
    softness=style_profile.material_softness
    skin, hair, shirt = ident["skin"], ident["hair"], ident["shirt"]
    highlight="#bfd1e7" if lighting=="night" else "#ffe8cd"
    pale="#ccd5df" if lighting=="night" else "#f1eadc"
    skin_shadow = _shade(skin, "#51465b" if lighting=="night" else "#814b43", .25)
    shirt_shadow = _shade(shirt, INK, .23)
    shirt_light = _shade(shirt, highlight, .23)
    # Lighting follows the scene, even when a character is mirrored.
    shade_side=-key_light*facing
    skin_edge=_shade(skin,INK,.58*edge_weight)
    cloth_edge=_shade(shirt,INK,.60*edge_weight)
    hair_edge=_shade(hair,INK,.54*edge_weight)
    def side_segments(segments):
        return [tuple((x*shade_side,y) for x,y in seg) for seg in segments]
    hair_light = _shade(hair, "#a9bad0" if lighting=="night" else "#e2b58a", .23)
    build = ident["build"]
    face = (45, 50, 54)[ident["face"]]
    garment = ident["garment"]
    skin_light = _shade(skin, highlight, .28)
    seam = _shade(shirt, INK, .17)
    outerwear=ident["outerwear"]
    sw = max(1, round(1.95*s*edge_weight))
    top = floor - 390*s
    profile=styled_body(body_profile(name),style_profile)
    dims=torso_dimensions(profile,build)
    part="body"
    shift=balance_shift(gesture,phase)
    motion = str(motion).lower()
    nod = math.sin(phase*math.tau*1.15)*4 if "nod" in motion or "agree" in motion else 0
    breath = (math.sin(phase*math.tau*.55)+1)*2 if any(
        x in motion for x in ("breath", "inhale", "exhale")) else 0

    def p(x,y):
        # Hair and facial coordinates shrink together, not independently.
        if part=="hair":
            x=x*(1+(style_profile.hair_volume-1)*.30)
            if y<35:
                y=max(-23,35+(y-35)*style_profile.hair_volume)
        from_x=body_x(x,y,"head" if part=="hair" else part,profile)
        physical_y=y if part in ("rig","pelvis") else anatomical_y(y,profile["head_ratio"],profile["hip"])
        if part in ("head","hair","torso","pelvis") or (part=="body" and physical_y<profile["hip"]):
            from_x+=shift
        return (round(cx+facing*from_x*s),round(top+physical_y*s))
    def box(x0,y0,x1,y1):
        a,b=p(x0,y0),p(x1,y1)
        return (min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1]))
    def ellipse(x0,y0,x1,y1,color,outline=None,width=sw):
        draw.ellipse(box(x0,y0,x1,y1),fill=color,outline=outline,width=width)
    def line(points,color=INK,width=2):
        _line(draw,[p(*v) for v in points],color,max(1,round(width*s)))
    def poly(points,color,outline=INK):
        pts=[p(*v) for v in points]
        draw.polygon(pts,fill=color)
        if outline:
            _line(draw,pts+[pts[0]],outline,sw)
    def path(segments,color,outline=INK,width=sw):
        _path(draw,[tuple(p(*v) for v in seg) for seg in segments],color,outline,width)
    def volume_path(segments,color,material,outline=INK,width=sw):
        if surface_image is None:
            path(segments,color,outline,width)
            return
        pts=[]
        for seg in segments:
            curve=_bezier(*(p(*v) for v in seg))
            pts.extend(curve if not pts else curve[1:])
        paint_polygon(surface_image,pts,color,material,key_light,lighting,softness)
        if outline:
            _line(draw,pts+[pts[0]],outline,width)
    def glaze_path(segments,color,opacity=.34,softness=3.):
        if surface_image is None:
            path(segments,color,None)
            return
        pts=[]
        for seg in segments:
            curve=_bezier(*(p(*v) for v in seg))
            pts.extend(curve if not pts else curve[1:])
        glaze_polygon(surface_image,pts,color,opacity,max(.6,softness*s))
    def volume_ellipse(x0,y0,x1,y1,color,material,outline=None,width=sw):
        if surface_image is None:
            ellipse(x0,y0,x1,y1,color,outline,width)
            return
        b=box(x0,y0,x1,y1)
        paint_ellipse(surface_image,b,color,material,key_light,lighting,softness)
        if outline:
            draw.ellipse(b,outline=outline,width=width)
    def tube(points,radii,color,outline=INK,stroke=1.15):
        radii=[r*style_profile.limb_roundness for r in radii]
        stroke*=edge_weight
        # Draw the union of all outer pieces first, then all interior pieces.
        # Round shared joints avoid the self-intersecting elbow polygon and
        # interior seam that appeared when the old arm bent sharply.
        def layer(rs,fill):
            for corners in tapered_segments(points,rs):
                poly(corners,fill,None)
            for (x,y),r in zip(points,rs):
                ellipse(x-r,y-r,x+r,y+r,fill)
        if outline:
            layer([r+stroke for r in radii],outline)
        if surface_image is not None and isinstance(color,str):
            material="skin" if color==skin else "cloth"
            polygons=[[p(*q) for q in corners] for corners in tapered_segments(points,radii)]
            circles=[(*p(x,y),r*s) for (x,y),r in zip(points,radii)]
            paint_tube(surface_image,polygons,circles,color,material,key_light,lighting,softness)
        else:
            layer(radii,color)
    def limb(points,color,width):
        radii=[width*.55,width*.43,width*.30]
        tube(points,radii,color,skin_edge)
        # One restrained curved highlight on each segment, never across joint.
        for a,b,r in zip(points,points[1:],radii):
            ux,uy=(b[0]-a[0],b[1]-a[1]); length=max(1,math.hypot(ux,uy))
            nx,ny=-shade_side*uy/length,shade_side*ux/length
            line([(a[0]+ux*.19+nx*r*.47,a[1]+uy*.19+ny*r*.47),
                  (a[0]+ux*.72+nx*r*.40,a[1]+uy*.72+ny*r*.40)],
                 _shade(color,highlight,.15),1.1)
    def hand(elbow,wrist,sign,shape="relaxed"):
        # A single connected contour for each pose. Four fingers are suggested
        # with shallow knuckle valleys; no independently outlined sticks.
        def q(x,y): return hand_point(elbow,wrist,sign,x*style_profile.hand_scale,y*style_profile.hand_scale)
        def hp(segments,fill,outline=INK,width=sw):
            path([tuple(q(*v) for v in seg) for seg in segments],fill,outline,width)
        if shape=="wave":
            contour=[(-5,-3),(-7,5),(-8,16),(-8,24),(-6,26),(-4,24),
                     (-3.5,30),(-1,32),(1,30),(1.5,27),(3,30),(5.5,28),
                     (5.8,23),(7.5,26),(9.5,24),(9.5,13),(12,10),
                     (14,5),(12,3),(8,7),(5,-3)]
        elif shape=="point":
            contour=[(-5,-3),(-8,5),(-8,14),(-5,18),(-4,31),(-1,33),
                     (2,31),(2,17),(5,19),(8,17),(9,12),(13,9),(13,5),
                     (9,4),(5,-3)]
        elif shape=="grip":
            contour=[(-5,-3),(-8,6),(-8,14),(-5,18),(3,19),(8,16),
                     (10,11),(13,9),(13,5),(10,4),(6,7),(5,-3)]
        else:
            contour=[(-5,-3),(-7,5),(-8,13),(-6,19),(-2,22),(3,21),
                     (7,18),(8,12),(12,9),(12,5),(8,5),(5,-3)]
        # Round the polygon vertices with quadratic corner transitions. The
        # fingers remain part of the same palm, even at a tiny render size.
        pts=[q(*v) for v in contour]
        curve=[]
        for i,b in enumerate(pts):
            a=pts[i-1]; c=pts[(i+1)%len(pts)]
            start=(b[0]+(a[0]-b[0])*.24,b[1]+(a[1]-b[1])*.24)
            end=(b[0]+(c[0]-b[0])*.24,b[1]+(c[1]-b[1])*.24)
            for t in (0,.25,.5,.75,1):
                curve.append(((1-t)**2*start[0]+2*(1-t)*t*b[0]+t*t*end[0],
                              (1-t)**2*start[1]+2*(1-t)*t*b[1]+t*t*end[1]))
        screen=[p(*v) for v in curve]
        if surface_image is not None:
            paint_polygon(surface_image,screen,skin,"skin",key_light,lighting,softness)
        else:
            draw.polygon(screen,fill=skin)
        _line(draw,screen+[screen[0]],skin_edge,max(1,round(1.25*s*edge_weight)))
        line([q(-4,10),q(0,13),q(4,11)],skin_shadow,.9)
        if shape=="wave":
            for x,y in ((-3.5,23),(1.5,24),(5.5,20)):
                line([q(x,y),q(x,y-4)],skin_shadow,.8)
        elif shape=="grip":
            line([q(-4,15),q(2,15),q(5,12)],skin_shadow,1)
        line([q(-4,4),q(-5,7)],skin_light,1.1)

    # The shadow follows visible feet even when the actor holds a phone.
    # In a close-up the off-frame feet and shadow are naturally clipped.
    if surface_image is None:
        if getattr(draw,"mode","RGB")=="RGBA":
            for rx,ry,alpha in ((77,10,20),(68,7,28),(55,4,36)):
                ellipse(-rx,389-ry,rx,389+ry,(25,32,40,alpha))
        else:
            ellipse(-71,379,71,398,"#6e7466")
    # A back hair mass is placed behind the body so long hair has a true
    # silhouette rather than a decoration attached over the face.
    part="hair" if stylized else "head"
    if ident["hair_length"]==1:
        volume_path([((0,2+nod),(-55,-7+nod),(-66,35),(-62,84)),
              ((-62,84),(-64,125),(-72,143),(-64,169)),
              ((-64,169),(-43,185),(-24,150),(0,139)),
              ((0,139),(25,151),(43,183),(64,165)),
              ((64,165),(72,142),(62,120),(62,83)),
              ((62,83),(66,34),(55,-8+nod),(0,2+nod))],hair,"hair",hair_edge)
        for sign in (-1,1):
            line([(sign*57,86),(sign*57,120),(sign*62,148)],hair_light,2.4)
    elif ident["hair_length"]==2:
        volume_path([((0,4+nod),(-52,3+nod),(-62,41),(-58,83)),
              ((-58,83),(-55,110),(-42,119),(-28,114)),
              ((-28,114),(0,102),(28,106),(52,118)),
              ((52,118),(60,101),(64,62),(57,37)),
              ((57,37),(50,6),(26,-5+nod),(0,4+nod))],hair,"hair",hair_edge)
    part="body"
    # Hips, knees and ankles are drawn in physical coordinates, with a shared
    # pelvis and tapered joint contours. The shoe soles still end at y=390.
    pants=ident["pants"]
    stepping=_walking_pose(phase) if gesture=="walk" else [(-1,-32,0),(1,32,0)]
    part="rig"
    hip=profile["hip"]
    waist=profile["waist"]*build
    part="pelvis"
    volume_path([((-30*waist,hip-14),(-34*waist,hip-5),(-34*waist,hip+8),(-26*waist,hip+19)),
          ((-26*waist,hip+19),(-12,hip+22),(12,hip+22),(26*waist,hip+19)),
          ((26*waist,hip+19),(34*waist,hip+8),(34*waist,hip-5),(30*waist,hip-14)),
          ((30*waist,hip-14),(12,hip-18),(-12,hip-18),(-30*waist,hip-14))],pants,"cloth",_shade(pants,INK,.62))
    part="rig"
    for sign,end,lift in sorted(stepping,key=lambda item:-item[2]):
        root,knee,ankle=leg_pose(profile,build,sign,end,lift,shift)
        # Preserve the actual target ankle and foot contact. A rare reach
        # clamp is absorbed by the trouser cuff rather than moving the sole.
        target=(end*profile["stance"],anatomical_y(372-lift,profile["head_ratio"],hip))
        thickness=profile["leg_width"]
        leg_fill=_shade(pants,INK,.10) if lift>0 else pants
        tube([root,knee,target],[16*thickness,11.5*thickness,8.8*thickness],leg_fill,
             _shade(leg_fill,INK,.65),stroke=1.15)
        line([(root[0]-5,root[1]+16),(knee[0]-4,knee[1]-4),
              (target[0]-4,target[1]-13)],_shade(pants,"#a9b5b4",.17),1.2)
        line([(knee[0]-5,knee[1]+5),(knee[0]+4,knee[1]+7)],_shade(pants,INK,.19),1)
        # Keep shoes slender relative to the shins, with a coherent sole.
        part="body"
        end*=profile["stance"]
        # The foot's width expands around its own anchor; the sole stays put.
        shoe_segments=[((end-8,366-lift),(end-11,370-lift),(end-16,375-lift),(end-16,381-lift)),
              ((end-16,381-lift),(end-16,388-lift),(end-11,390-lift),(end-4,390-lift)),
              ((end-4,390-lift),(end+7,390-lift),(end+15,390-lift),(end+16,385-lift)),
              ((end+16,385-lift),(end+17,378-lift),(end+9,373-lift),(end+7,367-lift)),
              ((end+7,367-lift),(end,365-lift),(end-5,365-lift),(end-8,366-lift))]
        volume_path([tuple((end+(x-end)*style_profile.foot_scale,y) for x,y in seg)
                     for seg in shoe_segments],"#303944","leather","#27333c")
        line([(end-13,385-lift),(end-5,387-lift),(end+13,385-lift)],"#919da0",1.3)
        for d in (-4,1,6):
            line([(end+d-3,373-lift),(end+d+1,375-lift)],"#85949b",1.1)
        part="rig"

    # The shoulder socket is shared with the torso and limb lengths are solved
    # in the same physical coordinates, after the anatomical y remapping.
    part="rig"
    left,right=arm_pose(profile,build,gesture,phase,held_phone,point_down,breath)
    left,right=([tuple((x+shift,y)) for x,y in arm] for arm in (left,right))
    for points in (left,right):
        limb(points,skin,19)
        # Fabric follows the same connected rig as the arm. Sleeve thickness
        # and cuff width are derived from the same radii; no separate bulky
        # polygons or dark outline across the bent elbow.
        a,e,wrist=points
        if outerwear in (0,2,3):
            t=.88
            cuff=(e[0]+(wrist[0]-e[0])*t,e[1]+(wrist[1]-e[1])*t)
            radii=[11.5 if outerwear==0 else 10.8,9.4,6.8]
            tube([a,e,cuff],radii,shirt,cloth_edge,stroke=1.15)
            dx,dy=wrist[0]-e[0],wrist[1]-e[1]
        else:
            t=.47
            cuff=(a[0]+(e[0]-a[0])*t,a[1]+(e[1]-a[1])*t)
            radii=[10.8,9.1]
            tube([a,cuff],radii,shirt,cloth_edge,stroke=1.15)
            dx,dy=e[0]-a[0],e[1]-a[1]
        length=max(1,math.hypot(dx,dy))
        nx,ny=-dy/length*radii[-1],dx/length*radii[-1]
        line([(cuff[0]+nx*.83,cuff[1]+ny*.83),
              (cuff[0]-nx*.83,cuff[1]-ny*.83)],seam,1.3)
        line([(cuff[0]+nx*.70-dx/length*2,cuff[1]+ny*.70-dy/length*2),
              (cuff[0]-nx*.70-dx/length*2,cuff[1]-ny*.70-dy/length*2)],shirt_light,1)
        # Hands are painted after the torso and head so thinking and grip
        # gestures can naturally overlap clothing without disappearing.

    # Neck overlaps the shoulder seam and sits behind the jaw.
    part="body"
    neck=dims["neck"]
    volume_path([((-neck,108+nod),(-neck,123),(-neck,134),(-neck-4,142)),
          ((-neck-4,142),(-10,154),(10,154),(neck+4,142)),
          ((neck+4,142),(neck,134),(neck,123),(neck,108+nod)),
          ((neck,108+nod),(7,111),(-7,111),(-neck,108+nod))],skin,"skin",skin_edge)
    # A soft jaw shadow gives the neck volume without a hard outline band.
    path(side_segments([((neck*.85,117+nod),(neck*.89,127),(neck*.92,134),(neck+2,141)),
          ((neck+2,141),(neck*.3,145),(neck*.22,132),(neck*.15,121+nod)),
          ((neck*.15,121+nod),(neck*.36,120),(neck*.72,119),(neck*.85,117+nod))]),
         _shade(skin,skin_shadow,.42),None)
    part="torso"
    b=build
    sh,ch,wa,he=(dims[k] for k in ("shoulder","chest","waist","hem"))
    volume_path([((-neck,137),(-25*b,139),(-35*b,141),(-sh,151)),
          ((-sh,151),(-sh-3,160),(-ch,173),(-ch,190)),
          ((-ch,190),(-ch,215),(-wa,238),(-he,262)),
          ((-he,262),(-15,266),(15,266),(he,262)),
          ((he,262),(wa,238),(ch,215),(ch,190)),
          ((ch,190),(ch,173),(sh+3,160),(sh,151)),
          ((sh,151),(35*b,141),(25*b,139),(neck,137)),
          ((neck,137),(8,151),(-8,151),(-neck,137))],shirt,"cloth",cloth_edge)
    glaze_path(side_segments([((25*b,154),(34*b,156),(38*b,171),(34*b,190)),
          ((34*b,190),(32*b,217),(29*b,244),(27*b,260)),
          ((27*b,260),(21*b,261),(15*b,262),(12*b,262)),
          ((12*b,262),(22*b,230),(23*b,185),(25*b,154))]),shirt_shadow,.30,3.)
    # A tapered curved highlight follows the chest plane.
    pts=_bezier(p(-shade_side*26*b,176),p(-shade_side*28*b,185),
                p(-shade_side*25*b,201),p(-shade_side*24*b,213))
    _line(draw,pts,_shade(shirt,highlight,.19),max(1,round(1.25*s)))
    line([(-29*b,246),(-17*b,250),(-8*b,250)],seam,1.4)
    line([(20*b,236),(27*b,232)],seam,1.2)
    line([(-30*b,257),(-14*b,260),(14*b,260),(30*b,257)],seam,1.2)
    if outerwear==2:
        # Fitted open jacket; small lapels are connected to the collar.
        volume_path([((-neck,137),(-7,145),(7,145),(neck,137)),
              ((neck,137),(12,180),(11,221),(12,263)),
              ((12,263),(5,264),(-5,264),(-12,263)),
              ((-12,263),(-11,221),(-12,180),(-neck,137))],pale,"cloth",None)
        for sign in (-1,1):
            poly([(sign*neck,137),(sign*24*b,144),(sign*13*b,176),
                  (sign*7,153)],shirt_light,seam)
            line([(sign*13,174),(sign*13,219),(sign*14,261)],seam,1.4)
            line([(sign*20,219),(sign*29*b,216)],seam,1.2)
        for yy in (184,212,241):
            ellipse(16,yy,19,yy+3,shirt_light)
    elif outerwear==0:
        # A soft hood rim around the neck, with two short drawstrings.
        path([((-neck-7,138),(-26,146),(-15,158),(0,160)),
              ((0,160),(15,158),(26,146),(neck+7,138)),
              ((neck+7,138),(7,151),(-7,151),(-neck-7,138))],shirt_shadow,None)
        for sign in (-1,1):
            line([(sign*9,155),(sign*11,174)],pale,1.4)
            ellipse(sign*11-1,173,sign*11+1,177,seam)
        volume_path([((-25,222),(-15,220),(15,220),(25,222)),
              ((25,222),(22,234),(22,239),(24,243)),
              ((24,243),(12,246),(-12,246),(-24,243)),
              ((-24,243),(-22,239),(-22,234),(-25,222))],_shade(shirt,highlight,.06),"cloth",seam,max(1,round(s)))
        line([(-30*b,257),(-12,259),(12,259),(30*b,257)],seam,1.4)
    elif garment==0:
        # Fold-down collar with a narrow centre placket.
        poly([(-neck,137),(-3,151),(-12,160),(-22,143)],pale,seam)
        poly([(neck,137),(3,151),(12,160),(22,143)],pale,seam)
        line([(0,153),(0,260)],seam,1.2)
        for yy in (176,201,227,250):
            ellipse(-1.5,yy,1.5,yy+3,shirt_light)
    else:
        pts=_bezier(p(-neck-1,138),p(-11,156),p(11,156),p(neck+1,138))
        _line(draw,pts,shirt_shadow,max(1,round(3*s)))
        if garment==2:
            path([((-27,194),(-22,194),(-15,194),(-10,194)),
                  ((-10,194),(-10,201),(-10,208),(-10,214)),
                  ((-10,214),(-16,219),(-22,219),(-27,214)),
                  ((-27,214),(-27,208),(-27,200),(-27,194))],_shade(shirt,highlight,.06),seam,max(1,round(s)))
    # Soft, narrow fabric folds emanate from the armhole and hem.
    for sign in (-1,1):
        q=sign*b
        path([((30*q,171),(28*q,175),(24*q,184),(22*q,190)),
              ((22*q,190),(26*q,185),(30*q,177),(30*q,171))],
             _shade(shirt,INK,.13),None)
        path([((28*q,243),(25*q,248),(20*q,251),(13*q,251)),
              ((13*q,251),(19*q,249),(25*q,245),(28*q,243))],
             _shade(shirt,highlight,.17),None)

    # Rounded face geometry with modest ears and curved jaw planes.
    part="head"
    face_ink=facial_outline(skin) if not stylized else _shade(skin,INK,.30)
    face_sw=max(1,round(1.65*s*edge_weight))
    def hp(x,y): return (x,y+nod)
    def hpath(segments,color,outline=face_ink,width=face_sw):
        path([tuple(hp(*v) for v in seg) for seg in segments],color,outline,width)
    for sign in (-1,1):
        if view>.24 and sign==1:
            continue
        x=sign*face*(.94-view*.30 if sign==1 else .94)
        ear=8*(1-view*.65 if sign==1 else 1)
        volume_ellipse(x-ear,53+nod,x+ear,76+nod,skin,"skin",face_ink,face_sw)
        ellipse(x-3,59+nod,x+3,70+nod,_shade(skin,skin_shadow,.65))
        line([(x-2,64+nod),(x+1,61+nod),(x+3,65+nod)],skin_light,1)
    volume_path([tuple(hp(*v) for v in seg) for seg in rounded_head(
                    projected_head(face,ident["jaw_shape"],view),face,style_profile)],
                skin,"skin",face_ink,face_sw)
    # Broad tonal gradients suggested by restrained translucent-colored
    # shapes; no hard triangular nose or unnatural cheek patches.
    glaze_path([tuple(hp(*v) for v in seg) for seg in side_segments([((face*.90,44),(face*.98,67),(face*.84,93),(face*.54,109)),
           ((face*.54,109),(face*.26,119),(face*.13,120),(0,121)),
           ((0,121),(face*.46,109),(face*.64,94),(face*.72,74)),
           ((face*.72,74),(face*.83,64),(face*.85,51),(face*.90,44))])],
          skin_shadow,.28,3.2)
    glaze_path([tuple(hp(*v) for v in seg) for seg in side_segments([((-face*.79,45),(-face*.89,62),(-face*.70,87),(-face*.53,91)),
           ((-face*.53,91),(-face*.60,77),(-face*.59,57),(-face*.79,45))])],
          _shade(skin,highlight,.17),.26,3.)
    style=ident["hair_style"]
    part="hair" if stylized else "head"
    volume_path([tuple(hp(*v) for v in seg) for seg in hairline_segments(face,style)],
                hair,"hair",hair_edge,max(1,round(1.35*s)))
    # Texture follows the scalp; curls are suggested with open arcs within
    # one silhouette, rather than a row of individually outlined balls.
    if style==1:
        for row in range(2):
            for j in range(5-row):
                x=face*(-.66+j*.32+row*.16); y=5+row*9+(j%3)*1.6
                z=face*(.13+.025*(j%3))
                pts=_bezier(p(x-z,y+5+nod),p(x-z*.8,y-5+nod),
                            p(x+z*.75,y-4+nod),p(x+z,y+4+nod))
                _line(draw,pts,_shade(hair,hair_light,.28 if row else .43),max(1,round(.9*s)))
    else:
        for j in range(6):
            x=face*(-.67+j*.25)
            if style==2:
                pts=_bezier(p(x-5,18+nod),p(x+face*.12,4+nod),
                            p(x+face*.20,6+nod),p(x+face*.35,10+nod))
            elif style==3:
                pts=_bezier(p(x*.30,7+nod),p(x*.50,7+nod),
                            p(x*.85,13+nod),p(x,22+nod))
            else:
                pts=_bezier(p(x-5,17+nod),p(x+2,8+nod),
                            p(x+face*.15,6+nod),p(x+face*.22,13+nod))
            _line(draw,pts,_shade(hair,hair_light,.36+.08*(j%2)),max(1,round(.9*s)))
    if ident["hair_length"]==1:
        for side in (-1,1):
            for off in (0,5):
                pts=_bezier(p(side*min(58,face+off),73+nod),p(side*min(58,face+2+off),104),
                            p(side*min(58,face+2+off),137),p(side*min(58,face+off),155))
                _line(draw,pts,_shade(hair,hair_light,.48),max(1,round(.9*s)))

    part="head"
    features=feature_profile(name)
    eyes=features["eye_y"]+nod
    yaw=max(view,face_turn(look_to,held_phone,gesture))
    turn=face*yaw*.94
    blink_phase=(phase+(index%5)*.41)%3.7
    blink=2.82 < blink_phase < 2.98
    eye_data=(view_eyes(face,ident["eye_shape"],mood,view,features) if view else
              turned_eyes(face,ident["eye_shape"],mood,yaw,features))
    eye_data=styled_eyes(eye_data,face,style_profile,yaw)
    for sign,(x,ew,eh) in zip((-1,1),eye_data):
        by=eyes-features["brow_height"]-(4 if mood=="surprised" else 0)-(3 if stylized else 0)
        tilt=sign*(3.6 if mood in ("sad","worried") else -3 if mood=="angry" else 0)
        bw=ew*.90*ident["brow"]
        brow_path=_bezier(p(x-bw,by-tilt),p(x-bw*.36,by-3),
                          p(x+bw*.44,by-3),p(x+bw,by+tilt))
        _line(draw,brow_path,_shade(hair,skin,.10),max(1,round(2.15*s)))
        if blink or (mood=="happy" and "laugh" in motion):
            pts=_bezier(p(x-ew,eyes),p(x-ew*.3,eyes-3),p(x+ew*.3,eyes-3),p(x+ew,eyes))
            _line(draw,pts,face_ink,max(1,round(1.75*s)))
        else:
            top_eye=((x-ew,eyes),(x-ew*.38,eyes-eh*1.55),(x+ew*.40,eyes-eh*1.48),(x+ew,eyes))
            bottom_eye=((x+ew,eyes),(x+ew*.43,eyes+eh*.86),(x-ew*.44,eyes+eh*.84),(x-ew,eyes))
            if stylized:
                volume_path([top_eye,bottom_eye],"#fff9ed" if lighting!="night" else "#d1dbe1","skin",None)
            else:
                path([top_eye,bottom_eye],"#eeeae2" if lighting!="night" else "#d1dbe1",None)
            gaze=1.7 if turn else 0
            gy=.8 if held_phone or mood=="sad" else -.4 if mood=="surprised" else 0
            iris_r=min(ew*.64,eh*.76) if stylized else min(4.5,eh*.75)
            ey=eyes+gy-(eh*.20 if stylized else 0)
            volume_ellipse(x-iris_r+gaze,ey-iris_r,x+iris_r+gaze,ey+iris_r,ident["iris"],"glass")
            pupil=iris_r*(.59 if stylized else .51)
            ellipse(x-pupil+gaze,ey-pupil,x+pupil+gaze,ey+pupil,INK)
            dot=iris_r*(.27 if stylized else .24)
            ellipse(x-iris_r*.45+gaze-dot,ey-iris_r*.48-dot,
                    x-iris_r*.45+gaze+dot,ey-iris_r*.48+dot,"#f8f5ef")
            _line(draw,_bezier(*(p(*v) for v in top_eye)),face_ink,max(1,round(1.6*s*edge_weight)))
            _line(draw,_bezier(*(p(*v) for v in bottom_eye)),_shade(face_ink,skin,.46),max(1,round(.85*s*edge_weight)))
        if ident["freckles"]:
            for j in range(3):
                xx=x-5+j*4.5; yy=eyes+16+(j%2)*1.5
                ellipse(xx-.7,yy-.7,xx+.7,yy+.7,_shade(skin,skin_shadow,.72))
    n=ident["nose"]
    nc=tuple((turn+(x-turn)*features["nose_width"],y) for x,y in nose_curve(n,eyes,turn))
    # A subtle lit nose bridge and compact base create a third plane.
    if surface_image is not None:
        glaze_path([((turn-2,eyes+4),(turn-3,eyes+8),(turn-5,eyes+14),(turn-4,eyes+16)),
                     ((turn-4,eyes+16),(turn-1,eyes+18),(turn+3,eyes+18),(turn+4,eyes+15)),
                     ((turn+4,eyes+15),(turn+3,eyes+11),(turn+2,eyes+7),(turn-2,eyes+4))],
                    _shade(skin,skin_shadow,.45),.24,1.7)
    _line(draw,_bezier(*(p(*v) for v in nc)),_shade(skin,skin_shadow,.55),max(1,round(.9*s)))
    line([(turn+1,eyes+15),(turn+3.5,eyes+16.5)],_shade(skin,skin_shadow,.62),.8)

    if ident["glasses"]:
        frame=_shade(hair,INK,.45)
        for x,ew,eh in eye_data:
            draw.rounded_rectangle(box(x-ew-3,eyes-10,x+ew+3,eyes+10),
                                   radius=max(1,round(6*s)),outline=frame,width=max(1,round(1.75*s)))
        left_x,right_x=eye_data[0][0],eye_data[1][0]
        line([(left_x+eye_data[0][1]+3,eyes-1),(right_x-eye_data[1][1]-3,eyes-1)],frame,1.6)
        line([(left_x-eye_data[0][1]-3,eyes-2),(-face,eyes-6)],frame,1.5)
        line([(right_x+eye_data[1][1]+3,eyes-2),(face,eyes-6)],frame,1.5)
    my=features["mouth_y"]+nod
    mw,corner,opening=mouth_expression(mood,gesture,phase,ident["mouth_width"])
    center=turn*.62
    # Mouth corners curve gently into the cheeks. Opening height is bounded
    # below the nose and above the jaw, even when speaking or surprised.
    lip_dark=_shade(skin,"#623d3c",.68)
    upper=((center-mw,my+corner),(center-mw*.34,my-opening*.55),
           (center+mw*.34,my-opening*.55),(center+mw,my+corner))
    lower=((center+mw,my+corner),(center+mw*.42,my+opening),
           (center-mw*.42,my+opening),(center-mw,my+corner))
    if opening>2:
        volume_path([upper,lower],lip_dark,"skin",None)
        if mood=="happy" or (gesture=="talk" and opening>4):
            path([((center-mw*.73,my+corner+.7),(center-mw*.25,my-opening*.16),
                   (center+mw*.25,my-opening*.16),(center+mw*.73,my+corner+.7)),
                  ((center+mw*.73,my+corner+.7),(center+mw*.28,my+opening*.37),
                   (center-mw*.28,my+opening*.37),(center-mw*.73,my+corner+.7))],
                 "#eae0d5",None)
        if mood=="surprised":
            ellipse(center-mw*.33,my+opening*.40,center+mw*.33,my+opening*.66,
                    _shade(skin,"#a94f52",.48))
    else:
        _line(draw,_bezier(*(p(*v) for v in upper)),lip_dark,max(1,round(1.55*s)))
    if mood in ("happy","neutral","worried"):
        _line(draw,_bezier(p(center-mw*.36,my+opening+3),p(center-mw*.12,my+opening+3.7),
                           p(center+mw*.12,my+opening+3.7),p(center+mw*.36,my+opening+3)),
              _shade(skin,skin_shadow,.40),max(1,round(.85*s)))
    part="rig"
    for sign,points in ((-1,left),(1,right)):
        shape=("grip" if held_phone and sign==1 else "wave" if gesture=="wave" and sign==1 else
               "point" if gesture=="point" and sign==1 else "grip" if gesture=="think" and sign==1 else "relaxed")
        hand(points[-2],points[-1],sign,shape)
    part="body"
    if held_phone:
        # The phone is held at chest height, never floating across the face.
        draw.rounded_rectangle(box(73,144,99,188),radius=max(1,round(5*s)),
                               fill="#293d4c",outline=INK,width=sw)
        draw.rounded_rectangle(box(77,149,95,179),radius=max(1,round(2*s)),fill="#a9d2df")
        line([(80,157),(92,157)],"#f0f8fa",2)
        line([(80,164),(90,164)],"#f0f8fa",2)
        # The hand behind the phone supplies the palm; only the gripping thumb
        # overlaps its lower corner.
        ellipse(77,176,84,183,skin,INK,max(1,sw//3))


def _prop_kinds(props):
    if isinstance(props,str):
        props=[props]
    words=set(re.findall("[a-z]+"," ".join(str(x).lower() for x in (props or []))))
    aliases={"table":("table","desk","counter"),"book":("book","notebook","journal"),
             "phone":("phone","mobile","smartphone"),"laptop":("laptop","computer","monitor"),
             "box":("box","boxes","crate","carton"),
             "cup":("cup","mug"),"bottle":("bottle","flask"),
             "lamp":("lamp","desklamp"),"bag":("bag","backpack","satchel"),
             "chair":("chair","stool")}
    return [kind for kind, terms in aliases.items() if any(
        term in words or term+"s" in words for term in terms)]


def _stage_rows(width,height,ranges,poses,facings,active_index,camera,bubble,statures=None):
    """Portrait ensemble: foreground and rear ranks with protected faces."""
    count=len(ranges)
    statures=statures or [1.0]*count
    remaining=[i for i in range(count) if i!=active_index]
    rear=remaining[:(count+1)//2]
    front=sorted([active_index]+remaining[(count+1)//2:])
    # Keep the lead in front and establish a separate ground contact for each rank.
    margin=width*.06
    gap=width*.025
    front_floor=height*.94
    rear_floor=height*.70
    top=height*(.24 if bubble else .095)
    def fit(indices,max_height):
        spans=sum((ranges[i][1]-ranges[i][0])*statures[i] for i in indices)
        return min((width-2*margin-gap*(len(indices)-1))/spans,
                   max_height/(ACTOR_TOP*max(statures[i] for i in indices)))
    # Reserve the foreground width budget first so a crowded lead rank
    # never forces the rear rank to appear larger or collapse the layout.
    front_width_scale=fit(front,height*.60)
    rear_scale=min(fit(rear,min(rear_floor-top,height*(.43 if camera=="wide" else .48))),
                   front_width_scale*.84)
    # Conservatively reserve the previous, larger head envelope so that
    # legacy group compositions continue to protect all faces.
    rear_face_bottom=rear_floor-266*rear_scale*min(statures[i] for i in rear)
    front_scale=fit(front,min(height*.60,front_floor-rear_face_bottom-height*.025))
    # Do not fake depth when there is too little separation for readable faces.
    if front_scale<rear_scale*.92:
        return None
    result=[None]*count
    for indices,scale,floor,depth in ((rear,rear_scale,rear_floor,0),
                                      (front,front_scale,front_floor,1)):
        occupied=sum((ranges[i][1]-ranges[i][0])*scale*statures[i] for i in indices)+gap*(len(indices)-1)
        spare=max(0,width-2*margin-occupied)
        start=margin+spare*(.38 if depth==0 else .62)
        for i in indices:
            lo,hi=ranges[i]
            actor_scale=scale*statures[i]
            span=(hi-lo)*actor_scale
            cx=start-lo*actor_scale
            result[i]={"cx":cx,"floor":floor,"scale":actor_scale,"gesture":poses[i],
                       "facing":facings[i],"held_phone":False,"point_down":False,
                       "depth":depth,"stature":statures[i],"bounds":(start,floor-ACTOR_TOP*actor_scale,start+span,floor+ACTOR_BOTTOM*actor_scale)}
            start+=span+gap
    return result


def _scene_layout(width,height,names,camera,composition,gesture,props,bubble=False,
                  interaction=False,active_index=0,hold_phone=False):
    """Fit pose envelopes; allow a side table between actors when requested.

    The interaction surface is contained in the gap between the protected
    body silhouettes. All other props remain in their own foreground band.
    """
    count=len(names)
    if count==0:
        return [],(width*.12,height*.67,width*.88,height*.96) if props else None
    held=(count==1 and (camera in ("close_up","medium_close_up","extreme_close_up") or hold_phone) and props==["phone"])
    furniture=bool(props) and not held
    # Furniture interaction remains at a common conservative staging scale.
    statures=[1.0]*count if furniture or count==1 else stature_factors(names)
    interactive=(interaction and count==2 and camera=="medium" and
                 gesture=="point" and "table" in props and len(props)<=3)
    group_table=(interaction and 2<=count<=4 and not interactive and camera=="medium" and
                 gesture=="point" and "table" in props)
    top=height*(.24 if bubble else .095)
    bottom=height*(.84 if group_table else .82 if interactive else .73 if furniture else
                   .93 if camera=="low_angle" else .79 if camera in ("high_angle","overhead") else
                   .83 if camera=="wide" else .88)
    margin=width*.06
    gap=width*.025
    # The active hand extends to one side only. Reserve its complete swept
    # silhouette without wasting the same amount of space on the other side.
    extents={"point":(-86,158),"wave":(-86,135),"talk":(-120,120),
             "rest":(-86,86),"walk":(-100,100),"think":(-100,110)}
    poses=["rest"]*count
    poses[active_index]=gesture
    if held:
        poses=["rest"]
    align=.18 if "left" in composition and "right" not in composition else (
        .82 if "right" in composition and "left" not in composition else .5)
    facings=[(1 if i<active_index else -1) if i!=active_index else
             (-1 if (i==count-1 and count>1) or (count==1 and align>.5) else 1)
             for i in range(count)]
    ranges=[]
    for pose,facing in zip(poses,facings):
        lo,hi=(-86,115) if held else extents[pose]
        ranges.append((lo,hi) if facing==1 else (-hi,-lo))
    if not furniture and not held and count in (2,3) and any(
            cue in composition for cue in ("foreground and background","depth staging","staggered","different distances")):
        staged=perspective_cast(width,height,ranges,poses,facings,statures,active_index,camera,bubble)
        if staged is not None:
            return staged,None
    if width<height and 4<=count<=6 and not furniture and camera in ("medium","wide"):
        staged=_stage_rows(width,height,ranges,poses,facings,active_index,camera,bubble,statures)
        if staged is not None:
            return staged,None
    spans=[(hi-lo)*factor for (lo,hi),factor in zip(ranges,statures)]
    close=(camera in ("close_up","medium_close_up","extreme_close_up") and count==1 and not furniture)
    target_height=(bottom-top)*(.73 if camera=="wide" else .87 if camera in ("high_angle","overhead") else 1)
    scale=min((width-2*margin-gap*(count-1))/sum(spans),target_height/(ACTOR_TOP*max(statures)))
    if close:
        # Compose around the visible upper-body envelope rather than fitting
        # offscreen shoes and the complete arm swing into a portrait close-up.
        zoom={"medium_close_up":1.40,"close_up":2.05,"extreme_close_up":3.1}[camera]
        if held:
            zoom=min(zoom,1.78)
        visible_width=(174 if held else 150 if gesture=="wave" else
                       96 if camera=="extreme_close_up" else 125)
        scale=min(width*.94/visible_width,height*zoom/390)
        if camera=="medium_close_up" and gesture in ("wave","talk","point") and not held:
            scale=min(scale,width*.90/(ranges[0][1]-ranges[0][0]))
    group=sum(spans)*scale+gap*(count-1)
    spare=width-2*margin-group
    start=margin+max(0,spare)*align
    floor=(top+ACTOR_TOP*scale if close else bottom)
    if close:
        floor=max(floor,height*1.08)
        floor=min(floor,height*.40+390*scale)
        lo,hi=ranges[0]
        # Maintain readable eyes and protect the held object within the crop.
        cx=width*(.44+.12*align)
        if camera=="medium_close_up" and gesture in ("wave","talk","point") and not held:
            cx=width*.5-(lo+hi)*scale*.5
        if held:
            cx=min(width-103*scale-width*.025,cx) if facings[0]==1 else max(103*scale+width*.025,cx)
        start=cx+lo*scale
    result=[]
    for i,((lo,hi),span) in enumerate(zip(ranges,spans)):
        actor_scale=scale*statures[i]
        cx=start-lo*actor_scale
        result.append({"cx":cx,"floor":floor,"scale":actor_scale,"gesture":poses[i],
                       "facing":facings[i],"held_phone":held,
                       "point_down":(interactive or group_table) and i==active_index,
                       "depth":0,"stature":statures[i],"bounds":(start,floor-ACTOR_TOP*actor_scale,start+span*scale,floor+ACTOR_BOTTOM*actor_scale)})
        start+=span*scale+gap
    prop_bounds=(width*.10,height*.76,width*.90,height*.97) if furniture else None
    if interactive:
        # Keep the desk and everything on it outside the protected body areas.
        # The active hand points down toward the book/box but remains above it.
        left=result[0]["cx"]+67*scale
        right=result[1]["cx"]-67*scale
        inset=max(1,width*.004)
        prop_bounds=(left+inset,floor-180*scale,right-inset,floor+8*scale)
    elif group_table:
        # Deliberate foreground furniture: legs may be occluded, but faces,
        # chests and acting hands stay clear of the support and its objects.
        prop_bounds=(width*.10,floor-165*scale,width*.90,min(height*.97,floor+16*scale))
    return result,prop_bounds


def _scene_props(draw,kinds,bounds,interactive=False,lighting="day",projection=None):
    """Paint grounded furniture and objects in the protected foreground region."""
    if not bounds:
        return
    l,t,r,b=bounds
    total_w,h=r-l,b-t
    def tone(color):
        return _shade(color,"#48566e",.26) if lighting=="night" else (
            _shade(color,"#d6a780",.10) if lighting=="dusk" else color)
    def shadow(rect):
        if getattr(draw,"mode","RGB")=="RGBA":
            draw.ellipse(rect,fill=(34,38,43,37))
        else:
            draw.ellipse(rect,fill=tone("#8a8074"))
    ground_items=[k for k in kinds if k in ("chair","bag")]
    items=[k for k in kinds if k not in ("table","chair","bag")]
    needs_table="table" in kinds or bool(items)
    if ground_items:
        zone=total_w*(.27 if needs_table else 1)
        start=r-zone
        cell=zone/len(ground_items)
        for i,kind in enumerate(ground_items):
            cx=start+cell*(i+.5)
            ow=min(cell*.72,h*.44)
            base=b-h*.06
            sw=max(1,round(min(ow,h)*.025))
            shadow((cx-ow*.50,base-h*.035,cx+ow*.56,b))
            if kind=="chair":
                yy=base-h*.35; back=base-h*.76
                draw.rounded_rectangle((cx-ow*.40,back,cx+ow*.34,yy),
                                       radius=sw*3,fill=tone("#ad9679"),outline=INK,width=sw)
                draw.rounded_rectangle((cx-ow*.32,back+h*.045,cx+ow*.26,yy-h*.07),
                                       radius=sw*3,fill=tone("#d4b98f"),outline=tone("#94795b"),width=sw)
                draw.polygon([(cx-ow*.44,yy),(cx+ow*.34,yy),(cx+ow*.49,yy+h*.075),
                              (cx-ow*.34,yy+h*.075)],fill=tone("#c2a17c"),outline=INK)
                for x in (cx-ow*.30,cx+ow*.32):
                    draw.rectangle((x-sw,yy+h*.07,x+sw,base),fill=tone("#81674f"),outline=INK,width=sw)
            else:
                y=base-h*.46
                draw.rounded_rectangle((cx-ow*.40,y,cx+ow*.40,base),radius=sw*5,
                                       fill=tone("#6e8990"),outline=INK,width=sw)
                draw.rounded_rectangle((cx-ow*.27,y+h*.18,cx+ow*.27,base-h*.025),
                                       radius=sw*3,fill=tone("#94aab0"),outline=INK,width=sw)
                draw.arc((cx-ow*.16,y-h*.045,cx+ow*.16,y+h*.065),180,360,
                         fill=INK,width=max(1,sw*2))
                draw.line((cx-ow*.19,y+h*.21,cx+ow*.19,y+h*.21),fill=tone("#526b73"),width=sw)
        if not needs_table:
            return
        r=start-total_w*.025
    w=r-l
    sw=max(1,round(min(w,h)*.016))
    surface=t+h*(.50 if interactive else .61)
    detail_h=h*(.72 if interactive else .94)
    depth=h*.12
    if projection and projection.get("eye_m"):
        # Use a 0.76 m tabletop, capped only by the protected prop region.
        # Reserve clearance for the objects and their perspective depth.
        k=pixels_per_metre(b-h*.04,projection)
        measured=b-h*.04-TABLE*k
        reserve=h*(.36 if items else .15)
        surface=max(t+reserve,min(b-h*.20,measured))
        detail_h=min(detail_h,max(h*.20,(surface-t)*1.55))
        depth=min(depth,max(h*.045,(surface-t)*.30))
    wood=tone("#c9a274"); edge=tone("#936b4f"); dark=tone("#72523f")
    shadow((l,b-h*.12,r,b))
    # Back and front legs use the same perspective corners as the tabletop.
    for x in (l+w*.11,r-w*.16):
        draw.polygon([(x-w*.018,surface-depth*.65),(x+w*.022,surface-depth*.65),
                      (x+w*.018,b-h*.10),(x-w*.012,b-h*.10)],fill=dark,outline=INK)
    for x in (l+w*.12,r-w*.12):
        draw.rounded_rectangle((x-w*.025,surface,x+w*.025,b-h*.04),
                               radius=sw,fill=edge,outline=INK,width=sw)
        draw.line((x-w*.012,surface+h*.10,x-w*.012,b-h*.065),fill=tone("#bc9973"),width=sw)
    draw.polygon([(l+w*.055,surface-depth),(r-w*.07,surface-depth),
                  (r,surface),(l,surface)],fill=wood,outline=INK)
    for i in range(3):
        y=surface-depth*(.19+i*.24)
        draw.line((l+w*.07,y,r-w*.09,y),fill=tone("#b28c63"),width=sw)
    draw.rounded_rectangle((l,surface,r,surface+h*.10),radius=sw*2,
                           fill=edge,outline=INK,width=sw)
    draw.line((l+sw*2,surface+h*.018,r-sw*2,surface+h*.018),fill=tone("#dbb686"),width=sw)
    cell=w*.88/max(1,len(items))
    for i,kind in enumerate(items):
        cx=l+w*.06+cell*(i+.5)
        ow=min(cell*.79,detail_h*.76)
        y=surface-detail_h*.045
        shadow((cx-ow*.48,y-detail_h*.035,cx+ow*.56,y+detail_h*.025))
        if kind=="book":
            # Cover, page block, spine and individually shaded page faces.
            draw.polygon([(cx-ow*.53,y-detail_h*.20),(cx,y-detail_h*.13),
                          (cx+ow*.53,y-detail_h*.20),(cx+ow*.53,y+detail_h*.025),
                          (cx,y+detail_h*.06),(cx-ow*.53,y+detail_h*.025)],
                         fill=tone("#8f6c57"),outline=INK)
            draw.polygon([(cx-ow/2,y-detail_h*.20),(cx,y-detail_h*.14),(cx+ow/2,y-detail_h*.20),
                          (cx+ow/2,y),(cx,y+detail_h*.025),(cx-ow/2,y)],
                         fill=tone("#f2e5c7"),outline=INK)
            draw.polygon([(cx,y-detail_h*.14),(cx+ow/2,y-detail_h*.20),(cx+ow/2,y),
                          (cx,y+detail_h*.025)],fill=tone("#e0d0aa"))
            _line(draw,[(cx,y-detail_h*.14),(cx,y+detail_h*.025)],tone("#a68560"),sw)
            for k in range(4):
                yy=y-detail_h*(.145-k*.038)
                _line(draw,[(cx+ow*.09,yy),(cx+ow*.40,yy-detail_h*.025)],tone("#b2a17f"),sw)
                _line(draw,[(cx-ow*.39,yy-detail_h*.025),(cx-ow*.10,yy)],tone("#b2a17f"),sw)
        elif kind=="phone":
            ow=min(ow,detail_h*.27)
            draw.rounded_rectangle((cx-ow/2,y-detail_h*.48,cx+ow/2,y),radius=max(1,sw*3),
                                   fill=tone("#344653"),outline=INK,width=sw)
            draw.rounded_rectangle((cx-ow*.38,y-detail_h*.43,cx+ow*.38,y-detail_h*.07),
                                   radius=sw,fill=tone("#a9d2df"))
            for j in range(3):
                yy=y-detail_h*(.36-j*.08)
                draw.rounded_rectangle((cx-ow*.29,yy,cx+ow*.21,yy+detail_h*.038),
                                       radius=sw,fill=tone("#e8f1ef"))
            draw.line((cx-ow*.12,y-detail_h*.035,cx+ow*.12,y-detail_h*.035),
                      fill=tone("#b2c1c5"),width=sw)
        elif kind=="laptop":
            draw.rounded_rectangle((cx-ow/2,y-detail_h*.47,cx+ow/2,y-detail_h*.07),
                                   radius=sw*2,fill=tone("#344653"),outline=INK,width=sw)
            draw.rectangle((cx-ow*.42,y-detail_h*.42,cx+ow*.42,y-detail_h*.13),
                           fill=tone("#a9d2df"))
            draw.rectangle((cx-ow*.39,y-detail_h*.39,cx+ow*.39,y-detail_h*.35),
                           fill=tone("#eef0e6"))
            for j in range(3):
                yy=y-detail_h*(.31-j*.045)
                draw.line((cx-ow*.35,yy,cx+ow*.18,yy),fill=tone("#7fa1ac"),width=sw)
            draw.polygon([(cx-ow/2,y-detail_h*.07),(cx+ow/2,y-detail_h*.07),
                          (cx+ow*.56,y),(cx-ow*.56,y)],fill=tone("#798d96"),outline=INK)
            for j in range(7):
                xx=cx-ow*.36+j*ow*.12
                draw.line((xx,y-detail_h*.055,xx,y-detail_h*.035),fill=tone("#344653"),width=sw)
            draw.rectangle((cx-ow*.13,y-detail_h*.027,cx+ow*.13,y-detail_h*.012),
                           fill=tone("#a9bbc0"))
        elif kind=="box":
            depth_x=ow*.17
            draw.polygon([(cx+ow*.36,y-detail_h*.34),(cx+ow*.53,y-detail_h*.43),
                          (cx+ow*.53,y-detail_h*.08),(cx+ow*.36,y)],
                         fill=tone("#9c704e"),outline=INK)
            draw.rectangle((cx-ow/2,y-detail_h*.34,cx+ow*.36,y),
                           fill=tone("#c18d59"),outline=INK,width=sw)
            draw.polygon([(cx-ow/2,y-detail_h*.34),(cx-ow/2+depth_x,y-detail_h*.43),
                          (cx+ow*.53,y-detail_h*.43),(cx+ow*.36,y-detail_h*.34)],
                         fill=tone("#e1b580"),outline=INK)
            draw.polygon([(cx-ow*.09,y-detail_h*.34),(cx+ow*.08,y-detail_h*.34),
                          (cx+ow*.25,y-detail_h*.43),(cx+ow*.08,y-detail_h*.43)],
                         fill=tone("#f3d9a8"))
            draw.rectangle((cx-ow*.09,y-detail_h*.34,cx+ow*.08,y-detail_h*.07),fill=tone("#efd6a2"))
        elif kind=="cup":
            z=min(ow*.32,detail_h*.15); yy=y-detail_h*.25
            draw.ellipse((cx+z*.52,yy+z*.1,cx+z*1.4,y-z*.08),outline=tone("#8c7663"),width=max(1,sw*2))
            draw.rounded_rectangle((cx-z,yy,cx+z,y),radius=max(1,sw*3),
                                   fill=tone("#d6b19a"),outline=INK,width=sw)
            draw.ellipse((cx-z,yy-z*.19,cx+z,yy+z*.19),fill=tone("#eee0c9"),outline=INK,width=sw)
            draw.ellipse((cx-z*.76,yy-z*.09,cx+z*.76,yy+z*.12),fill=tone("#80614c"))
        elif kind=="bottle":
            z=min(ow*.25,detail_h*.10); yy=y-detail_h*.39
            draw.rounded_rectangle((cx-z,yy,cx+z,y),radius=sw*3,fill=tone("#87a9aa"),outline=INK,width=sw)
            draw.rectangle((cx-z*.45,yy-detail_h*.04,cx+z*.45,yy+detail_h*.015),
                           fill=tone("#466e7b"),outline=INK,width=sw)
            draw.rectangle((cx-z*.85,yy+detail_h*.13,cx+z*.85,yy+detail_h*.23),fill=tone("#e6dfc7"))
            draw.line((cx-z*.53,yy+detail_h*.04,cx-z*.53,y-detail_h*.04),fill=tone("#c1d2cd"),width=sw)
        elif kind=="lamp":
            z=min(ow*.37,detail_h*.16); yy=y-detail_h*.42
            draw.ellipse((cx-z,y-detail_h*.04,cx+z,y+detail_h*.015),fill=tone("#8b7d6d"),outline=INK,width=sw)
            draw.line((cx,y-detail_h*.02,cx,yy+detail_h*.10),fill=tone("#69777b"),width=max(1,sw*2))
            draw.polygon([(cx-z*.55,yy),(cx+z*.55,yy),(cx+z,yy+detail_h*.13),
                          (cx-z,yy+detail_h*.13)],fill=tone("#e0c89d"),outline=INK)
            draw.ellipse((cx-z,yy+detail_h*.105,cx+z,yy+detail_h*.14),fill=tone("#edd9a9"))


def _caption_layout(draw,caption,max_width,max_height,initial):
    """Wrap by measured pixel width, including a long unbroken word."""
    caption=" ".join(caption.split())
    def measure(text,font):
        b=draw.textbbox((0,0),text,font=font)
        return b[2]-b[0],b[3]-b[1]
    min_size=max(10,int(initial*.52))
    font=_font(min_size,True)
    rows=[]
    for size in range(max(min_size,initial),min_size-1,-max(1,initial//12)):
        font=_font(size,True)
        rows=[]; current=""
        for word in caption.split():
            candidate=(current+" "+word).strip()
            if measure(candidate,font)[0]<=max_width:
                current=candidate
                continue
            if current: rows.append(current)
            current=""
            for char in word:
                if current and measure(current+char,font)[0]>max_width:
                    rows.append(current); current=""
                current+=char
        if current: rows.append(current)
        line_height=max(1,measure("Ag",font)[1])
        if len(rows)<=2 and line_height*len(rows)*1.18<=max_height:
            return rows,font,line_height
    # At minimum type size, keep two lines and ellipsize without overflow.
    if not rows: return [],font,0
    rows=rows[:2]
    suffix="…"
    while rows[-1] and measure(rows[-1]+suffix,font)[0]>max_width:
        rows[-1]=rows[-1][:-1]
    rows[-1]+=suffix
    return rows,font,max(1,measure("Ag",font)[1])


def _draw_caption(draw,width,height,caption):
    bx,by=int(width*.075),int(height*.04)
    bw,bh=int(width*.85),int(height*.12)
    radius=max(2,int(min(width,height)*.022))
    draw.rounded_rectangle((bx,by,bx+bw,by+bh),radius=radius,fill="#fffdf7",
                           outline="#c1b6a5",width=max(1,width//420))
    rows,font,line_height=_caption_layout(draw,caption,bw-int(width*.12),bh*.75,
                                          max(14,int(min(width,height)*.043)))
    leading=line_height*1.18
    start=by+(bh-leading*len(rows))/2
    for i,row in enumerate(rows):
        b=draw.textbbox((0,0),row,font=font)
        draw.text((bx+(bw-(b[2]-b[0]))/2-b[0],start+i*leading-b[1]),row,font=font,fill=INK)


def _city_ground_mode(actors,width,setting=""):
    """Keep feet and explicitly pedestrian spaces outside vehicle lanes."""
    if any(word in str(setting).casefold() for word in ("plaza","town square","city square","pedestrian square")):
        return "plaza"
    if not actors:
        return "road"
    if len(actors)>1:
        return "plaza"
    actor=actors[0]
    cx,s=actor["cx"],actor["scale"]
    # Foot sweep includes the furthest walking position and the shoe.
    if cx+82*s<=width*.58:
        return "road_right"
    if cx-82*s>=width*.42:
        return "road_left"
    return "plaza"


def _render_native(scene, output, width, height, time_seconds):
    style_profile=resolve_style(scene)
    studio=(style_profile.name!=LEGACY.name and scene.get("studio_backdrop") is True)
    image=Image.new("RGB",(width,height),"#fffaf0")
    setting=str(scene.get("setting",""))
    visual_type=str(scene.get("visual_type","illustration")).lower()
    names=scene.get("characters") or ([] if visual_type=="environment" else ["Main character"])
    if isinstance(names,str):
        names=[names]
    names=[str(x) for x in names[:8]]
    active,mood,gesture=_scene_performance(scene,names)
    camera=camera_name(scene.get("camera","medium"))
    composition=str(scene.get("composition","")).lower()
    bubble=str(scene.get("on_screen_text","")).strip()[:70]
    props=_prop_kinds(scene.get("props"))
    action_words=(str(scene.get("action",""))+" "+str(scene.get("motion",""))).lower()
    hold_phone=any(x in action_words for x in ("read","message","phone","call","text"))
    actors,prop_bounds=_scene_layout(width,height,names,camera,composition,gesture,props,bool(bubble),
                                     interaction=(gesture=="point" and "table" in props),
                                     active_index=active,hold_phone=hold_phone)
    # The ground plane follows the rear rank or camera elevation; depth is
    # composited from back to front without changing cast identity.
    ground_ratio=None
    if any(a["depth"] for a in actors):
        ground_ratio=min(a["floor"] for a in actors)/height-.055
    elif camera in ("high_angle","overhead"):
        ground_ratio=.54
    elif camera=="low_angle":
        ground_ratio=.81
    projection=camera_geometry(width,height,actors,camera,composition,ground_ratio)
    if actors and setting_kind(setting)=="city":
        if prop_bounds is None and camera not in ("close_up","medium_close_up","extreme_close_up"):
            actors,projection=metric_stage(width,height,actors,camera,composition,bool(bubble))
        else:
            projection=metric_projection(width,height,actors,camera,composition,
                                         horizon=projection["horizon"])
    if actors and setting_kind(setting)=="indoor":
        room_projection=metric_room_projection(width,height,actors,camera,composition)
        if room_projection is not None:
            projection=room_projection
    street_mode=_city_ground_mode(actors,width,setting)
    if projection.get("metric"):
        projection["street_axis"]=street_axis(width,actors,projection,street_mode)
    if studio:
        studio_backdrop(image)
    else:
        _background(image,setting,visual_type,projection["base"]/height,scene.get("visual_intent",""),
                    scene.get("suggested_assets") or (),street_mode,projection)
        image=apply_background_focus(image,camera,actors,projection,composition)
    lighting=sky_palette((setting+" "+str(scene.get("visual_intent",""))).lower())[2]
    if not studio:
        image=light_background(image,setting,lighting,projection,composition)
    draw=ImageDraw.Draw(image,"RGBA")
    # Paint all shadows under the cast before any actor can obscure another.
    for name,actor in zip(names,actors):
        soft_cast_shadow(image,actor,light_direction(setting,composition),lighting,name,
                         max(0.,float(time_seconds)))
    for i in sorted(range(len(actors)),key=lambda i:(actors[i]["depth"],actors[i]["floor"])):
        name,actor=names[i],actors[i]
        facing=actor["facing"]
        if i!=active:
            facing=1 if actors[active]["cx"]>actor["cx"] else -1
        reaction="neutral" if mood in ("angry","sad","worried") else "happy" if mood=="happy" and len(actors)>1 else "neutral"
        if style_profile.name==CHARACTER_V2.name:
            from .character_model import render_character
            render_character(image,actor,name,mood if i==active else reaction,
                             max(0.,float(time_seconds)),composition,lighting,
                             light_direction(setting,composition),facing)
            continue
        _draw_character(draw,actor["cx"],actor["floor"],actor["scale"],name,
                        mood if i==active else reaction,actor["gesture"],
                        max(0.0,float(time_seconds)),
                        (str(scene.get("action",""))+" "+str(scene.get("motion",""))) if i==active else "breathe",i,
                        facing,actor["held_phone"],actor["point_down"],lighting,
                        look_to=(i!=active and len(actors)>1),
                        key_light=light_direction(setting,composition),surface_image=image,
                        view=view_yaw(composition,i!=active and len(actors)>1,actor["held_phone"]),
                        style_profile=style_profile)
    _scene_props(draw,props,prop_bounds,interactive=any(a["point_down"] for a in actors),lighting=lighting,projection=projection)
    if not studio:
        image=add_foreground_layer(image,setting,lighting,camera,actors,prop_bounds,composition)
        image=cinematic_finish(image,lighting,actors,composition)
    if bubble:
        _draw_caption(ImageDraw.Draw(image,"RGBA"),width,height,bubble)
    path=Path(output)
    path.parent.mkdir(parents=True,exist_ok=True)
    image.save(path,format="PNG",optimize=True)
    return path


def render_cartoon_scene(scene: dict[str, Any], output: str | Path, *,
                         width: int = 1080, height: int = 1920,
                         time_seconds: float = 0.0) -> Path:
    """Render an offline frame with the selected illustration or 3D character mode."""
    if width < 320 or height < 240:
        raise ValueError("Canvas is too small")
    if not math.isfinite(float(time_seconds)):
        raise ValueError("time_seconds must be finite")
    path=Path(output)
    path.parent.mkdir(parents=True,exist_ok=True)
    if scene.get("style_mode")=="brick_world":
        from .brick_renderer import render_brick_scene
        resolve_style(scene)
        return render_brick_scene(scene,output,width=width,height=height,time_seconds=time_seconds)
    factor=3
    with tempfile.TemporaryDirectory(prefix="cartoon-hires-") as temp_dir:
        high=Path(temp_dir)/"frame.png"
        _render_native(scene,high,width*factor,height*factor,float(time_seconds))
        with Image.open(high) as rendered:
            final=rendered.resize((width,height),Image.Resampling.LANCZOS)
            final.save(path,format="PNG",optimize=True)
    return path
