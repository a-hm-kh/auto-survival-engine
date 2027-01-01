"""Brick World stage 2: local softbox lighting, plastic and contact shadows.

Normal-interpolated pixel shading; original colors and geometry remain intact.
Analytic studio reflection lobes and approximate screen-space occlusion,
not a ray tracer or a full global-illumination/PBR implementation.
"""
from __future__ import annotations
from functools import lru_cache
import math
import numpy as np
from PIL import Image,ImageDraw,ImageFilter,ImageChops
from .character_mesh import hex_rgb,unit

# Environment presets: ambient, key strength, fill strength, key RGB,
# fill RGB, rim RGB. Values represent linear light, not display colors.
PRESETS={
 "day":(.40,.77,.24,(1.,.96,.90),(.80,.90,1.),(.83,.92,1.)),
 "dusk":(.34,.76,.25,(1.,.76,.52),(.62,.78,1.),(1.,.79,.58)),
 "night":(.23,.53,.18,(.75,.86,1.),(.52,.68,1.),(.69,.82,1.)),
 "overcast":(.52,.48,.25,(.93,.97,1.),(.90,.95,1.),(.92,.96,1.)),
}

def dot(n,v):
    return n[:,0]*v[0]+n[:,1]*v[1]+n[:,2]*v[2]

@lru_cache(maxsize=8)
def lighting_vectors(key):
    key=float(key)
    primary=unit((key*.55,.72,.58))
    fill=unit((-key*.72,.32,.68))
    rim=unit((-key*.35,.62,-.74))
    # Two broad reflection lobes emulate studio panels.
    half=unit(primary+np.array((0.,0.,1.)))
    panel=unit(unit((key*.30,.42,.85))+np.array((0.,0.,1.)))
    return primary,fill,rim,half,panel

def linear_to_srgb(v):
    v=np.clip(v,0.,1.)
    return np.where(v<=.0031308,v*12.92,1.055*np.power(v,1./2.4)-.055)

@lru_cache(maxsize=64)
def base_linear(color):
    c=hex_rgb(color)
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)

def shade_pixels(normals,base,material,key,mode,*,rich=False):
    """Per-pixel lighting using interpolated unit surface normals."""
    n=unit(normals)
    primary,fill,rim,half,panel=lighting_vectors(key)
    ambient,k,f,kt,ft,rt=PRESETS.get(mode,PRESETS["day"])
    if rich and mode=="night":
        # Neutral ambient preserves warm pigments, with cool directional light.
        ambient,k,f=.34,.58,.22
        kt,ft,rt=(.91,.96,1.),(.68,.82,1.),(.76,.88,1.)
    diffuse=np.maximum(dot(n,primary),0.)
    bounce=np.maximum(dot(n,fill),0.)
    back=np.maximum(dot(n,rim),0.)
    view=np.clip(n[:,2],0.,1.)
    c=base_linear(base)
    # Similar diffuse response across print and plastic, so printed details
    # belong to the same object; only their specular response differs.
    gloss=.105 if material=="plastic" else .019 if material=="print" else .045
    power=42. if material=="plastic" else 19.
    if mode=="overcast":
        power*=.48;gloss*=.65
    if mode=="night":
        gloss*=.70
    spec=gloss*(.66*np.maximum(dot(n,half),0.)**power+
                .34*np.maximum(dot(n,panel),0.)**(power*.23))
    fresnel=(1-view)**4
    # Edge reflection is deliberately subtle, to keep dark prints readable.
    edge=(.023 if material=="plastic" else .004)*fresnel*(.35+.65*back)
    illumination=c[None,:]*(ambient+diffuse[:,None]*k*np.array(kt)+
         bounce[:,None]*f*np.array(ft)+back[:,None]*.14*np.array(rt))
    illumination+=spec[:,None]*np.array(kt)+edge[:,None]*np.array(rt)
    rgb=linear_to_srgb(illumination)*255.
    if rich:
        # Modest saturation around luminance; no distance-dependent change.
        lum=rgb@np.array([.2126,.7152,.0722])
        strength=1.19 if mode=="night" else 1.09
        rgb=np.clip(lum[:,None]+strength*(rgb-lum[:,None]),0.,255.)
    return rgb

def rich_shade_pixels(normals,base,material,key,mode):
    return shade_pixels(normals,base,material,key,mode,rich=True)

def ambient_occlusion(layer,depth,scale):
    """Restrained depth-neighborhood shading, only on occupied pixels.

    Depth values stay unchanged; no external silhouette halo or new geometry.
    This local heuristic makes joins and nearby surfaces read more clearly.
    """
    pix=np.array(layer)
    valid=np.isfinite(depth)&(pix[:,:,3]>0)
    h,w=depth.shape
    if not valid.any():return layer
    safe=np.where(valid,depth,0.)
    score=np.zeros(depth.shape,dtype=np.float32)
    count=np.zeros(depth.shape,dtype=np.float32)
    step=max(1,min(18,round(scale*2.3)))
    for dx,dy in ((step,0),(-step,0),(0,step),(0,-step),
                  (step,step),(-step,step),(step,-step),(-step,-step)):
        if abs(dx)>=w or abs(dy)>=h:continue
        a=(slice(max(0,-dy),min(h,h-dy)),slice(max(0,-dx),min(w,w-dx)))
        b=(slice(max(0,dy),min(h,h+dy)),slice(max(0,dx),min(w,w+dx)))
        both=valid[a]&valid[b]
        delta=safe[b]-safe[a]
        # Fade distant discontinuities; emphasize nearby occluding joints.
        weight=np.clip((delta-1.1)/5.,0.,1.)*np.clip((34.-delta)/15.,0.,1.)
        score[a]+=weight*both
        count[a]+=both
    ao=np.where(valid&(count>=4),np.minimum(.13,.18*score/np.maximum(count,1)),0.)
    pix[:,:,:3]=np.round(pix[:,:,:3]*(1.-ao[:,:,None])).astype(np.uint8)
    return Image.fromarray(pix,"RGBA")

def project_shadow(vertices,normal,key,contact=False):
    """Project actual 3D vertices onto the ground plane.

    Camera-space plane normal includes pitch. Light points toward the source;
    projection travels opposite the source to the plane.
    """
    v=np.asarray(vertices)
    n=unit(normal)
    light=n if contact else unit((.55*key,.96,.50))
    denom=float(np.dot(light,n))
    if denom<=.10:raise ValueError("light below ground plane")
    heights=np.maximum(0.,v@n)
    return v-heights[:,None]*light[None,:]/denom

def _project_mask(im,meshes,normal,key,scale,cx,floor,origin,mode,contact=False,perspective=None):
    """Rasterize the projected mesh silhouette into a bounded local mask."""
    items=[]
    origin=np.asarray(origin)
    for m in meshes:
        v=m.vertices-origin
        if contact and float(np.min(v@normal))>2.0:continue
        p=project_shadow(v,normal,key,contact)+origin
        if perspective is None:
            points=np.stack((cx+p[:,0]*scale,floor-p[:,1]*scale),axis=1)
            items.append((points,m.triangles))
        else:
            from .brick_perspective import screen_points,clip_triangle
            for ids in m.triangles:
                for tri,_ in clip_triangle(p[ids],m.normals[ids],perspective):
                    items.append((screen_points(tri,scale,cx,floor,perspective),np.array([[0,1,2]],dtype=np.int32)))
    if not items:return
    allp=np.concatenate([p for p,_ in items])
    blur=max(.7,scale*(1.15 if contact else 4.2 if mode=="overcast" else 3.2))
    pad=math.ceil(blur*4)+2
    l=max(0,math.floor(allp[:,0].min())-pad);r=min(im.width,math.ceil(allp[:,0].max())+pad)
    t=max(0,math.floor(allp[:,1].min())-pad);b=min(im.height,math.ceil(allp[:,1].max())+pad)
    if l>=r or t>=b:return
    mask=Image.new("L",(r-l,b-t))
    draw=ImageDraw.Draw(mask)
    opacity=90 if contact else 46 if mode=="overcast" else 63 if mode=="dusk" else 49
    for points,triangles in items:
        local=points-np.array((l,t))
        for ids in triangles:
            draw.polygon([tuple(p) for p in local[ids]],fill=opacity)
    mask=mask.filter(ImageFilter.GaussianBlur(blur))
    color=(31,39,60) if mode=="night" else (72,66,68) if mode=="dusk" else (65,75,88)
    im.paste(color,(l,t,r,b),mask)

def ground_shadows(im,meshes,normal,key,scale,cx,floor,origin,mode,*,perspective=None):
    _project_mask(im,meshes,normal,key,scale,cx,floor,origin,mode,perspective=perspective)
    _project_mask(im,meshes,normal,key,scale,cx,floor,origin,mode,contact=True,perspective=perspective)

def studio_background(w,h,mode):
    """Seamless cyclorama with mild upper softbox and lower floor falloff."""
    base={"day":(244,246,248),"dusk":(245,231,214),
          "night":(78,92,115),"overcast":(235,240,244)}[mode]
    y=np.linspace(0,1,96)[:,None];x=np.linspace(0,1,64)[None,:]
    fall=np.clip((x-.5)**2*.95+(y-.36)**2*.55,0.,1.)
    highlight=3.*np.exp(-((x-.46)**2/.14+(y-.32)**2/.16))
    a=np.asarray(base)[None,None,:]-fall[:,:,None]*np.array([30,28,25])+highlight[:,:,None]
    return Image.fromarray(np.clip(a,0,255).astype(np.uint8),"RGB").resize((w,h),Image.Resampling.BILINEAR)
