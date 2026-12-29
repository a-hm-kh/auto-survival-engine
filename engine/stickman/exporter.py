"""Dependency-free deterministic SVG sequence export for a timeline."""
from __future__ import annotations

import json
import math
from pathlib import Path
import re

from .core import ValidationError
from .timeline import Timeline, render_timeline_svg


def export_svg_frames(
    timeline: Timeline,
    output_dir: str | Path,
    *,
    fps: float = 30.0,
    start: float = 0.0,
    end: float | None = None,
    prefix: str = "frame",
    overwrite: bool = False,
) -> dict:
    """Write numbered SVG frames and a JSON manifest; no video encoder required."""
    timeline.validate()
    resolved_end = timeline.duration if end is None else end
    if not all(math.isfinite(v) for v in (fps, start, resolved_end)):
        raise ValidationError("Export timing values must be finite")
    if fps <= 0 or start < 0 or resolved_end <= start or resolved_end > timeline.duration:
        raise ValidationError("Export range and fps are invalid")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", prefix):
        raise ValidationError("Export prefix may contain only letters, digits, '_' and '-'")
    frame_count = int(math.ceil((resolved_end - start) * fps))
    if frame_count <= 0:
        raise ValidationError("Export range produces no frames")
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    names = [f"{prefix}-{index:06d}.svg" for index in range(frame_count)]
    manifest_path = directory / f"{prefix}-manifest.json"
    targets = [directory / name for name in names] + [manifest_path]
    if not overwrite and any(path.exists() for path in targets):
        raise FileExistsError("Export target already exists; choose another prefix or set overwrite=True")
    timestamps = []
    for index, name in enumerate(names):
        timestamp = min(start + index / fps, resolved_end)
        (directory / name).write_text(
            render_timeline_svg(timeline, timestamp), encoding="utf-8"
        )
        timestamps.append(timestamp)
    manifest = {
        "format": "svg-sequence",
        "fps": fps,
        "start": start,
        "end": resolved_end,
        "frame_count": frame_count,
        "width": timeline.width,
        "height": timeline.height,
        "frames": names,
        "timestamps_seconds": timestamps,
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest
