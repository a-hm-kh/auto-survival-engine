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

INK = "#26313b"
PALETTE = ["#3f7898", "#bd624e", "#63866d", "#8b719e", "#c18a3d", "#477f7b"]
SKINS = ["#f1c5a2", "#dca27f", "#bd8061", "#efb894", "#9b654d", "#e7b18d"]
HAIRS = ["#302d2b", "#59392e", "#252a35", "#79543a", "#3d302b", "#a36a3c"]
OUTLINES = "#28333c"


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


def _background(image, setting, visual_type, ground_ratio=None):
    draw = ImageDraw.Draw(image)
    w, h = image.size
    words = setting.lower()
    indoor = any(x in words for x in ("room", "house", "home", "office", "kitchen",
                                       "restaurant", "bedroom", "shop", "classroom"))
    city = visual_type == "environment" or any(x in words for x in ("city", "street", "urban"))
    if indoor:
        _gradient(image, "#e9d8c6", "#f7e9d8")
        draw = ImageDraw.Draw(image)
        floor_y = int(h*(.70 if ground_ratio is None else ground_ratio))
        draw.rectangle((0, floor_y, w, h), fill="#b98c6b")
        # Warm wall panels, skirting and floorboard perspective.
        draw.rectangle((0, int(h*.08), w, int(h*.11)), fill="#d7bda4")
        for x in (int(w*.04), int(w*.96)):
            draw.line((x, int(h*.12), x, floor_y), fill="#e1cbb5", width=max(2,w//300))
        draw.rectangle((0, floor_y-int(h*.012), w, floor_y+int(h*.012)), fill="#8f6c55")
        for i in range(1, 7):
            y = floor_y + int(h*.045*i)
            draw.line((0,y,w,y), fill="#a77c5e", width=max(1,w//700))
        # Window with frame, sill and soft outdoor shapes.
        wx, wy, ww, wh = int(w*.07), int(h*.16), int(w*.27), int(h*.27)
        draw.rounded_rectangle((wx-8,wy-8,wx+ww+8,wy+wh+8), radius=12,
                               fill="#fff5e8", outline=INK, width=max(3,w//240))
        draw.rectangle((wx,wy,wx+ww,wy+wh), fill="#a9d2df")
        sr=int(min(ww,wh)*.13)
        sx,sy=wx+int(ww*.72),wy+int(wh*.25)
        draw.ellipse((sx-sr,sy-sr,sx+sr,sy+sr),fill="#f6d58a")
        draw.polygon([(wx,wy+int(wh*.78)),(wx+int(ww*.35),wy+int(wh*.42)),
                      (wx+int(ww*.62),wy+int(wh*.76)),(wx+ww,wy+int(wh*.48)),
                      (wx+ww,wy+wh),(wx,wy+wh)],fill="#8cae91")
        draw.line((wx+ww//2,wy,wx+ww//2,wy+wh),fill="#fff5e8",width=max(5,w//180))
        draw.line((wx,wy+wh//2,wx+ww,wy+wh//2),fill="#fff5e8",width=max(5,w//180))
        # Wall picture and plant.
        px, py = int(w*.76), int(h*.18)
        draw.rounded_rectangle((px,py,px+int(w*.15),py+int(h*.16)),radius=8,
                               fill="#f5eee2",outline=INK,width=max(3,w//300))
        draw.rectangle((px+int(w*.012),py+int(h*.012),px+int(w*.138),py+int(h*.145)),fill="#b7c9b0")
        draw.ellipse((px+int(w*.04),py+int(h*.05),px+int(w*.11),py+int(h*.12)),fill="#e8c47d")
        tx, ty = int(w*.88), floor_y-int(h*.08)
        draw.polygon([(tx-int(w*.045),ty),(tx+int(w*.045),ty),(tx+int(w*.03),ty+int(h*.08)),
                      (tx-int(w*.03),ty+int(h*.08))],fill="#b96f52",outline=INK)
        for dx, dy in ((-1,0),(0,-1),(1,0)):
            draw.ellipse((tx+dx*int(w*.025)-int(w*.025),ty+dy*int(h*.05)-int(h*.035),
                          tx+dx*int(w*.025)+int(w*.025),ty+dy*int(h*.05)+int(h*.035)),
                         fill="#64866b",outline="#42624d",width=max(2,w//450))
        return "indoor"
    if city:
        _gradient(image, "#a9c8d8", "#e7e6dc")
        draw = ImageDraw.Draw(image)
        # Distant skyline with muted atmospheric contrast.
        horizon = int(h*(.72 if ground_ratio is None else ground_ratio))
        buildings = [
            (.00,.29,.38,"#8da6b2"),(.18,.22,.54,"#9cafb8"),(.38,.25,.43,"#839ba8"),
            (.61,.20,.60,"#91a7b0"),(.80,.23,.46,"#9aadb3")
        ]
        for index,(x,bw,bh,color) in enumerate(buildings):
            left,right=int(w*x),int(w*(x+bw))
            top=int(horizon*(1-bh))
            draw.rectangle((left,top,right,horizon),fill=color)
            # Facade edges and rooftop fixtures follow the building geometry,
            # rather than independent screen coordinates.
            draw.rectangle((left,top,min(right,left+int(w*.014)),horizon),
                           fill=_shade(color,"#596e79",.22))
            draw.line((left,top,right,top),fill=_shade(color,"#eef1e8",.35),
                      width=max(1,w//300))
            if index in (1,3):
                xx=(left+right)//2
                antenna_top=top-int(h*.055)
                draw.line((xx,antenna_top,xx,top+max(2,w//200)),
                          fill="#718992",width=max(1,w//300))
                cross_y=antenna_top+int(h*.012)
                draw.line((xx-int(w*.025),cross_y,xx+int(w*.025),cross_y),
                          fill="#718992",width=max(1,w//350))
            for yy in range(top+int(h*.035),horizon-int(h*.02),int(h*.065)):
                for xx in range(left+int(w*.025),right-int(w*.02),int(w*.055)):
                    draw.rectangle((xx,yy,xx+int(w*.025),yy+int(w*.03)),fill="#e8d9ad")
        draw.rectangle((0,horizon,w,h),fill="#aaa9a1")
        # A separate pavement and narrower perspective road leave room for pedestrians.
        draw.polygon([(int(w*.45),horizon),(int(w*.62),horizon),(int(w*.82),h),(int(w*.29),h)],
                     fill="#656d73")
        for a,b in ((.45,.29),(.62,.82)):
            draw.line((int(w*a),horizon,int(w*b),h),fill="#e1d6b9",width=max(2,w//180))
        for t in (.12,.34,.65):
            y=int(horizon+(h-horizon)*t)
            draw.line((int(w*.535),y,int(w*.535),y+int(h*.035*(1+t))),
                      fill="#e8dcb9",width=max(1,int(w*.006*t)))
        rr=int(min(w,h)*.055)
        sx,sy=int(w*.84),int(h*.075)
        draw.ellipse((sx-rr,sy-rr,sx+rr,sy+rr),fill="#f4d18a")
        return "city"
    _gradient(image, "#a8cfdf", "#e8e5d7")
    draw = ImageDraw.Draw(image)
    w,h=image.size
    # Sun glow, layered hills and foreground grass.
    rr=int(min(w,h)*.065)
    sx,sy=int(w*.85),int(h*.055)
    draw.ellipse((sx-rr,sy-rr,sx+rr,sy+rr),fill="#f5d58b")
    draw.ellipse((-int(w*.18),int(h*.43),int(w*.53),int(h*.91)),fill="#9db99b")
    draw.ellipse((int(w*.39),int(h*.45),int(w*1.14),int(h*.91)),fill="#7fa58b")
    ground=.70 if ground_ratio is None else ground_ratio
    draw.rectangle((0,int(h*ground),w,h),fill="#8fae7f")
    draw.polygon([(0,int(h*.83)),(int(w*.18),int(h*.75)),(int(w*.45),int(h*.83)),
                  (int(w*.7),int(h*.74)),(w,int(h*.82)),(w,h),(0,h)],fill="#789b70")
    # The path widens toward the camera, grounding subjects in the park.
    if any(x in words for x in ("park","path","trail","garden")):
        path_points=[(int(w*.47),int(h*.72)),(int(w*.55),int(h*.72)),
                     (int(w*.62),int(h*.84)),(int(w*.88),h),
                     (int(w*.18),h),(int(w*.37),int(h*.84))]
        draw.polygon(path_points,fill="#b9ac8b")
        draw.line(path_points[:4],fill="#9d987b",width=max(1,w//280),joint="curve")
    # Distant tree silhouettes add depth without competing with the subject.
    for x,y,r in ((.10,.60,.075),(.88,.58,.09),(.96,.65,.06)):
        cx,cy=int(w*x),int(h*y); rr=int(w*r)
        draw.rectangle((cx-int(rr*.12),cy,cx+int(rr*.12),int(h*.20)+cy),fill="#795f4c")
        for ox,oy,scale in ((0,0,1),(-.5,.25,.75),(.5,.2,.8)):
            rad=int(rr*scale)
            draw.ellipse((cx+int(ox*rr)-rad,cy+int(oy*rr)-rad,
                          cx+int(ox*rr)+rad,cy+int(oy*rr)+rad),fill="#648b6c")
    return "outdoor"


def _shade(color, target, amount):
    a = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
    b = tuple(int(target[i:i+2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(x+(y-x)*amount):02x}" for x,y in zip(a,b))


def _walking_pose(phase):
    """Alternating steps with one foot planted throughout the cycle."""
    stride=math.cos(phase*math.tau*1.25)
    return [(-1,-33-22*stride,max(0,stride)*20),
            (1,33-22*stride,max(0,-stride)*20)]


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
    mood=("surprised" if has("surpris","shock","startl","discover","realiz") else
          "happy" if has("smil","laugh","celebrat","happy","cheer","delight") else
          "sad" if has("sad","cry","regret","griev") else
          "angry" if has("angry","furious","frustrat") else
          "worried" if has("worr","anxious","nervous","fear") else "neutral")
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


def _draw_character(draw, cx, floor, s, name, mood, gesture, phase, motion, index,
                    facing=1, held_phone=False, point_down=False):
    """Draw a connected 390-unit silhouette, with a separate head and torso."""
    ident = _identity(name)
    skin, hair, shirt = ident["skin"], ident["hair"], ident["shirt"]
    skin_shadow = _shade(skin, "#814b43", .25)
    shirt_shadow = _shade(shirt, INK, .28)
    shirt_light = _shade(shirt, "#fff5db", .28)
    hair_light = _shade(hair, "#e2b58a", .23)
    build = ident["build"]
    face = (45, 50, 54)[ident["face"]]
    garment = ident["garment"]
    skin_light = _shade(skin, "#ffe8cd", .28)
    seam = _shade(shirt, INK, .17)
    sw = max(1, round(2.6*s))
    top = floor - 390*s
    motion = str(motion).lower()
    nod = math.sin(phase*math.tau*1.15)*4 if "nod" in motion or "agree" in motion else 0
    breath = (math.sin(phase*math.tau*.55)+1)*2 if any(
        x in motion for x in ("breath", "inhale", "exhale")) else 0

    def p(x,y):
        return (round(cx+facing*x*s), round(top+y*s))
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
    def limb(points,color,width):
        line(points,INK,width+4)
        line(points,color,width)
        x,y=points[-1]
        ellipse(x-width/2,y-width/2,x+width/2,y+width/2,color)
    def hand(x,y):
        path([((x-9,y-9),(x-14,y-2),(x-12,y+8),(x-6,y+11)),
              ((x-6,y+11),(x+1,y+15),(x+10,y+11),(x+11,y+3)),
              ((x+11,y+3),(x+13,y-5),(x+8,y-10),(x+4,y-8)),
              ((x+4,y-8),(x+1,y-14),(x-6,y-13),(x-9,y-9))],skin)
        line([(x-5,y+2),(x-1,y+5),(x+5,y+4)],skin_shadow,1.3)
        line([(x-6,y-4),(x-2,y-7)],skin_light,1.8)

    if not held_phone:
        ellipse(-71,379,71,398,"#6e7466")
    # Legs start at the pelvis, not inside the head or shoulders.
    pants = ident["pants"]
    stepping=_walking_pose(phase) if gesture=="walk" else [(-1,-35,0),(1,35,0)]
    # Paint the raised foot first; one sole always remains on the ground.
    for sign,end,lift in sorted(stepping,key=lambda item:-item[2]):
        x=sign*25*build
        knee=(x+end)*.5+(sign*lift*.5)
        ankle=372-lift
        leg_fill=_shade(pants,INK,.12) if lift>0 else pants
        path([((x-19,252),(x-21,285),(knee-16,320-lift*.5),(end-13,ankle)),
              ((end-13,ankle),(end-7,ankle+5),(end+6,ankle+5),(end+13,ankle)),
              ((end+13,ankle),(knee+15,326-lift*.5),(x+21,284),(x+19,252)),
              ((x+19,252),(x+5,250),(x-4,250),(x-19,252))],leg_fill)
        poly([(x+6,264),(x+17,263),(end+12,ankle-3),(end+3,ankle)],
             _shade(leg_fill,INK,.30),None)
        line([(x-10,278),(knee-5,315-lift*.5),(end-7,ankle-19)],
             _shade(leg_fill,"#a9b5b4",.25),1.8)
        line([(end-8,ankle-15),(end+6,ankle-17)],_shade(leg_fill,INK,.22),1.6)
        path([((end-14,366-lift),(end-21,368-lift),(end-23,373-lift),(end-24,379-lift)),
              ((end-24,379-lift),(end-25,388-lift),(end-19,390-lift),(end-10,390-lift)),
              ((end-10,390-lift),(end+6,390-lift),(end+20,390-lift),(end+23,386-lift)),
              ((end+23,386-lift),(end+25,377-lift),(end+14,373-lift),(end+9,367-lift)),
              ((end+9,367-lift),(end+1,364-lift),(end-8,364-lift),(end-14,366-lift))],"#303944")
        line([(end-21,384-lift),(end-9,386-lift),(end+19,385-lift)],"#a0a9a9",2.4)
        line([(end-8,372-lift),(end+5,372-lift)],"#788a94",1.8)

    shoulder=143-breath
    left=[(-43*build,shoulder+11),(-65,198),(-64,249)]
    right=[(43*build,shoulder+11),(65,198),(64,249)]
    if held_phone:
        right=[(43*build,shoulder+11),(79,210),(91,172)]
    elif gesture=="wave":
        swing=math.sin(phase*math.tau*1.15)*12
        right=[(43*build,shoulder+11),(79,139),(94+swing,79)]
    elif gesture=="point":
        right=([(43*build,shoulder+11),(79,195),(113,215)] if point_down else
               [(43*build,shoulder+11),(82,156),(121,141)])
    elif gesture=="talk":
        beat=math.sin(phase*math.tau*1.35)
        left=[(-43*build,shoulder+11),(-77,193),(-91,174+11*beat)]
        right=[(43*build,shoulder+11),(77,190),(93,170-14*beat)]
    elif gesture=="walk":
        beat=math.cos(phase*math.tau*1.25)
        left=[(-43*build,shoulder+11),(-59,196+8*beat),(-57-14*beat,242+13*beat)]
        right=[(43*build,shoulder+11),(59,196-8*beat),(57-14*beat,242-13*beat)]
    elif gesture=="think":
        left=[(-43*build,shoulder+11),(-57,214),(-22,223)]
        right=[(43*build,shoulder+11),(70,184),(51,113)]
    for points in (left,right):
        limb(points,skin,19)
        # Separate sleeve, cuff and forearm; use the actual shoulder-to-elbow axis.
        a,e=points[:2]
        cuff=(a[0]+(e[0]-a[0])*.58,a[1]+(e[1]-a[1])*.58)
        dx,dy=e[0]-a[0],e[1]-a[1]
        length=max(1,math.hypot(dx,dy))
        nx,ny=-dy/length*12,dx/length*12
        poly([(a[0]+nx,a[1]+ny),(cuff[0]+nx,cuff[1]+ny),
              (cuff[0]-nx,cuff[1]-ny),(a[0]-nx,a[1]-ny)],shirt)
        line([(cuff[0]+nx*.78,cuff[1]+ny*.78),
              (cuff[0]-nx*.78,cuff[1]-ny*.78)],shirt_light,2.4)
        hand(*points[-1])
    if gesture=="wave" and not held_phone:
        x,y=right[-1]
        for j in range(4):
            line([(x-7+j*5,y-7),(x-9+j*6,y-19)],skin,5)
    elif gesture=="point" and not held_phone:
        x,y=right[-1]
        tip=y+12 if point_down else y-5
        line([(x+5,y-3),(x+22,tip)],INK,7)
        line([(x+5,y-3),(x+22,tip)],skin,4)

    # Neck overlaps the shoulder seam and sits behind the jaw.
    draw.rounded_rectangle(box(-17,108+nod,17,150),radius=max(1,round(8*s)),
                           fill=skin_shadow,outline=INK,width=sw)
    b=build
    path([((-16,135),(-27,135),(-42*b,134),(-54*b,145)),
          ((-54*b,145),(-65*b,155),(-54*b,173),(-48*b,187)),
          ((-48*b,187),(-47*b,215),(-44*b,244),(-43*b,265)),
          ((-43*b,265),(-15,271),(15,271),(43*b,265)),
          ((43*b,265),(44*b,244),(47*b,215),(48*b,187)),
          ((48*b,187),(54*b,173),(65*b,155),(54*b,145)),
          ((54*b,145),(42*b,134),(27,135),(16,135)),
          ((16,135),(9,153),(-9,153),(-16,135))],shirt)
    path([((30*b,149),(44*b,155),(48*b,167),(42*b,190)),
          ((42*b,190),(39*b,217),(40*b,249),(32*b,264)),
          ((32*b,264),(24*b,266),(17*b,266),(14*b,266)),
          ((14*b,266),(27*b,230),(26*b,185),(30*b,149))],shirt_shadow,None)
    line([(-31*b,177),(-29*b,196),(-30*b,216)],shirt_light,2.4)
    line([(-35*b,246),(-18*b,251),(-8*b,251)],seam,1.8)
    line([(19*b,236),(30*b,231)],seam,1.6)
    if garment==0:
        poly([(-17,137),(0,154),(-14,166),(-25,146)],"#f1eadc")
        poly([(17,137),(0,154),(14,166),(25,146)],"#f1eadc")
        for y in (178,202,226):
            ellipse(-2,y,2,y+4,shirt_light)
    elif garment==1:
        line([(-18,137),(-10,151),(0,155),(10,151),(18,137)],shirt_light,5)
        line([(-12,257),(12,257)],shirt_light,2)
    else:
        line([(0,157),(0,264)],shirt_shadow,3)
        poly([(-35,204),(-12,204),(-12,225),(-24,230),(-35,225)],shirt_light,None)

    # Face contour: distinct widths and jaw shapes, hair on top of the scalp.
    def hp(x,y): return (x,y+nod)
    def hpath(segments,color,outline=INK,width=sw):
        path([tuple(hp(*v) for v in seg) for seg in segments],color,outline,width)
    for sign in (-1,1):
        x=sign*face
        ellipse(x-10,52+nod,x+10,79+nod,skin,INK)
        ellipse(x-4,59+nod,x+4,73+nod,skin_shadow)
        line([(x-2,63+nod),(x+1,61+nod),(x+3,66+nod)],skin_light,1.5)
    jaw=face*(.65 if ident["face"]==0 else .84)
    hpath([((0,5),(-face,2),(-face-3,26),(-face,60)),
           ((-face,60),(-face,90),(-jaw,116),(0,124)),
           ((0,124),(jaw,116),(face,90),(face,60)),
           ((face,60),(face+3,26),(face,2),(0,5))],skin)
    hpath([((face-3,51),(face-4,85),(jaw,112),(0,122)),
           ((0,122),(22,112),(34,88),(face-3,51))],skin_shadow,None)
    style=ident["hair_style"]
    hpath([((-face,54),(-face-10,27),(-face-4,-3),(0,0)),
           ((0,0),(face+10,-6),(face+9,27),(face,54)),
           ((face,54),(face-7,33),(face-13,23),(face-20,25)),
           ((face-20,25),(8,38),(-8,9),(-face+10,39)),
           ((-face+10,39),(-face+5,43),(-face,55),(-face,54))],hair)
    if style==1:
        for x in (-32,-12,8,28):
            ellipse(x-15,-4+nod,x+15,23+nod,hair,INK,max(1,sw//2))
    elif style==2:
        poly([(-face,29+nod),(-37,1+nod),(-22,12+nod),(-7,-8+nod),
              (7,9+nod),(26,-5+nod),(face,24+nod)],hair)
    elif style==3:
        ellipse(-face-5,20+nod,-face+12,65+nod,hair)
        ellipse(face-12,20+nod,face+5,65+nod,hair)
    # Curved highlights follow the hair mass instead of zig-zag markings.
    for j in range(3):
        x=-31+j*19
        pts=_bezier(p(x-7,18+nod),p(x+1,8+nod),p(x+13,5+nod),p(x+23,12+nod))
        _line(draw,pts,hair_light,max(1,round(1.7*s)))

    eyes=63+nod
    blink=2.82 < phase%3.7 < 2.98
    for sign in (-1,1):
        x=sign*21
        by=eyes-16
        if mood=="surprised":
            by-=7
        tilt=sign*5 if mood in ("sad","angry","worried") else 0
        if mood=="angry":
            tilt=-tilt
        bw=11*ident["brow"]
        pts=_bezier(p(x-bw,by-tilt),p(x-4,by-4),p(x+4,by-4),p(x+bw,by+tilt))
        _line(draw,pts,hair,max(1,round(3.2*s)))
        if blink:
            line([(x-10,eyes),(x+10,eyes)],INK,2.5)
        else:
            eh=11 if mood=="surprised" else 8
            path([((x-12,eyes),(x-6,eyes-eh-3),(x+6,eyes-eh-3),(x+12,eyes)),
                  ((x+12,eyes),(x+7,eyes+eh),(x-7,eyes+eh),(x-12,eyes))],
                 "#fffaf1",INK,max(1,sw//2))
            gaze=3 if gesture in ("point","talk") else 0
            ellipse(x-5+gaze,eyes-5,x+5+gaze,eyes+6,ident["iris"],INK,max(1,sw//3))
            ellipse(x-2+gaze,eyes-3,x+3+gaze,eyes+4,INK)
            ellipse(x-3+gaze,eyes-4,x+0+gaze,eyes-1,"#ffffff")
            pts=_bezier(p(x-12,eyes),p(x-6,eyes-eh-3),p(x+6,eyes-eh-3),p(x+12,eyes))
            _line(draw,pts,hair,max(1,round(1.5*s)))
        ellipse(x-8,eyes+15,x+8,eyes+20,_shade(skin,"#b65350",.16))
    n=ident["nose"]
    line([(1,eyes+4),(-3-n,eyes+15),(3+n,eyes+19)],skin_shadow,1.8)
    ellipse(1,eyes+16,4+n,eyes+19,skin_shadow)
    line([(3,eyes+7),(4,eyes+12)],skin_light,1.5)
    my=99+nod
    if mood=="happy":
        hpath([((-17,99),(-8,106),(8,106),(17,99)),
               ((17,99),(9,119),(-9,119),(-17,99))],"#733e3c")
        line([(-12,my+4),(0,my+7),(12,my+4)],"#fff3df",3)
    elif mood=="surprised" or (gesture=="talk" and math.sin(phase*math.tau*2)>0):
        ellipse(-8,my-2,8,my+13,"#743e3c",INK,max(1,sw//2))
    elif mood=="sad":
        pts=_bezier(p(-13,my+7),p(-6,my-3),p(6,my-3),p(13,my+7))
        _line(draw,pts,INK,max(1,round(2.5*s)))
        line([(-5,my+10),(5,my+10)],skin_shadow,1.5)
    elif mood=="angry":
        line([(-12,my+3),(0,my),(12,my+3)],INK,3)
    elif mood=="worried":
        path([((-11,my+3),(-6,my-7),(5,my-7),(11,my+3)),
              ((11,my+3),(4,my+6),(-4,my+6),(-11,my+3))],"#743e3c",INK,max(1,sw//2))
    else:
        line([(-12,my),(0,my+3),(12,my)],INK,2.4)
    if held_phone:
        # The phone is held at chest height, never floating across the face.
        draw.rounded_rectangle(box(77,139,105,185),radius=max(1,round(5*s)),
                               fill="#293d4c",outline=INK,width=sw)
        draw.rounded_rectangle(box(81,144,101,176),radius=max(1,round(2*s)),fill="#a9d2df")
        line([(85,152),(97,152)],"#f0f8fa",2)
        line([(85,159),(95,159)],"#f0f8fa",2)
        ellipse(83,174,94,186,skin,INK,max(1,sw//2))


def _prop_kinds(props):
    if isinstance(props,str):
        props=[props]
    words=set(re.findall("[a-z]+"," ".join(str(x).lower() for x in (props or []))))
    aliases={"table":("table","desk","counter"),"book":("book","notebook","journal"),
             "phone":("phone","mobile","smartphone"),"laptop":("laptop","computer","monitor"),
             "box":("box","boxes","crate","carton")}
    return [kind for kind, terms in aliases.items() if any(
        term in words or term+"s" in words for term in terms)]


def _stage_rows(width,height,ranges,poses,facings,active_index,camera,bubble):
    """Portrait ensemble: foreground and rear ranks with protected faces."""
    count=len(ranges)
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
        spans=sum(ranges[i][1]-ranges[i][0] for i in indices)
        return min((width-2*margin-gap*(len(indices)-1))/spans,max_height/403)
    # Reserve the foreground width budget first so a crowded lead rank
    # never forces the rear rank to appear larger or collapse the layout.
    front_width_scale=fit(front,height*.60)
    rear_scale=min(fit(rear,min(rear_floor-top,height*(.43 if camera=="wide" else .48))),
                   front_width_scale*.84)
    rear_face_bottom=rear_floor-266*rear_scale
    front_scale=fit(front,min(height*.60,front_floor-rear_face_bottom-height*.025))
    # Do not fake depth when there is too little separation for readable faces.
    if front_scale<rear_scale*.92:
        return None
    result=[None]*count
    for indices,scale,floor,depth in ((rear,rear_scale,rear_floor,0),
                                      (front,front_scale,front_floor,1)):
        occupied=sum((ranges[i][1]-ranges[i][0])*scale for i in indices)+gap*(len(indices)-1)
        spare=max(0,width-2*margin-occupied)
        start=margin+spare*(.38 if depth==0 else .62)
        for i in indices:
            lo,hi=ranges[i]
            span=(hi-lo)*scale
            cx=start-lo*scale
            result[i]={"cx":cx,"floor":floor,"scale":scale,"gesture":poses[i],
                       "facing":facings[i],"held_phone":False,"point_down":False,
                       "depth":depth,"bounds":(start,floor-403*scale,start+span,floor+9*scale)}
            start+=span+gap
    return result


def _scene_layout(width,height,names,camera,composition,gesture,props,bubble=False,
                  interaction=False,active_index=0):
    """Fit pose envelopes; allow a side table between actors when requested.

    The interaction surface is contained in the gap between the protected
    body silhouettes. All other props remain in their own foreground band.
    """
    count=len(names)
    held=(count==1 and camera=="close_up" and props==["phone"])
    furniture=bool(props) and not held
    interactive=(interaction and count==2 and camera=="medium" and
                 gesture=="point" and "table" in props and len(props)<=3)
    group_table=(interaction and 3<=count<=4 and camera=="medium" and
                 gesture=="point" and "table" in props)
    top=height*(.24 if bubble else .095)
    bottom=height*(.84 if group_table else .82 if interactive else .73 if furniture else
                   .93 if camera=="low_angle" else .79 if camera in ("high_angle","overhead") else
                   .83 if camera=="wide" else .88)
    margin=width*.06
    gap=width*.025
    # The active hand extends to one side only. Reserve its complete swept
    # silhouette without wasting the same amount of space on the other side.
    extents={"point":(-86,150),"wave":(-86,125),"talk":(-110,110),
             "rest":(-86,86),"walk":(-100,100),"think":(-86,90)}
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
    if width<height and 4<=count<=6 and not furniture and camera in ("medium","wide"):
        staged=_stage_rows(width,height,ranges,poses,facings,active_index,camera,bubble)
        if staged is not None:
            return staged,None
    spans=[hi-lo for lo,hi in ranges]
    close=(camera=="close_up" and count==1 and not furniture)
    target_height=(bottom-top)*(.73 if camera=="wide" else .87 if camera in ("high_angle","overhead") else 1)
    if close:
        target_height=height*1.18
    scale=min((width-2*margin-gap*(count-1))/sum(spans),target_height/405)
    group=sum(spans)*scale+gap*(count-1)
    spare=width-2*margin-group
    start=margin+max(0,spare)*align
    floor=(top+403*scale if close else bottom)
    if close:
        floor=max(floor,height*1.08)
        floor=min(floor,height*.40+390*scale)
    result=[]
    for i,((lo,hi),span) in enumerate(zip(ranges,spans)):
        cx=start-lo*scale
        result.append({"cx":cx,"floor":floor,"scale":scale,"gesture":poses[i],
                       "facing":facings[i],"held_phone":held,
                       "point_down":(interactive or group_table) and i==active_index,
                       "depth":0,"bounds":(start,floor-403*scale,start+span*scale,floor+9*scale)})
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


def _scene_props(draw,kinds,bounds,interactive=False):
    """Place explicit objects on a common, grounded support surface."""
    if not bounds:
        return
    l,t,r,b=bounds
    w,h=r-l,b-t
    sw=max(1,round(min(w,h)*.016))
    surface=t+h*(.48 if interactive else .57)
    detail_h=h*(.72 if interactive else 1)
    draw.ellipse((l,b-h*.12,r,b),fill="#777269")
    for x in (l+w*.12,r-w*.12):
        draw.rounded_rectangle((x-w*.025,surface,x+w*.025,b-h*.04),
                               radius=sw,fill="#79553d",outline=INK,width=sw)
    draw.polygon([(l+w*.06,surface-h*.10),(r-w*.06,surface-h*.10),
                  (r,surface),(l,surface)],fill="#c69a6b",outline=INK)
    draw.rounded_rectangle((l,surface,r,surface+h*.10),radius=sw*2,
                           fill="#986746",outline=INK,width=sw)
    items=[x for x in kinds if x!="table"]
    cell=w*.88/max(1,len(items))
    for i,kind in enumerate(items):
        cx=l+w*.06+cell*(i+.5)
        ow=min(cell*.79,detail_h*.76)
        y=surface-detail_h*.045
        if kind=="book":
            draw.polygon([(cx-ow/2,y-detail_h*.20),(cx,y-detail_h*.14),(cx+ow/2,y-detail_h*.20),
                          (cx+ow/2,y),(cx,y+detail_h*.025),(cx-ow/2,y)],
                         fill="#f3e5bd",outline=INK)
            _line(draw,[(cx,y-detail_h*.14),(cx,y+detail_h*.025)],"#ad8658",sw)
            for k in range(3):
                yy=y-detail_h*(.13-k*.043)
                _line(draw,[(cx+ow*.10,yy),(cx+ow*.38,yy-detail_h*.025)],"#ad8658",sw)
        elif kind=="phone":
            ow=min(ow,detail_h*.26)
            draw.rounded_rectangle((cx-ow/2,y-detail_h*.48,cx+ow/2,y),radius=sw*3,
                                   fill="#344653",outline=INK,width=sw)
            draw.rounded_rectangle((cx-ow*.38,y-detail_h*.43,cx+ow*.38,y-detail_h*.07),
                                   radius=sw,fill="#a9d2df")
        elif kind=="laptop":
            draw.rounded_rectangle((cx-ow/2,y-detail_h*.47,cx+ow/2,y-detail_h*.07),
                                   radius=sw*2,fill="#344653",outline=INK,width=sw)
            draw.rectangle((cx-ow*.42,y-detail_h*.42,cx+ow*.42,y-detail_h*.13),fill="#a9d2df")
            draw.polygon([(cx-ow/2,y-detail_h*.07),(cx+ow/2,y-detail_h*.07),
                          (cx+ow*.56,y),(cx-ow*.56,y)],fill="#657987",outline=INK)
        elif kind=="box":
            draw.rectangle((cx-ow/2,y-detail_h*.34,cx+ow/2,y),fill="#c18d59",outline=INK,width=sw)
            draw.polygon([(cx-ow/2,y-detail_h*.34),(cx-ow*.34,y-detail_h*.43),
                          (cx+ow*.5,y-detail_h*.43),(cx+ow/2,y-detail_h*.34)],fill="#e1b580",outline=INK)
            draw.rectangle((cx-ow*.08,y-detail_h*.34,cx+ow*.08,y),fill="#f3d9a8")


def _render_native(scene, output, width, height, time_seconds):
    image=Image.new("RGB",(width,height),"#fffaf0")
    setting=str(scene.get("setting",""))
    visual_type=str(scene.get("visual_type","illustration")).lower()
    names=scene.get("characters") or ["Main character"]
    if isinstance(names,str):
        names=[names]
    names=[str(x) for x in names[:8]] or ["Main character"]
    active,mood,gesture=_scene_performance(scene,names)
    camera=str(scene.get("camera","medium")).lower()
    composition=str(scene.get("composition","")).lower()
    bubble=str(scene.get("on_screen_text","")).strip()[:70]
    props=_prop_kinds(scene.get("props"))
    actors,prop_bounds=_scene_layout(width,height,names,camera,composition,gesture,props,bool(bubble),
                                     interaction=(gesture=="point" and "table" in props),active_index=active)
    # The ground plane follows the rear rank or camera elevation; depth is
    # composited from back to front without changing cast identity.
    ground_ratio=None
    if any(a["depth"] for a in actors):
        ground_ratio=min(a["floor"] for a in actors)/height-.055
    elif camera in ("high_angle","overhead"):
        ground_ratio=.54
    elif camera=="low_angle":
        ground_ratio=.81
    _background(image,setting,visual_type,ground_ratio)
    draw=ImageDraw.Draw(image)
    for i in sorted(range(len(actors)),key=lambda i:(actors[i]["depth"],actors[i]["floor"])):
        name,actor=names[i],actors[i]
        _draw_character(draw,actor["cx"],actor["floor"],actor["scale"],name,
                        mood if i==active else "neutral",actor["gesture"],
                        max(0.0,float(time_seconds)),
                        (str(scene.get("action",""))+" "+str(scene.get("motion",""))) if i==active else "",i,
                        actor["facing"],actor["held_phone"],actor["point_down"])
    _scene_props(draw,props,prop_bounds,interactive=any(a["point_down"] for a in actors))
    if bubble:
        bx,by=int(width*.10),int(height*.035)
        bw,bh=int(width*.80),int(height*.095)
        draw.rounded_rectangle((bx,by,bx+bw,by+bh),radius=int(width*.035),
                               fill="#fffdf7",outline=INK,width=max(3,width//220))
        draw.polygon([(int(width*.47),by+bh-2),(int(width*.53),by+bh-2),
                      (int(width*.50),by+bh+int(height*.035))],fill="#fffdf7",outline=INK)
        font=_font(max(18,int(height*.026)),True)
        words=re.sub(r"\s+"," ",bubble)
        while draw.textbbox((0,0),words,font=font)[2] > bw-int(width*.08) and len(words)>8:
            words=words[:-4].rstrip()+"…"
        box=draw.textbbox((0,0),words,font=font)
        draw.text((bx+(bw-(box[2]-box[0]))//2,by+(bh-(box[3]-box[1]))//2),
                  words,font=font,fill=INK)
    path=Path(output)
    path.parent.mkdir(parents=True,exist_ok=True)
    image.save(path,format="PNG",optimize=True)
    return path


def render_cartoon_scene(scene: dict[str, Any], output: str | Path, *,
                         width: int = 1080, height: int = 1920,
                         time_seconds: float = 0.0) -> Path:
    """Render a polished, supersampled 2D cartoon frame without network access."""
    if width < 320 or height < 240:
        raise ValueError("Canvas is too small")
    if not math.isfinite(float(time_seconds)):
        raise ValueError("time_seconds must be finite")
    path=Path(output)
    path.parent.mkdir(parents=True,exist_ok=True)
    factor=3
    with tempfile.TemporaryDirectory(prefix="cartoon-hires-") as temp_dir:
        high=Path(temp_dir)/"frame.png"
        _render_native(scene,high,width*factor,height*factor,float(time_seconds))
        with Image.open(high) as rendered:
            final=rendered.resize((width,height),Image.Resampling.LANCZOS)
            final.save(path,format="PNG",optimize=True)
    return path
