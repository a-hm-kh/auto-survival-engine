"""Perspective-aware architectural primitives for the original cartoon sets."""
from __future__ import annotations
from .cartoon_volume import paint_plane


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


def facade(draw,left,top,right,base,depth,color,mode,style="stone",surface=None):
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
    if surface is not None:
        paint_plane(surface,geo["side"],side,1,mode)
        paint_plane(surface,geo["roof"],roof,-1,mode)
        paint_plane(surface,geo["front"],color,-1,mode)
    else:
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
            if surface is not None:
                paint_plane(surface,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)],pane,-1,mode,"glass")
            else:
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


def architecture_style(words):
    words=words.lower()
    if any(x in words for x in ("old town","historic town","medieval","historic street","old city")):
        return "historic"
    if any(x in words for x in ("residential","suburb","village","neighborhood","neighbourhood")):
        return "residential"
    if any(x in words for x in ("industrial","warehouse","factory district")):
        return "industrial"
    return "modern"


def pitched_roof(draw,left,top,right,depth,height,color):
    center=(left+right)/2
    peak=(center,top-height)
    back=(center+depth,top-height-depth*.35)
    draw.polygon([(left,top),peak,(right,top)],fill=tint(color,"#ead5bd",.16))
    draw.polygon([peak,back,(right+depth,top-depth*.35),(right,top)],
                 fill=tint(color,"#344454",.32))
    draw.line((left,top,peak[0],peak[1],right,top),fill=tint(color,"#ede3cd",.25),
              width=max(1,round((right-left)*.017)),joint="curve")
    for k in (.27,.52,.76):
        y=top-height*k
        x1=left+(center-left)*k; x2=right-(right-center)*k
        draw.line((x1,y,x2,y),fill=tint(color,"#4a4950",.24),
                  width=max(1,round((right-left)*.007)))


def historical_trim(draw,left,top,right,base,mode,color):
    bw=right-left; bh=base-top; sw=max(1,round(bw*.011))
    roof_color=tint("#986752","#3a4963",.36) if mode=="night" else "#986752"
    pitched_roof(draw,left,top,right,bw*.16,bw*.33,roof_color)
    stone=tint(color,"#e4d5b9",.32)
    for i in range(6):
        y=top+bh*i/6
        draw.rectangle((left,y,left+bw*.05,y+bh*.065),fill=stone)
        draw.rectangle((right-bw*.05,y,right,y+bh*.065),fill=stone)
    # Balcony projection and thin railings attach directly to the facade.
    y=top+bh*.51
    l=left+bw*.25; r=right-bw*.25
    draw.polygon([(l,y),(r,y),(r+bw*.04,y+bh*.02),(l-bw*.04,y+bh*.02)],fill=stone)
    rail=tint(color,"#4c4c4e",.58)
    draw.line((l,y-bh*.07,r,y-bh*.07),fill=rail,width=sw*2)
    for k in range(6):
        x=l+(r-l)*k/5
        draw.line((x,y-bh*.07,x,y),fill=rail,width=sw)


def street_furniture(draw,w,h,ground,mode,street_mode,style):
    """Small scale cues anchored to the curb, always behind actor layers."""
    u=min(w,h)
    dark="#51636a" if mode=="day" else "#344459"
    for x,depth in ((.10,.055),(.90,.085)):
        base=ground+(h-ground)*depth
        pole_height=u*(.19 if depth<.07 else .23)
        a=w*x; top=base-pole_height
        draw.ellipse((a-u*.026,base-u*.009,a+u*.036,base+u*.012),
                     fill="#a49f94" if mode=="day" else "#686e79")
        draw.line((a,base,a,top,a+u*.035,top-u*.018),fill=dark,
                  width=max(2,round(u*.008)),joint="curve")
        draw.rounded_rectangle((a+u*.015,top-u*.030,a+u*.061,top-u*.006),
                               radius=max(1,round(u*.007)),fill="#f3dca1" if mode!="day" else "#b5c5c4",
                               outline=dark,width=max(1,round(u*.003)))
        draw.rectangle((a-u*.012,base-u*.018,a+u*.012,base),fill=dark)
    if style in ("historic","residential") or street_mode=="plaza":
        # Low planter with foliage, not an object floating in front of people.
        # Keep the planter outside the projected road for every street layout.
        x=w*(.20 if street_mode=="road_right" else .83 if street_mode=="road_left" else .77)
        base=ground+(h-ground)*.13
        l=x-u*.06; r=x+u*.06
        draw.ellipse((l,base-u*.012,r+u*.025,base+u*.013),fill="#9b978c" if mode=="day" else "#686e79")
        draw.polygon([(l,base-u*.055),(r,base-u*.055),(r-u*.012,base),(l+u*.012,base)],
                     fill="#b99778" if mode=="day" else "#776f76")
        draw.ellipse((l,base-u*.066,r,base-u*.043),fill="#756f63")
        for ox,oy,rad in ((-.032,-.086,.034),(0,-.112,.045),(.035,-.085,.031)):
            cx=x+u*ox; cy=base+u*oy; z=u*rad
            draw.ellipse((cx-z,cy-z,cx+z,cy+z),fill="#72967e" if mode=="day" else "#4e716e")


def traditional_house(draw,left,top,right,base,depth,color,mode,historic=False,surface=None):
    """A low-rise house uses pitched roofs, masonry, shutters and real entrances."""
    geo=building_geometry(left,top,right,base,depth)
    bw=right-left; bh=base-top
    sw=max(1,round(bw*.012))
    shadow=tint(color,"#514f55",.31)
    trim=tint(color,"#f0dec5",.39)
    if surface is not None:
        paint_plane(surface,geo["side"],shadow,1,mode)
        paint_plane(surface,geo["front"],color,-1,mode)
    else:
        draw.polygon(geo["side"],fill=shadow)
        draw.rectangle((left,top,right,base),fill=color)
    roof_h=bw*(.31 if historic else .40)
    roof_col="#a37461" if mode=="day" else "#716779"
    pitched_roof(draw,left,top,right,depth,roof_h,roof_col)
    # Chimney rises from the roof plane rather than the skyline.
    x=left+bw*.70; y=top-roof_h*.55
    draw.rectangle((x-bw*.035,y-bw*.17,x+bw*.05,y+bw*.025),fill=shadow)
    draw.rectangle((x-bw*.045,y-bw*.18,x+bw*.06,y-bw*.14),fill=trim)
    floors=3 if historic else 2
    pane="#e6c58f" if mode=="night" else "#73919e"
    ground=base-bh*.36
    for k in range(floors-1):
        y=top+bh*.11+k*(ground-top)/max(1,floors-1)
        wh=min(bh*.18,bw*.23)
        for j in (.28,.70):
            x=left+bw*j; ww=bw*.16
            draw.rounded_rectangle((x-ww/2-sw,y-sw,x+ww/2+sw,y+wh+sw),
                                   radius=max(1,round(ww*.35)),fill=trim)
            draw.rounded_rectangle((x-ww/2,y,x+ww/2,y+wh),
                                   radius=max(1,round(ww*.30)),fill=shadow)
            draw.rectangle((x-ww*.36,y+wh*.17,x+ww*.36,y+wh*.88),fill=pane)
            draw.line((x,y+wh*.17,x,y+wh*.88),fill=trim,width=sw)
            draw.line((x-ww*.36,y+wh*.55,x+ww*.36,y+wh*.55),fill=trim,width=sw)
            for sign in (-1,1):
                cx=x+sign*ww*.69
                draw.rectangle((cx-ww*.13,y+wh*.10,cx+ww*.13,y+wh*.95),
                               fill=tint(color,"#536f68",.49))
            draw.rectangle((x-ww*.64,y+wh,x+ww*.64,y+wh+sw*2),fill=trim)
    # Door, stone arch, doorstep and side window.
    x=left+bw*.49; ww=bw*.19
    draw.rounded_rectangle((x-ww*.58,ground,x+ww*.58,base),
                           radius=max(2,round(ww*.47)),fill=trim)
    draw.rounded_rectangle((x-ww*.45,ground+sw*2,x+ww*.45,base),
                           radius=max(1,round(ww*.39)),fill=tint(color,"#594d44",.68))
    draw.ellipse((x+ww*.19-sw,base-bh*.11-sw,x+ww*.19+sw,base-bh*.11+sw),fill="#dbbf86")
    draw.rectangle((x-ww*.72,base-sw*2,x+ww*.72,base),fill=shadow)
    if historic:
        for k in range(8):
            y=top+k*bh/8
            draw.rectangle((left,y,left+bw*.04,y+bh*.07),fill=trim)
            draw.rectangle((right-bw*.04,y,right,y+bh*.07),fill=trim)
        y=ground-bh*.035
        draw.line((left+bw*.16,y,right-bw*.16,y),fill=shadow,width=sw*2)
    else:
        for k in range(6):
            y=top+bh*(.09+k*.14)
            draw.line((left+bw*.04,y,left+bw*.13,y),fill=tint(color,trim,.32),width=sw)
    draw.line((left,base-1,right,base-1),fill=shadow,width=sw)
    return geo
