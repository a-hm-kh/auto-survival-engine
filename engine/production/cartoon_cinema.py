"""Local 2.5D camera and ground-plane projection for the cartoon renderer.

All projections are deterministic and expressed in screen pixels. Stature is
a physical identity factor; depth is a separate perspective magnification.
"""
from __future__ import annotations

import math


def clamp(v,a,b):
    return max(a,min(b,v))


def camera_name(value):
    name=str(value).strip().lower().replace("-","_").replace(" ","_")
    return {"closeup":"close_up","medium_closeup":"medium_close_up",
            "extreme_closeup":"extreme_close_up","long_shot":"wide",
            "establishing":"wide","eye_level":"medium"}.get(name,name)


def perspective_cast(w,h,ranges,poses,facings,statures,active,camera,bubble):
    """Stage a two or three person shot on one perspective ground plane."""
    count=len(ranges)
    if count not in (2,3):
        return None
    depths=[.61 if i!=active else 1.0 for i in range(count)]
    if count==3:
        depths[next(i for i in range(count) if i!=active)]=.78
    top=h*(.24 if bubble else .095)
    bottom=h*.91
    margin=w*.055
    gap=w*.027
    weighted=[(hi-lo)*s*d for (lo,hi),s,d in zip(ranges,statures,depths)]
    eye=390*(.72 if camera in ("high_angle","overhead") else .45 if camera=="low_angle" else .62)
    scale=min((w-2*margin-gap*(count-1))/sum(weighted),
              (bottom-top)/(412*max(statures)))
    horizon=bottom-eye*scale
    # Leave sufficient space above each face. Perspective magnification is
    # proportional to distance below the horizon, independent of stature.
    group=sum(weighted)*scale+gap*(count-1)
    start=(w-group)/2
    actors=[]
    for i,((lo,hi),d,st) in enumerate(zip(ranges,depths,statures)):
        s=scale*st*d
        floor=horizon+eye*scale*d
        span=(hi-lo)*s
        actors.append({"cx":start-lo*s,"floor":floor,"scale":s,
                       "stature":st,"depth_factor":d,"depth":d,
                       "horizon":horizon,"gesture":poses[i],"facing":facings[i],
                       "held_phone":False,"point_down":False,
                       "bounds":(start,floor-412*s,start+span,floor+11*s)})
        start+=span+gap
    return actors


def camera_geometry(w,h,actors,camera,composition="",ground_ratio=None):
    """Separate the horizon/vanishing point from the rear wall or curb."""
    visible=[a for a in actors if a["floor"]<=h*1.02]
    if visible:
        lead=max(visible,key=lambda a:a["floor"])
        reference=lead["scale"]/max(.01,lead.get("stature",1))
        eye=390*(.80 if camera in ("high_angle","overhead") else .31 if camera=="low_angle" else .61)
        horizon=lead.get("horizon",lead["floor"]-eye*reference)
        horizon=clamp(horizon,h*.18,h*.77)
        nearest_floor=min(a["floor"] for a in visible)
        base=clamp(horizon+h*.14,h*.35,max(h*.35,nearest_floor-h*.065))
        if ground_ratio is not None:
            base=min(base,h*ground_ratio)
    else:
        horizon=h*(.37 if camera in ("high_angle","overhead") else .65 if camera=="low_angle" else .48)
        base=h*(ground_ratio if ground_ratio is not None else .70)
        reference=h*.0015
    vx=w*(.42 if "right" in composition and "left" not in composition else
          .58 if "left" in composition and "right" not in composition else .51)
    return {"vx":vx,"horizon":horizon,"base":base,"reference":reference,
            "eye":390*(.80 if camera in ("high_angle","overhead") else .31 if camera=="low_angle" else .61)}


def ground_x(x,y,w,h,projection):
    """Project a bottom-edge lane boundary onto a more distant ground row."""
    vx=projection["vx"]; horizon=projection["horizon"]
    return vx+(x-vx)*(y-horizon)/max(1,h-horizon)


def ground_rows(base,h,horizon,count=7):
    """Equal world-space intervals projected to progressively wider screen rows."""
    near=max(1,h-horizon); far=max(1,base-horizon)
    if far>=near:
        return []
    return [horizon+1/((1-t)/far+t/near) for t in (i/count for i in range(1,count))]


def focus_strength(camera,actors,composition=""):
    if not actors or "deep focus" in composition:
        return 0
    return {"extreme_close_up":1.0,"close_up":.82,"medium_close_up":.52,
            "medium":.15,"wide":.035,"low_angle":.13,"high_angle":.10}.get(camera,.10)


def apply_background_focus(image,camera,actors,projection,composition=""):
    """Selective defocus of background plate, not cast, props or captions."""
    from PIL import Image, ImageDraw, ImageFilter
    strength=focus_strength(camera,actors,composition)
    if strength<=0:
        return image
    w,h=image.size; u=min(w,h)
    radius=max(.7,u*.012*strength)
    blurred=image.filter(ImageFilter.GaussianBlur(radius))
    # Floor close to the visible foot plane remains crisp.
    foot=min((a["floor"] for a in actors if a["floor"]<h*1.02),default=h*1.4)
    fade=max(h*.12,foot-projection["base"])
    mask=Image.new("L",(1,h))
    mask.putdata([round(255*clamp((foot-y)/fade,0,1)) for y in range(h)])
    return Image.composite(blurred,image,mask.resize((w,h),Image.Resampling.BILINEAR))
