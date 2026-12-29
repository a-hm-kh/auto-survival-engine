"""Low-cost Pillow rasterizer for production scene cards."""
from __future__ import annotations

from pathlib import Path
from typing import Any
import textwrap

from PIL import Image, ImageDraw, ImageFont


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


def render_scene_png(scene: dict[str, Any], output: str | Path, *, width: int, height: int) -> Path:
    if width < 320 or height < 240:
        raise ValueError("Canvas is too small")
    kind = scene.get("visual_type", "illustration")
    title = str(scene.get("on_screen_text", ""))[:70]
    intent = str(scene.get("visual_intent", "A story unfolds"))[:160]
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
    elif kind == "environment":
        draw.rectangle((0, horizon, width, height), fill="#d8d1c3")
        # Simple layered, isometric-looking city masses.
        for x, w, h, color in [(0,.2,.34,"#aab8c7"),(.12,.18,.46,"#c0cad3"),
                               (.69,.17,.42,"#b7c4ce"),(.82,.18,.31,"#9eafbf")]:
            left=int(width*x); right=int(width*(x+w)); top=int(horizon*(1-h))
            draw.polygon([(left,horizon),(left,top+int(width*.025)),(left+int(width*.05),top),
                          (right,top),(right,horizon)],fill=color,outline="#627080")
        # Distinctive central tower silhouette, deliberately stylized.
        tx=int(width*.5); base=horizon; top=int(height*.23)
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
