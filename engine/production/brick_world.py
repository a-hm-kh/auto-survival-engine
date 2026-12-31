"""Stage 3 scene sets and a common 3D camera/ground plane.

The approved studio route remains intact. World scenes use the same toy
meshes, lighting and z-buffer, with separate floor and object passes.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
import math
import re
import numpy as np
from PIL import Image,ImageDraw
from .brick_geometry import transform,rx,ry,stud
from .brick_character import model,HEIGHT
from .character_mesh import rasterize
from .brick_lighting import shade_pixels,ambient_occlusion,ground_shadows
from .brick_assets import *

KINDS=("street","house","office","living_room","classroom","park")
def world_kind(scene):
    if scene.get("studio_backdrop") is True:return None
    explicit=scene.get("brick_world_set")
    if explicit is not None:
        if explicit not in KINDS:raise ValueError("unknown brick_world_set")
        return explicit
    text=" ".join(str(scene.get(k,"")) for k in ("setting","visual_intent")).lower()
    if not text or "studio" in text:return None
    if any(w in text for w in ("classroom","school","class room","مدرسة","صف دراسي")):return "classroom"
    if any(w in text for w in ("office","workplace","meeting room","مكتب")):return "office"
    if any(w in text for w in ("living room","interior","apartment","غرفة","داخل المنزل")):return "living_room"
    if any(w in text for w in ("park","garden","playground","حديقة")):return "park"
    if any(w in text for w in ("house","residential","home","منزل","حي سكني")):return "house"
    if any(w in text for w in ("street","city","road","town","urban","شارع","مدينة","طريق")):return "street"
    return None

@dataclass
class Set:
    ground:list
    objects:list
    slots:tuple
    target:tuple
    shadow_objects:list
    indoor:bool=False

def street_ground():
    out=[tile((1800,12,1500),"#aeb8ac",(0,-16,260)),
         tile((1800,8,360),"#626e78",(0,-8,-80)),
         tile((1800,8,220),"#b9b8a8",(0,-4,210)),
         tile((1800,8,160),"#b7b8a9",(0,-4,-340))]
    for x in range(-864,865,48):
        for z in (106,-260):
            out.append(tile((47,8,9),"#ded7c4",(x,-4,z)))
    for x in range(-840,841,112):
        out.append(tile((64,.8,5),"#e5dbba",(x,-3.55,-80)))
    # Visible modular pavement joints, not a noisy full surface of studs.
    for x in range(-864,865,64):
        for z in (138,202,266,-303,-367):
            out.append(tile((62,.7,62),"#c9c5b5",(x,.35,z)))
    for z in (320,-415):
        for x in range(-848,849,64):
            out.append(stud(x,0,z,"#b9b8a8",3.))
    return out

def outdoor(kind,night):
    if kind=="street":
        ground=street_ground()
        buildings=[]
        for x,c,s in ((-392,"#c3a58c",2),(0,"#b1c7c4",2),(392,"#c19b83",1)):
            buildings+=building(320,s,c,(x,0,-456),"shop",night)
        car_parts=car((120,-4,-79),"#bf6350")
        objects=buildings+car_parts
        small=lamp((-278,0,190),night)+bench((270,0,260))+tree((-410,0,220))
        objects+=small
        return Set(ground,objects,((-75,1,205),(80,1,205),(230,1,205)),(0,210,100),car_parts+small)
    if kind=="house":
        ground=street_ground()
        objects=house((-110,0,-380),night)+house((280,0,-410),night)
        small=tree((-340,0,220))+tree((350,0,-300))+bench((275,0,240))
        objects+=small+car((-125,-4,-80),"#648fa5")
        # Short front garden fence segments, leaving the entrance open.
        for x in (-300,-252,-204,120,168,216):
            objects.append(molded((9,62,9),"#eee2cb",(x,31,-260),1.))
        for x in (-252,168):
            objects.append(molded((105,8,8),"#eee2cb",(x,43,-260),1.))
        return Set(ground,objects,((-60,1,210),(95,1,210),(250,1,210)),(0,175,115),small)
    ground=[tile((1500,12,1380),"#87ab78",(0,-8,250)),
            tile((800,2,172),"#c8c5a9",(0,-1,150))]
    for x in range(-370,371,64):
        for z in (90,154,218):
            ground.append(tile((62,.65,59),"#d8cdb0",(x,.325,z)))
    objects=[]
    for x,z in ((-315,-140),(280,-185),(-130,-370),(120,-390),(410,-320)):
        objects+=tree((x,-2,z),"#6e9a63" if x<0 else "#87a961")
    objects+=bench((-220,0,30))+bench((225,0,40))
    for x in (-300,300):
        objects.append(molded((72,24,72),"#b48160",(x,10,-60),3.))
        for dx,dz in ((-16,10),(16,-7),(0,20)):
            objects+= [cylinder(3,30,"#64884e",(x+dx,37,-60+dz),bevel=.7,segments=8),
                       ellipsoid((x+dx,52,-60+dz),(11,6,11),"#d6a253","plastic",rings=7,segments=12)]
    return Set(ground,objects,((-65,1,155),(90,1,155),(245,1,155)),(0,150,100),objects)

def room_floor(kind):
    out=[tile((1060,14,1200),"#b59d83" if kind=="living_room" else "#b4bab8",(0,-7,290))]
    # Rectangular interlocking tiles maintain a consistent modular floor.
    color="#c9ad90" if kind=="living_room" else "#d0d3c9"
    for x in range(-504,505,96):
        for z in range(-260,501,96):
            out.append(tile((94,.6,94),mix(color,"#ffffff",.035*((x+z)%3)),(x,.3,z)))
    return out

def room_shell(kind,night):
    wall="#d7ded8" if kind=="office" else "#e0d2b9" if kind=="living_room" else "#d1ded8"
    out=row_wall(1000,384,32,wall,(0,192,-302))
    # One partial side wall to establish a room, not a closed obstructing box.
    out.append(molded((22,384,220),mix(wall,"#6a7d86",.13),(500,192,-194),2.))
    out.append(tile((1000,14,10),"#a6aca3",(0,7,-280)))
    for x in (-300,300):
        out+=window(x,232,-282,128,144,frame="#f1e8d7",night=night)
    return out

def indoor(kind,night):
    ground=room_floor(kind)
    objects=room_shell(kind,night)
    props=[]
    if kind=="office":
        props+=desk((-155,0,-78),192,96)+chair((-155,0,-158))+computer((-170,93,-89))
        props+=book((-99,93,-59),"#d4a953")+shelf((285,0,-252))
        props+=molded_plant((170,0,-132))
        slots=((-18,.6,170),(138,.6,170),(288,.6,170))
    elif kind=="living_room":
        props+=sofa((-135,0,-152))+desk((-135,0,-35),132,62,"#9e7d61")
        props+=book((-135,93,-35),"#548c9a")+shelf((270,0,-246))
        props+=molded_plant((135,0,-182))
        # Rug is a thin solid on the floor, not a floating picture.
        ground.append(molded((270,1.4,180),"#a78b78",(-100,1.1,0),.3))
        slots=((-28,.6,170),(128,.6,170),(284,.6,170))
    else:
        props+=[molded((300,142,10),"#b18b63",(0,227,-278),2.),
                tile((284,125,2),"#4e7568",(0,227,-272))]
        for i in range(4):
            props.append(tile((100-11*i,3,1),"#cedbc7",(-60+8*i,260-18*i,-270.3)))
        for x in (-206,190):
            props+=desk((x,0,-85),125,72)+chair((x,0,-153))+book((x,93,-85))
        props+=shelf((390,0,-245))
        slots=((-65,.6,170),(90,.6,170),(245,.6,170))
    return Set(ground,objects+props,slots,(0,158,85),props,True)

def molded_plant(center):
    x,y,z=center
    return [molded((43,42,43),"#b78262",(x,y+21,z),4.),
            cylinder(4,54,"#64884e",(x,y+62,z),bevel=1.,segments=10),
            ellipsoid((x-12,y+88,z),(14,24,10),"#6a9a69","plastic",rings=9,segments=14),
            ellipsoid((x+15,y+103,z),(15,24,11),"#86a96d","plastic",rings=9,segments=14)]

@lru_cache(maxsize=12)
def build_set(kind,night=False):
    return indoor(kind,night) if kind in ("office","living_room","classroom") else outdoor(kind,night)

def actor_slots(set_,count):
    if not count:return []
    if count==1:return [set_.slots[0]]
    # Every actor has the same unit scale and stands on the common plane.
    # More than three figures occupy two physical rows, not floating offsets.
    center=set_.slots[0][0]+35
    front=min(4,count);rear=count-front
    y=set_.slots[0][1];z=set_.slots[0][2]
    result=[(center+(i-(front-1)/2)*145.,y,z) for i in range(front)]
    result.extend((center+(i-(rear-1)/2)*145.,y,z+150) for i in range(rear))
    return result

def world_camera(width,height,camera,kind,count):
    # Orthographic miniature-set camera, common projection for every asset.
    # Wide and medium shots use real world units, never scale actors alone.
    span=760. if camera=="wide" or count==0 else 520. if count<=2 else max(720.,count*125.)
    if camera in ("close_up","extreme_close_up","medium_close_up") and count==1:
        span=230.
    scale=min(width/span,height/(span*.80))
    pitch=math.radians(19 if kind in ("street","house","park") else 16)
    yaw=math.radians(11)
    return scale,rx(pitch)@ry(yaw)

def world_background(w,h,mode,indoor):
    top,low={"day":((151,192,220),(232,237,230)),
             "dusk":((138,137,172),(247,205,159)),
             "night":((38,53,84),(113,132,160)),
             "overcast":((171,184,195),(225,231,232))}[mode]
    if indoor:top,low=((204,213,211),(229,224,212)) if mode!="night" else ((68,79,99),(119,126,137))
    t=np.linspace(0,1,128)[:,None]
    p=np.round(np.array(top)*(1-t)+np.array(low)*t).astype(np.uint8)
    return Image.fromarray(p[:,None,:],"RGB").resize((w,h),Image.Resampling.BILINEAR)

def draw_world(scene,w,h,names,mood,gesture,time,mode,key,camera,kind):
    set_=build_set(kind,mode=="night")
    s,rot=world_camera(w,h,camera,kind,len(names))
    slots=actor_slots(set_,len(names))
    target=np.array(set_.target,dtype=float)
    if camera in ("close_up","extreme_close_up","medium_close_up") and len(names)==1:
        target=np.array(slots[0])+np.array((0.,144.,0.))
    elif names:
        target[0]=sum(p[0] for p in slots)/len(slots)*.70
    screen_target=rot@target
    cx=w*.5-screen_target[0]*s
    floor=h*.49+screen_target[1]*s
    im=world_background(w,h,mode,set_.indoor)
    normal=rot@np.array((0.,1.,0.))
    def project(parts):return [transform(m,rotation=rot) for m in parts]
    ground=project(set_.ground)
    objects=project(set_.objects)
    layer,ground_depth=rasterize(ground,w,h,s,cx,floor,0,key,mode,pixel_shader=shade_pixels)
    im.paste(layer,(0,0),layer)
    # Ground shadow masks are clipped to the actual visible floor. No shadow
    # is painted on the sky, and all solids are depth-tested afterwards.
    shadowed=im.copy()
    if set_.shadow_objects:
        ground_shadows(shadowed,project(set_.shadow_objects),normal,key,s,cx,floor,(0,0,0),mode)
    for i,(name,slot) in enumerate(zip(names,slots)):
        actor=place(model(name,mood if i==0 else "happy",gesture if i==0 else "rest",time),slot)
        actor=project(actor)
        ground_shadows(shadowed,actor,normal,key,s,cx,floor,rot@np.array(slot),mode)
        objects.extend(actor)
    im.paste(shadowed,(0,0),layer.getchannel("A"))
    if objects:
        layer,depth=rasterize(objects,w,h,s,cx,floor,0,key,mode,pixel_shader=shade_pixels)
        # An actual floor tile may occlude a low object; do not paint through it.
        pix=np.array(ambient_occlusion(layer,depth,s))
        pix[:,:,3]=np.where(depth>=ground_depth-1e-4,pix[:,:,3],0)
        im.paste(Image.fromarray(pix,"RGBA"),(0,0),Image.fromarray(pix[:,:,3],"L"))
    return im
