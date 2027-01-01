"""Stage 4 bounded motion for modular toys, in world units and local seconds."""
from __future__ import annotations
import math
import re
import numpy as np
from .brick_geometry import rx,ry,transform,box,cylinder
from .brick_assets import molded,tile,CAR_LENGTH

OPTIONS=("style_mode","style_controls","studio_backdrop","brick_world_set",
         "brick_animation","brick_camera_motion","brick_traffic","brick_prop","brick_environment","brick_shot","brick_crowd","brick_interaction")
CAMERAS=("locked","pan","push_in","orbit","track")
PROPS=("none","book","phone","briefcase")
def options(scene):
    from .brick_enrichment import profile
    profile(scene)
    from .brick_director import shot_kind
    shot_kind(scene)
    from .brick_crowd import density
    density(scene)
    from .brick_interaction import selection
    selection(scene)
    active=scene.get("brick_animation",False)
    traffic=scene.get("brick_traffic",False)
    cam=scene.get("brick_camera_motion","locked")
    prop=scene.get("brick_prop","none")
    if type(active) is not bool or type(traffic) is not bool:
        raise ValueError("brick_animation and brick_traffic must be booleans")
    if cam not in CAMERAS or prop not in PROPS:
        raise ValueError("unsupported brick camera motion or prop")
    if not active and (traffic or cam!="locked" or prop!="none"):
        raise ValueError("motion options require brick_animation")
    return active,cam,traffic,prop

def gesture_for(scene,default):
    _,_,_,prop=options(scene)
    return "carry" if prop!="none" else default

def animated(scene,gesture):
    active,cam,traffic,prop=options(scene)
    from .brick_crowd import density
    return active and (cam!="locked" or traffic or gesture in ("wave","talk","walk","carry")
                       or bool(scene.get("characters")) or
                       (scene.get("brick_environment")=="rich" and density(scene)!="off" and
                        scene.get("studio_backdrop") is not True))

def progress(scene,time):
    duration=float(scene.get("duration_seconds",3.))
    if not math.isfinite(duration) or duration<=0:raise ValueError("invalid motion duration")
    return min(1.,max(0.,float(time)/duration))

def ease(t):
    return t*t*(3.-2.*t)

def walking_slot(slot,scene,time,kind,count,gesture):
    """Single cast member on a bounded clear path; no street crossing."""
    if gesture!="walk" or count!=1:return slot,0.
    # Travel parallel to the sidewalk; face the travel direction. Limit
    # the distance in furnished rooms to the open foreground corridor.
    distance=120. if kind in ("street","house","park") else 64.
    x,y,z=slot
    return (x+distance*(progress(scene,time)-.5),y,z),math.pi/2

def camera_adjust(scale,rotation,target,scene,time,cam,actor_slot=None):
    t=ease(progress(scene,time));target=np.array(target,dtype=float)
    if cam=="pan":target[0]+=100*(t-.5)
    elif cam=="push_in":scale*=1+.20*t
    elif cam=="orbit":rotation=rotation@ry(math.radians(22*(t-.5)))
    elif cam=="track" and actor_slot is not None:target[0]=actor_slot[0]
    return scale,rotation,target

def traffic_offset(scene,time):
    # A straight single-lane path, no wrapping/teleport within a shot.
    return 420.*(progress(scene,time)-.5)

def hand_prop(name,wrist,lower):
    """Prop in the two-jaw grip's local frame; handle is centered in the gap."""
    if name=="none":return []
    if name=="book":
        parts=[molded((28,31,8),"#477f96",(0,-35,0),1.5),
               tile((25,27,5),"#eee6cf",(0,-35,.5)),
               tile((25,27,1),"#477f96",(0,-35,4.2)),
               molded((4.5,8,7),"#477f96",(0,-18,0),.6)]
    elif name=="phone":
        parts=[molded((16,29,6),"#384b59",(0,-31,0),1.4),
               tile((12,22,1),"#8fb6c7",(0,-31,3.4)),
               molded((4.5,8,5),"#384b59",(0,-17,0),.6)]
    elif name=="briefcase":
        parts=[molded((38,29,20),"#a27b53",(0,-38,0),3.),
               molded((4.5,12,5),"#765638",(0,-20,0),.6),
               molded((20,5,6),"#765638",(0,-25,0),1.),
               tile((38,3,1),"#c3a27b",(0,-34,10.5)),
               tile((7,5,2),"#d7b46b",(0,-34,11.))]
    else:raise ValueError("unsupported prop")
    return [transform(m,wrist,lower) for m in parts]

def rolling_details(center,offset,*,metric=False):
    """Visible spokes rotate consistently with translation and wheel radius."""
    angle=-offset/35.
    out=[]
    for x in (-132.,132.):
        if metric:
            from .brick_scale import CAR_SCALE
            x*=CAR_SCALE[0]
        for sign in (-1,1):
            origin=np.array(center)+np.array((x,35.,sign*106.6))
            for k in range(3):
                a=angle+k*math.pi/3
                from .brick_geometry import rz
                out.append(molded((3,29,1.2),"#6d7980",origin,.3,rz(a)))
    return out
