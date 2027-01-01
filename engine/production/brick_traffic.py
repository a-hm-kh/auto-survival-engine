"""Physical traffic queue for a script-driven city overview."""
from functools import lru_cache
from .brick_assets import car,tile
# A single lane of cars, with 80+ toy units between hulls. The main car
# sits at x=120 and moves only 48 units during the congestion shot.
QUEUE_X=(-1380.,-880.,-380.,620.,1120.,1620.)
@lru_cache(maxsize=2)
def queue_assets(night=False):
    out=[]
    for i,x in enumerate(QUEUE_X):
        out+=car((x,-4.,-79.),("#397e9c","#c5a33f","#648b70","#b95b4d","#6d7eac","#c48c58")[i])
    # Continue urban frontage laterally to close the overview's edges.
    for x,z,h,c in ((-1190,-470,470,"#b68d69"),(900,-460,380,"#7eaaa6"),(1390,-500,610,"#c0a079")):
        out.append(tile((330,h,170),c,(x,h/2,z)))
        out.append(tile((346,12,186),"#617882",(x,h+6,z)))
        for y in range(105,h-25,105):
            for dx in (-105,0,105):
                out.append(tile((58,70,2),"#eaca7b" if night else "#547f93",(x+dx,y,z+86)))
    return out
