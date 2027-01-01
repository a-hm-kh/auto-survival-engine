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
from .brick_lighting import shade_pixels,ambient_occlusion,ground_shadows,studio_background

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

def studio_slots(count):
    """Two-row portrait composition for three or more toy figures."""
    if count<=2:
        return [((i-(count-1)/2)*110.,0.,0.,1.) for i in range(count)]
    # Stagger rear cast between foreground silhouettes; rear row is
    # slightly smaller and raised through actual projected depth.
    front=(count+1)//2; rear=count-front
    slots=[]
    for i in range(front):
        slots.append(((i-(front-1)/2)*116.,0.,0.,1.))
    for i in range(rear):
        slots.append(((i-(rear-1)/2)*116.,72.,-160.,.82))
    return slots

def sample_blocks():
    # All stud centers on the same modular grid; connected supported stack.
    return (brick(6,4,10,"#387e9b",(0,5,0))+
            brick(3,2,10,"#d2a343",(-4,15,0))+
            brick(2,2,10,"#b95e47",(0,25,0)))

def fit_full_body(meshes,width,scale):
    """Retain the approved framing unless actual pose geometry would clip."""
    if not meshes:return scale
    extent=max(float(np.max(np.abs(m.vertices[:,0]))) for m in meshes)
    return min(scale,width*.46/max(1.,extent))

def render_brick_scene(scene,output,*,width,height,time_seconds=0.):
    from .brick_director import prepare_scene
    scene=prepare_scene(scene)
    if width<320 or height<240 or not math.isfinite(float(time_seconds)):
        raise ValueError("invalid Brick World canvas/time")
    # Render at up to 2x and limit the working raster to 3 megapixels.
    factor=min(2.,math.sqrt(3_000_000/(width*height)))
    w,h=max(width,round(width*factor)),max(height,round(height*factor))
    words=(str(scene.get("setting",""))+" "+str(scene.get("composition",""))).lower()
    mode="night" if "night" in words else "dusk" if "sunset" in words else "overcast" if "overcast" in words else "day"
    im=studio_background(w,h,mode)
    names=scene.get("characters") or ([] if scene.get("visual_type")=="environment" else ["Main character"])
    if isinstance(names,str):names=[names]
    names=[str(n) for n in names[:8]]
    mood,gesture=performance(scene)
    from .brick_motion import options,gesture_for
    animated,cam,traffic,prop=options(scene)
    gesture=gesture_for(scene,gesture)
    from .brick_world import world_kind,draw_world
    kind=world_kind(scene)
    if kind is not None:
        key=1 if "light from the right" in words else -1
        camera=str(scene.get("camera","medium")).lower().replace(" ","_")
        im=draw_world(scene,w,h,names,mood,gesture,float(time_seconds),mode,key,camera,kind)
        return _save_frame(im,scene,output,width,height)
    if animated and (cam!="locked" or traffic):
        raise ValueError("moving camera/traffic require a Brick World environment")
    yaw,pitch=view(scene)
    key=1 if "light from the right" in words else -1
    camera=str(scene.get("camera","medium")).lower().replace(" ","_")
    close=camera in ("close_up","extreme_close_up","medium_close_up")
    group=max(1,len(names))
    slots=studio_slots(group)
    # Use a compact staggered layout for portraits, not a tiny row at the bottom.
    extent=max(abs(q[0])+60*q[3] for q in slots)
    top=max(q[1]+HEIGHT*q[3] for q in slots)
    s=min(h*.73/top,w*.90/(2*extent))
    if close and group==1:
        s=min(h/95.,w/83.)
    floor=h*.5+top*s*.5 if not close else h*.53+165*s*math.cos(pitch)
    meshes=[]
    shadow_groups=[]
    rot=rx(pitch)@ry(yaw)
    normal=rot@np.array((0.,1.,0.))
    for i,name in enumerate(names):
        x,y,z,k=slots[i]
        g=gesture if i==0 else "rest"
        actor=[]
        for m in model(name,mood if i==0 else "happy",g,float(time_seconds),
                       animated=animated,prop=prop if i==0 else "none"):
            q=transform(m,rotation=rot)
            q.vertices=q.vertices*k
            actor.append(transform(q,(x,y,z)))
        # Project the actual solid geometry and sole contacts onto the
        # actor's local ground plane, using the same camera and key light.
        if not close:
            shadow_groups.append((actor,(x,y,z)))
        meshes.extend(actor)
    if names and not close:
        s=fit_full_body(meshes,w,s)
        floor=h*.5+top*s*.5
        for actor,origin in shadow_groups:
            ground_shadows(im,actor,normal,key,s,w*.5,floor,origin,mode)
    if not names:
        s=min(w/69.,h/74.);floor=h*.68
        for m in sample_blocks():
            meshes.append(transform(m,rotation=rot))
        ground_shadows(im,meshes,normal,key,s,w*.5,floor,(0,0,0),mode)
    if meshes:
        layer,depth=rasterize(meshes,w,h,s,w*.5,floor,0,key,mode,pixel_shader=shade_pixels)
        layer=ambient_occlusion(layer,depth,s)
        im.paste(layer,(0,0),layer)
    return _save_frame(im,scene,output,width,height)

def _save_frame(im,scene,output,width,height):
    if im.size!=(width,height):
        im=im.resize((width,height),Image.Resampling.LANCZOS)
    # Captions are an overlay shared with the previous production pipeline.
    text=str(scene.get("on_screen_text","")).strip()[:70]
    if text:
        from .cartoon_renderer import _draw_caption
        _draw_caption(ImageDraw.Draw(im,"RGBA"),width,height,text)
    path=Path(output);path.parent.mkdir(parents=True,exist_ok=True)
    im.save(path,format="PNG",optimize=True)
    return path
