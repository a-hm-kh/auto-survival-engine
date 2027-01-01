"""Perspective camera utilities for rich Brick World scenes.

Coordinates are already rotated into camera space. Positive z is nearer.
The tuple (target_x,target_y,camera_z,distance) is immutable for cache keys.
"""
import numpy as np
import math

def lens(target,scale,width):
    distance=max(450.,width/scale*1.75)
    return (float(target[0]),float(target[1]),float(target[2])+distance,distance)

def screen_points(p,scale,cx,floor,camera):
    p=np.asarray(p)
    if camera is None:
        return np.stack((cx+p[:,0]*scale,floor-p[:,1]*scale),axis=1)
    tx,ty,cz,d=camera
    q=d/np.maximum(cz-p[:,2],8.)
    return np.stack((cx+tx*scale+(p[:,0]-tx)*scale*q,
                     floor-ty*scale-(p[:,1]-ty)*scale*q),axis=1)

def clip_triangle(p,n,camera):
    """Clip against the near plane, retaining interpolated normal attributes."""
    if camera is None:return [(p,n)]
    near=camera[2]-8.
    if np.all(p[:,2]<=near):return [(p,n)]
    if np.all(p[:,2]>near):return []
    out=[]
    for i in range(3):
        a,b=p[i-1],p[i];na,nb=n[i-1],n[i]
        inside_a=a[2]<=near;inside_b=b[2]<=near
        if inside_a!=inside_b:
            f=(near-a[2])/(b[2]-a[2])
            out.append((a+(b-a)*f,na+(nb-na)*f))
        if inside_b:out.append((b,nb))
    return [(np.array([out[0][0],out[i][0],out[i+1][0]]),
             np.array([out[0][1],out[i][1],out[i+1][1]])) for i in range(1,len(out)-1)]

def endless_ground(w,h,s,cx,floor,camera,normal,color,sky):
    """Ray/plane intersection. Beyond the physical set, blend smoothly
    toward the sky at optical infinity, not a visible baseplate edge."""
    tx,ty,cz,d=camera
    eye=np.array([tx,ty,cz])
    x=(np.arange(w,dtype=np.float32)[None,:]+.5-(cx+tx*s))/(s*d)
    y=((floor-ty*s)-np.arange(h,dtype=np.float32)[:,None]-.5)/(s*d)
    denom=x*normal[0]+y*normal[1]-normal[2]
    height=float(eye@normal)
    valid=denom<-1e-6
    distance=np.where(valid,-height/np.minimum(denom,-1e-6),0.)
    valid&=distance>0
    # Keep the raw depth in camera-space world units, shared by every pass.
    z=np.where(valid,cz-distance,-np.inf).astype(np.float32)
    fog=np.clip((distance-1600.)/5500.,0.,1.)
    fog=fog*fog*(3-2*fog)
    base=np.array(color,dtype=np.float32)
    pixels=np.asarray(sky,dtype=np.float32).copy()
    blend=base[None,None,:]*(1-fog[:,:,None])+pixels*fog[:,:,None]
    pixels[valid]=blend[valid]
    return np.clip(pixels,0,255).astype(np.uint8),z,valid

def distance_haze(layer,depth,camera,mode):
    from PIL import Image
    if camera is None:return layer
    p=np.array(layer)
    valid=(p[:,:,3]>0)&np.isfinite(depth)
    dist=np.where(valid,camera[2]-depth,0.)
    f=np.clip((dist-camera[3]-250.)/2400.,0.,.42)
    color={"day":(178,199,207),"dusk":(190,171,168),
           "night":(81,99,131),"overcast":(192,204,210)}[mode]
    p[:,:,:3]=np.round(p[:,:,:3]*(1-f[:,:,None])+np.array(color)*f[:,:,None]).astype(np.uint8)
    return Image.fromarray(p,"RGBA")
