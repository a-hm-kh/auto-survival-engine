"""Dimensional coastal scenery and story-specific architectural landmarks."""
from __future__ import annotations

import math

from .cartoon_architecture import tint


def _curve(draw,points,color,width):
    draw.line(points,fill=color,width=max(1,round(width)),joint="curve")


def seaside(draw,w,h,ground,mode,words):
    u=min(w,h)
    horizon=min(h*.40,ground-h*.07)
    sea="#78acba" if mode=="day" else "#7b8fa3" if mode=="dusk" else "#3b526b"
    shallow=tint(sea,"#c3d9cf",.42)
    for j in range(20):
        t=j/20; y=horizon+(ground-horizon)*t
        draw.rectangle((0,y,w,horizon+(ground-horizon)*(j+1)/20+1),
                       fill=tint(sea,shallow,t*.82))
    # A rocky headland rises directly from the distant waterline.
    cliffs=[(0,horizon),(0,horizon-h*.10),(w*.06,horizon-h*.12),
            (w*.13,horizon-h*.075),(w*.23,horizon-h*.09),(w*.31,horizon-h*.025),
            (w*.35,horizon),(0,horizon)]
    rock="#9baeb0" if mode=="day" else "#7c8496"
    draw.polygon(cliffs,fill=rock)
    draw.polygon([(0,horizon-h*.05),(w*.13,horizon-h*.035),(w*.23,horizon-h*.055),
                  (w*.31,horizon),(0,horizon)],fill=tint(rock,"#526e75",.24))
    for x,t,length in ((.12,.12,.15),(.44,.18,.23),(.74,.27,.14),(.27,.42,.24),
                       (.58,.52,.32),(.06,.68,.22),(.42,.82,.20),(.78,.92,.16)):
        yy=horizon+(ground-horizon)*t
        pts=[(w*(x+length*j/20),yy+math.sin(j/20*math.pi)*u*.004*(1+t)) for j in range(21)]
        _curve(draw,pts,tint(sea,"#e4ece3",.50+t*.22),u*(.002+t*.003))
    # Meandering foam bands and damp sand form separate layers.
    shore=[(w*i/60,ground+math.sin(i/60*math.tau*1.2)*h*.013) for i in range(61)]
    sand="#d9be98" if mode=="day" else "#b9a28f"
    draw.polygon(shore+[(w,h),(0,h)],fill=sand)
    for off,col,width in ((h*.017,tint(sand,"#9d8d7a",.22),u*.012),
                          (0,"#e9e7d1",u*.010),(-h*.012,tint(sea,"#f4f1d9",.58),u*.003)):
        _curve(draw,[(x,y+off) for x,y in shore],col,width)
    for i in range(15):
        x=w*((i*37)%101)/100; t=.14+((i*29)%77)/100
        y=ground+(h-ground)*t
        r=u*(.003+.006*t)
        draw.ellipse((x-r,y-r*.34,x+r,y+r*.34),fill=tint(sand,"#967e67",.29))
    if any(x in words for x in ("harbor","harbour","port","dock","quay")):
        # A stone quay, piling tops and planks anchor the working harbor.
        y=ground-h*.095
        draw.polygon([(0,y),(w*.44,y),(w*.50,y+h*.037),(0,y+h*.037)],
                     fill="#b09a80")
        draw.polygon([(0,y+h*.037),(w*.50,y+h*.037),(w*.50,ground),(0,ground)],
                     fill="#8f8b80")
        for j in range(7):
            x=w*(.025+j*.065)
            draw.rectangle((x,y-h*.012,x+u*.012,y+h*.055),fill="#76675a")
            draw.ellipse((x,y-h*.017,x+u*.012,y-h*.008),fill="#b09b81")
        for j in range(4):
            yy=y+h*.045+j*h*.013
            draw.line((0,yy,w*.49,yy),fill="#a6a095",width=max(1,round(u*.002)))


def _arch(draw,cx,top,width,height,color):
    """A stone arch is an opening silhouette with a rounded crown."""
    left=cx-width/2; right=cx+width/2; r=width/2
    pts=[(left,top+height),(left,top+r)]
    pts.extend((cx+r*math.cos(math.pi+i*math.pi/24),top+r+r*math.sin(math.pi+i*math.pi/24)) for i in range(25))
    pts.extend([(right,top+height)])
    draw.polygon(pts,fill=color)


def castle(draw,w,h,ground,mode):
    u=min(w,h); cx=w*.5
    l=cx-u*.34; r=cx+u*.34; top=ground-h*.26
    base=ground; sw=max(1,round(u*.004))
    stone="#c7b397" if mode=="day" else "#a49b9d"
    dark=tint(stone,"#5b5b62",.42); lit=tint(stone,"#f2debb",.42)
    depth=u*.075
    draw.polygon([(l,base),(r,base),(r+depth,base-depth*.34),(l+depth,base-depth*.34)],
                 fill=tint(stone,dark,.24))
    draw.polygon([(r,top),(r+depth,top-depth*.34),(r+depth,base-depth*.34),(r,base)],fill=dark)
    draw.rectangle((l,top,r,base),fill=stone)
    draw.rectangle((l,top,r,top+u*.023),fill=lit)
    # The wall parapet uses alternating stone crenellations.
    for i in range(9):
        x=l+(r-l)*i/9
        draw.rectangle((x,top-u*.038,x+(r-l)/9*.56,top),fill=stone)
        draw.line((x,top-u*.038,x+(r-l)/9*.56,top-u*.038),fill=lit,width=sw)
    for j in range(9):
        yy=top+(base-top)*(j+1)/10
        draw.line((l,yy,r,yy),fill=tint(stone,dark,.22),width=sw)
        for k in range(8):
            x=l+(k+(j%2)*.5)*(r-l)/8
            if l<x<r:
                draw.line((x,yy-(base-top)/10,x,yy),fill=tint(stone,dark,.16),width=sw)
    for side in (-1,1):
        x=cx+side*u*.28; a=x-u*.085; b=x+u*.085; tt=top-h*.10
        draw.polygon([(b,tt),(b+depth*.65,tt-depth*.24),(b+depth*.65,base-depth*.24),(b,base)],
                     fill=dark)
        draw.rectangle((a,tt,b,base),fill=tint(stone,lit,.16))
        draw.rectangle((b-u*.03,tt,b,base),fill=tint(stone,dark,.30))
        draw.rectangle((a-u*.008,tt,b+u*.008,tt+u*.022),fill=lit)
        for i in range(4):
            xx=a+(b-a)*i/4
            draw.rectangle((xx,tt-u*.046,xx+(b-a)*.16,tt),fill=stone)
        for yy in (tt+h*.055,tt+h*.15):
            _arch(draw,x,yy,u*.035,h*.055,dark)
            draw.line((x,yy+u*.023,x,yy+h*.050),fill=lit,width=sw)
        for k in range(5):
            yy=tt+(base-tt)*(k+1)/6
            draw.line((a,yy,b,yy),fill=tint(stone,dark,.15),width=sw)
    gate_w=u*.155; gate_top=base-h*.135
    _arch(draw,cx,gate_top-u*.012,gate_w+u*.025,h*.135+u*.012,lit)
    _arch(draw,cx,gate_top,gate_w,h*.135,dark)
    for i in range(5):
        x=cx-gate_w*.36+i*gate_w*.18
        draw.line((x,gate_top+gate_w*.42,x,base),fill=tint(dark,"#aa8b6d",.34),width=sw)
    for x in (cx-u*.15,cx+u*.15):
        _arch(draw,x,top+h*.065,u*.036,h*.062,dark)


def eiffel(draw,w,h,ground,mode):
    u=min(w,h); cx=w*.5; base=ground; top=max(h*.07,ground-h*.53)
    ht=base-top; foot=u*.24
    iron="#8a715d" if mode=="day" else "#837a80"
    shade=tint(iron,"#494f59",.38); light=tint(iron,"#e4c69c",.32)
    # Piecewise tapered open-lattice legs. The arch is empty sky, not a filled triangle.
    levels=(0,.13,.30,.48,.65,.82,1)
    half=(1,.76,.48,.29,.16,.075,.025)
    for sign in (-1,1):
        pts=[(cx+sign*foot*half[i],base-ht*t) for i,t in enumerate(levels)]
        for i,(a,b) in enumerate(zip(pts,pts[1:])):
            width=u*(.020-.0022*i)
            _curve(draw,[a,b],shade,width*1.25)
            _curve(draw,[(a[0]-sign*width*.13,a[1]),(b[0]-sign*width*.13,b[1])],iron,width)
        # Continuous inner leg rail, joined by visible cross-lattice.
        inner=[(cx+sign*foot*k*.66,base-ht*t) for k,t in zip(half,levels)]
        _curve(draw,inner,iron,u*.010)
        for i in range(len(pts)-1):
            _curve(draw,[pts[i],inner[i+1]],light,u*.005)
            _curve(draw,[inner[i],pts[i+1]],light,u*.005)
    for t,k in ((.13,.82),(.30,.53),(.48,.32),(.66,.19),(.82,.10)):
        y=base-ht*t; x=foot*k
        draw.rectangle((cx-x,y-u*.009,cx+x,y+u*.009),fill=shade)
        draw.line((cx-x,y-u*.009,cx+x,y-u*.009),fill=light,width=max(1,round(u*.003)))
    # Lower elliptical arch and high observation deck.
    pts=[]
    for i in range(41):
        t=i/40; x=cx+foot*.78*(2*t-1)
        y=base-ht*.14*math.sin(t*math.pi)
        pts.append((x,y))
    _curve(draw,pts,iron,u*.013)
    draw.rectangle((cx-u*.027,top-u*.015,cx+u*.027,top+u*.016),fill=shade)
    _curve(draw,[(cx,top),(cx,top-h*.035)],shade,u*.006)


def bridge(draw,w,h,ground,mode):
    u=min(w,h); deck=ground-h*.16; base=ground
    stone="#b4a28c" if mode=="day" else "#95929a"
    shade=tint(stone,"#58616b",.42)
    # Abutments at both banks connect the road deck to land.
    for a,b in ((0,.13),(.87,1)):
        l=w*a; r=w*b
        draw.polygon([(l,deck-u*.008),(r,deck-u*.008),(r,base+h*.023),
                      (l,base+h*.023)],fill=tint(stone,"#908576",.28))
        for k in range(4):
            yy=deck+(base-deck)*(k+1)/5
            draw.line((l,yy,r,yy),fill=tint(stone,shade,.23),width=max(1,round(u*.003)))
    draw.polygon([(w*.04,deck),(w*.94,deck),(w*.98,deck+u*.04),(w*.08,deck+u*.04)],fill=tint(stone,"#e4d3b5",.35))
    draw.rectangle((w*.08,deck+u*.04,w*.98,deck+u*.065),fill=shade)
    for cx in (.25,.50,.75):
        x=w*cx; r=w*.108
        # Arches are curved structural bands above an open passage.
        pts=[(x+r*math.cos(math.pi+i*math.pi/36),base-u*.014+(base-deck-u*.075)*math.sin(math.pi+i*math.pi/36)) for i in range(37)]
        _curve(draw,pts,shade,u*.038)
        _curve(draw,pts,stone,u*.026)
    for x in (.13,.375,.625,.87):
        px=w*x
        draw.rectangle((px-u*.025,deck+u*.055,px+u*.025,base),fill=stone)
        draw.rectangle((px+u*.012,deck+u*.055,px+u*.025,base),fill=shade)
    for x in range(1,12):
        px=w*(.08+x*.075)
        draw.rectangle((px-u*.004,deck-u*.035,px+u*.004,deck+u*.004),fill=shade)
    _curve(draw,[(w*.08,deck-u*.034),(w*.98,deck-u*.034)],shade,u*.007)


def ship(draw,w,h,ground,mode,words):
    u=min(w,h); cx=w*.58; y=ground-h*.085
    size=u*.42; dark="#695345"; wood="#a67955"; pale="#e7dec5"
    if mode!="day":
        dark=tint(dark,"#4f5d75",.30); wood=tint(wood,"#5c6a7f",.24); pale=tint(pale,"#9da6b3",.28)
    draw.polygon([(cx-size*.50,y),(cx+size*.54,y-size*.035),(cx+size*.37,y+size*.13),
                  (cx-size*.34,y+size*.13)],fill=dark)
    draw.polygon([(cx-size*.50,y),(cx+size*.54,y-size*.035),(cx+size*.45,y+size*.055),
                  (cx-size*.41,y+size*.065)],fill=wood)
    _curve(draw,[(cx-size*.46,y+size*.045),(cx+size*.45,y+size*.030)],pale,u*.005)
    for j in range(4):
        x=cx-size*.27+j*size*.16; r=u*.009
        draw.ellipse((x-r,y+size*.05-r,x+r,y+size*.05+r),fill=dark)
    modern=any(x in words for x in ("modern","motorboat","ferry","cargo ship"))
    if modern:
        draw.rounded_rectangle((cx-size*.25,y-size*.18,cx+size*.23,y-size*.015),
                               radius=max(1,round(u*.008)),fill=pale,outline=dark,width=max(1,round(u*.003)))
        for j in range(3):
            x=cx-size*.18+j*size*.15
            draw.rectangle((x,y-size*.135,x+size*.10,y-size*.075),fill="#7597a6")
        draw.rectangle((cx+size*.08,y-size*.26,cx+size*.14,y-size*.18),fill=dark)
    else:
        for x,z in ((cx-size*.20,size*.57),(cx+size*.13,size*.80)):
            _curve(draw,[(x,y),(x,y-z)],dark,u*.007)
            _curve(draw,[(x-size*.18,y-z*.77),(x+size*.19,y-z*.77)],dark,u*.006)
            draw.polygon([(x+size*.02,y-z*.94),(x+size*.02,y-z*.12),(x+size*.32,y-z*.22)],
                         fill=pale)
            draw.polygon([(x-size*.02,y-z*.77),(x-size*.02,y-z*.12),(x-size*.30,y-z*.24)],
                         fill=tint(pale,"#a9a492",.23))
            _curve(draw,[(x,y-z),(cx-size*.49,y)],dark,u*.003)
    # Reflections remain attached to the hull in the water.
    for j in range(4):
        yy=y+size*.17+j*size*.034
        _curve(draw,[(cx-size*.34+j*size*.055,yy),(cx+size*.34-j*size*.055,yy)],
               "#b9c8c7",u*.002)


def lighthouse(draw,w,h,ground,mode):
    u=min(w,h); x=w*.22; base=ground+h*.027; ht=h*.23
    light="#ded7c4" if mode=="day" else "#b5b7bd"; red="#b87862"
    # A rocky outcrop crosses the actual shoreline and carries the foundation.
    # The tower's feet end on solid ground rather than in open water.
    rock="#a79b8a" if mode=="day" else "#7f8189"
    draw.polygon([(x-u*.17,base+h*.025),(x-u*.15,base-h*.034),
                  (x-u*.092,base-h*.063),(x+u*.025,base-h*.045),
                  (x+u*.10,base-h*.020),(x+u*.17,base+h*.023)],
                 fill=rock)
    draw.polygon([(x-u*.16,base+h*.025),(x-u*.05,base-h*.012),
                  (x+u*.17,base+h*.023),(x+u*.06,base+h*.039)],
                 fill=tint(rock,"#5a626a",.23))
    draw.polygon([(x-u*.083,base-u*.020),(x+u*.083,base-u*.020),
                  (x+u*.102,base+u*.012),(x-u*.102,base+u*.012)],
                 fill=tint(rock,light,.28))
    draw.polygon([(x-u*.063,base),(x-u*.040,base-ht),(x+u*.040,base-ht),(x+u*.063,base)],
                 fill=light)
    draw.polygon([(x+u*.02,base),(x+u*.018,base-ht),(x+u*.04,base-ht),(x+u*.063,base)],
                 fill=tint(light,"#68757f",.27))
    for t in (.32,.65):
        y=base-ht*t
        draw.rectangle((x-u*.047,y-u*.017,x+u*.047,y+u*.019),fill=red)
    y=base-ht
    draw.rectangle((x-u*.061,y-u*.032,x+u*.061,y),fill="#606e73")
    draw.rectangle((x-u*.041,y-u*.084,x+u*.041,y-u*.032),
                   fill="#f3daa1" if mode!="day" else "#9dbac1")
    draw.polygon([(x-u*.063,y-u*.084),(x,y-u*.125),(x+u*.063,y-u*.084)],fill=red)
    draw.rounded_rectangle((x-u*.015,base-u*.055,x+u*.015,base),
                           radius=max(1,round(u*.011)),fill="#6e6a62")
    return x,base


def draw_landmark(draw,w,h,ground,words,mode="day",kind="outdoor"):
    words=words.lower()
    if "eiffel" in words:
        eiffel(draw,w,h,ground,mode)
    elif "castle" in words or "fortress" in words:
        castle(draw,w,h,ground,mode)
    elif "bridge" in words:
        bridge(draw,w,h,ground,mode)
    elif kind=="coast" and "lighthouse" in words:
        lighthouse(draw,w,h,ground,mode)
    if kind=="coast" and any(x in words for x in ("ship","sailing","boat","ferry")):
        ship(draw,w,h,ground,mode,words)
