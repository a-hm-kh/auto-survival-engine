"""Low-cost Pillow rasterizer for production scene cards."""
from __future__ import annotations

from pathlib import Path
import math
from typing import Any
import textwrap

from PIL import Image, ImageDraw, ImageFont

from .cartoon_renderer import render_cartoon_scene


def _font(size: int, bold: bool = False):
    candidates = (
        ["arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold
        else ["arial.ttf", "DejaVuSans.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_scene_png(scene: dict[str, Any], output: str | Path, *, width: int, height: int,
                     time_seconds: float = 0.0) -> Path:
    if width < 320 or height < 240:
        raise ValueError("Canvas is too small")
    kind = scene.get("visual_type", "illustration")
    if kind in {"illustration", "stickman"} or (kind=="environment" and scene.get("characters")):
        return render_cartoon_scene(scene, output, width=width, height=height,
                                    time_seconds=time_seconds)
    title = str(scene.get("on_screen_text", ""))[:70]
    intent = str(scene.get("visual_intent", "A story unfolds"))[:160]
    asset_tags = set(scene.get("suggested_assets", []))
    subject = (intent + " " + " ".join(asset_tags)).lower()
    image = Image.new("RGB", (width, height), "#e8f0f3")
    draw = ImageDraw.Draw(image)
    horizon = int(height * .63)
    draw.rectangle((0, 0, width, horizon), fill="#e5eff5")
    draw.ellipse((int(width*.72), int(height*.12), int(width*.84), int(height*.24)), fill="#f3c66b")
    if kind == "map":
        draw.rectangle((0, horizon, width, height), fill="#8fb9c9")
        draw.polygon([(int(width*.08), int(horizon*.4)), (int(width*.2), int(horizon*.22)),
                      (int(width*.34), int(horizon*.38)), (int(width*.29), int(horizon*.8)),
                      (int(width*.12), int(horizon*.82))], fill="#a5c69c", outline="#456c5c")
        draw.polygon([(int(width*.64), int(horizon*.36)), (int(width*.8), int(horizon*.2)),
                      (int(width*.93), int(horizon*.42)), (int(width*.87), int(horizon*.8)),
                      (int(width*.68), int(horizon*.78))], fill="#a5c69c", outline="#456c5c")
        points = [(int(width*.22), int(horizon*.58)), (int(width*.4), int(horizon*.32)),
                  (int(width*.62), int(horizon*.3)), (int(width*.79), int(horizon*.56))]
        draw.line(points, fill="#d17a35", width=max(4, width//120), joint="curve")
        for x, y in points[1:-1]:
            r=max(5,width//100)
            draw.ellipse((x-r,y-r,x+r,y+r),fill="#fff6e8",outline="#d17a35",width=3)
        if "ship" in asset_tags or any(word in subject for word in ("ship","sailing","vessel")):
            sx, sy = int(width*.51), int(horizon*.57)
            draw.polygon([(sx-int(width*.12),sy),(sx+int(width*.12),sy),
                          (sx+int(width*.085),sy+int(horizon*.09)),
                          (sx-int(width*.085),sy+int(horizon*.09))],
                         fill="#79513b",outline="#49382e")
            mast=int(width*.006)
            draw.rectangle((sx-mast,sy-int(horizon*.36),sx+mast,sy),fill="#49382e")
            draw.polygon([(sx-mast*2,sy-int(horizon*.34)),(sx-int(width*.065),sy-int(horizon*.12)),
                          (sx-mast*2,sy-int(horizon*.12))],fill="#fff5df",outline="#6e6557")
            draw.polygon([(sx+mast*2,sy-int(horizon*.29)),(sx+int(width*.07),sy-int(horizon*.1)),
                          (sx+mast*2,sy-int(horizon*.1))],fill="#fff5df",outline="#6e6557")
    elif kind == "environment":
        draw.rectangle((0, horizon, width, height), fill="#d8d1c3")
        # Simple layered, isometric-looking city masses.
        for x, w, h, color in [(0,.2,.34,"#aab8c7"),(.12,.18,.46,"#c0cad3"),
                               (.69,.17,.42,"#b7c4ce"),(.82,.18,.31,"#9eafbf")]:
            left=int(width*x); right=int(width*(x+w)); top=int(horizon*(1-h))
            draw.polygon([(left,horizon),(left,top+int(width*.025)),(left+int(width*.05),top),
                          (right,top),(right,horizon)],fill=color,outline="#627080")
        tx=int(width*.5); base=horizon; top=int(height*.23)
        if "eiffel_tower" in asset_tags or "eiffel" in subject:
            # Recognisable open-lattice Eiffel-like silhouette, not a generic solid tower.
            draw.polygon([(tx-int(width*.09),base),(tx-int(width*.035),int(height*.48)),
                          (tx-int(width*.012),int(height*.31)),(tx,top),
                          (tx+int(width*.012),int(height*.31)),(tx+int(width*.035),int(height*.48)),
                          (tx+int(width*.09),base)],fill="#b98955",outline="#765a3c")
            draw.line((tx-int(width*.09),base,tx+int(width*.09),base),fill="#765a3c",width=8)
            draw.line((tx-int(width*.055),int(height*.55),tx+int(width*.055),int(height*.55)),fill="#765a3c",width=7)
            draw.line((tx-int(width*.032),int(height*.4),tx+int(width*.032),int(height*.4)),fill="#765a3c",width=6)
            draw.line((tx-int(width*.075),base,tx+int(width*.012),int(height*.31)),fill="#f0d2a8",width=5)
            draw.line((tx+int(width*.075),base,tx-int(width*.012),int(height*.31)),fill="#f0d2a8",width=5)
        elif "bridge" in subject:
            draw.rectangle((int(width*.12),int(height*.46),int(width*.88),int(height*.5)),fill="#b98955")
            draw.arc((int(width*.18),int(height*.43),int(width*.48),int(height*.82)),180,360,fill="#765a3c",width=16)
            draw.arc((int(width*.52),int(height*.43),int(width*.82),int(height*.82)),180,360,fill="#765a3c",width=16)
            for x in (.2,.35,.5,.65,.8):
                px=int(width*x); draw.line((px,int(height*.46),px,int(height*.34)),fill="#765a3c",width=6)
        elif "castle" in subject or "fort" in subject:
            draw.rectangle((int(width*.27),int(height*.42),int(width*.73),base),fill="#b7a58d",outline="#6f6253",width=6)
            for x in (.25,.4,.6,.75):
                px=int(width*x); draw.rectangle((px-int(width*.035),int(height*.32),px+int(width*.035),base),fill="#c7b59d",outline="#6f6253",width=5)
                draw.rectangle((px-int(width*.035),int(height*.29),px-int(width*.01),int(height*.32)),fill="#c7b59d")
                draw.rectangle((px+int(width*.01),int(height*.29),px+int(width*.035),int(height*.32)),fill="#c7b59d")
        else:
            draw.polygon([(tx-int(width*.045),base),(tx-int(width*.025),int(height*.45)),
                          (tx-int(width*.012),int(height*.32)),(tx,top),
                          (tx+int(width*.012),int(height*.32)),(tx+int(width*.025),int(height*.45)),
                          (tx+int(width*.045),base)],fill="#c69a62",outline="#765a3c")
        draw.polygon([(0,horizon),(width,horizon),(width,height),(0,height)],fill="#ded8cb")
        draw.line((tx,horizon,width*.12,height),fill="#c0b7a5",width=max(3,width//250))
        draw.line((tx,horizon,width*.88,height),fill="#c0b7a5",width=max(3,width//250))
    elif kind == "diagram":
        draw.rectangle((0,horizon,width,height),fill="#e1e6e5")
        box=(int(width*.18),int(horizon*.23),int(width*.82),int(horizon*.82))
        draw.rounded_rectangle(box,radius=24,fill="#d4e2e8",outline="#456273",width=7)
        draw.rectangle((int(width*.22),int(horizon*.58),int(width*.78),int(horizon*.68)),fill="#70a9bd")
        for x in (.32,.68):
            px=int(width*x)
            draw.line((px,int(horizon*.2),px,int(horizon*.8)),fill="#456273",width=8)
        draw.line((int(width*.24),int(horizon*.42),int(width*.76),int(horizon*.42)),fill="#d17a35",width=7)
        if "waterwheel" in asset_tags or "waterwheel" in subject:
            wx,wy=int(width*.5),int(horizon*.48); radius=int(width*.12)
            draw.ellipse((wx-radius,wy-radius,wx+radius,wy+radius),outline="#765a3c",width=14)
            for angle in range(0,360,45):
                radians=math.radians(angle)
                draw.line((wx,wy,wx+int(radius*math.cos(radians)),wy+int(radius*math.sin(radians))),fill="#765a3c",width=8)
            draw.ellipse((wx-12,wy-12,wx+12,wy+12),fill="#765a3c")
        elif "dam" in asset_tags or "dam" in subject:
            draw.polygon([(int(width*.25),int(horizon*.25)),(int(width*.38),int(horizon*.82)),
                          (int(width*.62),int(horizon*.82)),(int(width*.75),int(horizon*.25))],
                         fill="#9ca9ae",outline="#52636c")
            draw.rectangle((int(width*.2),int(horizon*.2),int(width*.8),int(horizon*.3)),fill="#70a9bd")
    else:
        draw.rectangle((0,horizon,width,height),fill="#ded8cb")
        draw.arc((int(width*.15),int(horizon*.68),int(width*.85),int(height*1.05)),180,350,fill="#8eb4a0",width=16)
    # Minimal clothed Stickman: simple head, jacket torso, arms and legs.
    cx=int(width*(.25 if width>height else .5)); base=int(height*.86); scale=min(width,height)/900
    sw=max(6,int(12*scale)); head=max(24,int(43*scale))
    draw.ellipse((cx-head,base-int(330*scale)-head,cx+head,base-int(330*scale)+head),
                 fill="#fffdf8",outline="#172033",width=sw)
    draw.ellipse((cx-int(13*scale),base-int(343*scale),cx-int(5*scale),base-int(335*scale)),fill="#172033")
    draw.ellipse((cx+int(5*scale),base-int(343*scale),cx+int(13*scale),base-int(335*scale)),fill="#172033")
    shoulder=(cx,base-int(275*scale)); hip=(cx,base-int(125*scale))
    draw.line((shoulder,hip),fill="#4c78a8",width=max(18,int(34*scale)))
    draw.line((shoulder,(cx-int(75*scale),base-int(210*scale))),fill="#172033",width=sw)
    draw.line((shoulder,(cx+int(75*scale),base-int(210*scale))),fill="#172033",width=sw)
    draw.line((hip,(cx-int(60*scale),base)),fill="#172033",width=sw)
    draw.line((hip,(cx+int(60*scale),base)),fill="#172033",width=sw)
    # Legible title panel and visual cue.
    panel=(int(width*.055),int(height*.045),int(width*.945),int(height*.19))
    draw.rounded_rectangle(panel,radius=24,fill="#fffdf8")
    title_font=_font(max(22,int(height*.033)),True)
    detail_font=_font(max(15,int(height*.016)))
    max_chars=max(16,int(width/ max(12,height*.018)))
    wrapped=textwrap.wrap(title,width=max_chars)[:2] or [" "]
    y=int(height*.075)
    for line in wrapped:
        draw.text((int(width*.09),y),line,font=title_font,fill="#172033")
        y += int(height*.04)
    detail=textwrap.wrap(intent,width=max_chars*2)[:1]
    if detail:
        draw.text((int(width*.09),int(height*.155)),detail[0],font=detail_font,fill="#435365")
    path=Path(output)
    path.parent.mkdir(parents=True,exist_ok=True)
    image.save(path,format="PNG",optimize=True)
    return path
