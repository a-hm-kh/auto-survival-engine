"""Versioned style contract for the original offline character renderer.

Reference-inspired rounded animated-film aesthetic, not a 3D mesh renderer.
Legacy mode is deliberately the default for saved scenes without style metadata.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from collections.abc import Mapping
import math

@dataclass(frozen=True)
class StyleProfile:
    name: str
    head_scale: float
    eye_scale: float
    limb_roundness: float
    hair_volume: float
    material_softness: float
    face_roundness: float
    outline_weight: float
    hand_scale: float
    foot_scale: float

LEGACY=StyleProfile("legacy_2_5d",1.,1.,1.,1.,1.,0.,1.,1.,1.)
STYLIZED=StyleProfile("stylized_3d_cartoon",1.18,1.30,1.12,1.12,1.35,.72,.56,1.04,1.08)
CHARACTER_V2=StyleProfile("character_v2",1.,1.,1.,1.,1.,0.,1.,1.,1.)
BRICK=StyleProfile("brick_world",1.,1.,1.,1.,1.,0.,1.,1.,1.)
LIMITS={"head_scale":(1.08,1.23),"eye_scale":(1.10,1.40),
        "limb_roundness":(1.,1.16),"hair_volume":(1.,1.16),
        "material_softness":(1.,1.55),"face_roundness":(.25,1.),
        "outline_weight":(.40,.85),"hand_scale":(1.,1.08),"foot_scale":(1.,1.10)}

def resolve_style(scene=None):
    scene=scene or {}
    name=scene.get("style_mode",LEGACY.name)
    if name not in (LEGACY.name,STYLIZED.name,CHARACTER_V2.name,BRICK.name):
        raise ValueError("Unsupported style_mode: "+str(name))
    controls=scene.get("style_controls",{})
    if not isinstance(controls,Mapping):
        raise ValueError("style_controls must be an object")
    if name==BRICK.name:
        if controls:
            raise ValueError("brick_world uses modular part profiles")
        return BRICK
    if name==CHARACTER_V2.name:
        if controls:
            raise ValueError("character_v2 uses spatial model profiles, not 2.5D style_controls")
        return CHARACTER_V2
    if name==LEGACY.name:
        if controls:
            raise ValueError("style_controls require stylized_3d_cartoon")
        return LEGACY
    values={}
    for key,value in controls.items():
        if key not in LIMITS or isinstance(value,bool) or not isinstance(value,(float,int)):
            raise ValueError("Invalid style control: "+str(key))
        lo,hi=LIMITS[key]
        if not math.isfinite(value) or not lo<=value<=hi:
            raise ValueError(f"{key} must be between {lo} and {hi}")
        values[key]=round(float(value),3)
    return replace(STYLIZED,**values)

def styled_body(base,style):
    if style.name==LEGACY.name:
        return dict(base)
    return {**base,
            "head_ratio":min(.81,base["head_ratio"]*style.head_scale),
            "head_width":min(.94,base["head_width"]*style.head_scale*1.10),
            "shoulder":base["shoulder"]*.98,
            "waist":base["waist"]*.99}

def styled_eyes(data,face,style,yaw=0.):
    if style.name==LEGACY.name:
        return data
    distance=data[1][0]-data[0][0]
    return [(x,min(w*style.eye_scale,distance*.43,max(w,face*.90-abs(x))),
             h*style.eye_scale*1.13) for x,w,h in data]

def rounded_head(segments,face,style):
    if style.name==LEGACY.name:
        return segments
    # Full cheeks and a rounded chin, without enlarging the skull envelope.
    def point(x,y):
        weight=max(0,min(1,(y-71)/38))
        return (x+math.copysign(min(face*.98-abs(x),abs(x)*.16*weight*style.face_roundness),x),y)
    return [tuple(point(x,y) for x,y in seg) for seg in segments]

def studio_backdrop(image):
    """Neutral seamless backdrop for reference-like character inspection."""
    from PIL import Image
    w,h=image.size
    tile=Image.new("RGB",(48,64))
    values=[]
    for iy in range(64):
        y=iy/63
        for ix in range(48):
            x=ix/47
            shade=min(1.,((x-.5)/.75)**2+((y-.40)/.95)**2)
            values.append(tuple(round(v-shade*d) for v,d in ((252,22),(250,20),(245,16))))
    tile.putdata(values)
    image.paste(tile.resize((w,h),Image.Resampling.BILINEAR))
