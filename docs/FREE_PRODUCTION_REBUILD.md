# Free production engine rebuild

## Cost policy
The default production path must remain local and free. No paid image/video provider
is called automatically. Higgsfield is a future optional provider adapter only; its
API key and any paid request require explicit user setup and confirmation.

## Pipeline
1. Gemini produces the narration and structured scene plan.
2. A scene plan assigns each beat a concrete subject, action, environment, props,
   camera framing, and narration interval.
3. The local renderer draws scene-specific vector/raster assets and animates them.
4. FFmpeg assembles narration, captions, sound design and video.
5. The quality gate blocks invalid exports.

## Mandatory Shorts constraints
- True 9:16 output (1080x1920 by default).
- Narration and final video no longer than 60 seconds.
- Scene IDs and timing must be valid; each scene must have narration.
- Never silently truncate narration or speed up speech to force a duration limit.
- Long-form output remains uncapped by the Shorts rule.

## Current implementation boundary
The deterministic quality gate is implemented first. It prevents long-form audio
from being mislabeled/exported as a Short and verifies frame geometry and scene
timing. It does not claim to judge artistic quality or semantic image relevance;
those require the scene-plan renderer and a reviewable preview stage.


## Cartoon visual baseline (first implementation)

- Added a deterministic Pillow-based flat 2D cartoon renderer for illustration and character scenes.
- Character scenes now use complete clothed cartoon figures with faces, hair, outlined limbs, stable per-character clothing colours, and simple gestures.
- Indoor and outdoor backgrounds, speech-label bubbles, and selected props are drawn locally without external image services.
- The production raster renderer routes illustration and stickman scenes through this cartoon renderer; maps and diagrams retain their dedicated rendering paths.
- Added tests for vertical resolution, pipeline routing, and deterministic output.

This is the first visual-engine implementation, not a claim that every possible scene already matches the reference reel. The next acceptance step is to render a multi-scene sample, inspect it at phone size, and improve scene-specific environments, pose variety, character continuity, and visual quality before treating the minimum bar as met.

## Cartoon scene fidelity increment

The local Pillow renderer now consumes storyboard camera and composition hints:
- `close_up` and `wide` alter character scale/framing.
- A single character can be positioned left or right when the composition requests it.
- Action cues select pointing, waving, talking, and basic emotional expressions.
- Explicit props include desk/table, book, phone, and laptop/monitor shapes.
- The same renderer remains shared by storyboard previews and final raster frames.

This is still a deterministic illustrated-frame renderer, not a full character-animation system. Scene motion is not yet animated between frames, and visual acceptance against the supplied reference reel remains pending a rendered sample review. No paid image/video provider is used.

## Visual acceptance pack

A reproducible four-scene showcase is available through `python scripts/render_cartoon_showcase.py`.
It covers a single character outdoors, two characters with props indoors, a close-up reaction,
and a wide city environment. The GitHub Actions workflow now renders these images after the
unit tests and uploads them as the `cartoon-visual-acceptance-pack` artifact. The workflow
also supports manual dispatch. The artifact is intended for visual review; its existence alone
does not establish that the artwork meets the supplied reference reel.
