# Brick World foundation (stage 1)

Opt in with `"style_mode": "brick_world"`. Original construction-toy figure,
rigid mechanical hinges, printed expressions and wardrobe, beveled solid
geometry and studs. Uses the shared CPU depth-buffer rasterizer; no human
model imports, no Blender, no downloads at runtime. Legacy modes remain
available. The current scene route is intentionally a studio preview, not
a finished outdoor/interior world. Map/diagram routing is unchanged.

Run `python scripts/render_brick_showcase.py --output-dir brick-showcase`.
The acceptance pack contains four views, wave, point, business and worker
variants, closeup, group, gait, modular blocks and night preview. Timings are
measured in the CI environment, not the owner's laptop. Stage 2 requires
visual inspection of actual output. Existing tests are retained; no merge
or deletion of legacy code until replacement acceptance.

## First visual review revision
Rounded molded headwear and shoulder caps, additional printed garment details, supported grid-aligned blocks, per-figure contact shadows, and a staggered portrait cast composition. 14 review scenes; stage 2 remains a separate material and lighting pass.

## Stage 1.1 — cap and wardrobe polish
The owner accepted the underlying toy design and requested limited cap and clothing refinements. A fitted rounded-rectangle crown and one curved solid visor replace the intersecting rectangular brim pieces. Three coherent printed outfits use contained decal bounds, restrained seams, lapels, pockets, fasteners and reflective-style stripes. No changes to body dimensions, hinges, faces, camera, environment or general material shader. Six additional scenes isolate cap views and outfits (20 total). Two regression tests check cap geometry and garment bounds. Stage 2 lighting remains separate.