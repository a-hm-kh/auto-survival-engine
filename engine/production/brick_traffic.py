"""Physical traffic queue for a script-driven city overview."""
from functools import lru_cache
from .brick_assets import car,tile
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
