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
from .brick_lighting import shade_pixels,rich_shade_pixels,ambient_occlusion,ground_shadows
from .brick_terrain import continuous_floor,floor_details
from .brick_assets import *
from .brick_enrichment import profile as environment_profile, additions, city_fronts, foreground_details
from .brick_perspective import lens,endless_ground,distance_haze
from .brick_director import camera_pose,traffic_overview,shot_kind,vertical_anchor
from .brick_traffic import queue_assets,aerial_city_assets
from .brick_crowd import density,plan as plan_crowd,stationary,walking,ordinary_vehicles,parked_vehicles,secondary_traffic_meshes
from .brick_scale import affine,road_anchor,road_z,FRONT_LANE,ROAD_MAX,ROAD_MIN
from .brick_interaction import actor_setup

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
    vehicle:tuple=()
    vehicle_origin:tuple=()

def grid_floor(width,z0,z1,y,color,seam,spacing=64.):
    """Continuous molded base with shallow seams, no visible front edge."""
    out=[tile((width,8,z1-z0),color,(0,y-4,(z0+z1)/2))]
    for x in np.arange(-width/2+spacing,width/2,spacing):
        out.append(tile((.85,.10,z1-z0),seam,(x,y+.055,(z0+z1)/2)))
    for z in np.arange(z0+spacing,z1,spacing):
        out.append(tile((width,.10,.85),seam,(0,y+.055,z)))
    return out

def street_ground():
    out=[tile((3000,12,3500),"#aeb8ac",(0,-16,1200)),
         tile((3000,8,360),"#626e78",(0,-8,-80))]
    out+=grid_floor(3000,110,2900,.7,"#c9c5b5","#aeb0a5")
    out+=grid_floor(3000,-430,-260,.7,"#bfc1b4","#a5ada4")
    for x in range(-1456,1457,48):
        for z in (105,-265):
            out.append(tile((47,8,10),"#ded7c4",(x,-3,z)))
    for x in range(-1400,1401,112):
        out.append(tile((64,.8,5),"#e5dbba",(x,-3.55,-80)))
    # Recessed crossing on the distant left, and a single line of molded studs.
    for z in range(-235,95,40):
        out.append(tile((112,.8,19),"#e2e0cd",(-480,-3.55,z)))
    for z in (306,-410):
        for x in range(-864,865,64):
            out.append(stud(x,.7,z,"#b9b8a8",3.))
    return out

def outdoor(kind,night,rich=False):
    if kind=="street":
        ground=street_ground()
        buildings=[]
        for x,c,s in ((-392,"#c3a58c",2),(0,"#b1c7c4",2),(392,"#c19b83",1)):
            buildings+=building(320,s,c,(x,0,-456),"shop",night)
        if rich:
            buildings=city_fronts(night)
        car_parts=car((120,-4,-79),"#bf6350",metric=rich)
        objects=buildings+car_parts
        small=lamp((-278,0,190),night,metric=rich)+bench((270,0,260))+tree((-410,0,220),metric=rich)
        objects+=small
        return Set(ground,objects,((-75,1,205),(80,1,205),(230,1,205)),(0,210,100),car_parts+small,vehicle=tuple(car_parts),vehicle_origin=(120,-4,-79))
    if kind=="house":
        ground=street_ground()
        if rich:
            objects=house((-360,0,-576),night,width=600.,depth=600.)+house((380,0,-606),night,width=600.,depth=600.)
            small=tree((-740,0,220),metric=True)+tree((740,0,-300),metric=True)+bench((275,0,240))
        else:
            objects=house((-110,0,-380),night)+house((280,0,-410),night)
            small=tree((-340,0,220))+tree((350,0,-300))+bench((275,0,240))
        car_parts=car((-125,-4,-80),"#648fa5",metric=rich)
        objects+=small+car_parts
        # Short front garden fence segments, leaving the entrance open.
        for x in ((-660,-612,-564,620,668,716) if rich else (-300,-252,-204,120,168,216)):
            objects.append(molded((9,62,9),"#eee2cb",(x,31,-260),1.))
        for x in ((-612,668) if rich else (-252,168)):
            objects.append(molded((105,8,8),"#eee2cb",(x,43,-260),1.))
        return Set(ground,objects,((-60,1,210),(95,1,210),(250,1,210)),(0,175,115),small,vehicle=tuple(car_parts),vehicle_origin=(-125,-4,-80))
    ground=[tile((3000,12,3500),"#87ab78",(0,-8,1200))]
    ground+=grid_floor(3000,65,255,.6,"#d8cdb0","#b6b29a")
    # Foreground lawn remains continuous and has subtle molded tile joints.
    ground+=grid_floor(3000,255,2900,-.4,"#8daa78","#84a36f",128.)
    objects=[]
    for x,z in ((-315,-140),(280,-185),(-130,-370),(120,-390),(410,-320)):
        objects+=tree((x,-2,z),"#6e9a63" if x<0 else "#87a961",metric=rich)
    objects+=bench((-220,0,30))+bench((225,0,40))
    for x in (-300,300):
        objects.append(molded((72,24,72),"#b48160",(x,10,-60),3.))
        for dx,dz in ((-16,10),(16,-7),(0,20)):
            objects+= [cylinder(3,30,"#64884e",(x+dx,37,-60+dz),bevel=.7,segments=8),
                       ellipsoid((x+dx,52,-60+dz),(11,6,11),"#d6a253","plastic",rings=7,segments=12)]
    return Set(ground,objects,((-65,1,155),(90,1,155),(245,1,155)),(0,150,100),objects)

def room_floor(kind):
    color="#c9ad90" if kind=="living_room" else "#d0d3c9"
    seam="#b49b81" if kind=="living_room" else "#b5bcb4"
    return grid_floor(2400,-316,2700,.6,color,seam,96.)

def room_shell(kind,night):
    wall="#d7ded8" if kind=="office" else "#e0d2b9" if kind=="living_room" else "#d1ded8"
    # Extend the back wall above the camera crop like an open studio set;
    # windows, baseboards and furnishings keep the measured room scale.
    out=row_wall(1200,640,32,wall,(0,320,-302))
    out.append(molded((22,640,220),mix(wall,"#6a7d86",.13),(600,320,-194),2.))
    out.append(tile((1200,14,10),"#a6aca3",(0,7,-280)))
    out.append(molded((1200,12,12),mix(wall,"#a6aca3",.24),(0,350,-278),1.4))
    for xx in (-450,450):
        out.append(molded((12,336,10),mix(wall,"#f6f1e6",.25),(xx,176,-279),1.2))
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

@lru_cache(maxsize=24)
def build_set(kind,night=False,environment="classic"):
    environment_profile({"brick_environment":environment})
    rich=environment=="rich"
    result=indoor(kind,night) if kind in ("office","living_room","classroom") else outdoor(kind,night,rich)
    if rich:
        result.shadow_objects=list(result.shadow_objects)
        for parts,shadow in additions(kind,night):
            result.objects.extend(parts)
            if shadow:result.shadow_objects.extend(parts)
    if rich and kind in ("street","house"):
        # Preserve geometry within each sidewalk object and keep vehicle
        # geometry rigid. All references share the same transformed meshes.
        original_vehicle={id(m) for m in result.vehicle}
        vehicle_delta=FRONT_LANE-result.vehicle_origin[2]
        mapped={}
        for mesh in result.objects+result.ground+result.shadow_objects:
            if id(mesh) in mapped:continue
            z=float(mesh.vertices[:,2].mean())
            dz=vehicle_delta if id(mesh) in original_vehicle else road_z(z)-z
            mapped[id(mesh)]=transform(mesh,(0.,0.,dz))
        # Extend crossing stripes through the full width of the wider road.
        # Leave studs and all solid sidewalk objects at their original size.
        crossing=[m for m in result.ground if m.color=="#e2e0cd"]
        for mesh in crossing:
            # The old crossing occupies most of the old carriageway.
            # Retain each stripe width; shift and duplicate across new lanes.
            z=float(mesh.vertices[:,2].mean())
            mapped[id(mesh)]=transform(mesh,(0.,0.,road_z(z)-z))
        result.objects=[mapped[id(m)] for m in result.objects]
        result.shadow_objects=[mapped[id(m)] for m in result.shadow_objects]
        result.vehicle=tuple(mapped[id(m)] for m in result.vehicle)
        result.ground=[mapped[id(m)] for m in result.ground]
        # Replace the old sparse stripes with a full road crossing.
        result.ground=[m for m in result.ground if m.color!="#e2e0cd"]
        for z in np.arange(ROAD_MIN+22.,ROAD_MAX-10.,44.):
            result.ground.append(tile((112,.8,21),"#e2e0cd",(-480,-3.55,z)))
        result.vehicle_origin=(result.vehicle_origin[0],-4.,FRONT_LANE)
        result.slots=tuple(road_anchor(slot) for slot in result.slots)
        result.target=road_anchor(result.target)
    if rich:
        foreground=foreground_details(kind)
        result.objects.extend(foreground)
        result.shadow_objects.extend(foreground)
    return result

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
    span=690. if camera=="wide" or count==0 else 465. if count<=2 else max(690.,count*125.)
    if camera in ("close_up","extreme_close_up","medium_close_up") and count==1:
        span={"medium_close_up":180.,"close_up":148.,"extreme_close_up":110.}[camera]
    scale=min(width/span,height/(span*.80))
    pitch=math.radians(19 if kind in ("street","house","park") else 16)
    yaw=math.radians(11)
    return scale,rx(pitch)@ry(yaw)

def world_background(w,h,mode,indoor,rich=False):
    top,low={"day":((151,192,220),(232,237,230)),
             "dusk":((138,137,172),(247,205,159)),
             "night":((38,53,84),(113,132,160)),
             "overcast":((171,184,195),(225,231,232))}[mode]
    if indoor:top,low=((204,213,211),(229,224,212)) if mode!="night" else ((68,79,99),(119,126,137))
    if rich and not indoor:
        top,low={"day":((112,178,222),(209,230,234)),
                 "dusk":((114,112,171),(247,191,132)),
                 "night":((23,39,86),(74,111,163)),
                 "overcast":((157,181,202),(219,231,234))}[mode]
    t=np.linspace(0,1,128)[:,None]
    p=np.round(np.array(top)*(1-t)+np.array(low)*t).astype(np.uint8)
    return Image.fromarray(p[:,None,:],"RGB").resize((w,h),Image.Resampling.BILINEAR)

def rich_lens(environment,target,s,w):
    return lens(target,s,w,focal_ratio=3.0) if environment=="rich" else None

def floor_pass(im,ground,w,h,s,cx,floor,key,mode,normal,perspective,kind,rotation):
    if perspective is None:
        layer,gd=rasterize(ground,w,h,s,cx,floor,0,key,mode,pixel_shader=shade_pixels)
        im.paste(layer,(0,0),layer)
        return im,layer.getchannel("A"),gd
    im,gd,valid=continuous_floor(w,h,s,cx,floor,perspective,rotation,kind,key,mode,im)
    if ground:
        layer,detail_depth=rasterize(ground,w,h,s,cx,floor,0,key,mode,
                                      pixel_shader=rich_shade_pixels,perspective=perspective)
        pix=np.array(layer)
        visible=detail_depth>=gd-1e-3
        pix[:,:,3]=np.where(visible,pix[:,:,3],0)
        im.paste(Image.fromarray(pix,"RGBA"),(0,0),Image.fromarray(pix[:,:,3],"L"))
        gd=np.maximum(gd,detail_depth)
    return im,Image.fromarray(np.where(np.isfinite(gd),255,0).astype(np.uint8),"L"),gd

@lru_cache(maxsize=32)
def world_population(kind,night,environment,slots,value,overview=False,city_aerial=False):
    if environment!="rich" or value=="off":return ()
    set_=build_set(kind,night,environment)
    extras=(queue_assets(night) if overview else [])+(aerial_city_assets(night) if city_aerial else [])
    return plan_crowd(kind,set_.objects+extras,list(slots),value,aerial=city_aerial)

def draw_world(scene,w,h,names,mood,gesture,time,mode,key,camera,kind):
    from .brick_motion import options
    if options(scene)[0]:
        return draw_animated_world(scene,w,h,names,mood,gesture,time,mode,key,camera,kind)
    set_=build_set(kind,mode=="night",environment_profile(scene))
    s,rot=world_camera(w,h,camera,kind,len(names))
    slots,interaction,gesture,prop=actor_setup(scene,kind,actor_slots(set_,len(names)),gesture,"none")
    target=np.array(set_.target,dtype=float)
    if camera in ("close_up","extreme_close_up","medium_close_up") and len(names)==1:
        target=np.array(slots[0])+np.array((0.,164. if camera!="medium_close_up" else 140.,0.))
    elif names:
        target[0]=sum(p[0] for p in slots)/len(slots)*.70
    rich=environment_profile(scene)=="rich"
    overview=traffic_overview(scene,kind)
    if rich:s,rot,target=camera_pose(scene,w,h,camera,kind,slots,target)
    if interaction.seat and shot_kind(scene)!="aerial":
        target[1]+=interaction.seat-60.
        # Show the furniture instead of only the seated actor's face.
        if camera=="medium":s=min(s,w/360.)
    screen_target=rot@target
    perspective=rich_lens(environment_profile(scene),screen_target,s,w)
    cx=w*.5-screen_target[0]*s
    close=camera in ("close_up","extreme_close_up","medium_close_up") and len(names)==1
    floor=h*vertical_anchor(scene,camera,rich,close)+screen_target[1]*s
    im=world_background(w,h,mode,set_.indoor,perspective is not None)
    normal=rot@np.array((0.,1.,0.))
    def project(parts):return [transform(m,rotation=rot) for m in parts]
    ground=project(floor_details(kind,set_.ground) if perspective is not None else set_.ground)
    city_aerial=rich and kind=="street" and shot_kind(scene)=="aerial"
    crowd=world_population(kind,mode=="night",environment_profile(scene),tuple(slots),density(scene),overview,city_aerial)
    extra=list(ordinary_vehicles(kind)) if rich and density(scene)!="off" and not overview else []
    objects=project(set_.objects+(queue_assets(mode=="night") if overview else [])+
                    (aerial_city_assets(mode=="night") if city_aerial else [])+extra)
    im,ground_mask,ground_depth=floor_pass(im,ground,w,h,s,cx,floor,key,mode,normal,perspective,kind,rot)
    # Ground shadow masks are clipped to the actual visible floor. No shadow
    # is painted on the sky, and all solids are depth-tested afterwards.
    shadowed=im.copy()
    if set_.shadow_objects:
        ground_shadows(shadowed,project(set_.shadow_objects),normal,key,s,cx,floor,(0,0,0),mode,perspective=perspective)
    for i,(name,slot) in enumerate(zip(names,slots)):
        actor=place(model(name,mood if i==0 else "happy",gesture if i==0 else "rest",time,
                          seat=interaction.seat if i==0 else 0.,prop=prop if i==0 else "none"),slot)
        actor=project(actor)
        ground_shadows(shadowed,actor,normal,key,s,cx,floor,rot@np.array(slot),mode,perspective=perspective)
        objects.extend(actor)
    if extra:ground_shadows(shadowed,project(extra),normal,key,s,cx,floor,rot@np.array((0.,-4.,0.)),mode,perspective=perspective)
    for person in crowd:
        parts=project(stationary(person))
        objects.extend(parts)
        ground_shadows(shadowed,parts,normal,key,s,cx,floor,rot@np.array(person.slot),mode,perspective=perspective)
    im.paste(shadowed,(0,0),ground_mask)
    if objects:
        layer,depth=rasterize(objects,w,h,s,cx,floor,0,key,mode,pixel_shader=rich_shade_pixels if perspective is not None else shade_pixels,perspective=perspective)
        # An actual floor tile may occlude a low object; do not paint through it.
        pix=np.array(distance_haze(ambient_occlusion(layer,depth,s),depth,perspective,mode))
        pix[:,:,3]=np.where(depth>=ground_depth-1e-4,pix[:,:,3],0)
        im.paste(Image.fromarray(pix,"RGBA"),(0,0),Image.fromarray(pix[:,:,3],"L"))
    return im


@lru_cache(maxsize=1)
def static_world_frame(kind,mode,key,w,h,s,cx,floor,rotation,traffic,environment="classic",perspective=None,overview=False,city_aerial=False,crowd=(),extra_cars=False,moving_extra=False):
    """One bounded cached camera view. Cached images/depth are never mutated."""
    rot=np.array(rotation).reshape(3,3)
    set_=build_set(kind,mode=="night",environment)
    normal=rot@np.array((0.,1.,0.))
    excluded={id(m) for m in set_.vehicle} if traffic else set()
    def project(parts):
        return [transform(m,rotation=rot) for m in parts if id(m) not in excluded]
    im=world_background(w,h,mode,set_.indoor,perspective is not None)
    im,ground_mask,gd=floor_pass(im,project(floor_details(kind,set_.ground) if perspective is not None else set_.ground),
                                       w,h,s,cx,floor,key,mode,normal,perspective,kind,rot)
    shadowed=im.copy()
    shadow=project(set_.shadow_objects)
    if shadow:ground_shadows(shadowed,shadow,normal,key,s,cx,floor,(0,0,0),mode,perspective=perspective)
    extra=list(parked_vehicles(kind) if moving_extra else ordinary_vehicles(kind)) if extra_cars else []
    if extra:ground_shadows(shadowed,project(extra),normal,key,s,cx,floor,rot@np.array((0.,-4.,0.)),mode,perspective=perspective)
    cast=[]
    for person in crowd:
        parts=project(stationary(person))
        cast.extend(parts)
        ground_shadows(shadowed,parts,normal,key,s,cx,floor,rot@np.array(person.slot),mode,perspective=perspective)
    im.paste(shadowed,(0,0),ground_mask)
    layer,depth=rasterize(project(set_.objects+(queue_assets(mode=="night") if overview else [])+
                                         (aerial_city_assets(mode=="night") if city_aerial else [])+extra)+cast,w,h,s,cx,floor,0,key,mode,pixel_shader=rich_shade_pixels if perspective is not None else shade_pixels,perspective=perspective)
    pix=np.array(distance_haze(ambient_occlusion(layer,depth,s),depth,perspective,mode))
    pix[:,:,3]=np.where(depth>=gd-1e-4,pix[:,:,3],0)
    objects=Image.fromarray(pix,"RGBA")
    return im,ground_mask,objects,np.maximum(gd,depth)

def draw_animated_world(scene,w,h,names,mood,gesture,time,mode,key,camera,kind):
    from .brick_motion import options,gesture_for,walking_slot,camera_adjust,traffic_offset,rolling_details
    _,cam,traffic,prop=options(scene)
    set_=build_set(kind,mode=="night",environment_profile(scene))
    if traffic and not set_.vehicle:
        raise ValueError("brick_traffic requires a road scene")
    gesture=gesture_for(scene,gesture)
    s,rot=world_camera(w,h,camera,kind,len(names))
    slots,interaction,gesture,prop=actor_setup(scene,kind,actor_slots(set_,len(names)),gesture,prop)
    moved=[walking_slot(slot,scene,time,kind,len(names),gesture if i==0 else "rest")
           for i,slot in enumerate(slots)]
    target=np.array(set_.target,dtype=float)
    close=camera in ("close_up","extreme_close_up","medium_close_up") and len(names)==1
    if close:target=np.array(slots[0])+np.array((0.,164. if camera!="medium_close_up" else 140.,0.))
    elif names:target[0]=sum(p[0] for p in slots)/len(slots)*.70
    rich=environment_profile(scene)=="rich"
    overview=traffic_overview(scene,kind)
    if rich:s,rot,target=camera_pose(scene,w,h,camera,kind,slots,target)
    if interaction.seat and shot_kind(scene)!="aerial":
        target[1]+=interaction.seat-60.
        if camera=="medium":s=min(s,w/360.)
    # A wide establishing shot cannot accidentally track a tiny narrator.
    if rich and shot_kind(scene)=="aerial" and cam=="track":cam="locked"
    s,rot,target=camera_adjust(s,rot,target,scene,time,cam,moved[0][0] if moved else None)
    screen_target=rot@target
    perspective=rich_lens(environment_profile(scene),screen_target,s,w)
    cx=w*.5-screen_target[0]*s
    floor=h*vertical_anchor(scene,camera,rich,close)+screen_target[1]*s
    city_aerial=rich and kind=="street" and shot_kind(scene)=="aerial"
    crowd=world_population(kind,mode=="night",environment_profile(scene),tuple(slots),density(scene),overview,city_aerial)
    fixed=tuple(person for person in crowd if not person.travel)
    extra_cars=rich and density(scene)!="off" and not overview and kind in ("street","house")
    # Keep one stopped vehicle in the static layer; animate the other.
    base,mask,static,depth=static_world_frame(kind,mode,key,w,h,s,cx,floor,tuple(rot.ravel()),traffic,environment_profile(scene),perspective,overview,city_aerial,fixed,extra_cars,extra_cars)
    im=base.copy()
    shadowed=im.copy()
    normal=rot@np.array((0.,1.,0.))
    dynamic=[]
    for i,(name,(slot,angle)) in enumerate(zip(names,moved)):
        actor=place(model(name,mood if i==0 else "happy",gesture if i==0 else "rest",time,
                          animated=True,prop=prop if i==0 else "none",seat=interaction.seat if i==0 else 0.),slot,angle)
        actor=[transform(m,rotation=rot) for m in actor]
        dynamic.extend(actor)
        ground_shadows(shadowed,actor,normal,key,s,cx,floor,rot@np.array(slot),mode,perspective=perspective)
    for person in crowd:
        if not person.travel:continue
        parts,slot=walking(person,time,float(scene.get("duration_seconds",3.)))
        parts=[transform(m,rotation=rot) for m in parts]
        dynamic.extend(parts)
        ground_shadows(shadowed,parts,normal,key,s,cx,floor,rot@np.array(slot),mode,perspective=perspective)
    if extra_cars:
        parts=[transform(m,rotation=rot) for m in secondary_traffic_meshes(kind,time,float(scene.get("duration_seconds",3.)))]
        dynamic.extend(parts)
        if parts:ground_shadows(shadowed,parts,normal,key,s,cx,floor,rot@np.array((0.,-4.,0.)),mode,perspective=perspective)
    if traffic:
        dx=traffic_offset(scene,time)*(48./420. if overview else 1.)
        center=np.array(set_.vehicle_origin)+np.array((dx,0,0))
        car_parts=[transform(m,(dx,0,0)) for m in set_.vehicle]+rolling_details(center,dx,metric=rich)
        car_parts=[transform(m,rotation=rot) for m in car_parts]
        dynamic.extend(car_parts)
        ground_shadows(shadowed,car_parts,normal,key,s,cx,floor,rot@np.array((0.,-4.,0.)),mode,perspective=perspective)
    im.paste(shadowed,(0,0),mask)
    im.paste(static,(0,0),static)
    if dynamic:
        layer,z=rasterize(dynamic,w,h,s,cx,floor,0,key,mode,pixel_shader=rich_shade_pixels if perspective is not None else shade_pixels,perspective=perspective)
        pix=np.array(distance_haze(ambient_occlusion(layer,z,s),z,perspective,mode))
        pix[:,:,3]=np.where(z>=depth-1e-4,pix[:,:,3],0)
        im.paste(Image.fromarray(pix,"RGBA"),(0,0),Image.fromarray(pix[:,:,3],"L"))
    return im
