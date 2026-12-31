# A-Rebuild: spatial character foundation (experimental)

The previous reference-inspired 2.5D style was rejected visually. This
implementation introduces a separate original 3D character backend,
`style_mode: "character_v2"`, with actual XYZ vertices, smooth mesh normals,
camera yaw and per-pixel depth testing. It does not use external character
assets, paid services, or Blender. NumPy is an additional local dependency.
Old scene styles remain available and remain the default.

A0: versioned opt-in route; raster and video integration.
A1: fixed 390-unit reference body, deterministic proportions, adult-inspired
ribcage, shoulders, waist and pelvis. A2: continuous lofts and swept limb
meshes with true geometric depth. A3: spatial head, eyes, nose, brows and
mouth surface patches. A4: layered scalp, hair locks, sleeves, garment
panels, tie and shoes. A5: 3D two-bone IK, separate fingers, walking pose and
basic phone grip. A6: material-specific key/fill/rim light, neutral studio,
turnaround and regression scenes 120–131.

This is a first spatial prototype, not a claim of production-grade
reference fidelity. Orthographic camera only, no skinned mesh deformation
or physically based global illumination; facial components and clothing
layers need visual acceptance, and animation is procedural rather than
production rigged. Keep the PR unmerged pending the actual rendered review.

Example scene:
```json
{"style_mode":"character_v2","studio_backdrop":true,"characters":["Mira"],"camera":"medium","composition":"three-quarter view","action":"Mira smiles happily."}
```

## Visual correction after the first 234-test pass
The first review revealed shoulder gaps, bulging eyes, scalp holes and garment intersections. The revision uses inset shoulder sockets and caps, shared loft attachment geometry, shallow surface-conforming eyes with lids, a continuous sculpted scalp, thicker torso and legs, and wider shoes. Acceptance remains conditional on new images.
