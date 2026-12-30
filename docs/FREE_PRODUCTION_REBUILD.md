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
