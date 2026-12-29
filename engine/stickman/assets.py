"""Reusable original vector prop catalogue for Stickman scenes."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from .timeline import Prop
from .core import ValidationError


@dataclass(frozen=True)
class ShapeSpec:
    kind: str
    x: float
    y: float
    width: float
    height: float
    fill: str = "none"
    stroke: str = "#171717"
    text: str = ""


@dataclass(frozen=True)
class AssetTemplate:
    name: str
    width: float
    height: float
    shapes: Sequence[ShapeSpec]

    def validate(self) -> None:
        if not self.name.strip() or not math.isfinite(self.width) or not math.isfinite(self.height):
            raise ValidationError("Asset name and dimensions must be valid")
        if self.width <= 0 or self.height <= 0 or not self.shapes:
            raise ValidationError(f"Asset '{self.name}' needs positive dimensions and shapes")
        for shape in self.shapes:
            if shape.kind not in {"rect", "circle", "line", "text"}:
                raise ValidationError(f"Asset '{self.name}' contains unsupported shape '{shape.kind}'")
            if not all(math.isfinite(v) for v in (shape.x, shape.y, shape.width, shape.height)):
                raise ValidationError(f"Asset '{self.name}' contains non-finite geometry")
            # Lines use signed width/height as endpoint offsets.
            if shape.kind != "line" and (shape.width < 0 or shape.height < 0):
                raise ValidationError(f"Asset '{self.name}' contains negative dimensions")


def _catalogue() -> dict[str, AssetTemplate]:
    ink = "#171717"
    gold = "#e0a526"
    return {
        "car": AssetTemplate("car", 160, 76, (
            ShapeSpec("rect", 12, 27, 136, 35, gold, ink),
            ShapeSpec("rect", 42, 8, 76, 35, "#f3f3f3", ink),
            ShapeSpec("circle", 42, 62, 24, 24, "#ffffff", ink),
            ShapeSpec("circle", 118, 62, 24, 24, "#ffffff", ink),
            ShapeSpec("line", 53, 12, 0, 27, fill="none", stroke=ink),
            ShapeSpec("line", 82, 12, 0, 27, fill="none", stroke=ink),
        )),
        "house": AssetTemplate("house", 120, 110, (
            ShapeSpec("rect", 15, 45, 90, 60, "#f3f3f3", ink),
            ShapeSpec("line", 8, 48, 52, -42, fill="none", stroke=ink),
            ShapeSpec("line", 60, 6, 52, 42, fill="none", stroke=ink),
            ShapeSpec("rect", 50, 70, 24, 35, gold, ink),
            ShapeSpec("rect", 25, 60, 18, 18, "#ffffff", ink),
            ShapeSpec("rect", 78, 60, 18, 18, "#ffffff", ink),
        )),
        "phone": AssetTemplate("phone", 54, 100, (
            ShapeSpec("rect", 4, 2, 46, 96, "#222222", ink),
            ShapeSpec("rect", 8, 12, 38, 72, "#f3f3f3", ink),
            ShapeSpec("circle", 27, 91, 5, 5, gold, ink),
        )),
        "money": AssetTemplate("money", 120, 65, (
            ShapeSpec("rect", 2, 4, 116, 57, "#8bc59a", ink),
            ShapeSpec("rect", 9, 10, 102, 45, "none", ink),
            ShapeSpec("circle", 60, 32, 18, 18, "#f3f3f3", ink),
            ShapeSpec("text", 52, 40, 0, 0, ink, "none", "$"),
        )),
        "tree": AssetTemplate("tree", 90, 130, (
            ShapeSpec("rect", 38, 77, 14, 53, "#8b5a2b", ink),
            ShapeSpec("circle", 45, 42, 68, 68, "#76ad78", ink),
            ShapeSpec("circle", 20, 62, 38, 38, "#76ad78", ink),
            ShapeSpec("circle", 70, 62, 38, 38, "#76ad78", ink),
        )),
        "building": AssetTemplate("building", 110, 150, (
            ShapeSpec("rect", 8, 8, 94, 142, "#d9dce2", ink),
            ShapeSpec("rect", 18, 20, 18, 22, "#ffffff", ink),
            ShapeSpec("rect", 46, 20, 18, 22, "#ffffff", ink),
            ShapeSpec("rect", 74, 20, 18, 22, "#ffffff", ink),
            ShapeSpec("rect", 18, 56, 18, 22, "#ffffff", ink),
            ShapeSpec("rect", 46, 56, 18, 22, "#ffffff", ink),
            ShapeSpec("rect", 74, 56, 18, 22, "#ffffff", ink),
            ShapeSpec("rect", 43, 110, 25, 40, gold, ink),
        )),
    }


ASSETS = _catalogue()


def list_assets() -> tuple[str, ...]:
    """Return stable, sorted catalogue keys."""
    return tuple(sorted(ASSETS))


def instantiate_asset(
    name: str, instance_id: str, x: float, y: float, *,
    scale: float = 1.0, start: float = 0.0, end: float | None = None,
) -> tuple[Prop, ...]:
    """Create timeline props for one reusable asset instance."""
    if name not in ASSETS:
        raise ValidationError(f"Unknown asset: {name}")
    if not instance_id.strip():
        raise ValidationError("Asset instance ID cannot be empty")
    if not all(math.isfinite(v) for v in (x, y, scale, start)):
        raise ValidationError("Asset placement values must be finite")
    if scale <= 0 or start < 0 or (end is not None and (not math.isfinite(end) or end < start)):
        raise ValidationError("Asset scale or visibility interval is invalid")
    template = ASSETS[name]
    template.validate()
    props = []
    for index, shape in enumerate(template.shapes):
        props.append(Prop(
            prop_id=f"{instance_id}-{index + 1}",
            kind=shape.kind,
            x=x + shape.x * scale,
            y=y + shape.y * scale,
            width=shape.width * scale,
            height=shape.height * scale,
            fill=shape.fill,
            stroke=shape.stroke,
            text=shape.text,
            start=start,
            end=end,
        ))
    return tuple(props)
