"""Fast, deterministic SVG storyboard renderer for the first production MVP."""
from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Any

from .cartoon_renderer import render_cartoon_scene


def _stickman(cx: int, cy: int, scale: float = 1.0) -> str:
    s = scale
    return (
        f'<g transform="translate({cx} {cy}) scale({s})" stroke="#172033" stroke-width="13" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="0" cy="-105" r="48" fill="#fffdf8"/>'
        '<path d="M0 -55 L0 105" fill="none"/>'
        '<path d="M0 -25 L-78 35 M0 -25 L78 35" fill="none"/>'
        '<path d="M0 105 L-62 205 M0 105 L62 205" fill="none"/>'
        '<path d="M-30 5 L30 5" stroke="#4c78a8" stroke-width="30" fill="none"/>'
        '<circle cx="-16" cy="-112" r="5" fill="#172033" stroke="none"/>'
        '<circle cx="16" cy="-112" r="5" fill="#172033" stroke="none"/>'
        '<path d="M-15 -88 Q0 -76 15 -88" fill="none" stroke-width="5"/>'
        '</g>'
    )


def render_scene_svg(scene: dict[str, Any], *, width: int = 1080, height: int = 1920) -> str:
    """Render a scene card with a simple Stickman and lightweight 2.5D backdrop."""
    if width < 320 or height < 240:
        raise ValueError("Canvas is too small")
    kind = scene.get("visual_type", "illustration")
    intent = escape(str(scene.get("visual_intent", "A story unfolds"))[:220])
    title = escape(str(scene.get("on_screen_text", ""))[:70])
    landscape = width > height
    horizon = int(height * 0.63)
    cx, cy = int(width * (0.25 if landscape else 0.5)), int(height * 0.64)
    elements = []
    if kind == "map":
        elements.extend([
            f'<path d="M{width*.08} {horizon*.35} Q{width*.2} {horizon*.1} {width*.35} {horizon*.32} L{width*.3} {horizon*.8} L{width*.12} {horizon*.78}Z" fill="#9fc6a2" stroke="#315b50" stroke-width="5"/>',
            f'<path d="M{width*.62} {horizon*.3} Q{width*.8} {horizon*.12} {width*.92} {horizon*.42} L{width*.86} {horizon*.82} L{width*.68} {horizon*.76}Z" fill="#9fc6a2" stroke="#315b50" stroke-width="5"/>',
            f'<path d="M{width*.23} {horizon*.55} Q{width*.5} {horizon*.05} {width*.78} {horizon*.56}" fill="none" stroke="#d17a35" stroke-width="9" stroke-dasharray="18 14"/>',
            f'<path d="M{width*.5} {horizon*.48} l-18 -24 m18 24 l18 -24" stroke="#d17a35" stroke-width="8" fill="none"/>',
        ])
    elif kind == "environment":
        # Layered silhouettes and a perspective ground plane suggest a compact 2.5D set.
        elements.extend([
            f'<path d="M{width*.08} {horizon} L{width*.08} {horizon*.35} L{width*.18} {horizon*.18} L{width*.28} {horizon*.35} L{width*.28} {horizon}Z" fill="#b9c3cf"/>',
            f'<path d="M{width*.68} {horizon} L{width*.68} {horizon*.25} L{width*.78} {horizon*.12} L{width*.88} {horizon*.25} L{width*.88} {horizon}Z" fill="#aab8c7"/>',
            f'<path d="M{width*.42} {horizon} L{width*.46} {horizon*.25} L{width*.5} {horizon*.08} L{width*.54} {horizon*.25} L{width*.58} {horizon}Z" fill="#d2a35d" stroke="#715333" stroke-width="5"/>',
            f'<path d="M0 {horizon} L{width} {horizon} L{width} {height} L0 {height}Z" fill="#d8d2c4"/>',
            f'<path d="M{width*.5} {horizon} L{width*.12} {height} M{width*.5} {horizon} L{width*.88} {height}" stroke="#c0b7a5" stroke-width="5" fill="none"/>',
        ])
    elif kind == "diagram":
        elements.extend([
            f'<rect x="{width*.18}" y="{horizon*.25}" width="{width*.64}" height="{horizon*.55}" rx="28" fill="#d8e3e8" stroke="#456273" stroke-width="7"/>',
            f'<path d="M{width*.22} {horizon*.58} L{width*.78} {horizon*.58}" stroke="#3b82a0" stroke-width="20"/>',
            f'<path d="M{width*.32} {horizon*.2} L{width*.32} {horizon*.78} M{width*.68} {horizon*.2} L{width*.68} {horizon*.78}" stroke="#456273" stroke-width="8"/>',
            f'<path d="M{width*.24} {horizon*.42} L{width*.76} {horizon*.42}" stroke="#d17a35" stroke-width="8" stroke-dasharray="16 12"/>',
        ])
    else:
        elements.extend([
            f'<circle cx="{width*.78}" cy="{horizon*.25}" r="{min(width,height)*.065}" fill="#f3c66b"/>',
            f'<path d="M0 {horizon} Q{width*.25} {horizon*.82} {width*.5} {horizon} T{width} {horizon}" fill="none" stroke="#8eb4a0" stroke-width="18"/>',
            f'<path d="M0 {horizon} L{width} {horizon} L{width} {height} L0 {height}Z" fill="#e4dfd4"/>',
        ])
    elements.append(_stickman(cx, int(height * (0.76 if landscape else 0.72)), 1.05 if landscape else 0.82))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        '<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#dceaf2"/><stop offset="1" stop-color="#f8f2e7"/></linearGradient></defs>'
        '<rect width="100%" height="100%" fill="url(#sky)"/>'
        + "".join(elements)
        + f'<rect x="{width*.06}" y="{height*.055}" width="{width*.88}" height="{height*.15}" rx="28" fill="#fffdf8" opacity=".92"/>'
        + f'<text x="{width*.1}" y="{height*.12}" font-family="Arial,sans-serif" font-size="{int(height*.032)}" font-weight="700" fill="#172033">{title}</text>'
        + f'<text x="{width*.1}" y="{height*.17}" font-family="Arial,sans-serif" font-size="{int(height*.016)}" fill="#435365">{intent}</text>'
        + '</svg>'
    )


def render_storyboard(blueprint: dict[str, Any], output_dir: str | Path, *, width: int, height: int) -> list[Path]:
    scenes = blueprint.get("scenes", [])
    if not scenes:
        raise ValueError("Blueprint has no scenes")
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    outputs = []
    for scene in scenes:
        extension = "png" if scene.get("visual_type", "illustration") in {"illustration", "stickman", "environment"} else "svg"
        path = directory / f"{scene['scene_id']}.{extension}"
        if extension == "png":
            render_cartoon_scene(scene, path, width=width, height=height)
        else:
            path.write_text(render_scene_svg(scene, width=width, height=height), encoding="utf-8")
        outputs.append(path)
    return outputs
