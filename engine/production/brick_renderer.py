"""Standalone Brick World foundation renderer, independent of human models."""
from __future__ import annotations
from pathlib import Path
import math
import re
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from .brick_geometry import transform,rx,ry,box,brick
from .brick_character import model,HEIGHT
from .character_mesh import rasterize

def view(scene):
    c=str(scene.get("composition","")).lower()
    yaw=0. if "front view" in c else math.pi if "rear view" in c else math.pi/2 if "side view" in c or "profile view" in c else math.radians(32)
    pitch=math.radians(10 if "front view" in c else 13)
    return yaw,pitch

def performance(scene):
    words=(str(scene.get("action",""))+" "+str(scene.get("motion",""))).lower()
    gesture=next((g for g,keys in (("wave",("wave","greet")),("point",("point",)),("walk",("walk",)),("talk",("talk","speak"))) if any(k in words for k in keys)),"rest")
    mood=next((g for g in ("surprised","angry","sad") if g in words),"happy")
    return mood,gesture

def backdrop(w,h,night=False):
    tile=Image.new("RGB",(48,64))
    a=np.linspace(0,1,64)[:,None];b=np.linspace(0,1,48)[None,:]
    shade=np.clip((b-.5)**2*.9+(a-.35)**2*.68,0,1)
    base=np.array([242,244,246] if not night else [76,89,111])
    pix=np.clip(base[None,None,:]-shade[:,:,None]*np.array([32,29,24]),0,255).astype(np.uint8)
    return Image.fromarray(pix,"RGB").resize((w,h),Image.Resampling.BILINEAR)

def _shadow(im,cx,floor,s):
    # Soft studio contact; never apply to the actual mesh.
    w,h=im.size; l=max(0,int(cx-90*s));r=min(w,int(cx+90*s)+1)
    t=max(0,int(floor-24*s));b=min(h,int(floor+30*s)+1)
    if l>=r or t>=b:return
    mask=Image.new("L",(r-l,b-t))
    d=ImageDraw.Draw(mask)
    d.ellipse((cx-57*s-l,floor-8*s-t,cx+57*s-l,floor+9*s-t),fill=80)
    mask=mask.filter(ImageFilter.GaussianBlur(max(1,4.4*s)))
    im.paste((60,66,74),(l,t,r,b),mask)

def render_brick_scene(scene,output,*,width,height,time_seconds=0.):
    if width<320 or height<240 or not math.isfinite(float(time_seconds)):
        raise ValueError("invalid Brick World canvas/time")
    # Render at up to 2x and limit the working raster to 3 megapixels.
    factor=min(2.,math.sqrt(3_000_000/(width*height)))
    w,h=max(width,round(width*factor)),max(height,round(height*factor))
    words=(str(scene.get("setting",""))+" "+str(scene.get("composition",""))).lower()
    mode="night" if "night" in words else "dusk" if "sunset" in words else "day"
    im=backdrop(w,h,mode=="night")
    names=scene.get("characters") or ([] if scene.get("visual_type")=="environment" else ["Main character"])
    if isinstance(names,str):names=[names]
    names=[str(n) for n in names[:8]]
    mood,gesture=performance(scene)
    yaw,pitch=view(scene)
    key=1 if "light from the right" in words else -1
    camera=str(scene.get("camera","medium")).lower().replace(" ","_")
    close=camera in ("close_up","extreme_close_up","medium_close_up")
    group=max(1,len(names))
    s=min(h*.70/HEIGHT,w*.82/(group*122.))
    if close and group==1:
        s=min(h/95.,w/83.)
    floor=h*.85 if not close else h*.53+165*s
    if not close:
        _shadow(im,w*.5,floor,s*min(group,2.4))
    meshes=[]
    rot=rx(pitch)@ry(yaw)
    for i,name in enumerate(names):
        # World offset is applied after yaw, so the cast remains in frame.
        x=(i-(group-1)/2)*122.
        g=gesture if i==0 else "rest"
        for m in model(name,mood if i==0 else "happy",g,float(time_seconds)):
            meshes.append(transform(m,(x,0,0),rot))
    if not names:
        # First reusable geometry acceptance set, not a complete environment.
        s=min(w/95.,h/90.);floor=h*.78
        for m in brick(6,4,10,"#387e9b",(0,5,0))+brick(3,2,10,"#d2a343",(-8,15,0))+brick(2,2,10,"#b95e47",(8,25,0)):
            meshes.append(transform(m,rotation=rot))
    if meshes:
        # Compensate camera pitch for closeup target, and place projected feet
        # on the studio ground with a common depth buffer for every solid.
        if close: floor=h*.53+165*s*math.cos(pitch)
        layer,_=rasterize(meshes,w,h,s,w*.5,floor,0,key,mode)
        im.paste(layer,(0,0),layer)
    if (w,h)!=(width,height):
        im=im.resize((width,height),Image.Resampling.LANCZOS)
    # Captions are an overlay shared with the previous production pipeline.
    text=str(scene.get("on_screen_text","")).strip()[:70]
    if text:
        from .cartoon_renderer import _draw_caption
        _draw_caption(ImageDraw.Draw(im,"RGBA"),width,height,text)
    path=Path(output);path.parent.mkdir(parents=True,exist_ok=True)
    im.save(path,format="PNG",optimize=True)
    return path
