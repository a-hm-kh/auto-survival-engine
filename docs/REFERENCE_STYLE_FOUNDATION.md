# Reference-inspired cartoon style — Group A

The six supplied character references establish a visual direction, not a set
of reusable images or meshes: rounded animated-film heads, expressive eyes,
soft sculpted edges, fuller hair, readable clothing, and natural limb joints.
The engine creates original characters procedurally; it does not embed the
reference pictures.

## Versioned style contract

`style_mode: "stylized_3d_cartoon"` activates the new profile. Missing
`style_mode` or `"legacy_2_5d"` preserves the prior style. This is a deliberate
compatibility decision for existing productions. Set the mode on a scene or
on a blueprint before validated scene planning. Example:

```json
{"style_mode":"stylized_3d_cartoon","style_controls":{"eye_scale":1.35,"material_softness":1.4},"studio_backdrop":true}
```

The optional seamless studio backdrop is for isolated character inspection;
omit it for ordinary indoor/outdoor production. Controls are numeric, finite,
bounded and validated. Unknown styles/controls are rejected, not ignored.

| Control | Default | Range |
|---|---:|---:|
| head_scale | 1.18 | 1.08–1.23 |
| eye_scale | 1.30 | 1.10–1.40 |
| limb_roundness | 1.12 | 1.00–1.16 |
| hair_volume | 1.12 | 1.00–1.16 |
| material_softness | 1.35 | 1.00–1.55 |
| face_roundness | 0.72 | 0.25–1.00 |
| outline_weight | 0.56 | 0.40–0.85 |
| hand_scale | 1.04 | 1.00–1.08 |
| foot_scale | 1.08 | 1.00–1.10 |

Style resolution is shared by raster previews and video frames, with the
validated scene planner preserving explicitly configured style settings.
The 390-unit body envelope and identity stature remain fixed. Enlarged heads
receive extra neck clearance; shared joint anchors and physical urban scale
are unchanged. The legacy style is not replaced.

## Acceptance
Compare matching legacy and new portraits and full-body scenes 110–119, check
pose envelopes, joint lengths, stable identity, material response, deterministic
output, and old scene compatibility. Run the existing full test suite on both
operating systems. Group A is a style foundation, not final reference fidelity:
actual 3D meshes, true rotation, sculpted hair locks, redesigned garments,
and fully articulated anatomy remain outside this group's scope.
