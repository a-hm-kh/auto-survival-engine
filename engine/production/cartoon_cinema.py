"""Local 2.5D camera and ground-plane projection for the cartoon renderer.

All projections are deterministic and expressed in screen pixels. Stature is
a physical identity factor; depth is a separate perspective magnification.
"""
from __future__ import annotations

import math


def clamp(v,a,b):
    return max(a,min(b,v))


def camera_name(value):
    name=str(value).strip().lower().replace("-","_").replace(" ","_")
    return {"closeup":"close_up","medium_closeup":"medium_close_up",
            "extreme_closeup":"extreme_close_up","long_shot":"wide",
            "establishing":"wide","eye_level":"medium"}.get(name,name)


def perspective_cast(w,h,ranges,poses,facings,statures,active,camera,bubble):
    """Stage a two or three person shot on one perspective ground plane."""
    count=len(ranges)
    if count not in (2,3):
        return None
    depths=[.61 if i!=active else 1.0 for i in range(count)]
    if count==3:
        depths[next(i for i in range(count) if i!=active)]=.78
    top=h*(.24 if bubble else .095)
    bottom=h*.91
    margin=w*.055
    gap=w*.027
    weighted=[(hi-lo)*s*d for (lo,hi),s,d in zip(ranges,statures,depths)]
    eye=390*(.72 if camera in ("high_angle","overhead") else .45 if camera=="low_angle" else .62)
    scale=min((w-2*margin-gap*(count-1))/sum(weighted),
              (bottom-top)/(412*max(statures)))
    horizon=bottom-eye*scale
    # Leave sufficient space above each face. Perspective magnification is
    # proportional to distance below the horizon, independent of stature.
    group=sum(weighted)*scale+gap*(count-1)
    start=(w-group)/2
    actors=[]
    for i,((lo,hi),d,st) in enumerate(zip(ranges,depths,statures)):
        s=scale*st*d
        floor=horizon+eye*scale*d
        span=(hi-lo)*s
        actors.append({"cx":start-lo*s,"floor":floor,"scale":s,
                       "stature":st,"depth_factor":d,"depth":d,
                       "horizon":horizon,"gesture":poses[i],"facing":facings[i],
                       "held_phone":False,"point_down":False,
                       "bounds":(start,floor-412*s,start+span,floor+11*s)})
        start+=span+gap
    return actors


def camera_geometry(w,h,actors,camera,composition="",ground_ratio=None):
    """Separate the horizon/vanishing point from the rear wall or curb."""
    visible=[a for a in actors if a["floor"]<=h*1.02]
    if visible:
        lead=max(visible,key=lambda a:a["floor"])
        reference=lead["scale"]/max(.01,lead.get("stature",1))
        eye=390*(.80 if camera in ("high_angle","overhead") else .31 if camera=="low_angle" else .61)
        horizon=lead.get("horizon",lead["floor"]-eye*reference)
        horizon=clamp(horizon,h*.18,h*.77)
        nearest_floor=min(a["floor"] for a in visible)
        base=clamp(horizon+h*.14,h*.35,max(h*.35,nearest_floor-h*.065))
        if ground_ratio is not None:
            base=min(base,h*ground_ratio)
    else:
        horizon=h*(.37 if camera in ("high_angle","overhead") else .65 if camera=="low_angle" else .48)
        base=h*(ground_ratio if ground_ratio is not None else .70)
        reference=h*.0015
    vx=w*(.42 if "right" in composition and "left" not in composition else
          .58 if "left" in composition and "right" not in composition else .51)
    return {"vx":vx,"horizon":horizon,"base":base,"reference":reference,
            "eye":390*(.80 if camera in ("high_angle","overhead") else .31 if camera=="low_angle" else .61)}


def ground_x(x,y,w,h,projection):
    """Project a bottom-edge lane boundary onto a more distant ground row."""
    vx=projection["vx"]; horizon=projection["horizon"]
    return vx+(x-vx)*(y-horizon)/max(1,h-horizon)


def ground_rows(base,h,horizon,count=7):
    """Equal world-space intervals projected to progressively wider screen rows."""
    near=max(1,h-horizon); far=max(1,base-horizon)
    if far>=near:
        return []
    return [horizon+1/((1-t)/far+t/near) for t in (i/count for i in range(1,count))]


def focus_strength(camera,actors,composition=""):
    if not actors or "deep focus" in composition:
        return 0
    return {"extreme_close_up":1.0,"close_up":.82,"medium_close_up":.52,
            "medium":.15,"wide":.035,"low_angle":.13,"high_angle":.10}.get(camera,.10)


def apply_background_focus(image,camera,actors,projection,composition=""):
    """Selective defocus of background plate, not cast, props or captions."""
    from PIL import Image, ImageDraw, ImageFilter
    strength=focus_strength(camera,actors,composition)
    if strength<=0:
        return image
    w,h=image.size; u=min(w,h)
    radius=max(.7,u*.012*strength)
    blurred=image.filter(ImageFilter.GaussianBlur(radius))
    # Floor close to the visible foot plane remains crisp.
    foot=min((a["floor"] for a in actors if a["floor"]<h*1.02),default=h*1.4)
    fade=max(h*.12,foot-projection["base"])
    mask=Image.new("L",(1,h))
    mask.putdata([round(255*clamp((foot-y)/fade,0,1)) for y in range(h)])
    return Image.composite(blurred,image,mask.resize((w,h),Image.Resampling.BILINEAR))


def light_direction(setting,composition=""):
    from .cartoon_sets import setting_kind
    words=(str(setting)+" "+str(composition)).lower()
    if "light from the left" in words or "left light" in words:
        return -1
    if "light from the right" in words or "right light" in words:
        return 1
    return -1 if setting_kind(str(setting))=="indoor" else 1


def light_background(image,setting,mode,projection,composition=""):
    """Low-frequency key light and air perspective; no cast or caption blur."""
    from PIL import Image
    w,h=image.size; side=light_direction(setting,composition)
    key_x=.18 if side==-1 else .82
    key_y=.32 if "room" in str(setting).lower() else .17
    color=(255,222,175) if mode=="dusk" else (206,223,250) if mode=="night" else (255,243,215)
    # Small sampled mask is interpolated smoothly at output resolution.
    mw,mh=48,72
    mask=Image.new("L",(mw,mh))
    data=[]
    for y in range(mh):
        for x in range(mw):
            dx=(x/(mw-1)-key_x)/.58
            dy=(y/(mh-1)-key_y)/.64
            data.append(round((26 if mode=="dusk" else 18)*math.exp(-(dx*dx+dy*dy)*1.7)))
    mask.putdata(data)
    return Image.composite(Image.new("RGB",(w,h),color),image,
                           mask.resize((w,h),Image.Resampling.BILINEAR))


def draw_cast_shadow(draw,actor,w,h,setting,lighting,composition=""):
    floor=actor["floor"]; s=actor["scale"]; x=actor["cx"]
    if floor>h*1.02 or floor<h*.20:
        return
    side=light_direction(setting,composition)
    reach=s*(145 if lighting=="dusk" else 85 if lighting=="night" else 104)
    dx=-side*reach
    dy=s*(22 if lighting=="dusk" else 17)
    # Anchored tapered shadow. All polygons originate at the two planted feet.
    for i,(width,alpha) in enumerate(((1.0,12),(.74,16),(.46,16))):
        half=s*50*width
        end=s*(24-4*i)*width
        draw.polygon([(x-half,floor-s*3),(x+half,floor-s*3),
                      (x+dx+end,floor+dy),(x+dx-end,floor+dy+s*6)],
                     fill=(34,43,57,alpha))


def foreground_clearances(w,actors,prop_bounds=None):
    protected=[a["bounds"] for a in actors]
    if prop_bounds:
        protected.append(prop_bounds)
    if not protected:
        return w*.13,w*.13
    left=max(0,min(b[0] for b in protected)-w*.018)
    right=max(0,w-max(b[2] for b in protected)-w*.018)
    return min(w*.14,left),min(w*.14,right)


def add_foreground_layer(image,setting,mode,camera,actors,prop_bounds,composition=""):
    """Near-plane edge occluders frame the subject without covering it."""
    from PIL import Image, ImageDraw, ImageFilter
    from .cartoon_sets import setting_kind
    if "foreground framing" not in composition and "cinematic framing" not in composition:
        return image
    w,h=image.size
    left,right=foreground_clearances(w,actors,prop_bounds)
    kind=setting_kind(str(setting))
    layer=Image.new("RGBA",(w,h))
    d=ImageDraw.Draw(layer)
    for side,space in ((-1,left),(1,right)):
        if space<w*.026:
            continue
        # The art occupies only a strict edge strip with room for blur.
        width=space*.78
        def x(f):
            return width*f if side==-1 else w-width*f
        if kind=="indoor":
            col=(84,77,73,220) if mode!="night" else (53,62,80,228)
            d.polygon([(x(0),0),(x(.63),0),(x(1),h*.72),(x(.80),h),(x(0),h)],fill=col)
            d.line([(x(.46),0),(x(.78),h*.73),(x(.60),h)],fill=(156,140,115,190),width=max(1,round(width*.12)),joint="curve")
        elif kind=="city":
            col=(102,105,101,225) if mode=="day" else (60,69,87,225)
            d.polygon([(x(0),0),(x(.8),h*.12),(x(.66),h*.80),(x(1),h),(x(0),h)],fill=col)
            for t in (.18,.39,.61,.82):
                d.line([(x(0),h*t),(x(.55),h*(t+.025))],fill=(164,160,145,155),width=max(1,round(width*.08)))
        else:
            trunk=(77,83,62,225) if mode=="day" else (61,68,72,225)
            leaves=(83,112,76,222) if mode=="day" else (65,86,81,225)
            d.polygon([(x(0),h),(x(.70),h),(x(.37),h*.46),(x(.56),h*.13),(x(0),h*.05)],fill=trunk)
            for t,z in ((.08,.85),(.15,.95),(.24,.72),(.89,.55),(.96,.95)):
                a,b=sorted((x(-.18),x(z)))
                d.ellipse((a,h*(t-.055),b,h*(t+.045)),fill=leaves)
    # Restrict blurred pixels to the same protected edge strips.
    layer=layer.filter(ImageFilter.GaussianBlur(max(.7,min(w,h)*.004)))
    result=image.convert("RGBA")
    for side,space in ((-1,left),(1,right)):
        limit=int(space)
        if limit<=0:
            continue
        box=(0,0,limit,h) if side==-1 else (w-limit,0,w,h)
        result.alpha_composite(layer.crop(box),(box[0],0))
    return result.convert("RGB")
