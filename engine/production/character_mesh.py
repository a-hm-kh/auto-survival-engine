"""CPU 3D mesh renderer for character_v2. NumPy + Pillow; no external assets.

Coordinates: x across the body, y up from the floor, z toward the camera.
Indexed, smooth-normal surfaces are projected orthographically and rendered
with interpolated normals' lighting and per-pixel depth testing.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
import math
import numpy as np
from PIL import Image

@dataclass
class Mesh:
    vertices: np.ndarray
    normals: np.ndarray
    triangles: np.ndarray
    color: str
    material: str

def unit(v):
    v=np.asarray(v,dtype=np.float64)
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-10)

def rotation_y(angle):
    c,s=math.cos(angle),math.sin(angle)
    return np.array(((c,0,s),(0,1,0),(-s,0,c)),dtype=float)

@lru_cache(maxsize=64)
def indices(rows,cols,wrap=True):
    return np.asarray([(a,b,c) for i in range(rows-1) for j in range(cols if wrap else cols-1)
                       for a,b,c in ((i*cols+j,i*cols+(j+1)%cols,(i+1)*cols+j),
                         (i*cols+(j+1)%cols,(i+1)*cols+(j+1)%cols,(i+1)*cols+j))],dtype=np.int32)

def grid_mesh(grid,normals,color,material,wrap=True):
    rows,cols=grid.shape[:2]
    return Mesh(grid.reshape(-1,3),unit(normals.reshape(-1,3)),indices(rows,cols,wrap),color,material)

def interp_rows(rows,steps=3):
    """Cubic interpolation with bounded radii, retaining authored control rings."""
    a=np.asarray(rows,dtype=float)
    out=[]
    for i in range(len(a)-1):
        p0,p1,p2,p3=a[max(0,i-1)],a[i],a[i+1],a[min(len(a)-1,i+2)]
        for t in np.linspace(0,1,steps,endpoint=False):
            p=.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+
                   (-p0+3*p1-3*p2+p3)*t*t*t)
            p[-2:]=np.clip(p[-2:],np.minimum(p1[-2:],p2[-2:]),np.maximum(p1[-2:],p2[-2:]))
            out.append(p)
    return np.array(out+[a[-1]])

def swept(rows,color,material="skin",segments=24,steps=3):
    """A continuous round tapered 3D surface following a spatial centerline.

    rows: (x,y,z,width_radius,depth_radius). Adjacent rings share vertices;
    no discrete elbow disks or intersecting two-dimensional limb outlines.
    """
    r=interp_rows(rows,steps)
    centers=r[:,:3]; rad=r[:,3:]
    t=unit(np.gradient(centers,axis=0))
    ref=np.array([0.,0.,1.])
    if np.max(np.abs(t@ref))>.94:
        ref=np.array([1.,0.,0.])
    u=unit(np.cross(t,ref)); v=unit(np.cross(u,t))
    theta=np.arange(segments)*math.tau/segments
    radial=u[:,None,:]*np.cos(theta)[None,:,None]*rad[:,None,0:1]+v[:,None,:]*np.sin(theta)[None,:,None]*rad[:,None,1:2]
    grid=centers[:,None,:]+radial
    tangent=np.roll(grid,-1,axis=1)-np.roll(grid,1,axis=1)
    longitudinal=np.gradient(grid,axis=0)
    normals=unit(np.cross(longitudinal,tangent))
    normals=np.where((np.sum(normals*radial,axis=-1)<0)[:,:,None],-normals,normals)
    return grid_mesh(grid,normals,color,material)

@lru_cache(maxsize=128)
def loft_rings(rows,steps=4):
    return interp_rows(rows,steps)

def loft(rows,color,material="skin",segments=36,steps=4):
    """Horizontal rings: attachments use the same underlying surface."""
    r=loft_rings(tuple(tuple(row) for row in rows),steps)
    theta=np.arange(segments)*math.tau/segments
    x=r[:,1,None]+r[:,3,None]*np.cos(theta)[None,:]
    y=np.broadcast_to(r[:,0,None],x.shape)
    z=r[:,2,None]+r[:,4,None]*np.sin(theta)[None,:]
    grid=np.stack((x,y,z),axis=-1)
    tangent=np.roll(grid,-1,axis=1)-np.roll(grid,1,axis=1)
    n=unit(np.cross(np.gradient(grid,axis=0),tangent))
    radial=grid-np.stack((r[:,1],r[:,0],r[:,2]),axis=-1)[:,None,:]
    n=np.where((np.sum(n*radial,axis=-1)<0)[:,:,None],-n,n)
    return grid_mesh(grid,n,color,material)

def loft_front(rows,x,y,steps=4):
    r=loft_rings(tuple(tuple(row) for row in rows),steps)
    cx=np.interp(y,r[:,0],r[:,1])
    rx=max(.05,np.interp(y,r[:,0],r[:,3]))
    rz=np.interp(y,r[:,0],r[:,4]); cz=np.interp(y,r[:,0],r[:,2])
    return cz+rz*math.sqrt(max(0.,1-((x-cx)/rx)**2))

@lru_cache(maxsize=12)
def sphere_grid(rings,segments):
    p=np.linspace(-math.pi/2+.0001,math.pi/2-.0001,rings)
    a=np.arange(segments)*math.tau/segments
    return np.stack(np.broadcast_arrays(np.cos(p)[:,None]*np.cos(a)[None,:],
        np.sin(p)[:,None],np.cos(p)[:,None]*np.sin(a)[None,:]),axis=-1)

def ellipsoid(center,radii,color,material="skin",basis=None,rings=14,segments=24):
    grid=sphere_grid(rings,segments)
    r=np.asarray(radii,dtype=float)
    rot=np.eye(3) if basis is None else np.asarray(basis)
    verts=(grid*r)@rot.T+np.asarray(center)
    normals=unit((grid/r)@rot.T)
    return grid_mesh(verts,normals,color,material)

def patch(xyz,color,material="cloth"):
    """Curved surface strip, used for garment layers and facial details."""
    g=np.asarray(xyz,dtype=float)
    du=np.gradient(g,axis=0); dv=np.gradient(g,axis=1)
    n=unit(np.cross(du,dv))
    n=np.where((n[:,:,2]<0)[:,:,None],-n,n)
    return grid_mesh(g,n,color,material,wrap=False)

def hex_rgb(color):
    return np.array([int(color[i:i+2],16) for i in (1,3,5)])/255.

def mix(a,b,t):
    c=np.clip(np.round((hex_rgb(a)*(1-t)+hex_rgb(b)*t)*255),0,255).astype(int)
    return "#"+"".join(f"{v:02x}" for v in c)

MATERIALS={"skin":(.11,18,.48),"cloth":(.035,12,.43),"hair":(.22,24,.35),
           "leather":(.15,24,.35),"eye":(.35,42,.56),"metal":(.28,28,.35),
           "mouth":(.015,12,.60),"teeth":(.08,20,.55),
           "plastic":(.12,20,.54),"print":(.025,14,.64)}

def vertex_colors(normals,base,material,key,mode):
    spec,power,ambient=MATERIALS[material]
    light=unit((.57*key,.70,.61)); fill=unit((-.75*key,.18,.68))
    rim=unit((-.3*key,.55,-.72))
    diffuse=np.maximum(normals@light,0)
    softfill=np.maximum(normals@fill,0)
    back=np.maximum(normals@rim,0)
    half=unit(light+np.array((0,0,1.)))
    gloss=np.maximum(normals@half,0)**power
    # Linear-space lighting, gamma-encoded for output. Warm key and cooler fill.
    c=hex_rgb(base)**2.2
    gain=ambient+diffuse[:,None]*np.array((.82,.73,.64))+softfill[:,None]*np.array((.12,.17,.24))
    illumination=c[None,:]*gain+gloss[:,None]*spec*np.array((1.,.93,.83))+back[:,None]*c*.18
    if mode=="night":
        illumination*=np.array((.46,.56,.79))
    elif mode=="dusk":
        illumination*=np.array((1.,.83,.72))
    return np.clip(illumination,0,1)**(1/2.2)*255.

def rasterize(meshes,width,height,scale,cx,floor,yaw=0.,key=-1,mode="day",*,pixel_shader=None,perspective=None):
    """Returns RGBA image and a depth buffer. Positive z wins at each pixel."""
    zbuf=np.full((height,width),-np.inf,dtype=np.float32)
    rgb=np.zeros((height,width,4),dtype=np.uint8)
    rot=rotation_y(yaw)
    if perspective is not None:
        from .brick_perspective import screen_points,clip_triangle
    if pixel_shader is not None:
        # Deferred shading: record only the nearest surface normal/material.
        # Shade visible pixels in batches, not repeatedly per triangle.
        normalbuf=np.zeros((height,width,3),dtype=np.float32)
        materialbuf=np.full((height,width),-1,dtype=np.int32)
        material_ids={}
        material_keys=[]
    for mesh in meshes:
        if pixel_shader is not None:
            mk=(mesh.color,mesh.material)
            if mk not in material_ids:
                material_ids[mk]=len(material_keys)
                material_keys.append(mk)
            mid=material_ids[mk]
        p=mesh.vertices@rot.T
        norms=mesh.normals@rot.T
        colors=vertex_colors(norms,mesh.color,mesh.material,key,mode) if pixel_shader is None else None
        if perspective is None:
            p[:,0]=p[:,0]*scale+cx
            p[:,1]=floor-p[:,1]*scale
        for ids in mesh.triangles:
            triangles=[(p[ids],norms[ids])] if perspective is None else clip_triangle(p[ids],norms[ids],perspective)
            for tri,tri_n in triangles:
                if perspective is not None:
                    xy=screen_points(tri,scale,cx,floor,perspective)
                    tri=np.column_stack((xy,tri[:,2]))
                a,b,c=tri
                l=max(0,int(math.floor(min(a[0],b[0],c[0]))))
                r=min(width,int(math.ceil(max(a[0],b[0],c[0])))+1)
                t=max(0,int(math.floor(min(a[1],b[1],c[1]))))
                d=min(height,int(math.ceil(max(a[1],b[1],c[1])))+1)
                if l>=r or t>=d:
                    continue
                den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
                if abs(den)<1e-9:
                    continue
                xx=np.arange(l,r)[None,:]+.5
                yy=np.arange(t,d)[:,None]+.5
                w0=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den
                w1=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den
                w2=1-w0-w1
                if perspective is None:
                    z=w0*a[2]+w1*b[2]+w2*c[2]
                else:
                    inv=1./(perspective[2]-np.array([a[2],b[2],c[2]]))
                    q=w0*inv[0]+w1*inv[1]+w2*inv[2]
                    q=np.maximum(q,1e-12)
                    w0,w1,w2=w0*inv[0]/q,w1*inv[1]/q,w2*inv[2]/q
                    z=perspective[2]-1./q
                view=zbuf[t:d,l:r]
                m=(w0>=-1e-7)&(w1>=-1e-7)&(w2>=-1e-7)&(z>view)
                if not m.any():
                    continue
                view[m]=z[m]
                patch_rgb=rgb[t:d,l:r]
                if pixel_shader is None:
                    col=colors[ids] if perspective is None else vertex_colors(tri_n,mesh.color,mesh.material,key,mode)
                    values=w0[m,None]*col[0]+w1[m,None]*col[1]+w2[m,None]*col[2]
                    patch_rgb[m,:3]=np.clip(values,0,255).astype(np.uint8)
                else:
                    n=tri_n
                    interpolated=w0[m,None]*n[0]+w1[m,None]*n[1]+w2[m,None]*n[2]
                    normalbuf[t:d,l:r][m]=interpolated
                    materialbuf[t:d,l:r][m]=mid
                patch_rgb[m,3]=255
    if pixel_shader is not None:
        flat=materialbuf.ravel()
        normals=normalbuf.reshape(-1,3)
        pixels=rgb.reshape(-1,4)
        for mid,(color,material) in enumerate(material_keys):
            visible=np.flatnonzero(flat==mid)
            # Bound temporary arrays even on large closeup renders.
            for start in range(0,len(visible),131072):
                ii=visible[start:start+131072]
                values=pixel_shader(normals[ii],color,material,key,mode)
                pixels[ii,:3]=np.clip(values,0,255).astype(np.uint8)
    return Image.fromarray(rgb,"RGBA"),zbuf
