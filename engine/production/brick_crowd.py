"""Environment B: deterministic secondary cast with reserved walking corridors.

Every person uses the same physical scale as the approved primary toy.
Stationary figures are cached with the world; one outdoor walker uses a
simpler rigid mesh to limit the added per-frame cost.
"""
from dataclasses import dataclass
from functools import lru_cache
import math
import numpy as np
from .brick_assets import tile,place,car
from .brick_geometry import box,rx,ry,rz,transform
from .brick_character import identity,model,arm_pose,_face,_garment
from .brick_scale import BACK_LANE,ROAD_MAX,ROAD_MIN

DENSITIES=("off","auto","sparse","busy")
RADIUS=68.
NAMES=("Business Elias glasses","Lina","Rami","Sara","Worker Samir","Nour","Omar","Maya")

def density(scene):
    value=scene.get("brick_crowd","off")
    if value not in DENSITIES:
        raise ValueError("brick_crowd must be off, auto, sparse or busy")
    return value

def population_limit(kind,value):
    if value=="off":return 0
    if value=="sparse":return 2
    if value=="busy":return 6 if kind in ("street","park","classroom") else 4
    return {"street":4,"park":4,"office":3,"classroom":4,"house":2,"living_room":1}.get(kind,0)

@dataclass(frozen=True)
class Person:
    name:str
    slot:tuple
    angle:float
    travel:float=0.
    direction:int=1

def obstacle_bounds(meshes):
    boxes=[]
    for m in meshes:
        lo=m.vertices.min(axis=0);hi=m.vertices.max(axis=0)
        # Floor-level things and low obstacles matter, but upper canopy and
        # roof decoration need not exclude a pedestrian below them.
        if hi[1]<5. or lo[1]>210.:continue
        boxes.append((lo[0],hi[0],lo[2],hi[2]))
    return np.asarray(boxes,dtype=float).reshape(-1,4)

def footprint(person):
    x,_,z=person.slot
    return (x-RADIUS-person.travel,x+RADIUS+person.travel,z-RADIUS,z+RADIUS)

def clear_rect(rect,obstacles):
    if len(obstacles)==0:return True
    x0,x1,z0,z1=rect
    return not np.any((obstacles[:,0]<x1)&(obstacles[:,1]>x0)&
                      (obstacles[:,2]<z1)&(obstacles[:,3]>z0))

def candidate_slots(kind,main_slots=(),aerial=False):
    """Prefer visible lateral pockets, then use deeper rows for density."""
    center=float(np.mean([p[0] for p in main_slots])) if main_slots else 0.
    offsets=(-230.,230.,-300.,300.,-165.,165.,-380.,380.,0.,-520.,520.,-750.,750.)
    xs=tuple(center+x for x in offsets)
    if kind in ("street","house"):
        # Across-road figures are often hidden by cars at eye level.
        # Fill the near sidewalk first, with ground-plane depth variation.
        rows=(-520.,-500.,385.,435.,500.,560.,750.,835.) if aerial else (385.,435.,500.,-520.,560.,-500.,750.,835.)
        return [(x,.7,z) for z in rows for x in xs]
    if kind=="park":
        return [(x,.6 if z<=255 else -.4,z) for z in (85.,155.,215.,310.,470.,570.)
                for x in xs]
    return [(x,.6,z) for z in (95.,35.,170.,325.,390.,465.) for x in xs]

def plan(kind,meshes,main_slots,value,*,aerial=False):
    limit=population_limit(kind,value)
    if not limit:return ()
    obstacles=obstacle_bounds(meshes)
    # Main cast can gesture, walk and carry props. Reserve their swept
    # envelopes rather than only checking the starting anchor.
    reservations=[(x-130.,x+130.,z-72.,z+72.) for x,y,z in main_slots]
    people=[];walking=False
    for slot in candidate_slots(kind,main_slots,aerial):
        if len(people)>=limit:break
        x,y,z=slot
        if kind in ("street","house") and not (z+RADIUS<ROAD_MIN or z-RADIUS>ROAD_MAX):continue
        # Keep foreground extras off the main actor's projected centre.
        # Physical swept reservations still apply to every candidate.
        if not aerial and main_slots and any(
            z>mz+80. and abs(x-mx)<175. for mx,my,mz in main_slots):
            continue
        angle=(-.48,.38,-.85,.70)[len(people)%4]
        travel=0.
        # Reserve walking only in a useful visible pocket, not an
        # offscreen street corner. A second pass may leave people stationary.
        if kind in ("street","house","park") and not walking and abs(x)<420. and (
            kind=="park" or z>ROAD_MAX):
            candidate=Person(NAMES[1],slot,math.pi/2,36.)
            obstacles_now=np.vstack((obstacles,np.asarray(reservations).reshape(-1,4)))
            if clear_rect(footprint(candidate),obstacles_now):
                travel=36.;angle=math.pi/2
        # Walk toward the frame centre from the chosen side; don't walk
        # backwards. Keep the entire reserved corridor independent of direction.
        direction=-1 if travel and x>0 else 1
        if travel:angle=direction*math.pi/2
        person=Person(NAMES[(len(people)+1 if travel else len(people)+4)%len(NAMES)],slot,angle,travel,direction)
        if not clear_rect(footprint(person),np.vstack((obstacles,np.asarray(reservations).reshape(-1,4)))):continue
        people.append(person)
        reservations.append(footprint(person))
        walking|=travel>0
    return tuple(people)

@lru_cache(maxsize=64)
def stationary(person):
    return tuple(place(model(person.name,"happy","rest",.1),person.slot,person.angle))

def lite_walker(name,phase):
    """Original rigid proportions with economical limb/garment meshes.
    Retains molded head, hair and the same face and torso print style.
    """
    p=identity(name)
    out=[]
    for sign in (-1,1):
        a=np.array((sign*16.,63.,0.))
        rot=rx(-math.radians(22*sign*math.sin(phase*math.tau)))
        out.append(tile((27.,49.,30.),p["pants"],a+rot@np.array((0,-25.,0)),rot))
        out.append(tile((28.,12.,41.),"#303b44",a+rot@np.array((0,-57.,5.)),rot))
        out.append(tile((27.,11.,38.),p["pants"],a+rot@np.array((0,-49.,4.)),rot))
    lift=-min(float(m.vertices[:,1].min()) for m in out)
    out=[transform(m,(0,lift,0)) for m in out]
    core=[tile((59.,16.,36.),p["pants"],(0,68.,0)),
          box((66.,58.,38.),p["body"],5.,(0,104.,0)),
          tile((20.,11.,20.),p["head"],(0,136.5,0)),
          box((56.,50.,52.),p["head"],11.8,(0,163.,0)),
          box((59.,22.,55.),p["hair"],10.,(0,185.,-4.)),
          box((57.,25.,14.),p["hair"],6.,(0,173.,-21.))]
    core+=_face("happy",phase,"walk",p["glasses"])+_garment(p)
    for sign in (-1,1):
        a,e,w,upper,lower,_=arm_pose(sign,"walk",phase,animated=True)
        core.extend([tile((21.,21.,23.),p["body"],a,upper),
                     tile((20.,30.,22.),p["body"],a+upper@np.array((0,-12,0)),upper),
                     tile((19.,26.,20.),p["body"],e+lower@np.array((0,-11,0)),lower),
                     box((15.,16.,17.),p["head"],3.,w+lower@np.array((0,-6.,0)),lower)])
    out.extend(transform(m,(0,lift,0)) for m in core)
    return out

def walking(person,time,duration):
    # Bound path continuously to shot duration; no wrap or teleport.
    f=min(1.,max(0.,time/max(duration,.001)))
    x,y,z=person.slot
    dx=person.direction*person.travel*(2*f-1)
    # Phase measures travelled distance, not signed world displacement.
    phase=(person.travel*2*f)/70.
    slot=(x+dx,y,z)
    return place(lite_walker(person.name,phase),slot,person.angle),slot

@lru_cache(maxsize=4)
def ordinary_vehicle_groups(kind):
    """Individual rigid vehicles in the reverse lane, facing -x."""
    if kind not in ("street","house"):return ()
    colors=("#447e9c","#c5a34a") if kind=="street" else ("#758f77","#aa7056")
    return tuple(tuple(car((x,-4.,BACK_LANE),color,math.pi,metric=True))
                 for x,color in zip((-470.,500.),colors))

def ordinary_vehicles(kind):
    return tuple(m for group in ordinary_vehicle_groups(kind) for m in group)

def parked_vehicles(kind):
    groups=ordinary_vehicle_groups(kind)
    return groups[0] if groups else ()

def secondary_traffic(kind,time,duration):
    """The right-hand car moves along -x without approaching the stopped car.

    Cap displacement at 140 units (~1.23 m), or 110 units/s on short shots.
    Start/end positions are bounded and continuous, with no wraparound.
    """
    groups=ordinary_vehicle_groups(kind)
    if not groups:return (),None,0.
    duration=max(.001,float(duration))
    length=min(140.,110.*duration)
    elapsed=min(duration,max(0.,float(time)))
    dx=length*(.5-elapsed/duration)
    return tuple(transform(m,(dx,0.,0.)) for m in groups[1]),(500.+dx,-4.,BACK_LANE),dx

def secondary_traffic_meshes(kind,time,duration):
    parts,center,dx=secondary_traffic(kind,time,duration)
    if center is None:return ()
    from .brick_motion import rolling_details
    return parts+tuple(rolling_details(center,dx,metric=True))
