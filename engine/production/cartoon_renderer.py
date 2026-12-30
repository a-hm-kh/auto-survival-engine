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


def _background(image, setting, visual_type):
    draw = ImageDraw.Draw(image)
    w, h = image.size
    words = setting.lower()
    indoor = any(x in words for x in ("room", "house", "home", "office", "kitchen",
                                       "restaurant", "bedroom", "shop", "classroom"))
    city = visual_type == "environment" or any(x in words for x in ("city", "street", "urban"))
    if indoor:
        _gradient(image, "#e9d8c6", "#f7e9d8")
        draw = ImageDraw.Draw(image)
        floor_y = int(h*.70)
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
        draw.ellipse((wx+int(ww*.58),wy+int(wh*.12),wx+int(ww*.83),wy+int(wh*.42)),fill="#f6d58a")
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
        tx, ty = int(w*.88), int(h*.59)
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
        horizon = int(h*.72)
        buildings = [
            (.00,.29,.26,"#8da6b2"),(.18,.22,.38,"#9cafb8"),(.38,.25,.30,"#839ba8"),
            (.61,.20,.43,"#91a7b0"),(.80,.23,.32,"#9aadb3")
        ]
        for x,bw,bh,color in buildings:
            left,right=int(w*x),int(w*(x+bw))
            top=int(horizon*(1-bh))
            draw.rectangle((left,top,right,horizon),fill=color)
            for yy in range(top+int(h*.035),horizon-int(h*.02),int(h*.065)):
                for xx in range(left+int(w*.025),right-int(w*.02),int(w*.055)):
                    draw.rectangle((xx,yy,xx+int(w*.025),yy+int(w*.03)),fill="#e8d9ad")
        draw.rectangle((0,horizon,w,h),fill="#aaa9a1")
        draw.polygon([(int(w*.39),horizon),(int(w*.61),horizon),(int(w*.95),h),(int(w*.05),h)],
                     fill="#656d73")
        draw.line((int(w*.5),horizon,int(w*.5),h),fill="#f4e5b6",width=max(3,w//200))
        draw.ellipse((int(w*.78),int(h*.09),int(w*.88),int(h*.19)),fill="#f4d18a")
        return "city"
    _gradient(image, "#a8cfdf", "#e8e5d7")
    draw = ImageDraw.Draw(image)
    w,h=image.size
    # Sun glow, layered hills and foreground grass.
    draw.ellipse((int(w*.75),int(h*.10),int(w*.89),int(h*.24)),fill="#f5d58b")
    draw.ellipse((-int(w*.18),int(h*.43),int(w*.53),int(h*.91)),fill="#9db99b")
    draw.ellipse((int(w*.39),int(h*.45),int(w*1.14),int(h*.91)),fill="#7fa58b")
    draw.rectangle((0,int(h*.70),w,h),fill="#8fae7f")
    draw.polygon([(0,int(h*.83)),(int(w*.18),int(h*.75)),(int(w*.45),int(h*.83)),
                  (int(w*.7),int(h*.74)),(w,int(h*.82)),(w,h),(0,h)],fill="#789b70")
    # Distant tree silhouettes add depth without competing with the subject.
    for x,y,r in ((.10,.60,.075),(.88,.58,.09),(.96,.65,.06)):
        cx,cy=int(w*x),int(h*y); rr=int(w*r)
        draw.rectangle((cx-int(rr*.12),cy,cx+int(rr*.12),int(h*.20)+cy),fill="#795f4c")
        for ox,oy,scale in ((0,0,1),(-.5,.25,.75),(.5,.2,.8)):
            rad=int(rr*scale)
            draw.ellipse((cx+int(ox*rr)-rad,cy+int(oy*rr)-rad,
                          cx+int(ox*rr)+rad,cy+int(oy*rr)+rad),fill="#648b6c")
    return "outdoor"


def _draw_character(draw, cx, floor, s, name, mood, gesture, phase, motion, index):
    ident = _identity(name)
    ink, skin, hair, shirt = OUTLINES, ident["skin"], ident["hair"], ident["shirt"]
    sw = max(3, int(5*s))
    def P(x,y): return (int(cx+x*s),int(y*s))
    # Character proportions: full silhouette, tapered limbs and soft contact shadow.
    motion_text = str(motion).lower()
    head_shift = int(math.sin(phase*math.tau*1.15)*5*s) if any(
        x in motion_text for x in ("nod", "nodding", "agree", "yes")) else 0
    body_shift = int((math.sin(phase*math.tau*.55)+1)*1.5*s) if any(
        x in motion_text for x in ("breathe", "breathing", "inhale", "exhale")) else 0
    head_top = floor - int(330*s) + head_shift
    head_w, head_h = int(57*s), int(68*s)
    shoulder = floor-int(238*s)-body_shift
    hip = floor-int(118*s)
    draw.ellipse((cx-int(92*s),floor-int(12*s),cx+int(92*s),floor+int(12*s)),fill="#5d625b")
    # Shoes and legs, with separate trouser shapes and seam highlights.
    leg_color = "#344653" if ident["face"] != 1 else "#4b4650"
    _path(draw,[ (P(-23,hip/s),P(-39,hip/s+25),P(-38,floor/s-37),P(-45,floor/s-13)),
                 (P(-45,floor/s-13),P(-49,floor/s-5),P(-32,floor/s+1),P(-17,floor/s-7)),
                 (P(-17,floor/s-7),P(-12,floor/s-48),P(-8,hip/s+22),P(-5,hip/s)) ],leg_color,ink,sw)
    _path(draw,[ (P(5,hip/s),P(8,hip/s+28),P(16,floor/s-43),P(18,floor/s-13)),
                 (P(18,floor/s-13),P(24,floor/s-4),P(46,floor/s+1),P(54,floor/s-7)),
                 (P(54,floor/s-7),P(47,floor/s-48),P(39,hip/s+22),P(27,hip/s)) ],leg_color,ink,sw)
    draw.rounded_rectangle((cx-int(53*s),floor-int(16*s),cx-int(8*s),floor+int(5*s)),
                           radius=int(9*s),fill="#303943",outline=ink,width=sw)
    draw.rounded_rectangle((cx+int(8*s),floor-int(16*s),cx+int(59*s),floor+int(5*s)),
                           radius=int(9*s),fill="#303943",outline=ink,width=sw)
    draw.line((cx-int(43*s),floor-int(9*s),cx-int(19*s),floor-int(9*s)),fill="#71808a",width=max(2,int(3*s)))
    draw.line((cx+int(18*s),floor-int(9*s),cx+int(46*s),floor-int(9*s)),fill="#71808a",width=max(2,int(3*s)))

    # Arms are drawn behind the torso and have rounded elbows and hands.
    armw=max(12,int(25*s))
    shoulder_y=shoulder
    if gesture=="wave":
        swing=int(math.sin(phase*math.tau*1.15)*12*s)
        left_end=P(-74,shoulder_y/s+65)
        right_elbow=P(68,shoulder_y/s-42+swing)
        right_hand=P(91,shoulder_y/s-94+swing)
        _line(draw,[P(-29,shoulder_y/s+20),left_end],skin,armw)
        _line(draw,[P(29,shoulder_y/s+20),right_elbow,right_hand],skin,armw)
        hx,hy=right_hand
        draw.ellipse((hx-int(13*s),hy-int(13*s),hx+int(13*s),hy+int(13*s)),fill=skin,outline=ink,width=sw)
        for f in range(4):
            fx=hx-int(9*s)+f*int(6*s)
            draw.line((fx,hy-int(7*s),fx-int(2*s),hy-int(25*s)),fill=skin,width=max(3,int(6*s)))
    elif gesture=="point":
        hand=P(-108,shoulder_y/s-17)
        _line(draw,[P(-29,shoulder_y/s+18),P(-72,shoulder_y/s-5),hand],skin,armw)
        _line(draw,[P(29,shoulder_y/s+18),P(67,shoulder_y/s+70)],skin,armw)
        hx,hy=hand
        draw.ellipse((hx-int(12*s),hy-int(12*s),hx+int(12*s),hy+int(12*s)),fill=skin,outline=ink,width=sw)
        draw.line((hx,hy,hx-int(30*s),hy-int(7*s)),fill=skin,width=max(4,int(8*s)))
    elif gesture=="talk":
        _line(draw,[P(-29,shoulder_y/s+20),P(-68,shoulder_y/s+4),P(-82,shoulder_y/s+36)],skin,armw)
        _line(draw,[P(29,shoulder_y/s+20),P(68,shoulder_y/s+2),P(79,shoulder_y/s+29)],skin,armw)
        for hx,hy in (P(-82,shoulder_y/s+36),P(79,shoulder_y/s+29)):
            draw.ellipse((hx-int(11*s),hy-int(11*s),hx+int(11*s),hy+int(11*s)),fill=skin,outline=ink,width=max(2,sw-1))
    else:
        _line(draw,[P(-29,shoulder_y/s+20),P(-70,shoulder_y/s+75)],skin,armw)
        _line(draw,[P(29,shoulder_y/s+20),P(70,shoulder_y/s+75)],skin,armw)

    # Torso: softly tapered silhouette, colored side shadow and fabric highlights.
    body_top=shoulder_y-int(4*s)
    body_bottom=hip+int(18*s)
    torso=[P(-39,body_top/s),P(-55,body_top/s+30),P(-48,body_bottom/s-8),P(-35,body_bottom/s),
           P(35,body_bottom/s),P(48,body_bottom/s-8),P(55,body_top/s+30),P(39,body_top/s)]
    draw.polygon(torso,fill=shirt)
    draw.line(torso+[torso[0]],fill=ink,width=sw,joint="curve")
    draw.polygon([P(27,body_top/s+10),P(48,body_top/s+30),P(42,body_bottom/s-8),
                  P(31,body_bottom/s-3)],fill="#000000" if shirt=="#302d2b" else "#26313b")
    draw.line([P(-28,body_top/s+31),P(-23,body_bottom/s-18)],fill="#ffffff",width=max(2,int(4*s)))
    draw.line([P(26,body_top/s+42),P(21,body_bottom/s-20)],fill="#ffffff",width=max(1,int(2*s)))
    # Neck and neck shadow.
    draw.rounded_rectangle((cx-int(17*s),head_top+int(91*s),cx+int(17*s),head_top+int(139*s)),
                           radius=int(9*s),fill=skin,outline=ink,width=max(2,sw-1))
    draw.ellipse((cx-int(18*s),head_top+int(111*s),cx+int(18*s),head_top+int(143*s)),fill="#a96f58")

    # Head, ears and jaw: an oval with a slightly tapered chin.
    hy=head_top+int(55*s)
    hw,hh=int(55*s),int(69*s)
    for ex in (cx-hw-int(5*s),cx+hw-int(5*s)):
        draw.ellipse((ex,hy+int(37*s),ex+int(19*s),hy+int(65*s)),fill=skin,outline=ink,width=max(2,sw-1))
    face_box=(cx-hw,hy,cx+hw,hy+2*hh)
    draw.ellipse(face_box,fill=skin,outline=ink,width=sw)
    # Jaw shading and cheek warmth.
    draw.arc((cx-int(40*s),hy+int(65*s),cx+int(40*s),hy+int(125*s)),5,175,fill="#c98e70",width=max(2,int(3*s)))
    for ex in (cx-int(35*s),cx+int(25*s)):
        draw.ellipse((ex,hy+int(79*s),ex+int(13*s),hy+int(87*s)),fill="#d98f7c")
    # Hair cap with individual silhouette variants.
    style=ident["hair_style"]
    draw.pieslice((cx-hw-int(5*s),hy-int(15*s),cx+hw+int(5*s),hy+int(78*s)),
                  180,360,fill=hair,outline=ink,width=max(2,sw-1))
    if style==0:
        _path(draw,[(P(-54,hy/s+30),P(-38,hy/s-30),P(12,hy/s-29),P(49,hy/s+6)),
                    (P(49,hy/s+6),P(28,hy/s-4),P(18,hy/s+8),P(8,hy/s+22)),
                    (P(8,hy/s+22),P(-12,hy/s+4),P(-27,hy/s+18),P(-54,hy/s+30))],hair,ink,max(2,sw-1))
    elif style==1:
        for xx in (-42,-22,0,22):
            draw.ellipse((cx+int(xx*s),hy-int(12*s),cx+int((xx+35)*s),hy+int(34*s)),fill=hair,outline=ink,width=max(1,sw//2))
    elif style==2:
        draw.polygon([P(-55,hy/s+34),P(-47,hy/s-6),P(-25,hy/s-20),P(-8,hy/s-8),
                      P(8,hy/s-24),P(35,hy/s-8),P(52,hy/s+25),P(25,hy/s+12),
                      P(5,hy/s+30),P(-16,hy/s+15)],fill=hair,outline=ink)
    else:
        draw.arc((cx-int(45*s),hy-int(22*s),cx+int(48*s),hy+int(47*s)),185,350,fill="#a77a56",width=max(3,int(7*s)))
        draw.ellipse((cx-int(49*s),hy+int(4*s),cx-int(29*s),hy+int(70*s)),fill=hair)

    # Facial features are scaled for mobile viewing, not tiny decorative marks.
    eye_y=hy+int(66*s)
    eye_dx=int(21*s)
    brow_y=eye_y-int(18*s)
    if mood=="surprised":
        brow_y-=int(8*s)
    elif mood=="sad":
        brow_y+=int(4*s)
    for sign in (-1,1):
        ex=cx+sign*eye_dx
        draw.arc((ex-int(11*s),brow_y-int(5*s),ex+int(11*s),brow_y+int(13*s)),
                 190,345,fill=hair,width=max(2,int(4*s)))
    blink=(phase%3.7) > 3.52 and (phase%3.7) < 3.66
    for ex in (cx-eye_dx,cx+eye_dx):
        if blink:
            _line(draw,[(ex-int(8*s),eye_y),(ex+int(8*s),eye_y)],ink,max(3,int(4*s)))
        else:
            draw.ellipse((ex-int(7*s),eye_y-int(7*s),ex+int(7*s),eye_y+int(8*s)),fill="#fffdf7",outline=ink,width=max(1,int(2*s)))
            draw.ellipse((ex-int(3*s),eye_y-int(3*s),ex+int(4*s),eye_y+int(5*s)),fill="#26313b")
            draw.ellipse((ex-int(1*s),eye_y-int(2*s),ex+int(1*s),eye_y),fill="#ffffff")
    # Nose bridge and nostril.
    _line(draw,[(cx+int(2*s),eye_y+int(5*s)),(cx-int(1*s),eye_y+int(22*s)),
                (cx+int(6*s),eye_y+int(25*s))], "#a96f58",max(2,int(3*s)))
    mouth_y=eye_y+int(43*s)
    if mood=="happy":
        draw.arc((cx-int(20*s),mouth_y-int(10*s),cx+int(20*s),mouth_y+int(17*s)),5,175,fill=ink,width=max(3,int(5*s)))
        draw.arc((cx-int(13*s),mouth_y-int(3*s),cx+int(13*s),mouth_y+int(11*s)),5,175,fill="#fff4e8",width=max(2,int(3*s)))
    elif mood=="surprised":
        draw.ellipse((cx-int(7*s),mouth_y-int(4*s),cx+int(7*s),mouth_y+int(13*s)),fill="#773f3b",outline=ink,width=max(2,int(3*s)))
    elif mood=="sad":
        draw.arc((cx-int(19*s),mouth_y,cx+int(19*s),mouth_y+int(24*s)),185,350,fill=ink,width=max(3,int(5*s)))
    else:
        _line(draw,[(cx-int(13*s),mouth_y+int(4*s)),(cx+int(13*s),mouth_y+int(4*s))],ink,max(3,int(4*s)))
    # Collar and garment accents.
    draw.polygon([P(-18,body_top/s+2),P(0,body_top/s+29),P(18,body_top/s+2),
                  P(9,body_top/s-5),P(-9,body_top/s-5)],fill="#f3eee4",outline=ink)
    draw.ellipse((cx-int(3*s),body_top+int(44*s),cx+int(3*s),body_top+int(50*s)),fill="#f3eee4")


def _scene_props(draw, props, w, h):
    props=" ".join(str(x).lower() for x in (props or []))
    if not props:
        return
    ink=INK
    if any(x in props for x in ("table","desk","counter")):
        x,y=int(w*.07),int(h*.68)
        draw.rounded_rectangle((x,y,x+int(w*.34),y+int(h*.035)),radius=10,fill="#986746",outline=ink,width=max(3,w//260))
        draw.line((x+int(w*.04),y+int(h*.035),x+int(w*.04),y+int(h*.13)),fill="#714b36",width=max(5,w//180))
        draw.line((x+int(w*.30),y+int(h*.035),x+int(w*.30),y+int(h*.13)),fill="#714b36",width=max(5,w//180))
    if any(x in props for x in ("book","notebook","journal")):
        x,y=int(w*.58),int(h*.62)
        draw.rounded_rectangle((x,y,x+int(w*.20),y+int(h*.075)),radius=5,fill="#d5a45f",outline=ink,width=max(3,w//300))
        draw.line((x+int(w*.10),y+5,x+int(w*.10),y+int(h*.07)),fill="#fff1d4",width=max(2,w//300))
        for n in range(3):
            yy=y+int(h*(.02+.015*n))
            draw.line((x+int(w*.12),yy,x+int(w*.18),yy),fill="#8f6d4e",width=max(1,w//500))
    if any(x in props for x in ("phone","mobile","smartphone")):
        x,y=int(w*.78),int(h*.60)
        draw.rounded_rectangle((x,y,x+int(w*.07),y+int(h*.13)),radius=12,fill="#344653",outline=ink,width=max(3,w//300))
        draw.rounded_rectangle((x+int(w*.008),y+int(h*.012),x+int(w*.062),y+int(h*.105)),radius=4,fill="#a9d2df")
        draw.ellipse((x+int(w*.031),y+int(h*.112),x+int(w*.039),y+int(h*.12)),fill="#e8edf0")
    if any(x in props for x in ("laptop","computer","monitor")):
        x,y=int(w*.07),int(h*.54)
        draw.rounded_rectangle((x,y,x+int(w*.23),y+int(h*.12)),radius=8,fill="#344653",outline=ink,width=max(3,w//300))
        draw.rectangle((x+int(w*.012),y+int(h*.012),x+int(w*.218),y+int(h*.095)),fill="#a9d2df")
        draw.polygon([(x-int(w*.012),y+int(h*.12)),(x+int(w*.24),y+int(h*.12)),
                      (x+int(w*.21),y+int(h*.14)),(x+int(w*.02),y+int(h*.14))],fill="#657987")


def _render_native(scene, output, width, height, time_seconds):
    image=Image.new("RGB",(width,height),"#fffaf0")
    setting=str(scene.get("setting",""))
    visual_type=str(scene.get("visual_type","illustration")).lower()
    environment=_background(image,setting,visual_type)
    draw=ImageDraw.Draw(image)
    names=scene.get("characters") or ["Main character"]
    if isinstance(names,str):
        names=[names]
    names=[str(x) for x in names[:3]] or ["Main character"]
    action=(str(scene.get("action",""))+" "+str(scene.get("motion",""))).lower()
    mood=("surprised" if any(x in action for x in ("surpris","shock","discover","realiz")) else
          "happy" if any(x in action for x in ("smil","laugh","celebrat","happy","cheer")) else
          "sad" if any(x in action for x in ("sad","cry","regret","lose")) else "neutral")
    gesture=("point" if any(x in action for x in ("point","show","explain","indicate","present","reach toward")) else
             "wave" if any(x in action for x in ("wave","greet","hello","raise a hand")) else
             "talk" if any(x in action for x in ("talk","speak","discuss","say","explain")) else "rest")
    camera=str(scene.get("camera","medium")).lower()
    composition=str(scene.get("composition","")).lower()
    centers=({1:[.50],2:[.35,.67],3:[.23,.50,.77]}[len(names)])
    if len(names)==1 and "left" in composition:
        centers=[.34]
    elif len(names)==1 and "right" in composition:
        centers=[.66]
    scale=min(width/1080,height/1920)*1.62
    if camera=="wide":
        scale*=.78
    elif camera=="close_up":
        scale*=1.28
    floor=int(height*(.87 if camera!="close_up" else .99))
    for i,(name,center) in enumerate(zip(names,centers)):
        _draw_character(draw,int(width*center),floor,scale,name,
                        mood if i==0 else "neutral",gesture,
                        max(0.0,float(time_seconds)),str(scene.get("motion","")),i)
    _scene_props(draw,scene.get("props"),width,height)
    bubble=str(scene.get("on_screen_text","")).strip()[:70]
    if bubble:
        bx,by=int(width*.10),int(height*.105)
        bw,bh=int(width*.80),int(height*.105)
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
