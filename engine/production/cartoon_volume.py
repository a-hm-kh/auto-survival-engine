"""Original deterministic 2.5D material shader (Pillow, no external assets).

Analytic normals on rounded surfaces, diffuse key light, ambient bounce and
material-dependent specular lobes. Shapes remain authored 2D contours.
"""
from __future__ import annotations
import math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageChops, ImageFilter

MATERIALS={
    "skin":(.34,.20,.08,17),
    "cloth":(.35,.19,.025,10),
    "hair":(.44,.25,.12,15),
    "leather":(.40,.24,.12,22),
    "glass":(.33,.22,.19,24),
    "stone":(.26,.15,.015,12),
    "foliage":(.31,.20,.025,8),
    "wood":(.28,.17,.025,10),
}

def rgb(color):
    return tuple(int(color[i:i+2],16) for i in (1,3,5))


def clamp(x,lo=0.,hi=1.):
    return max(lo,min(hi,x))


def tone(color,amount,mode="day"):
    """Cool ambient shadow and warm diffuse highlight, without black crush."""
    base=rgb(color) if isinstance(color,str) else color
    target=(50,53,73) if amount<0 else ((213,229,250) if mode=="night" else (255,236,210))
    f=abs(clamp(amount,-.85,.85))
    return tuple(round(a+(b-a)*f) for a,b in zip(base,target))


@lru_cache(maxsize=192)
def material_tile(color,material,key,mode="day",softness=1.):
    shadow,light,spec,power=MATERIALS[material]
    n=72
    tile=Image.new("RGB",(n,n))
    data=[]
    for iy in range(n):
        y=(iy/(n-1)*2-1)*.78
        for ix in range(n):
            x=ix/(n-1)*2-1
            z=math.sqrt(max(0.,1.-x*x-y*y))
            d=clamp(x*key*.58-y*.40+z*.76)
            # Gentle ambient bounce keeps the far edge readable.
            diffuse=(d-.53)*1.45
            amount=diffuse*(shadow if diffuse<0 else light)
            hx=x-key*.32; hy=y+.25
            shine=math.exp(-(hx*hx+hy*hy)*power*.55)*spec
            bounce=.035*max(0.,y)*max(0.,-x*key)
            if softness!=1.:
                # Broader diffuse lobe, less pin-point gloss and a gentle
                # cool reflected light on the far side of the material.
                amount=amount/softness
                shine=math.exp(-(hx*hx+hy*hy)*power*.55/softness)*spec*(.86+.08*softness)
                bounce+=.05*(softness-1)*max(0.,-x*key)
            data.append(tone(color,amount+shine+bounce,mode))
    tile.putdata(data)
    return tile


def _extent(image,points,pad=0):
    x0=math.floor(min(p[0] for p in points))-pad
    y0=math.floor(min(p[1] for p in points))-pad
    x1=math.ceil(max(p[0] for p in points))+pad+1
    y1=math.ceil(max(p[1] for p in points))+pad+1
    bounds=(max(0,x0),max(0,y0),min(image.width,x1),min(image.height,y1))
    if bounds[0]>=bounds[2] or bounds[1]>=bounds[3]:
        return None,None
    return (x0,y0,x1,y1),bounds


def _sample_tile(tile,full,box):
    x0,y0,x1,y1=full; l,t,r,b=box
    sx=(tile.width-1)/max(1,x1-x0-1)
    sy=(tile.height-1)/max(1,y1-y0-1)
    return tile.transform((r-l,b-t),Image.Transform.AFFINE,
                          (sx,0,(l-x0)*sx,0,sy,(t-y0)*sy),
                          resample=Image.Resampling.BILINEAR)


def paint_polygon(image,points,color,material,key=-1,mode="day",softness=1.):
    """Paint a rounded material inside the exact polygon; never outside it."""
    full,box=_extent(image,points)
    if box is None:
        return
    l,t,r,b=box
    mask=Image.new("L",(r-l,b-t))
    ImageDraw.Draw(mask).polygon([(x-l,y-t) for x,y in points],fill=255)
    tile=_sample_tile(material_tile(color,material,key,mode,softness),full,box)
    image.paste(tile,(l,t),mask)


def paint_ellipse(image,box,color,material,key=-1,mode="day",softness=1.):
    l,t,r,b=box
    full,clip=_extent(image,[(l,t),(r,b)])
    if clip is None:
        return
    x,y,x1,y1=clip
    mask=Image.new("L",(x1-x,y1-y))
    ImageDraw.Draw(mask).ellipse((l-x,t-y,r-x,b-y),fill=255)
    tile=_sample_tile(material_tile(color,material,key,mode,softness),full,clip)
    image.paste(tile,(x,y),mask)


def paint_tube(image,polygons,circles,color,material,key=-1,mode="day",softness=1.):
    """Shade one connected limb mask, never separate elbow pieces."""
    vertices=[v for poly in polygons for v in poly]
    for x,y,r in circles:
        vertices.extend(((x-r,y-r),(x+r,y+r)))
    if not vertices:
        return
    radius=max((r for _,_,r in circles),default=1.)
    pad=max(2,round(radius*.85))
    full,box=_extent(image,vertices,pad)
    if box is None:
        return
    l,t,r,b=box; size=(r-l,b-t)
    mask=Image.new("L",size)
    d=ImageDraw.Draw(mask)
    for poly in polygons:
        d.polygon([(x-l,y-t) for x,y in poly],fill=255)
    for x,y,rad in circles:
        d.ellipse((x-rad-l,y-rad-t,x+rad-l,y+rad-t),fill=255)
    # A blurred occupancy field approximates cylindrical normals near edges.
    # Its derivative gives left/right light and shared elbow continuity.
    blur=mask.filter(ImageFilter.GaussianBlur(max(.65,radius*.36*softness)))
    step=max(1,round(radius*.35))
    dx=ImageChops.offset(blur,step,0)
    other=ImageChops.offset(blur,-step,0)
    grad=ImageChops.subtract(dx,other,scale=1.,offset=128)
    if key<0:
        grad=ImageChops.invert(grad)
    shadow,light,spec,power=MATERIALS[material]
    shade=ImageChops.add(blur.point(lambda v:round(v*.52)),
                         grad.point(lambda v:round(v*.48)))
    lut=[tone(color,(i-155)/155*(shadow if i<155 else light*1.7)/softness,mode)
         for i in range(256)]
    pixels=Image.merge("RGB",tuple(shade.point([v[c] for v in lut]) for c in range(3)))
    image.paste(pixels,(l,t),mask)


@lru_cache(maxsize=160)
def plane_tile(color,key,mode,material="stone"):
    """Flat surface light falloff, distinct from rounded-surface normals."""
    n=48
    out=Image.new("RGB",(n,n))
    data=[]
    for y in range(n):
        v=y/(n-1)
        for x in range(n):
            u=x/(n-1)
            toward=u if key>0 else 1-u
            amount=.15*toward-.12*v-.035
            if material=="glass":
                amount+=.10*math.exp(-((u+v-.70)/.24)**2)
            if material=="wood":
                amount+=.012*math.sin(u*math.pi*13+v*3)
            data.append(tone(color,amount,mode))
    out.putdata(data)
    return out


def paint_plane(image,points,color,key=-1,mode="day",material="stone"):
    full,box=_extent(image,points)
    if box is None:
        return
    l,t,r,b=box
    mask=Image.new("L",(r-l,b-t))
    ImageDraw.Draw(mask).polygon([(x-l,y-t) for x,y in points],fill=255)
    tile=_sample_tile(plane_tile(color,key,mode,material),full,box)
    image.paste(tile,(l,t),mask)


def _shadow_shape(image,points,color,opacity,blur):
    full,box=_extent(image,points,max(3,round(blur*4)))
    if box is None:
        return
    l,t,r,b=box
    mask=Image.new("L",(r-l,b-t))
    ImageDraw.Draw(mask).polygon([(x-l,y-t) for x,y in points],fill=opacity)
    mask=mask.filter(ImageFilter.GaussianBlur(max(.6,blur)))
    image.paste(color,(l,t,r,b),mask)


def _oval(cx,cy,rx,ry):
    return [(cx+rx*math.cos(i*math.tau/40),cy+ry*math.sin(i*math.tau/40))
            for i in range(40)]


def soft_cast_shadow(image,actor,key,mode,name="",phase=0.):
    """A contact shadow follows each foot; a wider penumbra follows the key."""
    from .cartoon_anatomy import body_profile,gait
    s=actor["scale"]; x=actor["cx"]; floor=actor["floor"]
    if not image.height*.18<floor<image.height*1.02 or s<=0:
        return
    reach=s*(108 if mode=="dusk" else 69 if mode=="night" else 82)
    dx=-key*reach
    dy=s*(25 if mode=="dusk" else 17)
    ink=(43,46,61) if mode=="night" else (66,58,53)
    pts=[(x-s*43,floor-s*2),(x+s*43,floor-s*2),
         (x+dx+s*24,floor+dy),(x+dx-s*18,floor+dy+s*8)]
    _shadow_shape(image,pts,ink,65 if mode=="dusk" else 47,max(.7,s*7.2))
    _shadow_shape(image,_oval(x,floor+s*3,s*54,s*7),ink,52,max(.6,s*3.6))
    profile=body_profile(name)
    stepping=gait(phase) if actor.get("gesture")=="walk" else [(-1,-32,0),(1,32,0)]
    for sign,end,lift in stepping:
        foot=x+actor.get("facing",1)*end*profile["stance"]*s
        opacity=round(83*(1-clamp(lift/18)))
        _shadow_shape(image,_oval(foot,floor+s*1.5,s*18,s*3.4),ink,opacity,
                      max(.65,s*(1.5+lift*.17)))


def glaze_polygon(image,points,color,opacity=.32,softness=2.):
    """Blend an edge-feathered local color over existing rounded material."""
    full,box=_extent(image,points,max(2,round(softness*2)))
    if box is None:
        return
    l,t,r,b=box
    mask=Image.new("L",(r-l,b-t))
    ImageDraw.Draw(mask).polygon([(x-l,y-t) for x,y in points],fill=255)
    blurred=mask.filter(ImageFilter.GaussianBlur(max(.6,softness)))
    mask=ImageChops.multiply(mask,blurred).point(lambda v:round(v*opacity))
    image.paste(rgb(color),(l,t,r,b),mask)


@lru_cache(maxsize=16)
def finish_mask(aspect,focus_x,focus_y):
    n,m=64,96
    out=Image.new("L",(n,m))
    values=[]
    for y in range(m):
        for x in range(n):
            dx=(x/(n-1)-focus_x)/.75
            dy=(y/(m-1)-focus_y)/.83
            d=dx*dx+dy*dy
            values.append(round(20*clamp((d-.25)/1.35)))
    out.putdata(values)
    return out


def cinematic_finish(image,mode,actors,composition=""):
    """Subtle optical falloff; neutral center, no heavy film effect."""
    if "flat lighting" in composition:
        return image
    w,h=image.size
    if actors:
        lead=max(actors,key=lambda a:a["scale"])
        fx=round(clamp(lead["cx"]/w,.23,.77),2)
        fy=round(clamp((lead["floor"]-220*lead["scale"])/h,.30,.65),2)
    else:
        fx,fy=.5,.46
    mask=finish_mask(round(w/h,2),fx,fy).resize((w,h),Image.Resampling.BILINEAR)
    color=(47,53,72) if mode=="night" else (71,65,81) if mode=="dusk" else (79,83,87)
    return Image.composite(Image.new("RGB",(w,h),color),image,mask)
