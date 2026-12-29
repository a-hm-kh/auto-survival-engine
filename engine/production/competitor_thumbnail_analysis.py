"""Safe, lightweight visual feature extraction for public YouTube thumbnails.

This reports pixel-level composition signals only; it does not perform OCR,
face recognition, or infer competitor CTR.
"""
from __future__ import annotations

from io import BytesIO
from urllib.parse import urlparse

import httpx
from PIL import Image, ImageStat

MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_HOST_SUFFIXES = (".ytimg.com",)


def analyze_public_thumbnail(url: str) -> dict:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not any(host.endswith(suffix) for suffix in ALLOWED_HOST_SUFFIXES):
        return {"status": "skipped", "reason": "Thumbnail host is not an approved YouTube image host."}
    try:
        response = httpx.get(url, timeout=12.0, follow_redirects=False,
                             headers={"Accept": "image/jpeg,image/png,image/webp"})
        response.raise_for_status()
        content = response.content
        if not content or len(content) > MAX_IMAGE_BYTES:
            return {"status": "skipped", "reason": "Image is empty or exceeds 5 MB."}
        with Image.open(BytesIO(content)) as source:
            source.load()
            image = source.convert("RGB")
            width, height = image.size
            if width < 120 or height < 68 or width > 4096 or height > 4096:
                return {"status": "skipped", "reason": "Unexpected thumbnail dimensions."}
            small = image.resize((160, 90))
            gray = small.convert("L")
            luminance = ImageStat.Stat(gray).mean[0] / 255.0
            contrast = ImageStat.Stat(gray).stddev[0] / 128.0
            saturation = ImageStat.Stat(small.convert("HSV").getchannel("S")).mean[0] / 255.0
            quadrants = {}
            for name, bounds in {
                "top_left": (0, 0, 80, 45), "top_right": (80, 0, 160, 45),
                "bottom_left": (0, 45, 80, 90), "bottom_right": (80, 45, 160, 90),
            }.items():
                quadrants[name] = round(ImageStat.Stat(gray.crop(bounds)).mean[0] / 255.0, 3)
            palette = small.quantize(colors=5).convert("RGB")
            dominant = []
            for color, count in palette.getcolors(maxcolors=160 * 90) or []:
                dominant.append((count, color))
            dominant_colors = [
                "#{:02X}{:02X}{:02X}".format(*rgb)
                for _, rgb in sorted(dominant, reverse=True)[:5]
            ]
            return {
                "status": "analyzed", "width": width, "height": height,
                "aspect_ratio": round(width / height, 3),
                "mean_luminance": round(luminance, 3),
                "contrast_index": round(contrast, 3),
                "mean_saturation": round(saturation, 3),
                "quadrant_luminance": quadrants,
                "dominant_colors": dominant_colors,
                "analysis_scope": "Pixel-level signals only; no OCR, face detection, or CTR inference.",
            }
    except Exception as exc:
        return {"status": "unavailable", "reason": str(exc)[:180]}
