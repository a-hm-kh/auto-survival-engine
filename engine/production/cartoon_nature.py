"""Original natural set artwork with deterministic depth and vegetation."""
from __future__ import annotations

import hashlib
import math
import random

from .cartoon_architecture import tint
from .cartoon_volume import paint_polygon, paint_ellipse, paint_plane


def _rng(words):
    return random.Random(int.from_bytes(hashlib.sha256(words.encode("utf8")).digest()[:8],"big"))


def _ridge(draw,w,y,amplitude,color,phase):
    pts=[]
    for i in range(65):
        t=i/64
        yy=y+amplitude*(.58*math.sin(t*math.tau*1.4+phase)+.28*math.sin(t*math.tau*3.1+phase*.7))
        pts.append((w*t,yy))
    draw.polygon(pts+[(w,y+amplitude*3),(0,y+amplitude*3)],fill=color)


def _mountain_range(draw,w,h,base,mode,snow):
    far="#9aadb5" if mode=="day" else "#81839e"
    near="#788d95" if mode=="day" else "#666f87"
    light="#bfc9c9" if mode=="day" else "#adabb9"
    for ridge,col,scale,shift in (((.03,.20,.38,.57,.73,.93),far,.64,-.03),
                                  ((-.10,.16,.35,.56,.78,1.04),near,1,.02)):
        points=[(-w*.10,base)]
        peaks=[]
        for i,x in enumerate(ridge):
            height=h*(.17+.06*((i*7)%4))*scale
            peak=(w*x,base-height)
            peaks.append(peak)
            points.extend([(w*(x-.10),base-height*.28),peak,
                           (w*(x+.08),base-height*.36)])
        points.extend([(w*1.1,base),(w*1.1,base+h*.08),(-w*.1,base+h*.08)])
        draw.polygon(points,fill=col)
        for x,y in peaks:
            drop=(base-y)*.55
            draw.polygon([(x,y),(x+w*.08,y+drop),(x+w*.025,y+drop*.81),
                          (x+w*.01,y+drop*.40)],fill=tint(col,"#40565d",.19))
            if snow:
                d=(base-y)*.30
                draw.polygon([(x,y),(x+w*.037,y+d),(x+w*.012,y+d*.74),
                              (x-w*.005,y+d*.92),(x-w*.027,y+d*.67)],fill=light)


def _tree(draw,cx,base,size,mode,conifer=False,variant=0,season="green",surface=None):
    """The trunk, branches, canopy and ground share an anchor."""
    if season=="winter":
        base_leaf="#708d94"; light="#b5cbca"; dark="#587477"
    elif season=="autumn":
        base_leaf="#b18857"; light="#d0aa66"; dark="#916b4d"
    else:
        base_leaf="#6e9774"; light="#93b38b"; dark="#4d795f"
    if mode!="day":
        base_leaf=tint(base_leaf,"#41586a",.35); light=tint(light,"#526375",.30)
        dark=tint(dark,"#3b4f64",.32)
    trunk="#7f6a54" if mode=="day" else "#625d60"
    def foliage(box,color):
        if surface is not None and size>18:
            paint_ellipse(surface,box,color,"foliage",-1,mode)
        else:
            draw.ellipse(box,fill=color)
    draw.ellipse((cx-size*.25,base-size*.035,cx+size*.34,base+size*.045),
                 fill=tint(dark,"#9eab91",.45))
    trunk_pts=[(cx-size*.035,base),(cx-size*.021,base-size*.68),
               (cx+size*.028,base-size*.70),(cx+size*.05,base)]
    if surface is not None:
        paint_polygon(surface,trunk_pts,trunk,"wood",-1,mode)
    else:
        draw.polygon(trunk_pts,fill=trunk)
    draw.line((cx+size*.015,base-size*.05,cx+size*.009,base-size*.57),
              fill=tint(trunk,"#c1ad8c",.29),width=max(1,round(size*.018)))
    if conifer:
        for i in range(4):
            top=base-size*(1-.17*i); half=size*(.17+.045*i)
            bottom=top+size*.41
            points=[(cx,top),(cx-half*.55,top+size*.20),(cx-half, bottom-size*.055),
                    (cx-half*.36,bottom-size*.035),(cx-half*.55,bottom),
                    (cx+half*.60,bottom),(cx+half*.35,bottom-size*.045),
                    (cx+half,bottom-size*.055),(cx+half*.55,top+size*.20)]
            if surface is not None:
                paint_polygon(surface,points,dark if i%2 else base_leaf,"foliage",-1,mode)
            else:
                draw.polygon(points,fill=dark if i%2 else base_leaf)
            draw.polygon([(cx,top+size*.025),(cx-half*.48,top+size*.20),
                          (cx-half*.11,bottom-size*.10),(cx+half*.10,top+size*.13)],
                         fill=tint(base_leaf,light,.30))
            if season=="winter":
                draw.polygon([(cx,top+size*.035),(cx-half*.57,top+size*.21),
                              (cx+half*.08,top+size*.16),(cx+half*.48,top+size*.22)],
                             fill="#dbe4e1")
        return
    for side in (-1,1):
        draw.line((cx,base-size*.40,cx+side*size*.17,base-size*.69),
                  fill=trunk,width=max(1,round(size*.043)),joint="curve")
    # Scalloped but irregular silhouette, with separate lower and upper masses.
    cy=base-size*.72
    lobes=((- .16,.03,.16),(.13,.04,.16),(-.06,-.11,.18),(.12,-.11,.13),(0,.11,.18))
    for ox,oy,r in lobes:
        xx=cx+size*ox; yy=cy+size*oy; rr=size*r
        foliage((xx-rr,yy-rr,xx+rr,yy+rr),dark)
    for i,(ox,oy,r) in enumerate(lobes[:4]):
        xx=cx+size*(ox-.018); yy=cy+size*(oy-.035); rr=size*r*.88
        foliage((xx-rr,yy-rr,xx+rr,yy+rr),base_leaf if i%2 else tint(base_leaf,light,.20))
    for ox,oy,r in ((-.12,-.14,.11),(.035,-.21,.10),(.15,-.07,.075)):
        xx=cx+size*ox; yy=cy+size*oy; rr=size*r
        foliage((xx-rr,yy-rr*.67,xx+rr,yy+rr*.67),tint(base_leaf,light,.32))
    if season=="autumn":
        for ox,oy in ((-.11,.05),(.06,-.07),(.15,.08),(-.18,-.03)):
            r=size*.018; xx=cx+size*ox; yy=cy+size*oy
            draw.ellipse((xx-r,yy-r,xx+r,yy+r),fill="#d5ad6a")


def landscape(draw,w,h,ground,words,mode,surface=None):
    u=min(w,h); rng=_rng(words)
    desert=any(x in words for x in ("desert","dune","arid","sahara"))
    winter=any(x in words for x in ("winter","snow","snowy","frozen","alpine"))
    autumn=any(x in words for x in ("autumn","fall foliage"))
    forest=any(x in words for x in ("forest","woodland","mountain","alpine","woods"))
    season="winter" if winter else "autumn" if autumn else "green"
    if desert:
        cols=("#d7bd96","#c8a476","#d5b17f","#b58f67")
    elif winter:
        cols=("#bacbcf","#a5babf","#d9e1de","#b9ccce")
    elif autumn:
        cols=("#c6b591","#9da68a","#c3b082","#a59873")
    else:
        cols=("#b1c5a9","#8eae91","#a3bb8a","#7e9e72")
    if mode!="day":
        cols=tuple(tint(c,"#5f7180",.33 if mode=="night" else .17) for c in cols)
    if forest or winter:
        _mountain_range(draw,w,h,ground*.94,mode,winter or "mountain" in words)
    _ridge(draw,w,ground*.78,h*.043,cols[0],.4)
    _ridge(draw,w,ground*.92,h*.048,cols[1],2.7)
    draw.rectangle((0,ground,w,h),fill=cols[2])
    _ridge(draw,w,ground+(h-ground)*.41,(h-ground)*.14,cols[3],1.4)
    # Ground gradients and broad color fields preserve a clear focal zone.
    if surface is not None:
        from PIL import Image
        band=Image.new("RGB",(1,128))
        band.putdata([tuple(int(tint(cols[2],cols[3],.22+.55*i/127)[k:k+2],16)
                            for k in (1,3,5)) for i in range(128)])
        g=max(0,round(ground))
        if g<h:
            surface.paste(band.resize((w,h-g),Image.Resampling.BILINEAR),(0,g))
    else:
        for i in range(8):
            t=i/8
            yy=ground+(h-ground)*t
            draw.rectangle((0,yy,w,yy+max(1,(h-ground)/8+1)),
                           fill=tint(cols[2],cols[3],.22+t*.55))
    if any(x in words for x in ("park","path","trail","garden","forest","village")) and not desert:
        pts_l=[]; pts_r=[]
        for i in range(31):
            t=i/30; yy=ground+(h-ground)*t
            mid=w*(.51+.10*math.sin(t*math.pi)-.07*t)
            half=w*(.022+.35*t**1.45)
            pts_l.append((mid-half,yy)); pts_r.append((mid+half,yy))
        path="#c9b99a" if not winter else "#bfc9c8"
        if mode!="day": path=tint(path,"#687888",.28)
        path_pts=pts_l+list(reversed(pts_r))
        if surface is not None:
            paint_plane(surface,path_pts,path,-1,mode)
        else:
            draw.polygon(path_pts,fill=path)
        draw.line(pts_l,fill=tint(path,"#827a66",.26),width=max(1,w//300),joint="curve")
        draw.line(pts_r,fill=tint(path,"#e6d9be",.35),width=max(1,w//300),joint="curve")
        for i in range(7):
            t=.17+i*.11; yy=ground+(h-ground)*t
            mid=w*(.51+.10*math.sin(t*math.pi)-.07*t)
            xx=mid+(-1)**i*w*.10*t; rr=u*(.005+.004*t)
            draw.ellipse((xx-rr,yy-rr*.4,xx+rr,yy+rr*.4),fill=tint(path,"#948976",.30))
    if desert:
        for i in range(3):
            y=ground+(h-ground)*(.20+i*.23)
            pts=[(w*x/40,y+math.sin(x/40*math.pi*1.7+i)*h*.018) for x in range(41)]
            draw.line(pts,fill=tint(cols[2],"#8f765f",.20),width=max(1,round(u*.003)),joint="curve")
        for x,t in ((.08,.33),(.87,.58),(.94,.19)):
            cx=w*x; base=ground+(h-ground)*t; z=u*(.08+.05*t)
            color="#85916c" if mode=="day" else "#637a72"
            draw.rounded_rectangle((cx-z*.09,base-z,cx+z*.09,base),radius=max(1,round(z*.08)),fill=color)
            draw.line((cx,base-z*.37,cx-z*.26,base-z*.37,cx-z*.26,base-z*.70),
                      fill=color,width=max(1,round(z*.13)),joint="curve")
            draw.line((cx,base-z*.50,cx+z*.27,base-z*.50,cx+z*.27,base-z*.78),
                      fill=color,width=max(1,round(z*.13)),joint="curve")
        return
    # Distant treeline, then larger individual silhouettes on the scene edges.
    for x in (.025,.10,.18,.26,.74,.82,.90,.975):
        base=ground+(h-ground)*rng.uniform(.015,.10)
        size=u*rng.uniform(.075,.14)
        _tree(draw,w*x,base,size,mode,forest,season=season,surface=surface)
    for x,t,scale in ((.04,.30,.34),(.18,.14,.22),(.86,.19,.28),(.98,.39,.42)):
        _tree(draw,w*x,ground+(h-ground)*t,u*scale,mode,forest,season=season,surface=surface)
    for i in range(34):
        t=rng.uniform(.15,.97); y=ground+(h-ground)*t
        x=w*(rng.uniform(.01,.16) if i%2 else rng.uniform(.86,.99))
        size=u*(.006+.014*t)
        grass=tint(cols[3],"#476b5a",.29)
        draw.line((x-size,y-size*.8,x,y,x+size*.15,y-size*1.25,x,y),
                  fill=grass,width=max(1,round(u*.002)),joint="curve")
        if i%5==0 and not winter:
            r=size*.23
            draw.ellipse((x-r,y-size*1.12-r,x+r,y-size*1.12+r),
                         fill="#e5c281" if autumn else "#e1d4b0")
