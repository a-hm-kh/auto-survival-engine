# Brick World foundation (stage 1)

Opt in with `"style_mode": "brick_world"`. Original construction-toy figure,
rigid mechanical hinges, printed expressions and wardrobe, beveled solid
geometry and studs. Uses the shared CPU depth-buffer rasterizer; no human
model imports, no Blender, no downloads at runtime. Legacy modes remain
available. The current scene route is intentionally a studio preview, not
a finished outdoor/interior world in the historical stage-1 baseline. Map/diagram routing is unchanged.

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

## Stage 3 — modular world
Stage 2 approved by the owner, baseline 30f3f06b3b52ff2039d80fe681387fee0493e323; 252 tests on both OSes. The new scene sets are street, residential house, office, living room, classroom, and park. Assets share a 200-unit nominal actor, 240-unit door, 320-unit storey and 360-unit road lane. The asset kit uses modular masonry, beveled frames, solid furniture and car wheels, molded greenery, roof panels and visible tile joints. The world renderer shares the same orthographic 3D camera, unit scale, depth tests and plastic shader for character and environment. Separate floor/object passes constrain projected floor shadows to occupied ground. Studio previews and prior rendering routes remain unchanged. The scene setting selects a world set; explicit brick_world_set can override it at scene level. Unknown settings still use studio. Twelve additional real scenes and five regression tests. No full perspective lens, raytraced reflections, building cast shadows, dynamic collisions or animated vehicle motion yet. Stage 4 handles motion and broader integration. Final visual acceptance and performance measurements required.

Visual review of the first 38-scene pack: all 26 previous studio images were pixel-identical, but several new world images exposed an unintended foreground baseplate edge and left excess space around the cast. Corrected continuous floor surfaces with subtle grid seams, tighter full-body framing and separate close-up lenses, side-wall courses, raised facade trim, varied shop signs and corrected front/rear vehicle glazing. Interior backdrops extend beyond the camera crop (not a measured ceiling). Added two scenes and two regressions. First world median was 3.83 seconds on CI at 540x960; remeasure corrected output before acceptance.

## Stage 4 — motion and production (first implementation)
Stage 3 accepted by the owner; baseline 7a6d09a5abcc80e5ff114ed091a4fdbd51eef7e3 with 259 passing tests on both OSes. Explicit scene or blueprint `brick_animation: true` enables new motion. `brick_camera_motion` supports locked/pan/push_in/orbit/track in world scenes; `brick_traffic: true` moves the existing car along its lane, and `brick_prop` supports book/phone/briefcase with a rigid grip attachment. Single-character walk traverses a bounded foreground corridor; multi-cast walking remains in place. The rigid alternating hip swing is a toy gait, not a no-slip foot-lock solver. Floor contact is enforced. One cached static world view preserves depth and reuses floor/furniture rendering while characters and traffic animate; changing camera invalidates the view. No cache changes to approved still images. Dynamic occlusion is depth-correct against static objects, but no inter-object dynamic light transport or general collision solver. Video exporter preserves blueprint options after audio retiming; static Brick scenes render once, animated opt-in scenes sample at up to 12fps (configurable) with requested output FPS. Optional even render_size allows low-power preview. CI renders an actual 4.5-second MP4 at 320x560, 24fps from 8fps samples with silent test audio. No new dependencies or paid services. Test output and visual review required before acceptance.


## Stage 4.1 — native high-cadence video
Owner accepted first motion sample but requested smoother motion and higher resolution. Default animated Brick output now renders every requested frame (30fps normally, up to 60fps), with explicit reduced sampling available for previews. One integer output timeline spans scene boundaries. FFmpeg receives raw RGB at the exact requested input rate instead of PNG concat with millisecond durations/25Hz quantization; static or explicitly low-rate frames are reused. Only a single temporary PNG is retained. Brick encoding uses CRF 18 instead of 23. CI acceptance: same 4.5s three-shot demo, native 720x1280 at 30fps, 135 rendered frames; verify decoded count, uniform timestamps and adjacent frame changes. A separate real FFmpeg timing test exercises 30/60fps with synthetic test frames. Full HD remains the production default, but 60fps and full-HD performance on the owner's computer are not certified. Silent test track as before. No visual geometry changes.


## Environment A — static enrichment
The owner accepted motion smoothing and requested richer sets. New planned Brick scenes use brick_environment rich; old direct scenes without metadata retain classic. The option is inherited in video export and included in the static view cache. Six sets gain distinct architecture, skyline, planters, conifers, fountain, street furniture, cabinets, wall art and clocks, away from cast corridors and road lanes. Ten additional visual scenes; three regression tests. No character geometry, frame rate, shader or dependency changes. Groups B–D handle crowds, interactions and cinematic staging. Visual approval remains required.


## Environment A.1 — continuous world and depth
Owner requested removal of visible world edges and clearer spatial separation. Rich sets now use a true pinhole perspective with near-plane triangle clipping and reciprocal-depth interpolation; classic remains orthographic and unchanged. Infinite ray-plane ground continuation blends with distant finite ground and atmospheric color, with the same depth buffer and perspective for shadows. Staggered city buildings and three skyline rows, distant conifers and residential silhouettes add physical depth. Tests cover distance scale, occlusion, near clipping and continuous ground. Visual acceptance required. No change to output FPS or character geometry.


## A.2–A.4 — continuous material, deep landscape, color
User requested no fog or washed-out ground, richer distance, stronger colors especially at night. Rich mode now replaces finite base surfaces with analytic world-space ray/plane materials, continuous grid/road markings and constant color. Physical crossing/studs/rug retain depth. No distance haze; subpixel seam coverage alone is filtered. Distant layered hills and tree belts, rotated detailed city blocks and deeper skyline retain saturated materials. Rich-only lighting uses modest saturation and more neutral night ambient, preserving warm colors; classic studio and classic world shader unchanged. Four new scenes and three regression tests. Existing rich images intentionally change. Test and visual acceptance pending; no crowd/interaction expansion yet.