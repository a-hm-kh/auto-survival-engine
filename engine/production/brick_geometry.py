"""Original construction-toy primitives. XYZ, y up, +z front.

All solids use the common 8-unit grid; beveled surfaces have geometric depth,
not painted edges. Pure NumPy and Pillow via the shared mesh rasterizer.
"""
from __future__ import annotations
from functools import lru_cache
import math
import numpy as np
from .character_mesh import Mesh,unit,grid_mesh

GRID=8.0

def rx(a):
    c,s=math.cos(a),math.sin(a)
    return np.array(((1,0,0),(0,c,-s),(0,s,c)))

def ry(a):
    c,s=math.cos(a),math.sin(a)
    return np.array(((c,0,s),(0,1,0),(-s,0,c)))

def rz(a):
    c,s=math.cos(a),math.sin(a)
    return np.array(((c,-s,0),(s,c,0),(0,0,1)))

def transform(m,offset=(0,0,0),rotation=None):
    rot=np.eye(3) if rotation is None else rotation
    return Mesh(m.vertices@rot.T+np.asarray(offset),m.normals@rot.T,
                m.triangles,m.color,m.material)

@lru_cache(maxsize=128)
def _rounded_geometry(size,radius):
    half=np.asarray(size,dtype=float)*.5
    radius=float(radius)
    if radius<=0 or radius>=min(half):
        raise ValueError("invalid bevel")
    core=half-radius
    vv=[];nn=[];tt=[]
    for axis in range(3):
        u,v=[i for i in range(3) if i!=axis]
        def samples(i):
            h=half[i]; c=core[i]
            return np.array([-h,-h+radius*.35,-c,c,h-radius*.35,h])
        us,vs=samples(u),samples(v)
        for sign in (-1,1):
            start=len(vv)
            for a in us:
                for b in vs:
                    p=np.zeros(3);p[axis]=half[axis]*sign;p[u]=a;p[v]=b
                    nearest=np.clip(p,-core,core)
                    normal=unit(p-nearest)
                    vv.append(nearest+normal*radius);nn.append(normal)
            for i in range(5):
                for j in range(5):
                    a=start+i*6+j
                    tt.extend(((a,a+1,a+6),(a+1,a+7,a+6)))
    return np.array(vv),np.array(nn),np.array(tt,dtype=np.int32)

def box(size,color,radius=2.,center=(0,0,0),rotation=None,material="plastic"):
    v,n,t=_rounded_geometry(tuple(size),radius)
    return transform(Mesh(v,n,t,color,material),center,rotation)

@lru_cache(maxsize=96)
def _cylinder_geometry(radius,length,bevel,segments):
    if not 0<bevel<min(radius,length/2):
        raise ValueError("invalid cylinder bevel")
    # Straight wall plus rounded top and bottom rim, capped at both ends.
    h=length/2
    rings=[(0.,-h),(radius-bevel,-h),
           (radius-bevel+bevel*.707,-h+bevel*(1-.707)),
           (radius,-h+bevel),(radius,h-bevel),
           (radius-bevel+bevel*.707,h-bevel*(1-.707)),
           (radius-bevel,h),(0.,h)]
    angles=np.arange(segments)*math.tau/segments
    g=np.array([[(r*math.cos(a),y,r*math.sin(a)) for a in angles] for r,y in rings])
    nr=[(0,-1),(0,-1),(.707,-.707),(1,0),(1,0),(.707,.707),(0,1),(0,1)]
    n=np.array([[(rad*math.cos(a),y,rad*math.sin(a)) for a in angles] for rad,y in nr])
    m=grid_mesh(g,n,"#ffffff","plastic")
    return m.vertices,m.normals,m.triangles

def cylinder(radius,length,color,center=(0,0,0),rotation=None,bevel=1.,segments=24,material="plastic"):
    v,n,t=_cylinder_geometry(radius,length,bevel,segments)
    return transform(Mesh(v,n,t,color,material),center,rotation)

def print_polygon(points,color,z,material="print"):
    """Flat pigment bonded to a planar surface, without bulging facial parts."""
    p=np.array([(x,y,z) for x,y in points],dtype=float)
    if len(p)<3:
        raise ValueError("polygon needs three points")
    # Used for convex polygons only.
    t=np.array([(0,i,i+1) for i in range(1,len(p)-1)],dtype=np.int32)
    return Mesh(p,np.tile([0.,0.,1.],(len(p),1)),t,color,material)

def print_disk(x,y,rx_,ry_,color,z,segments=24):
    return print_polygon([(x+rx_*math.cos(a),y+ry_*math.sin(a)) for a in
                          np.arange(segments)*math.tau/segments],color,z)

def print_line(points,width,color,z):
    out=[]
    for a,b in zip(points,points[1:]):
        a=np.asarray(a);b=np.asarray(b)
        u=unit(b-a); n=np.array([-u[1],u[0]])*width/2
        out.append(print_polygon([a+n,b+n,b-n,a-n],color,z))
    for x,y in points:
        out.append(print_disk(x,y,width/2,width/2,color,z,12))
    return out

def stud(x,y,z,color,radius=3.0):
    return cylinder(radius,2.8,color,(x,y+1.4,z),bevel=.55,segments=16)

def brick(nx,nz,height,color,center=(0,0,0),studs=True):
    """A reusable toy building block, width/depth measured in grid units."""
    x,y,z=center
    if not isinstance(nx,int) or not isinstance(nz,int) or min(nx,nz)<1:
        raise ValueError("positive integer grid counts required")
    parts=[box((nx*GRID-.24,height,nz*GRID-.24),color,min(.9,height*.22),(x,y,z))]
    if studs:
        for i in range(nx):
            for j in range(nz):
                parts.append(stud(x+(i-(nx-1)/2)*GRID,y+height/2,z+(j-(nz-1)/2)*GRID,color))
    return parts
