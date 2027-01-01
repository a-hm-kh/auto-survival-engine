"""Stage 3 modular world kit. All dimensions in the character's toy units.

200 units = nominal adult height. Architecture uses the 8-unit construction
grid, with shallow seams and visible studs where they are useful.
"""
from __future__ import annotations
from functools import lru_cache
import math
import numpy as np
from .character_mesh import Mesh,mix,ellipsoid
from .brick_geometry import box,cylinder,stud,transform,rx,ry,rz,GRID

ADULT=200.
DOOR=240.
STOREY=320.
LANE=360.
CAR_LENGTH=416.

@lru_cache(maxsize=256)
def _tile_geometry(size):
    """Cheap rigid cuboid for fine or distant molded detail (12 triangles)."""
    h=np.asarray(size)*.5
    v=[];n=[];t=[]
    for a in range(3):
        u,b=[i for i in range(3) if i!=a]
        for sign in (-1,1):
            start=len(v)
            for j,k in ((-1,-1),(1,-1),(1,1),(-1,1)):
                p=np.zeros(3);p[a]=sign*h[a];p[u]=j*h[u];p[b]=k*h[b]
                normal=np.zeros(3);normal[a]=sign
                v.append(p);n.append(normal)
            t.extend(((start,start+1,start+2),(start,start+2,start+3)))
    return np.array(v),np.array(n),np.array(t,dtype=np.int32)

def tile(size,color,center=(0,0,0),rotation=None,material="plastic"):
    if min(size)<=0:raise ValueError("tile dimensions must be positive")
    v,n,t=_tile_geometry(tuple(size))
    return transform(Mesh(v,n,t,color,material),center,rotation)

def molded(size,color,center,radius=2.,rotation=None,material="plastic"):
    return box(size,color,min(radius,min(size)*.23),center,rotation,material)

def place(parts,center,angle=0.):
    rot=ry(angle)
    return [transform(m,center,rot) for m in parts]

def row_wall(width,height,depth,color,center):
    """Masonry facade with real shallow joints and staggered modular courses."""
    x,y,z=center
    out=[tile((width,height,depth),mix(color,"#454751",.18),center)]
    rows=round(height/32.)
    course=height/rows
    for i in range(rows):
        left=-width/2
        span=32. if i%2 else 64.
        j=0
        while left<width/2-.1:
            end=min(width/2,left+span)
            shade=mix(color,"#fcf4df",.025*((i+j)%3))
            out.append(tile((end-left-.65,course-.65,2.4),shade,
                            (x+(left+end)/2,y-height/2+(i+.5)*course,z+depth/2+.8)))
            left=end;span=64.;j+=1
    # Courses continue around both side walls. Shallow trim catches light
    # at grazing angles rather than leaving a plain slab beside the facade.
    for side in (-1,1):
        for i in range(1,rows):
            out.append(tile((1.1,.9,depth),mix(color,"#454751",.14),
                            (x+side*(width/2+.5),y-height/2+i*course,z)))
    return out

def window(x,y,z,w=64,h=88,frame="#eee6d5",night=False):
    # Solid inset glazing and a raised molded frame, with mullions.
    pane="#eac67b" if night else "#719cb4"
    out=[molded((w,h,5),frame,(x,y,z),2.),
         tile((w-10,h-10,2),pane,(x,y,z+3.1)),
         tile((3,h-10,2),frame,(x,y,z+4.4)),
         tile((w-10,3,2),frame,(x,y,z+4.4)),
         molded((w+10,6,10),frame,(x,y-h/2-2,z+2),1.4)]
    if not night:
        out.append(tile((w*.18,h*.72,0.8),mix(pane,"#eaf4fa",.33),(x-w*.22,y+2,z+4.25)))
    return out

def door(x,z,color="#557e83",night=False):
    y=DOOR/2
    out=[molded((120,DOOR,9),"#e7ddc8",(x,y,z),3.),
         molded((106,DOOR-12,5),color,(x,y-2,z+6),2.),
         tile((76,110,1.5),"#efc781" if night else "#80a5b7",(x,DOOR*.65,z+9.3)),
         tile((4,110,1.5),"#e7ddc8",(x,DOOR*.65,z+10.3)),
         molded((6,22,8),"#d8ad66",(x+38,110,z+12),1.2),
         molded((132,8,24),"#b4b2a9",(x,4,z+10),1.8)]
    return out

def building(width,storeys,color,center,style="shop",night=False,*,depth=144.):
    """An actual 3D building with a front-facing modular facade and roof."""
    x,_,z=center;h=STOREY*storeys;d=depth
    out=row_wall(width,h,d,color,(x,h/2,z))
    front=z+d/2+2.5
    out+=door(x,front,"#466a7a" if style=="shop" else "#775a49",night)
    # Ground floor openings flank the life-sized entrance.
    for s in (-1,1):
        out+=window(x+s*width*.30,153,front,70,110,night=night)
    for i in range(1,storeys):
        for s in (-1,0,1):
            out+=window(x+s*width*.30,i*STOREY+160,front,66,98,night=night)
    for i in range(1,storeys+1):
        out.append(molded((width+8,12,d+10),mix(color,"#eee2cf",.38),
                          (x,i*STOREY-7,z),2.))
    out.append(molded((width+16,12,d+16),"#667380",(x,h+6,z),2.))
    for xx in np.arange(-width/2+16,width/2,32):
        out.append(stud(x+xx,h+12,z+d/2-16,"#667380",4.))
    # Raised corner columns and decorative cornice tiles unify the brickwork.
    for side in (-1,1):
        out.append(molded((11,h-16,10),mix(color,"#eee4cf",.32),
                          (x+side*(width/2-7),h/2,front+2),1.4))
    if style=="shop":
        sign_color=mix(color,"#365d6a",.70)
        out.append(molded((width-20,28,10),sign_color,(x,278,front+7),2.))
        for i in range(5):
            out.append(tile((18,8,1.2),"#e6d5ad",(x+(i-2)*23,278,front+12.7)))
        out.append(molded((width-12,10,44),"#ba6651",(x,253,front+21),2.))
        for i in range(7):
            if i%2==0:
                out.append(tile(((width-12)/7-1,2,44),"#f0dec2",(x+(i-3)*(width-12)/7,259,front+21)))
    return out

def house(center,night=False,*,width=320.,depth=208.):
    x,_,z=center;w=width;h=304.;d=depth
    out=row_wall(w,h,d,"#d7ae78",(x,h/2,z))
    front=z+d/2+2.5
    out+=door(x-w*77/320,front,"#8b5c4b",night)
    out+=window(x+w*84/320,160,front,94,112,night=night)
    # Two interlocking pitched roof slabs with a ridge and visible tile seams.
    rise=80.*w/320.;run=w/2+16.;angle=math.atan2(rise,run)
    length=math.hypot(rise,run)
    for sign in (-1,1):
        a=-sign*angle
        center_=(x+sign*run/2,h+rise/2,z)
        out.append(molded((length+6,14,d+32),"#a65d4c",center_,2.,rz(a)))
        for i in range(5):
            local=np.array(((i-2)*length/5,8.,0.))
            pos=np.asarray(center_)+rz(a)@local
            out.append(tile((2,2,d+31),"#814c42",pos,rz(a)))
    # Solid triangular gables close the roof volume front and back.
    for zz in (z-d/2,z+d/2):
        v=np.array([(x-run+16,h,zz),(x+run-16,h,zz),(x,h+rise-7,zz)])
        n=np.tile([0.,0.,1. if zz>z else -1.],(3,1))
        out.append(Mesh(v,n,np.array([[0,1,2]],dtype=np.int32),"#d7ae78","plastic"))
    out.append(molded((14,14,d+36),"#88483f",(x,h+rise,z),2.))
    out.append(molded((35,87,35),"#b47c5a",(x+80,h+68,z-25),2.))
    return out

def car(center,color="#b9504d",angle=0.,*,metric=False):
    """Roadworthy toy car, nominal 3.54 m long at the actor scale."""
    out=[molded((CAR_LENGTH,42,176),"#394651",(0,35,0),6.),
         molded((CAR_LENGTH-12,56,180),color,(0,70,0),9.),
         molded((218,69,166),color,(-14,129,0),10.),
         molded((196,8,170),mix(color,"#eee8df",.13),(-14,165,0),3.)]
    for s in (-1,1):
        # Dark tire, molded hub and colored cap on both sides.
        for xx in (-132,132):
            out.append(cylinder(35,34,"#30363d",(xx,35,s*82),rx(math.pi/2),bevel=4.,segments=20))
            out.append(cylinder(19,5,"#a9b2b5",(xx,35,s*101),rx(math.pi/2),bevel=1.5,segments=16))
            out.append(cylinder(8,6,"#66737e",(xx,35,s*104),rx(math.pi/2),bevel=1.,segments=12))
        out.append(molded((91,46,3),"#597b90",(-66,130,s*84),1.))
        out.append(molded((91,46,3),"#7197a9",(37,130,s*84),1.))
        out.append(tile((16,4,3),"#d9e0df",(30,94,s*91)))
        out.append(molded((20,18,14),color,(86,119,s*91),3.))
    for s in (-1,1):
        out.append(molded((4,40,126),"#7392a4",(s*110-14,130,0),1.))
        out.append(tile((4,2,120),"#a3bcc4",(s*112-14,147,0)))
        out.append(molded((10,22,38),"#f5e6b3" if s==1 else "#913f3c",(s*203,72,-54),2.))
        out.append(molded((10,22,38),"#f5e6b3" if s==1 else "#913f3c",(s*203,72,54),2.))
    out.append(molded((9,14,174),"#c3c7c4",(208,38,0),2.))
    out.append(molded((9,12,174),"#a7b1b4",(-208,37,0),2.))
    out.append(tile((3,12,42),"#eee4d1",(213,52,0)))
    if metric:
        from .brick_scale import affine,CAR_SCALE
        # Keep wheels round: stretch the hull and wheelbase, not the tires.
        wheels=[]
        for part in out:
            if part.color in ("#30363d","#a9b2b5","#66737e"):
                xx=132. if part.vertices[:,0].mean()>0 else -132.
                wheels+=affine([part],(1.,1.,1.),offset=(xx*(CAR_SCALE[0]-1),0,0))
            else:
                wheels+=affine([part],CAR_SCALE)
        out=wheels
    return place(out,center,angle)

def tree(center,color="#6e9a63",*,metric=False):
    x,y,z=center
    out=[cylinder(16,100,"#927353",(x,y+50,z),bevel=3.,segments=16)]
    for dx,dy,dz,r in ((0,123,0,48),(-31,112,4,33),(30,120,-6,35),(0,164,0,31)):
        out.append(ellipsoid((x+dx,y+dy,z+dz),(r,r*.82,r),color,"plastic",rings=10,segments=18))
    if metric:
        from .brick_scale import affine,TREE_SCALE
        return affine(out,TREE_SCALE,center)
    return out

def bench(center):
    x,y,z=center
    out=[molded((144,12,48),"#b07b52",(x,y+51,z),2.),
         molded((144,44,9),"#b07b52",(x,y+84,z-23),2.)]
    for s in (-1,1):
        out.append(molded((12,52,40),"#596c71",(x+s*55,y+26,z),2.))
        out.append(molded((8,42,8),"#596c71",(x+s*55,y+76,z-24),1.))
    return out

def lamp(center,night=False,*,metric=False):
    x,y,z=center
    height=675. if metric else 290.
    return [molded((32,10,32),"#687680",(x,y+5,z),2.),
            cylinder(5,height,"#687680",(x,y+height/2,z),bevel=1.1,segments=12),
            molded((44,9,26),"#687680",(x+18,y+height-1,z),2.),
            molded((36,9,20),"#fff1b7" if night else "#dadcce",(x+18,y+height-9,z),1.)]

def desk(center,w=160,d=80,color="#b98861"):
    x,y,z=center
    out=[molded((w,12,d),color,(x,y+87,z),2.)]
    for sx in (-1,1):
        for sz in (-1,1):
            out.append(molded((12,81,12),"#687681",(x+sx*(w/2-13),y+40.5,z+sz*(d/2-12)),1.4))
    return out

def chair(center):
    x,y,z=center
    out=[molded((58,10,57),"#658e9c",(x,y+48,z),2.),
         molded((58,48,10),"#658e9c",(x,y+79,z-24),2.)]
    for sx in (-1,1):
        for sz in (-1,1):
            out.append(tile((8,43,8),"#53636b",(x+sx*21,y+21.5,z+sz*20)))
    return out

def computer(center):
    x,y,z=center
    return [molded((45,4,29),"#53616d",(x,y+2,z),1.),
            tile((9,23,9),"#53616d",(x,y+14,z)),
            molded((65,43,7),"#42535e",(x,y+39,z),2.),
            tile((56,34,1.2),"#91b3c0",(x,y+39,z+4.2)),
            tile((50,3,20),"#deded4",(x,y+1.5,z+32))]

def book(center,color="#b96151"):
    x,y,z=center
    return [molded((37,6,27),color,(x,y+3,z),1.),
            tile((32,3,26),"#eee5cb",(x+1,y+3,z+.6))]

def shelf(center):
    x,y,z=center
    out=[]
    for s in (-1,1):
        out.append(molded((10,196,50),"#a77e60",(x+s*62,y+98,z),1.5))
    for yy in (5,64,124,190):
        out.append(molded((134,9,50),"#b58b68",(x,y+yy,z),1.4))
    for i,yy in enumerate((10,69,129)):
        for j in range(6):
            h=29+(j%3)*7
            out.append(molded((13,h,31),("#527d91","#b65d51","#d3a853")[(i+j)%3],
                               (x-47+j*17,y+yy+h/2,z+3),1.2))
    return out

def sofa(center):
    x,y,z=center
    out=[molded((220,24,90),"#648e91",(x,y+28,z),5.),
         molded((220,66,20),"#648e91",(x,y+71,z-36),6.)]
    for i in (-1,0,1):
        out.append(molded((65,16,70),"#89aaa5",(x+i*67,y+48,z+4),4.))
        out.append(molded((65,48,16),"#89aaa5",(x+i*67,y+78,z-22),4.))
    for s in (-1,1):
        out.append(molded((18,48,90),"#648e91",(x+s*106,y+49,z),4.))
        for zz in (-31,31):
            out.append(tile((18,16,18),"#665648",(x+s*88,y+8,z+zz)))
    return out
