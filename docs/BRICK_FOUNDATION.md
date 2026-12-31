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

## Stage 2 — plastic and studio lighting
Stage 1.1 accepted by the owner. Baseline: cce8420ef2763d2daac8e39f68fc9b3d0f30d851 (246 tests on Windows and Ubuntu). Stage 2 keeps all character mesh dimensions, decals and poses untouched. Adds optional per-pixel interpolated normal shading in the shared rasterizer, used exclusively by Brick World, with diffuse key/fill/rim, material-dependent glossy reflection lobes, mild edge reflections and day/sunset/night/overcast palettes. Adds real mesh-projected floor shadows, separate contact shadows, restrained screen-space depth occlusion and a seamless studio backdrop. These are analytic approximations, not full PBR or ray traced global illumination. Four new regressions cover light response, unchanged depth/alpha, projection and bounded local shading. 26 showcase scenes. Full scene environments remain stage 3. No new dependencies or paid services.

First stage-2 review: actual shadows improve ground contact, but the initial per-triangle shader cost about 2.7x the median baseline and the waving hand could leave the portrait frame. Deferred visible-pixel material batches eliminate repeated shading of hidden fragments. Full-body shots now fit actual pose geometry before placing shadows; existing comfortable framing remains unchanged. Two regressions verify batching and pose bounds. Final benchmark and visual approval are still required.