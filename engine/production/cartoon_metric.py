"""Metric 2.5D reference geometry for urban and interior scenes.

Screen-space camera uses metres for all world dimensions. Characters are
1.72 m reference height; identity stature is separate from depth. A level
pinhole camera is used for the architectural plane (stylised, not 3D meshes).
"""
from __future__ import annotations
import math

HUMAN=1.72
RIG=390
DOOR=2.12
STOREY=3.15
LANE=3.1
SIDEWALK=1.9
TABLE=.76


def pixels_per_metre(row,projection):
    return max(0.,(row-projection["horizon"])/projection["eye_m"])


def metres_to_pixels(metres,row,projection):
    return metres*pixels_per_metre(row,projection)


def ground_row(depth,projection):
    return projection["horizon"]+projection["eye_m"]*projection["focal"]/depth


def project(x,height,depth,projection):
    k=projection["focal"]/max(.05,depth)
    return (projection["vx"]+x*k,projection["horizon"]+(projection["eye_m"]-height)*k)


def metric_stage(w,h,actors,camera,composition="",bubble=False):
    """Re-stage full-body urban actors on a single metric ground plane."""
    if not actors:
        return actors,None
    eye=1.55 if camera not in ("low_angle","high_angle","overhead") else (
        .90 if camera=="low_angle" else 2.0)
    horizon=h*(.45 if camera=="low_angle" else .36 if camera in ("high_angle","overhead") else .43)
    max_ratio=.31 if camera=="wide" else .40 if camera in ("high_angle","overhead") else .43
    max_scale=h*max_ratio/RIG
    lead=max(a["scale"]/a.get("stature",1) for a in actors)
    factor=min(1.,max_scale/lead)
    # Align all feet to the shared eye height and pixels-per-metre relation.
    # Preserve lateral centres and depth ordering. Tight pose envelopes shrink
    # about the original centre; actors cannot overlap more than before.
    output=[]
    for a in actors:
        s=a["scale"]*factor
        ref=s/a.get("stature",1)
        floor=horizon+eye*(RIG*ref/HUMAN)
        cx=a["cx"]
        x0,_,x1,_=a["bounds"]
        output.append({**a,"scale":s,"floor":floor,"horizon":horizon,
                       "bounds":(cx+(x0-cx)*factor,floor-412*s,cx+(x1-cx)*factor,floor+11*s)})
    return output,metric_projection(w,h,output,camera,composition,horizon,eye)


def metric_projection(w,h,actors,camera,composition="",horizon=None,eye=1.55):
    close=camera in ("close_up","medium_close_up","extreme_close_up")
    if horizon is None:
        horizon=h*(.44 if close else .43)
    ref=max((a["scale"]/a.get("stature",1) for a in actors),default=h*.001)*RIG/HUMAN
    # A close-up has its own focal framing; it is not shrunk to an establishing shot.
    if close:
        rear=horizon+min(h*.23,eye*ref*.24)
    else:
        rear=horizon+eye*ref*.56
    rear=max(horizon+2,min(h*.82,rear))
    return {"vx":w*.5,"horizon":horizon,"base":rear,"reference":ref*HUMAN/RIG,
            "eye":eye*RIG/HUMAN,"eye_m":eye,"focal":h*.88,
            "metric":True,"close":close}


def rear_facades(w,h,projection,district):
    """A continuous rear block; projected widths and heights share world units."""
    base=projection["base"]
    k=max(1.,pixels_per_metre(base,projection))
    heights={"modern":(12.6,15.75,9.45,18.9),"historic":(9.45,6.3,9.45),
             "residential":(6.3,6.3,6.3),"industrial":(6.3,9.45,6.3)}[district]
    # Lay out real-sized building widths, clipping at screen edges.
    width_m=4.8 if district in ("historic","residential") else 5.8
    bw=width_m*k
    count=max(1,math.ceil(w/bw)+2)
    result=[]
    for i in range(count):
        left=(i-1)*bw
        height=heights[i%len(heights)]
        result.append((left,base-height*k,left+bw*.98,base,k,height))
    return result


def draw_metric_city(draw,w,h,mode,street_mode,district,projection):
    from .cartoon_architecture import facade, traditional_house, tint
    colors=("#b9b8ab","#a8b9bc","#c7b69c","#a3aeb6","#c1ac9d")
    # Far continuous block at a real depth. This replaces percentage-based
    # miniature buildings with a real storey height relative to the people.
    for i,(l,t,r,b,k,height) in enumerate(rear_facades(w,h,projection,district)):
        if r<0 or l>w:
            continue
        color=colors[i%len(colors)]
        if mode!="day":
            color=tint(color,"#33455d",.48 if mode=="night" else .21)
        if district in ("historic","residential"):
            traditional_house(draw,l,t,r,b,k*.52,color,mode,district=="historic")
        else:
            facade(draw,l,t,r,b,k*.65,color,mode,"glass" if i%2 else "stone")
    base=projection["base"]
    paving="#b9b4a7" if mode=="day" else "#777c86"
    draw.rectangle((0,base,w,h),fill=paving)
