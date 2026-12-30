"""Perspective-aware architectural primitives for the original cartoon sets."""
from __future__ import annotations


def tint(a,b,t):
    a=tuple(int(a[i:i+2],16) for i in (1,3,5))
    b=tuple(int(b[i:i+2],16) for i in (1,3,5))
    return "#"+"".join(f"{round(x+(y-x)*t):02x}" for x,y in zip(a,b))


def building_geometry(left,top,right,base,depth):
    """A front, a side and a roof share exactly the same vertices."""
    rise=depth*.42
    return {
        "front":((left,top),(right,top),(right,base),(left,base)),
        "side":((right,top),(right+depth,top-rise),(right+depth,base-rise),(right,base)),
        "roof":((left,top),(left+depth,top-rise),(right+depth,top-rise),(right,top)),
    }


def facade(draw,left,top,right,base,depth,color,mode,style="stone"):
    geo=building_geometry(left,top,right,base,depth)
    bw=right-left; bh=base-top
    sw=max(1,round(bw*.012))
    dark=tint(color,"#35495a",.40)
    side=tint(color,"#35495a",.25)
    roof=tint(color,"#f4e8cf",.32)
    trim=tint(color,"#f0e4d0",.40)
    if mode=="night":
        roof=tint(roof,"#344660",.30)
        trim=tint(trim,"#344660",.22)
    draw.polygon(geo["side"],fill=side)
    draw.polygon(geo["roof"],fill=roof)
    draw.rectangle((left,top,right,base),fill=color)
    # Vertical structural piers and cornice divide the facade into readable floors.
    draw.rectangle((left,top,left+bw*.04,base),fill=tint(color,dark,.36))
    draw.rectangle((right-bw*.04,top,right,base),fill=tint(color,trim,.23))
    draw.line((left,top,right,top),fill=trim,width=sw*2)
    draw.line((right,top,right+depth,top-depth*.42),fill=trim,width=sw)
    ground=base-bh*.20
    usable=ground-top-bh*.08
    floors=max(2,min(8,round(bh/max(1,bw*.34))))
    cols=3 if bw>=bh*.42 else 2
    col=bw*.88/cols; row=usable/floors
    for k in range(floors):
        yy=top+bh*.055+k*row
        if style!="glass":
            draw.line((left+bw*.04,yy+row*.88,right-bw*.04,yy+row*.88),
                      fill=tint(color,dark,.19),width=sw)
        for j in range(cols):
            xx=left+bw*.06+col*j
            x0=xx+col*.16; x1=xx+col*.82
            y0=yy+row*.10; y1=yy+row*.74
            draw.rectangle((x0-sw,y0-sw,x1+sw,y1+sw),fill=dark)
            lit=mode=="night" and (k+2*j)%4!=0
            pane="#eecb89" if lit else "#789aa9" if mode=="day" else "#657b93"
            draw.rectangle((x0,y0,x1,y1),fill=pane)
            if style=="glass":
                draw.polygon([(x0,y0),(x0+col*.30,y0),(x0,y0+row*.48)],
                             fill=tint(pane,"#e0eced",.35))
            else:
                draw.line((x0,(y0+y1)/2,x1,(y0+y1)/2),fill=trim,width=sw)
                draw.line(((x0+x1)/2,y0,(x0+x1)/2,y1),fill=trim,width=sw)
                draw.rectangle((x0-sw,y1,x1+sw,y1+sw*2),fill=trim)
        if depth>=sw*5:
            xx=right+depth*.20; yy2=yy-depth*.13
            draw.polygon([(xx,yy2),(xx+depth*.40,yy2-depth*.16),
                          (xx+depth*.40,yy2+row*.58-depth*.16),(xx,yy2+row*.58)],
                         fill="#b8a57e" if mode=="night" and k%2==0 else tint(side,"#324c64",.38))
    # Recessed ground-level doors and shop windows, not a solid base strip.
    draw.rectangle((left+bw*.035,ground,right-bw*.035,base),fill=tint(color,dark,.29))
    draw.rectangle((left+bw*.03,ground,right-bw*.03,ground+bh*.014),fill=trim)
    door_l=left+bw*.43; door_r=left+bw*.60
    draw.rectangle((door_l,ground+bh*.034,door_r,base),fill=dark)
    draw.rectangle((door_l+sw*2,ground+bh*.045,door_r-sw*2,base-bh*.055),
                   fill="#cfba8f" if mode=="night" else "#8daeb4")
    for x0,x1 in ((left+bw*.09,left+bw*.36),(left+bw*.67,right-bw*.09)):
        draw.rectangle((x0,ground+bh*.042,x1,base-bh*.037),fill=dark)
        draw.rectangle((x0+sw,ground+bh*.050,x1-sw,base-bh*.048),
                       fill="#d9c391" if mode=="night" else "#94b2b8")
        draw.line(((x0+x1)/2,ground+bh*.050,(x0+x1)/2,base-bh*.048),fill=trim,width=sw)
    draw.line((left,base-1,right,base-1),fill=dark,width=sw)
    return geo
