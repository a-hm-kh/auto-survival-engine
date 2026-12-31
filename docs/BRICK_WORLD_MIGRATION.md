# Brick World Engine — migration decision

Status: approved direction, implementation not yet started.

## Decision
Replace the rejected human character/illustration art direction with an
original modular construction-toy aesthetic. Preserve the working script-to-video
pipeline and reuse low-level rendering primitives where they meet requirements.
No Blender, cloud rendering, paid APIs or external asset dependency is required.
Do not copy branded logos, exact proprietary minifigure geometry or product art.

## Branch and rollback
The previous experimental branch feature/free-visual-production-engine and
its draft PR #2 remain untouched, pinned at 95971da744e3de3f84611c977a8a0384f254b4ab at the time of this decision.
All Brick World development takes place on feature/brick-world-engine. Main
is untouched. No destructive deletion, force push, or merge is authorized by
this migration record. A failed experiment must remain recoverable.

## Component disposition
- KEEP: blueprint, scene planning, video export/FFmpeg, sound design,
  narration synchronization, captions, quality gates, thumbnail and publishing
  integrations, and all existing regression tests.
- REUSE AFTER AUDIT: Mesh, indexed geometry, transforms, depth-buffer rasterizer
  and image composition from character_mesh.py; improve performance and material
  lighting only with measurements. Reuse appropriate camera and metric-scale
  logic from cartoon_cinema.py and cartoon_metric.py. These are generic pieces,
  not a mandate to reuse old character meshes.
- REPLACE: human anatomy/face/hair/garment models, organic IK poses and
  incompatible illustrated set artwork. Brick characters use rigid parts,
  explicit connector anchors, bounded hinge angles and stable part identity.
  Brick buildings, roads, props and furniture use one coherent modular grid.
- KEEP TEMPORARILY AS LEGACY: cartoon_renderer.py, cartoon_anatomy.py,
  cartoon_face.py, character_model.py, cartoon_style.py and dependent
  sets/tests. Do not import the human model into the new Brick backend.
  Do not delete until replacement routing and migration tests establish no
  broken callers, saved projects, preview/video behavior or regression loss.
  If legacy compatibility is still needed, isolate it instead of deleting it.

## Phased work and acceptance gates
1. Foundation: reusable beveled modular solids, studs/connectors, coordinate
   grid, deterministic IDs, plastic material and one coherent basic figure.
   Compare front, side, rear and three-quarter views. Require clean part
   contact, no unintended gaps or reversed hinges. Render a small studio set
   before expanding the design.
2. Materials and lighting: softly beveled edges, physically plausible
   highlights, grounded contact shadows and depth. Test neutral/day/night.
3. World assets: modular buildings, street, interior, furniture, vehicles,
   props. Use consistent relative scales and a common visual language.
4. Motion and scene integration: rigid hinge motion, walking, waving,
   pointing and holding, feet grounded, explicit collision/clearance checks.
   Integrate the backend at the raster entry point; preview and FFmpeg video
   use identical scene metadata and frame timing. Keep the prior default
   until the new style passes visual and integration acceptance.
5. Final acceptance and cleanup: actual PNG contact sheets, before/after
   and multi-view samples, short real video, full Ubuntu/Windows test runs,
   recorded CPU render time and peak memory at practical resolutions.
   Test 540x960 first; consider 1080x1920 after benchmarking. Hardware
   performance is not certified until measured on the owner's machine.
   Remove only code proved unused after migration; preserve archived branch
   and historical tests, no weakening of regression coverage.

The visual gate is separate from the automated test gate. Do not advance
past foundation merely because unit tests pass. The owner must be able to
inspect actual generated output, not illustrations of an intended design.
