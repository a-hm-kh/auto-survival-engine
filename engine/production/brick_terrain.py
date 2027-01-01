"""A.2: continuous world-space floor materials with no distance fog.

Ray/plane intersections select road, pavement, lawn and room surfaces.
The same material, light and grid phase applies at any distance. Only
subpixel seam coverage is filtered; ground color never blends into sky.
"""
import numpy as np
from PIL import Image
from .brick_lighting import rich_shade_pixels
from .brick_scale import ROAD_MIN,ROAD_MAX,ROAD_CENTER,CURB

# (minimum z, maximum z, y, color, seam, grid spacing)
def bands(kind):
    inf=float("inf")
    if kind in ("street","house"):
        return [
            (-inf,ROAD_MIN-CURB,.7,"#c9c5b5","#aeb0a5",64.),
            (ROAD_MIN-CURB,ROAD_MIN,.7,"#ded7c4","#b5b3a7",48.),
            (ROAD_MIN,ROAD_MAX,-4.,"#626e78",None,0.),
            (ROAD_MAX,ROAD_MAX+CURB,.7,"#ded7c4","#b5b3a7",48.),
            (ROAD_MAX+CURB,inf,.7,"#c9c5b5","#aeb0a5",64.)]
    if kind=="park":
        return [(-inf,65.,-2.,"#8daa78","#84a36f",128.),
                (65.,255.,.6,"#d8cdb0","#b6b29a",64.),
                (255.,inf,-.4,"#8daa78","#84a36f",128.)]
    color,seam=("#c9ad90","#b49b81") if kind=="living_room" else ("#d0d3c9","#b5bcb4")
    return [(-inf,inf,.6,color,seam,96.)]

def floor_details(kind,ground):
    # Physical crossing, studs and rug remain; analytic surface replaces
    # all finite base plates, curb strips, grid seams and dashed lane marks.
    keep={"#e2e0cd","#b9b8a8"} if kind in ("street","house") else {"#a78b78"} if kind=="living_room" else set()
    return [m for m in ground if m.color in keep]

def continuous_floor(w,h,s,cx,floor,camera,rotation,kind,key,mode,sky):
    tx,ty,cz,d=camera
    rot=np.asarray(rotation,dtype=np.float32)
    eye=np.array([tx,ty,cz],dtype=np.float32)@rot
    xx=(np.arange(w,dtype=np.float32)[None,:]+.5-(cx+tx*s))/(s*d)
    yy=((floor-ty*s)-np.arange(h,dtype=np.float32)[:,None]-.5)/(s*d)
    # Camera-space ray (xx, yy, -1) transformed back into world space.
    directions=[xx*rot[0,i]+yy*rot[1,i]-rot[2,i] for i in range(3)]
    dx,dy,dz=directions
    downward=dy < -1e-6
    safe=np.minimum(dy,-1e-6)
    rgb=np.asarray(sky,dtype=np.uint8).copy()
    depth=np.full((h,w),-np.inf,dtype=np.float32)
    normal=rot[:,1][None,:]
    def lit(color):
        return rich_shade_pixels(normal,color,"plastic",key,mode)[0].astype(np.float32)
    for low,high,elevation,color,seam,spacing in bands(kind):
        distance=(elevation-eye[1])/safe
        wz=eye[2]+distance*dz
        valid=downward&(distance>8.)&(wz>=low)&(wz<high)
        z=cz-distance
        valid&=z>depth
        if not valid.any():continue
        depth[valid]=z[valid]
        base=lit(color)
        # Evaluate only occupied samples to keep the renderer lightweight.
        wx=eye[0]+distance[valid]*dx[valid]
        zz=wz[valid]
        footprint=np.maximum(.5,distance[valid]/(s*d*np.maximum(-dy[valid],.035)))
        pixels=np.broadcast_to(base,(len(wx),3)).copy()
        if spacing:
            # Fixed world-space tile grid, with coverage-based anti-aliasing.
            gx=np.abs((wx+spacing/2)%spacing-spacing/2)
            gz=np.abs((zz+spacing/2)%spacing-spacing/2)
            coverage=np.clip((.45+footprint*.5-np.minimum(gx,gz))/footprint,0.,1.)
            coverage=np.minimum(coverage,np.minimum(1.,.9/footprint))
            pixels+=(lit(seam)-base)*coverage[:,None]
        elif kind in ("street","house"):
            # Endless dashed center line, on the road only.
            line=np.clip((2.5+footprint*.5-np.abs(zz-ROAD_CENTER))/footprint,0.,1.)
            dash=np.clip((32.+footprint*.5-np.abs((wx+56.)%112.-56.))/footprint,0.,1.)
            pixels+=(lit("#e5dbba")-base)*(line*dash)[:,None]
        rgb[valid]=np.clip(np.round(pixels),0,255).astype(np.uint8)
    # At the tiny vertical curb transition, a ray can fall between the
    # horizontal bands. Continue the same pavement instead of exposing sky.
    missing=downward&~np.isfinite(depth)
    distance=(.0-eye[1])/safe
    missing&=distance>8.
    if missing.any():
        depth[missing]=cz-distance[missing]
        rgb[missing]=np.round(lit("#ded7c4" if kind in ("street","house") else bands(kind)[0][3])).astype(np.uint8)
    return Image.fromarray(rgb,"RGB"),depth,np.isfinite(depth)
