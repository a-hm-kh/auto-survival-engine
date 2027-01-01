"""Physical traffic queue for a script-driven city overview."""
from functools import lru_cache
from .brick_assets import car,tile,tree,bench
from .brick_scale import ROAD_MAX
from .brick_scale import FRONT_LANE,BACK_LANE
# A single lane of cars, with 80+ toy units between hulls. The main car
# sits at x=120 and moves only 48 units during the congestion shot.
QUEUE_X=(-1680.,-1080.,-480.,720.,1320.,1920.)
@lru_cache(maxsize=2)
def queue_assets(night=False):
    out=[]
    for i,x in enumerate(QUEUE_X):
        out+=car((x,-4.,FRONT_LANE),("#397e9c","#c5a33f","#648b70","#b95b4d","#6d7eac","#c48c58")[i],metric=True)
    import math
    for i,x in enumerate((-1500.,-900.,-300.,300.,900.,1500.)):
        out+=car((x,-4.,BACK_LANE),("#688ba5","#d1a85c","#8c9c83")[i%3],math.pi,metric=True)
    # Continue urban frontage laterally to close the overview's edges.
    for x,z,h,c in ((-1500,-700,660,"#b68d69"),(1300,-700,640,"#7eaaa6"),(1930,-780,910,"#c0a079")):
        out.append(tile((540,h,400),c,(x,h/2,z)))
        out.append(tile((556,12,416),"#617882",(x,h+6,z)))
        for y in range(105,h-25,105):
            for dx in (-105,0,105):
                out.append(tile((58,70,2),"#eaca7b" if night else "#547f93",(x+dx,y,z+201)))
    return out


# All foreground blocks sit beyond the main pedestrian corridor (z <= 570).
# Dimensions use the same metric scale as the street; these are not enlarged
# screen-space ornaments. Cheap roof/facade meshes keep aerial cost bounded.
AERIAL_BLOCKS=(
    (-1150.,1100.,520.,420.,640.,"#ba987b"),
    (-510.,1170.,490.,430.,340.,"#82a9a7"),
    (540.,1150.,520.,430.,510.,"#c5a579"),
    (1210.,1100.,520.,420.,670.,"#8c9eae"),
    (-1300.,2470.,640.,500.,680.,"#a4b6a9"),
    (-540.,2490.,620.,500.,470.,"#c49c86"),
    (220.,2470.,620.,500.,620.,"#9faeb9"),
    (980.,2510.,620.,500.,520.,"#b5a17d"),
)

@lru_cache(maxsize=2)
def aerial_city_assets(night=False):
    """A real foreground neighborhood, separated from the main road."""
    out=[]
    # Secondary street beyond the first row, with the same 6.3 m carriageway.
    # The long strip continues offscreen rather than revealing a miniature base.
    out.append(tile((12000.,.18,720.),"#626e78",(0.,.82,1770.)))
    for x in range(-5000,5001,180):
        out.append(tile((95.,.12,5.),"#e5dbba",(x,.99,1770.)))
    for x,z,width,depth,height,color in AERIAL_BLOCKS:
        out.append(tile((width,height,depth),color,(x,.7+height/2,z)))
        out.append(tile((width+10.,12.,depth+10.),"#71828b",(x,height+6.7,z)))
        # Roof parapets and a small roof-access volume give visible depth.
        for side in (-1,1):
            out.append(tile((width+8.,16.,8.),"#aeb9b7",(x,height+20.7,z+side*(depth/2))))
            out.append(tile((8.,16.,depth),"#aeb9b7",(x+side*width/2,height+20.7,z)))
        out.append(tile((75.,38.,68.),"#89999b",(x+width*.22,height+31.,z-depth*.2)))
        pane="#eac67b" if night else "#527d92"
        for y in range(155,int(height)-35,155):
            for dx in (-width*.30,0.,width*.30):
                for sign in (-1,1):
                    out.append(tile((57.,83.,2.),pane,(x+dx,y,z+sign*(depth/2+1))))
            for sign in (-1,1):
                for dz in (-depth*.27,depth*.27):
                    out.append(tile((2.,83.,57.),pane,(x+sign*(width/2+1),y,z+dz)))
        for sign in (-1,1):
            out.append(tile((108.,240.,3.),"#697d80",(x,120.7,z+sign*(depth/2+2))))
    # Leave the central gap between front blocks as a pocket park.
    out.append(tile((300.,.4,330.),"#8daa78",(0.,.95,1050.)))
    for x,z in ((-100.,960.),(100.,1140.)):
        # Low triangle count, same mature-tree dimensions as the other sets.
        out+=tree((x,1.15,z),metric=True)
    out+=bench((0.,1.15,1030.))
    return out
