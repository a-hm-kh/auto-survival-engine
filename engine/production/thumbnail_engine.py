"""Lightweight, deterministic YouTube thumbnail concepts built with Pillow.

This is a local baseline renderer, not an image-generation model. It creates
three editable composition variants from the project's own scene direction.
"""
from __future__ import annotations

import re
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from engine.production.raster_renderer import render_scene_png


def _font(size: int, bold: bool = True):
    names = ("DejaVuSans-Bold.ttf", "arialbd.ttf") if bold else ("DejaVuSans.ttf", "arial.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _headline(title: str, max_words: int = 6) -> str:
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", title)
    return " ".join(words[:max_words]).upper() or "THE UNTOLD STORY"


def _fit_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont,
               max_width: int, max_lines: int = 3) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = (current + " " + word).strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines[:max_lines]


def render_thumbnail_variants(blueprint: dict[str, Any], output_dir: str | Path) -> list[Path]:
    """Create three 1280x720 PNG variants using the strongest scene cue."""
    title = str(blueprint.get("title", "")).strip()
    scenes = blueprint.get("scenes") or []
    if not title or not scenes:
        raise ValueError("A titled project with at least one scene is required")
    # Prefer a scene with concrete visual assets; otherwise use the opening scene.
    scene = max(scenes, key=lambda item: len(item.get("suggested_assets", [])))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    base_path = out / "_thumbnail_base.png"
    render_scene_png(scene, base_path, width=1280, height=720)
    with Image.open(base_path) as source:
        base = source.convert("RGB")
    base_path.unlink(missing_ok=True)

    headline = _headline(title)
    variants = [
        ("curiosity", "#ffcf4a", "left"),
        ("contrast", "#ff665e", "bottom"),
        ("minimal", "#8fb5ff", "top"),
    ]
    paths: list[Path] = []
    for name, accent, layout in variants:
        image = base.copy()
        overlay = Image.new("RGBA", image.size, (5, 10, 22, 0))
        draw_overlay = ImageDraw.Draw(overlay)
        if layout == "left":
            draw_overlay.rectangle((0, 0, 700, 720), fill=(5, 10, 22, 185))
            text_box = (54, 145, 660, 650)
            marker_box = (54, 48, 340, 96)
        elif layout == "bottom":
            draw_overlay.rectangle((0, 420, 1280, 720), fill=(5, 10, 22, 220))
            text_box = (58, 440, 1210, 690)
            marker_box = (54, 48, 340, 96)
        else:
            draw_overlay.rectangle((650, 0, 1280, 720), fill=(5, 10, 22, 180))
            text_box = (690, 180, 1220, 650)
            marker_box = (54, 48, 340, 96)
        image = Image.alpha_composite(image.convert("RGBA"), overlay)
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle(marker_box, radius=18, fill=(12, 22, 42, 225))
        draw.text((76, 59), "THE STORY, EXPLAINED", font=_font(22), fill="#eaf1ff")
        available_width = text_box[2] - text_box[0]
        title_font = _font(70 if len(headline) < 24 else 58)
        lines = _fit_lines(draw, headline, title_font, available_width, 3)
        line_height = 82
        total_height = len(lines) * line_height
        y = max(text_box[1], text_box[1] + (text_box[3] - text_box[1] - total_height) // 2)
        for line in lines:
            draw.text((text_box[0], y), line, font=title_font, fill="#ffffff",
                      stroke_width=3, stroke_fill="#111827")
            y += line_height
        draw.rounded_rectangle((text_box[0], min(y + 8, 660),
                                min(text_box[0] + 190, text_box[2]), min(y + 18, 670)),
                               radius=5, fill=accent)
        path = out / f"thumbnail-{name}.png"
        image.convert("RGB").save(path, "PNG", optimize=True)
        paths.append(path)
    return paths
