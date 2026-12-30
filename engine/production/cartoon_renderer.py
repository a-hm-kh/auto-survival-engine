"""Deterministic, clean flat-vector cartoon scene renderer.

This is the free local visual baseline: reusable character construction, coherent
palette, outlined shapes, simple environments and speech/action cues. It deliberately
uses Pillow only, so it works offline and does not depend on paid image generation.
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
PAPER = "#fffaf0"
SKY = "#dcebf1"
GROUND = "#e8dfcf"
PALETTE = ["#4c82a8", "#c96c55", "#6d9276", "#9a79a8", "#d09a48"]


def _font(size: int, bold: bool = False):
    names = (["DejaVuSans-Bold.ttf", "arialbd.ttf"] if bold
             else ["DejaVuSans.ttf", "arial.ttf"])
    for name in names:
        try:
            return ImageFont.truetype(name, size=max(10, size))
        except OSError:
            pass
    return ImageFont.load_default()


def _stable_color(value: str) -> str:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    return PALETTE[digest[0] % len(PALETTE)]


def _rounded(draw: ImageDraw.ImageDraw, box, fill, outline=INK, width=5, radius=18):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _character(draw: ImageDraw.ImageDraw, cx: int, floor: int, scale: float,
               name: str, index: int, mood: str = "neutral", gesture: str = "talk",
               phase: float = 0.0, motion: str = ""):
    """Draw a complete, reusable cartoon person with separated visual parts."""
    s = scale
    line = max(3, int(6*s))
    head_r = int(43*s)
    motion_text = motion.lower()
    nodding = any(word in motion_text for word in ("nod", "nodding", "agree", "yes"))
    breathing = any(word in motion_text for word in ("breathe", "breathing", "inhale", "exhale"))
    head_nod = int(math.sin(phase * math.tau * 1.15) * 5*s) if nodding else 0
    breath_offset = int((math.sin(phase * math.tau * 0.55) + 1) * 1.5*s) if breathing else 0
    head_y = floor - int(245*s) + head_nod
    identity = hashlib.sha256((name or str(index)).encode("utf-8")).digest()
    shirt = PALETTE[identity[0] % len(PALETTE)]
    skin = ["#f2c6a5", "#dca27f", "#bd8061", "#f0b994", "#9b654d"][identity[1] % 5]
    hair = ["#302d2b", "#5a392d", "#272a35", "#79543a", "#3d302b"][identity[2] % 5]
    leg_top = floor - int(145*s)
    shoulder_y = floor - int(205*s) - breath_offset
    hip_y = floor - int(115*s)

    # Legs and shoes, drawn behind the torso.
    draw.line((cx-int(18*s), hip_y, cx-int(28*s), floor-int(8*s)),
              fill=INK, width=max(7, int(13*s)))
    draw.line((cx+int(18*s), hip_y, cx+int(31*s), floor-int(8*s)),
              fill=INK, width=max(7, int(13*s)))
    _rounded(draw, (cx-int(52*s), floor-int(15*s), cx-int(12*s), floor+int(2*s)),
             "#343b45", width=line, radius=max(4, int(8*s)))
    _rounded(draw, (cx+int(8*s), floor-int(15*s), cx+int(54*s), floor+int(2*s)),
             "#343b45", width=line, radius=max(4, int(8*s)))

    # Arms use visibly different silhouettes for each planned action.
    arm_width = max(10, int(19*s))
    if gesture == "wave":
        wave_swing = int(math.sin(phase * 1.8 * math.tau) * 24 * s)
        draw.line((cx-int(28*s), shoulder_y+int(12*s),
                   cx-int(64*s)+wave_swing, shoulder_y-int(48*s)), fill=skin, width=arm_width)
        draw.line((cx+int(28*s), shoulder_y+int(12*s),
                   cx+int(66*s), shoulder_y+int(48*s)), fill=skin, width=arm_width)
        hand_x, hand_y = cx-int(64*s)+wave_swing, shoulder_y-int(48*s)
        draw.ellipse((hand_x-int(11*s), hand_y-int(11*s), hand_x+int(11*s), hand_y+int(11*s)),
                     fill=skin, outline=INK, width=max(2,line//2))
        # Three short finger strokes make the raised hand read as a greeting.
        for offset in (-8, 0, 8):
            draw.line((hand_x+int(offset*s),hand_y-int(8*s),
                       hand_x+int(offset*s),hand_y-int(23*s)),
                      fill=skin,width=max(3,int(6*s)))
    elif gesture == "point":
        draw.line((cx-int(28*s), shoulder_y+int(12*s),
                   cx-int(78*s), shoulder_y-int(22*s)), fill=skin, width=arm_width)
        draw.line((cx+int(28*s), shoulder_y+int(12*s),
                   cx+int(66*s), shoulder_y+int(58*s)), fill=skin, width=arm_width)
        draw.line((cx-int(78*s), shoulder_y-int(22*s),
                   cx-int(101*s), shoulder_y-int(37*s)), fill=skin, width=max(5,int(9*s)))
    elif gesture == "talk":
        draw.line((cx-int(28*s), shoulder_y+int(10*s),
                   cx-int(72*s), shoulder_y+int(5*s)), fill=skin, width=arm_width)
        draw.line((cx+int(28*s), shoulder_y+int(10*s),
                   cx+int(70*s), shoulder_y+int(2*s)), fill=skin, width=arm_width)
    else:
        draw.line((cx-int(28*s), shoulder_y+int(10*s), cx-int(66*s), shoulder_y+int(58*s)),
                  fill=skin, width=arm_width)
        draw.line((cx+int(28*s), shoulder_y+int(10*s), cx+int(66*s), shoulder_y+int(58*s)),
                  fill=skin, width=arm_width)
    # Shirt body.
    _rounded(draw, (cx-int(42*s), shoulder_y-int(5*s), cx+int(42*s), hip_y+int(14*s)),
             shirt, width=line, radius=max(8, int(16*s)))
    # Neck and face.
    draw.rounded_rectangle((cx-int(13*s), head_y+head_r-int(4*s),
                            cx+int(13*s), head_y+head_r+int(24*s)),
                           radius=max(3, int(5*s)), fill=skin, outline=INK, width=max(2, line//2))
    draw.ellipse((cx-head_r, head_y-head_r, cx+head_r, head_y+head_r),
                 fill=skin, outline=INK, width=line)
    # Hair cap and side locks.
    draw.pieslice((cx-head_r-int(2*s), head_y-head_r-int(5*s),
                   cx+head_r+int(2*s), head_y+int(17*s)), 180, 360,
                  fill=hair, outline=INK, width=max(2, line//2))
    draw.ellipse((cx-head_r, head_y-int(4*s), cx-head_r+int(22*s), head_y+int(28*s)),
                 fill="#302d2b")
    draw.ellipse((cx+head_r-int(22*s), head_y-int(4*s), cx+head_r, head_y+int(28*s)),
                 fill="#302d2b")
    eye_y = head_y-int(2*s)
    eye_dx = int(15*s)
    brow_y = eye_y-int(12*s)
    brow_shift = -int(3*s) if mood == "sad" else (int(3*s) if mood == "surprised" else 0)
    draw.arc((cx-eye_dx-int(8*s),brow_y+brow_shift,cx-eye_dx+int(8*s),brow_y+int(8*s)+brow_shift), 195,345,fill=hair,width=max(2,int(3*s)))
    draw.arc((cx+eye_dx-int(8*s),brow_y+brow_shift,cx+eye_dx+int(8*s),brow_y+int(8*s)+brow_shift), 195,345,fill=hair,width=max(2,int(3*s)))
    # A short periodic blink gives otherwise static scenes a subtle living quality.
    blink_phase = phase % 3.2
    blinking = 2.82 <= blink_phase <= 2.98
    if blinking:
        draw.line((cx-eye_dx-int(5*s), eye_y+int(1*s), cx-eye_dx+int(5*s), eye_y+int(1*s)),
                  fill=INK, width=max(3, int(4*s)))
        draw.line((cx+eye_dx-int(5*s), eye_y+int(1*s), cx+eye_dx+int(5*s), eye_y+int(1*s)),
                  fill=INK, width=max(3, int(4*s)))
    else:
        draw.ellipse((cx-eye_dx-int(4*s), eye_y-int(3*s), cx-eye_dx+int(4*s), eye_y+int(5*s)), fill=INK)
        draw.ellipse((cx+eye_dx-int(4*s), eye_y-int(3*s), cx+eye_dx+int(4*s), eye_y+int(5*s)), fill=INK)
    if mood == "happy":
        draw.arc((cx-int(19*s), head_y+int(5*s), cx+int(19*s), head_y+int(31*s)),
                 5, 175, fill=INK, width=max(3, int(4*s)))
    elif mood == "surprised":
        draw.ellipse((cx-int(8*s), head_y+int(12*s), cx+int(8*s), head_y+int(29*s)),
                     outline=INK, width=max(2, int(3*s)))
    elif mood == "sad":
        draw.arc((cx-int(18*s), head_y+int(18*s), cx+int(18*s), head_y+int(39*s)),
                 185, 350, fill=INK, width=max(3, int(4*s)))
    else:
        draw.line((cx-int(12*s), head_y+int(22*s), cx+int(12*s), head_y+int(22*s)),
                  fill=INK, width=max(3, int(4*s)))
    # Tailored collar and garment seams give the torso more authored detail.
    draw.polygon([(cx-int(15*s),shoulder_y-int(2*s)),(cx,shoulder_y+int(22*s)),(cx+int(15*s),shoulder_y-int(2*s)),(cx+int(7*s),shoulder_y-int(9*s)),(cx-int(7*s),shoulder_y-int(9*s))], fill="#f3eee4", outline=INK)
    draw.line((cx-int(29*s),shoulder_y+int(42*s),cx-int(13*s),shoulder_y+int(60*s)),fill="#ffffff",width=max(1,int(2*s)))
    draw.line((cx+int(28*s),shoulder_y+int(44*s),cx+int(13*s),shoulder_y+int(60*s)),fill=INK,width=max(1,int(2*s)))
    draw.line((cx, shoulder_y+int(25*s), cx, hip_y-int(5*s)), fill="#ffffff", width=max(2, int(3*s)))


def _room(draw: ImageDraw.ImageDraw, w: int, h: int):
    horizon = int(h*.67)
    draw.rectangle((0, 0, w, horizon), fill="#f1e7d8")
    draw.rectangle((0, horizon, w, h), fill="#c99d78")
    draw.line((0, horizon, w, horizon), fill="#8f6c55", width=max(3, w//240))
    # Window with panes.
    wx, wy = int(w*.09), int(h*.13)
    ww, wh = int(w*.25), int(h*.25)
    _rounded(draw, (wx, wy, wx+ww, wy+wh), "#8fc0d6", width=max(4,w//180), radius=8)
    draw.line((wx+ww//2, wy, wx+ww//2, wy+wh), fill=PAPER, width=max(4,w//180))
    draw.line((wx, wy+wh//2, wx+ww, wy+wh//2), fill=PAPER, width=max(4,w//180))
    # Rug and side table.
    draw.ellipse((int(w*.24), int(h*.76), int(w*.78), int(h*.94)),
                 fill="#d9b78e", outline="#9d795b", width=max(3,w//300))
    _rounded(draw, (int(w*.79), int(h*.48), int(w*.94), int(h*.68)),
             "#9b6b4c", width=max(4,w//220), radius=8)
    draw.line((int(w*.81),int(h*.68),int(w*.81),int(h*.78)),fill=INK,width=max(4,w//220))
    draw.line((int(w*.92),int(h*.68),int(w*.92),int(h*.78)),fill=INK,width=max(4,w//220))


def _outdoor(draw: ImageDraw.ImageDraw, w: int, h: int):
    horizon = int(h*.68)
    draw.rectangle((0,0,w,horizon), fill=SKY)
    draw.ellipse((int(w*.76),int(h*.10),int(w*.88),int(h*.22)), fill="#f4c76d")
    draw.ellipse((int(-w*.1),int(h*.42),int(w*.48),int(h*.83)), fill="#9dbb9b")
    draw.ellipse((int(w*.48),int(h*.43),int(w*1.1),int(h*.84)), fill="#88a98c")
    draw.rectangle((0,horizon,w,h), fill="#d9c9a9")
    draw.line((0,horizon,w,horizon), fill="#718e72", width=max(3,w//250))



def _city(draw: ImageDraw.ImageDraw, w: int, h: int):
    horizon = int(h*.67)
    draw.rectangle((0, 0, w, horizon), fill="#dce8ee")
    draw.ellipse((int(w*.78), int(h*.09), int(w*.88), int(h*.19)), fill="#f2c56e")
    buildings = [
        (.02, .22, .30, "#a9bac5"), (.23, .18, .43, "#c2cbd0"),
        (.68, .15, .38, "#aebdc6"), (.82, .17, .27, "#c7c9c4"),
    ]
    for x, bw, bh, color in buildings:
        left, right = int(w*x), int(w*(x+bw))
        top = int(horizon*(1-bh))
        _rounded(draw, (left, top, right, horizon+int(h*.035)), color,
                 width=max(3,w//300), radius=max(4,w//100))
        for row in range(3):
            for col in range(2):
                wx = left + int((right-left)*(0.25+col*.48))
                wy = top + int((horizon-top)*(0.2+row*.23))
                draw.rectangle((wx-int(w*.012),wy-int(w*.012),wx+int(w*.012),wy+int(w*.012)),
                               fill="#e9d8a8", outline="#647681", width=max(1,w//500))
    draw.rectangle((0, horizon, w, h), fill="#cfc8ba")
    draw.polygon([(int(w*.38),horizon),(int(w*.62),horizon),(int(w*.95),h),(int(w*.05),h)],
                 fill="#b9b5ad")
    draw.line((int(w*.5),horizon,int(w*.5),h),fill="#f7efcf",width=max(3,w//220))


def _render_cartoon_scene_native(scene: dict[str, Any], output: str | Path, *,
                                 width: int = 1080, height: int = 1920,
                                 time_seconds: float = 0.0) -> Path:
    """Render a polished flat 2D cartoon scene, independent of external services."""
    if width < 320 or height < 240:
        raise ValueError("Canvas is too small")
    image = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(image)
    text = " ".join(str(scene.get(k, "")) for k in ("setting", "visual_intent", "action")).lower()
    indoor = any(word in text for word in ("room", "house", "home", "office", "kitchen", "restaurant", "bedroom", "shop"))
    visual_type = str(scene.get("visual_type", "illustration")).lower()
    if indoor:
        _room(draw, width, height)
    elif visual_type == "environment":
        _city(draw, width, height)
    else:
        _outdoor(draw, width, height)

    # Render only the characters explicitly planned for this scene.
    raw_names = scene.get("characters") or ["Main character"]
    if isinstance(raw_names, str):
        raw_names = [raw_names]
    names = [str(x) for x in raw_names[:3]] or ["Main character"]
    floors = [int(height*.86)] * len(names)
    centers = {
        1: [int(width*.5)],
        2: [int(width*.36), int(width*.68)],
        3: [int(width*.25), int(width*.5), int(width*.75)],
    }[len(names)]
    action = str(scene.get("action", "")).lower()
    motion = str(scene.get("motion", "")).lower()
    action_cues = action + " " + motion
    camera = str(scene.get("camera", "medium")).lower()
    composition = str(scene.get("composition", "")).lower()
    # Respect the storyboard camera: close-ups enlarge the character; wide shots
    # leave room for the environment and props instead of using one fixed layout.
    camera_scale = 1.28 if camera == "close_up" else (0.78 if camera == "wide" else 1.0)
    scale = min(width/1080, height/1920) * (1.45 if height > width else 1.0) * camera_scale
    if camera == "close_up":
        floors = [int(height*.91)] * len(names)
    elif camera == "wide":
        floors = [int(height*.88)] * len(names)
    centers = list(centers)
    if "left" in composition and len(centers) == 1:
        centers[0] = int(width*.34)
    elif "right" in composition and len(centers) == 1:
        centers[0] = int(width*.66)
    mood = "surprised" if any(x in action_cues for x in ("surpris", "shock", "discover", "realiz")) else (
        "happy" if any(x in action_cues for x in ("smil", "laugh", "celebrat", "happy", "cheer")) else (
        "sad" if any(x in action_cues for x in ("sad", "cry", "regret", "lose")) else "neutral"))
    for i, (name, cx, floor) in enumerate(zip(names, centers, floors)):
        if any(x in action_cues for x in ("point", "show", "explain", "indicate", "present", "reach toward")):
            gesture = "point"
        elif any(x in action_cues for x in ("wave", "greet", "hello", "raise a hand")):
            gesture = "wave"
        else:
            gesture = "talk"
        phase = max(0.0, float(time_seconds))
        _character(draw, cx, floor, scale, name, i, mood if i == 0 else "neutral",
                   gesture, phase, motion)

    # Speech bubble for explicit on-screen text only; narration is never copied into art.
    bubble = str(scene.get("on_screen_text", "")).strip()[:70]
    if bubble:
        bx, by = int(width*.12), int(height*.28)
        bw, bh = int(width*.76), int(height*.105)
        _rounded(draw, (bx,by,bx+bw,by+bh), PAPER, width=max(4,width//220), radius=max(14,width//35))
        draw.polygon([(int(width*.48),by+bh),(int(width*.53),by+bh),
                      (int(width*.51),by+bh+int(height*.035))], fill=PAPER, outline=INK)
        font = _font(max(18,int(height*.028)), True)
        words = re.sub(r"\s+", " ", bubble)
        # Keep the label short and centered, avoiding tiny, unreadable text.
        while draw.textbbox((0,0), words, font=font)[2] > bw-int(width*.08) and len(words)>8:
            words = words[:-4].rstrip() + "…"
        box = draw.textbbox((0,0), words, font=font)
        draw.text((bx+(bw-(box[2]-box[0]))//2, by+(bh-(box[3]-box[1]))//2),
                  words, font=font, fill=INK)

    # Small grounding props, selected from explicit scene props.
    prop_names = [str(x).lower() for x in (scene.get("props") or [])]
    props = " ".join(prop_names)
    # Props are placed in the lower middle ground so they remain visible
    # without obscuring faces. Their shapes are deliberately simple and legible.
    py = int(height*.69)
    if any(x in props for x in ("table", "desk", "counter")):
        px = int(width*.08); pw = int(width*.34); ph = int(height*.035)
        _rounded(draw,(px,py,px+pw,py+ph),"#9b6b4c",width=max(3,width//260),radius=8)
        for leg_x in (px+int(pw*.12), px+int(pw*.88)):
            draw.line((leg_x,py+ph,leg_x,py+ph+int(height*.07)),fill=INK,width=max(4,width//220))
    if any(x in props for x in ("book", "notebook", "journal")):
        bx, by = int(width*.58), py-int(height*.075)
        _rounded(draw,(bx,by,bx+int(width*.20),by+int(height*.07)),"#d6a45e",width=max(3,width//300),radius=5)
        draw.line((bx+int(width*.10),by+5,bx+int(width*.10),by+int(height*.065)),fill="#fff2d6",width=max(2,width//300))
    if any(x in props for x in ("phone", "mobile", "smartphone")):
        bx, by = int(width*.76), py-int(height*.09)
        _rounded(draw,(bx,by,bx+int(width*.075),by+int(height*.13)),"#394957",width=max(3,width//300),radius=12)
        draw.rectangle((bx+int(width*.009),by+int(height*.015),bx+int(width*.066),by+int(height*.105)),fill="#a9d2df")
    if any(x in props for x in ("laptop", "computer", "monitor")):
        bx, by = int(width*.08), py-int(height*.12)
        _rounded(draw,(bx,by,bx+int(width*.22),by+int(height*.11)),"#465967",width=max(3,width//300),radius=8)
        draw.rectangle((bx+int(width*.012),by+int(height*.012),bx+int(width*.208),by+int(height*.085)),fill="#a8d1df")
        draw.polygon([(bx-int(width*.015),by+int(height*.11)),(bx+int(width*.235),by+int(height*.11)),(bx+int(width*.21),by+int(height*.125)),(bx+int(width*.01),by+int(height*.125))],fill="#657987")

    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)
    return path



def render_cartoon_scene(scene: dict[str, Any], output: str | Path, *,
                         width: int = 1080, height: int = 1920,
                         time_seconds: float = 0.0) -> Path:
    """Render clean-edged cartoon artwork using 2x supersampling."""
    if width < 320 or height < 240:
        raise ValueError("Canvas is too small")
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    factor = 2
    with tempfile.TemporaryDirectory(prefix="cartoon-hires-") as temp_dir:
        high_res = Path(temp_dir) / "scene-hires.png"
        _render_cartoon_scene_native(scene, high_res, width=width * factor,
                                     height=height * factor, time_seconds=time_seconds)
        with Image.open(high_res) as rendered:
            final = rendered.resize((width, height), Image.Resampling.LANCZOS)
            final.save(path, format="PNG", optimize=True)
    return path
