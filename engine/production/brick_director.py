"""Script-aware local cinematography for Brick World.

The existing storyboard model may choose shot size, but the actual renderer
must distinguish shot size from elevation. No new external calls.
"""
import math
import re
import numpy as np
from .brick_geometry import rx,ry

SHOTS=("auto","eye_level","aerial","high_angle","low_angle")
CLOSE=("medium_close_up","close_up","extreme_close_up")

def overview_kind(scene):
    # Match the narrated beat, not a generic setting such as "city street".
    text=" ".join(str(scene.get(k,"")) for k in ("narration","visual_intent","action")).lower()
    text=re.sub(r"[\u064b-\u065f\u0670]","",text)
    text=text.translate(str.maketrans("أإآى","اااي"))
    if re.search(r"\b(?:traffic jam|traffic congestion|gridlock|congested traffic|heavy traffic|traffic is congested)\b|ازدحام\s+(?:مروري|المرور)|اختناق\s+مروري|ازمة\s+مرور|زحمة\s+(?:السير|المرور)",text):
        return "traffic"
    if re.search(r"\b(?:entire city|whole city|citywide|across the city|city skyline|entire region|entire neighborhood|across the region|aerial view|bird.s.eye view)\b|المدينة\s+بالكامل|كامل\s+المدينة|انحاء\s+المدينة|المنطقة\s+بالكامل|الحي\s+بالكامل|منظر\s+جوي",text):
        return "region"
    return None

def shot_kind(scene):
    explicit=scene.get("brick_shot","auto")
    if explicit not in SHOTS:raise ValueError("unsupported brick_shot")
    if explicit!="auto":return explicit
    camera=str(scene.get("camera","medium")).lower().replace(" ","_")
    if overview_kind(scene) or camera=="overhead":return "aerial"
    if camera in ("high_angle","low_angle"):return camera
    return "eye_level"

def prepare_scene(scene,*,production=False):
    """Idempotent effective scene options. Explicit classic stays available."""
    result=dict(scene)
    if result.get("style_mode")!="brick_world":return result
    if production or result.get("brick_animation") is True:
        result.setdefault("brick_environment","rich")
    if result.get("brick_environment")!="rich":return result
    if production:
        result.setdefault("brick_crowd","auto")
        result.setdefault("brick_interaction","auto")
    shot=shot_kind(result)
    result["brick_shot"]=shot
    if shot=="aerial" and overview_kind(result)=="traffic":
        result["brick_world_set"]="street"
        result["studio_backdrop"]=False
        # Establishing shots show actual cars, not an oversized narrator.
        result["camera"]="wide"
        if result.get("brick_animation") is True:
            result.setdefault("brick_traffic",True)
    if production:
        # Store the effective supported action, not just the "auto" request,
        # so video metadata and actual frame rendering agree.
        from .brick_interaction import resolve
        from .brick_world import world_kind
        count=len(result.get("characters") or ([] if result.get("visual_type")=="environment" else ["Main character"]))
        kind=world_kind(result)
        result["brick_interaction"]=resolve(result,kind,count).name if kind else "none"
    return result

def traffic_overview(scene,kind):
    return kind=="street" and scene.get("brick_environment")=="rich" and shot_kind(scene)=="aerial" and overview_kind(scene)=="traffic"

def camera_pose(scene,width,height,camera,kind,slots,target):
    """Camera elevation is physical; yaw is independent of shot size."""
    shot=shot_kind(scene)
    count=len(slots)
    target=np.array(target,dtype=float)
    if shot=="aerial":
        span=2400. if kind in ("street","house") else 1350.
        target=np.array((0.,100.,-490. if kind in ("street","house") else -170.))
        pitch=50.
        yaw=19.
    else:
        span={"wide":600.,"medium":325.,"tracking":390.,"medium_close_up":180.,
              "close_up":145.,"extreme_close_up":100.}.get(camera,300.)
        if count>1:span=max(span,count*145.+85.)
        if not count:span=max(span,650.)
        pitch=0. if shot=="eye_level" else 25. if shot=="high_angle" else -5.
        yaw=10.
        if slots:
            target=np.mean(np.asarray(slots),axis=0)
            target[1]+=164. if camera in CLOSE else 152.
    composition=str(scene.get("composition","")).lower()
    composition=re.sub(r"light(?:ing)? from the (left|right)","",composition)
    if shot!="aerial":
        if "front view" in composition or "straight on" in composition:yaw=0.
        elif "from the left" in composition or "left three-quarter" in composition:yaw=-25.
        elif "from the right" in composition or "right three-quarter" in composition:yaw=25.
        elif "side view" in composition or "profile view" in composition:yaw=65.
        else:
            # Stable variation across script segments, never per-frame jitter.
            match=re.search(r"(\d+)$",str(scene.get("scene_id","")))
            if match:yaw=(0.,-22.,22.)[(int(match.group(1))-1)%3]
    scale=min(width/span,height/(span*.80))
    return scale,rx(math.radians(pitch))@ry(math.radians(yaw)),target


def vertical_anchor(scene,camera,rich,close=False):
    """Vertical lens shift, not camera tilt: preserve physical eye height.

    Only population-enabled wide horizontal shots use the new composition;
    archived stills, aerial views, and close-ups keep their existing framing.
    """
    if not rich:return .49 if close else .59
    if (not close and camera=="wide" and shot_kind(scene)=="eye_level"
            and scene.get("brick_crowd","off")!="off"):
        return .59
    return .49
