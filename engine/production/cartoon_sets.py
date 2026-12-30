"""Original procedural background sets for the offline cartoon compositor."""
from __future__ import annotations

from PIL import ImageDraw
import re

from .cartoon_architecture import facade, architecture_style, historical_trim, pitched_roof, street_furniture


def mix(a,b,t):
    x=tuple(int(a[i:i+2],16) for i in (1,3,5))
    y=tuple(int(b[i:i+2],16) for i in (1,3,5))
    return "#"+"".join(f"{round(v+(q-v)*t):02x}" for v,q in zip(x,y))


def gradient(image,a,b):
    w,h=image.size
    draw=ImageDraw.Draw(image)
    for y in range(h):
        draw.line((0,y,w,y),fill=mix(a,b,y/max(1,h-1)))


def setting_kind(words):
    words=set(re.findall("[a-z]+",words.lower()))
    if words.intersection({"room","house","home","office","kitchen","restaurant",
                           "bedroom","shop","classroom","library","workshop","studio"}):
        return "indoor"
    if words.intersection({"coast","coastal","beach","seaside","ocean","harbor","harbour","port","shore"}):
        return "coast"
    if words.intersection({"city","street","urban","eiffel","downtown","town","skyline","village",
                           "suburb","residential","neighborhood","neighbourhood","warehouse","industrial"}):
        return "city"
    return "outdoor"


def sky_palette(words):
    if any(x in words for x in ("night","midnight","moonlit","after dark")):
        return ("#243651","#51647b","night")
    if any(x in words for x in ("sunset","dusk","evening","twilight")):
        return ("#8584a7","#f2bb8a","dusk")
    return ("#91b9d1","#e4e6d9","day")


def sky(draw,w,h,mode):
    r=min(w,h)*.044
    sx,sy=w*.84,h*.145
    if mode=="night":
        draw.ellipse((sx-r,sy-r,sx+r,sy+r),fill="#f3e7c2")
        draw.ellipse((sx-r*.1,sy-r*.94,sx+r*1.12,sy+r*.28),fill="#35475f")
        for x,y,z in ((.08,.09,.005),(.24,.18,.003),(.48,.08,.004),(.65,.23,.004),
                      (.34,.31,.003),(.94,.28,.003),(.12,.38,.003)):
            rr=max(1,min(w,h)*z)
            draw.ellipse((w*x-rr,h*y-rr,w*x+rr,h*y+rr),fill="#e1dfc7")
        return
    draw.ellipse((sx-r*1.20,sy-r*1.20,sx+r*1.20,sy+r*1.20),
                 fill="#eed8ac" if mode=="day" else "#eac08f")
    draw.ellipse((sx-r,sy-r,sx+r,sy+r),fill="#f8e2a2" if mode=="day" else "#f9d49e")
    cloud="#dbe5e4" if mode=="day" else "#d7b6b3"
    for x,y,scale in ((.16,.19,1),(.48,.12,.64),(.73,.32,.78)):
        a,b=w*x,h*y
        u=min(w,h)*.075*scale
        draw.ellipse((a-1.6*u,b-.18*u,a+1.6*u,b+.42*u),fill=cloud)
        draw.ellipse((a-.82*u,b-.57*u,a+.28*u,b+.36*u),fill=cloud)
        draw.ellipse((a-.06*u,b-.40*u,a+.94*u,b+.35*u),fill=cloud)


def room(image,floor,words,mode):
    w,h=image.size
    u=min(w,h)
    sw=max(1,round(u*.003))
    cool=any(x in words for x in ("office","classroom","library"))
    gradient(image,"#d1d9d3" if cool else "#ddc7ae","#f2e8d8")
    draw=ImageDraw.Draw(image)
    wall="#d1d9d3" if cool else "#ddc7ae"
    if mode=="night":
        wall=mix(wall,"#60718a",.40)
        gradient(image,wall,mix(wall,"#e3d8c4",.24))
        draw=ImageDraw.Draw(image)
    # Perspective side wall and ceiling; the seams meet at a common corner.
    corner=w*.91
    ceiling=floor*.10
    draw.polygon([(0,0),(w,0),(corner,ceiling),(0,ceiling)],fill=mix(wall,"#f9f3e8",.30))
    draw.polygon([(corner,ceiling),(w,0),(w,floor+(h-floor)*.20),(corner,floor)],
                 fill=mix(wall,"#8b8e8b",.24))
    draw.line((corner,ceiling,corner,floor),fill=mix(wall,"#9b8d7e",.24),
              width=max(1,round(u*.003)))
    def rect(x0,y0,x1,y1,fill,outline=None):
        draw.rectangle((w*x0,floor*y0,w*x1,floor*y1),fill=fill,outline=outline,width=sw)
    def rr(x0,y0,x1,y1,fill,outline=None,r=.012):
        draw.rounded_rectangle((w*x0,floor*y0,w*x1,floor*y1),
                               radius=max(1,round(u*r)),fill=fill,outline=outline,width=sw)
    # Wall skirting, converging floor seams and broad window light.
    floor_color="#ba9577" if not cool else "#b1a997"
    if mode=="night": floor_color=mix(floor_color,"#65748a",.35)
    draw.rectangle((0,floor,w,h),fill=floor_color)
    # Board-width expansion toward camera; alternate subtle material tones.
    seams=(-.7,-.20,.18,.53,.88,1.22,1.70)
    for k,(a,b) in enumerate(zip(seams,seams[1:])):
        xa=w*(.50+(a-.50)*.18); xb=w*(.50+(b-.50)*.18)
        draw.polygon([(xa,floor),(xb,floor),(w*b,h),(w*a,h)],
                     fill=mix(floor_color,"#e2c8a7" if k%2 else "#8e7767",.10))
        draw.line((xa,floor,w*a,h),fill=mix(floor_color,"#887262",.30),width=sw)
    for t in (.10,.23,.41,.66,.94):
        yy=floor+(h-floor)*t
        draw.line((0,yy,w,yy),fill=mix(floor_color,"#8b7464",.25),width=sw)
    if mode=="day":
        lit=ImageDraw.Draw(image,"RGBA")
        lit.polygon([(w*.08,floor),(w*.30,floor),(w*.68,h),(w*.25,h)],
                    fill=(255,227,177,37))
        lit.line((w*.19,floor,w*.47,h),fill=(116,97,79,30),width=sw*2)
    draw=ImageDraw.Draw(image)
    rect(0,.12,1,.145,"#c6af96" if not cool else "#b1beb4")
    rect(0,.982,1,1.015,"#8d7866")
    # Framed, recessed window with layered landscape and sill.
    rr(.046,.22,.394,.68,mix(wall,"#776e62",.22),None,.012)
    rr(.055,.23,.385,.66,"#f2eee3","#9e9a89",.008)
    rect(.073,.25,.367,.635,"#a9cad3" if mode=="day" else "#657a94")
    draw.polygon([(w*.073,floor*.52),(w*.14,floor*.40),(w*.225,floor*.54),
                  (w*.29,floor*.41),(w*.367,floor*.52),(w*.367,floor*.635),
                  (w*.073,floor*.635)],fill="#88a99a" if mode=="day" else "#576e70")
    rect(.214,.25,.225,.635,"#f2eee3")
    rect(.073,.432,.367,.445,"#f2eee3")
    rect(.047,.646,.393,.668,"#d0c6b5")
    draw.polygon([(w*.047,floor*.668),(w*.393,floor*.668),(w*.38,floor*.687),(w*.060,floor*.687)],
                 fill="#a99c89")
    # Glass reflection bands are clipped by the pane's proportions.
    glass=ImageDraw.Draw(image,"RGBA")
    glass.polygon([(w*.085,floor*.27),(w*.115,floor*.27),(w*.19,floor*.40),(w*.16,floor*.40)],
                  fill=(255,255,255,67))
    glass.polygon([(w*.237,floor*.465),(w*.255,floor*.465),(w*.34,floor*.61),(w*.32,floor*.61)],
                  fill=(255,255,255,48))
    draw=ImageDraw.Draw(image)
    if any(x in words for x in ("workshop","garage","factory","lab")):
        rr(.44,.25,.94,.71,"#bca98b","#8e806b")
        for iy in range(5):
            for ix in range(8):
                x=w*(.47+ix*.06); y=floor*(.29+iy*.084); r=u*.003
                draw.ellipse((x-r,y-r,x+r,y+r),fill="#948775")
        draw.line((w*.55,floor*.40,w*.55,floor*.60),fill="#7a6657",width=max(2,round(u*.015)))
        rect(.51,.37,.59,.42,"#65747a")
        draw.line((w*.69,floor*.37,w*.64,floor*.58),fill="#69777a",width=max(2,round(u*.013)))
        draw.arc((w*.65,floor*.31,w*.73,floor*.43),35,325,fill="#69777a",width=max(2,round(u*.012)))
        rect(.77,.44,.82,.59,"#b76f50"); rect(.785,.35,.805,.44,"#718085")
        draw.polygon([(w*.40,floor*.81),(w*.90,floor*.81),(w*.94,floor*.84),(w*.44,floor*.84)],
                     fill="#b6a184")
        rect(.44,.84,.94,.87,"#8e775d")
        for x in (.46,.89): rect(x,.87,x+.025,1,"#806b56")
        rect(.49,.88,.86,.895,"#786b5e")
        rr(.71,.86,.89,.985,"#a49580","#82735f")
        rect(.735,.91,.865,.925,"#746b61")
    elif any(x in words for x in ("office","study","library","classroom","school")):
        if "classroom" in words or "school" in words:
            rr(.43,.23,.95,.66,"#77918b","#6c756e")
            for y in (.33,.41,.49): rect(.50,y,.79,y+.008,"#d6e0d1")
            rect(.45,.66,.94,.68,"#a28b72")
        else:
            rr(.48,.24,.93,.59,"#c6c2ab","#958d79")
            colors=("#ad826b","#869c9b","#b1a075","#a1a1b2")
            for row,base in enumerate((.40,.57)):
                rect(.49,base,.92,base+.017,"#92836f")
                for i in range(7):
                    x=.51+i*.055
                    rect(x,base-.09-(i%3)*.016,x+.039,base,colors[(i+row)%len(colors)])
            draw.polygon([(w*.44,floor*.80),(w*.90,floor*.80),(w*.95,floor*.84),(w*.49,floor*.84)],
                         fill="#c1aa8b")
            rect(.49,.84,.95,.875,"#9d866f"); rect(.51,.875,.54,1,"#8c7965")
            rr(.76,.875,.92,.995,"#b1aa98","#938571")
            for y in (.91,.965): rect(.79,y,.88,y+.007,"#847b70")
            rr(.58,.65,.76,.80,"#627980","#50616c")
            rect(.595,.668,.745,.775,"#b7d4d7"); rect(.655,.80,.681,.82,"#718085")
            rect(.61,.685,.73,.696,"#e0e9df")
            for y in (.71,.73,.75): rect(.61,y,.70,y+.008,"#7e9ca3")
            # Office chair, pedestal and visible base remain connected.
            rr(.45,.88,.56,.955,"#7d9695","#6e7e7c",.015)
            rr(.43,.935,.59,.966,"#748c8c","#617a7a")
            rect(.50,.966,.52,.993,"#596d6f")
            rect(.46,.991,.57,1.003,"#697979")
    elif any(x in words for x in ("kitchen","restaurant")):
        for x in (.43,.61,.79):
            for y in (.56,.62,.68):
                rect(x,y,x+.16,y+.004,"#b1aea0")
        draw.polygon([(w*.42,floor*.70),(w*.92,floor*.70),(w*.97,floor*.735),(w*.42,floor*.735)],
                     fill="#d3c0a5")
        rect(.42,.735,.97,.76,"#a18d75")
        for x in (.43,.61,.79):
            rr(x,.74,x+.165,.99,"#b8b8a4","#979682")
            rect(x+.115,.80,x+.132,.82,"#8e8576")
        rr(.48,.28,.69,.52,"#c4c0aa","#a5a08c")
        rr(.72,.28,.94,.52,"#c4c0aa","#a5a08c")
        rect(.585,.45,.60,.47,"#847d71"); rect(.825,.45,.84,.47,"#847d71")
        rect(.48,.69,.67,.70,"#65777d")
        draw.arc((w*.52,floor*.59,w*.61,floor*.72),180,360,fill="#84979a",width=sw*2)
    elif "bedroom" in words:
        # Headboard, mattress, bedding and bedside cabinet share the floor.
        rr(.48,.55,.91,.82,"#a18b76","#847361",.016)
        rect(.50,.78,.94,.93,"#c6b29a")
        draw.polygon([(w*.50,floor*.78),(w*.88,floor*.78),(w*.95,floor*.85),(w*.57,floor*.85)],
                     fill="#e0ded0")
        rr(.57,.84,.95,.95,"#839eaa","#718993")
        rr(.56,.78,.72,.85,"#f1e6d4","#c1b8a8")
        rr(.73,.78,.88,.85,"#f1e6d4","#c1b8a8")
        for x in (.59,.90): rect(x,.95,x+.025,1,"#77695e")
        rr(.37,.84,.48,.995,"#b29a80","#8e7865")
        rect(.39,.90,.46,.912,"#8b7967")
    else:
        # Curtains, shaded upholstery and a floor lamp define domestic scale.
        for x0,x1 in ((.04,.105),(.335,.405)):
            rr(x0,.20,x1,.69,"#bfae97","#a99783",.009)
            for j in range(3):
                x=x0+(x1-x0)*(j+1)/4
                rect(x,.22,x+.006,.67,"#cbbda8")
        rr(.62,.27,.87,.55,"#e9dfcf","#a69987")
        rect(.64,.29,.85,.53,"#b4c4b5")
        draw.ellipse((w*.70,floor*.33,w*.79,floor*.43),fill="#d8b27b")
        rr(.45,.74,.92,.96,"#9eaba0","#828f83",.025)
        rr(.49,.69,.88,.84,"#b4bdb0","#929e91",.028)
        rr(.46,.79,.55,.91,"#adb8ac",None,.02)
        rr(.83,.79,.92,.91,"#adb8ac",None,.02)
        rect(.49,.95,.52,1,"#867564"); rect(.86,.95,.89,1,"#867564")
        rr(.60,.76,.70,.84,"#c4a982",None,.016)
        rr(.72,.76,.81,.84,"#a9b5b4",None,.016)
        rect(.55,.90,.83,.907,"#87978b")
        draw.ellipse((w*.52,floor*.995,w*.96,floor+(h-floor)*.045),fill="#a58e78")
        # A lamp stands on its own base alongside the sofa.
        rect(.425,.58,.435,.985,"#8a7a66")
        draw.ellipse((w*.397,floor*.975,w*.463,floor*1.008),fill="#877762")
        draw.polygon([(w*.403,floor*.48),(w*.455,floor*.48),(w*.474,floor*.58),(w*.384,floor*.58)],
                     fill="#d7c5a1",outline="#ab987b")


def city(draw,w,h,horizon,mode,street_mode="road",words=""):
    u=min(w,h)
    district=architecture_style(words)
    distant="#a5bec7" if mode=="day" else "#737e91"
    for x,bw,bh in ((.04,.11,.63),(.25,.12,.69),(.46,.13,.56),(.73,.12,.72),(.91,.10,.62)):
        draw.rectangle((w*x,horizon*(1-bh),w*(x+bw),horizon),fill=distant)
    buildings=[(.00,.29,.46,"#aeb9b7","stone"),(.18,.22,.54,"#93aeb7","glass"),
               (.38,.25,.48,"#c2b49b","stone"),(.61,.20,.60,"#91a7b0","glass"),
               (.80,.23,.46,"#b6a99a","stone")]
    if district=="historic":
        buildings=[(.00,.24,.45,"#d2b38b","stone"),(.20,.23,.54,"#c79c83","stone"),
                   (.40,.22,.43,"#d9c5a5","stone"),(.60,.25,.56,"#a7b3a0","stone"),
                   (.82,.23,.46,"#c4a28b","stone")]
    elif district=="residential":
        buildings=[(.02,.29,.31,"#d8c2a4","stone"),(.35,.29,.37,"#b3bdac","stone"),
                   (.70,.28,.32,"#d3a99a","stone")]
    elif district=="industrial":
        buildings=[(.00,.34,.29,"#ac9e90","stone"),(.30,.43,.36,"#9da9af","glass"),
                   (.73,.26,.46,"#b2a698","stone")]
    masts=[]
    for index,(x,bw,bh,color,style) in enumerate(buildings):
        left,right=int(w*x),int(w*(x+bw)); top=int(horizon*(1-bh))
        if mode!="day": color=mix(color,"#33455d",.52 if mode=="night" else .23)
        depth=w*(.035+.009*(index%2))
        facade(draw,left,top,right,horizon,depth,color,mode,style)
        if district=="historic":
            historical_trim(draw,left,top,right,horizon,mode,color)
        elif district=="residential":
            pitched_roof(draw,left,top,right,depth,(right-left)*.37,
                         "#946c62" if mode=="day" else "#665e70")
        elif district=="industrial":
            # Roof vents and large roller doors attach to industrial volumes.
            draw.rectangle((left+bw*w*.20,top-h*.025,left+bw*w*.28,top),fill="#6e7e83")
            gy=horizon-(horizon-top)*.29
            l=left+(right-left)*.28; r=right-(right-left)*.28
            draw.rectangle((l,gy,r,horizon),fill="#839297",outline="#65767c",width=max(1,w//350))
            for j in range(6):
                y=gy+(horizon-gy)*j/6
                draw.line((l,y,r,y),fill="#718085",width=max(1,w//450))
        elif index in (1,3):
            masts.append(((left+right)//2,top))
    for xx,top in masts:
        antenna_top=top-int(h*.055)
        draw.line((xx,antenna_top,xx,top+max(2,w//200)),fill="#718992",width=max(1,w//300))
        cross_y=antenna_top+int(h*.012)
        draw.line((xx-int(w*.025),cross_y,xx+int(w*.025),cross_y),fill="#718992",width=max(1,w//350))
    paving="#b1ada0" if mode=="day" else "#777c83"
    draw.rectangle((0,horizon,w,h),fill=paving)
    if street_mode=="plaza":
        # A pedestrian plaza preserves ground contact for ensemble shots
        # and large subjects without putting them in a traffic lane.
        seam=mix(paving,"#656d73",.27)
        for t in (.11,.26,.45,.69,.91):
            y=horizon+(h-horizon)*t
            draw.line((0,y,w,y),fill=seam,width=max(1,w//350))
        for x in (-.6,-.10,.23,.50,.77,1.10,1.6):
            draw.line((w*.54,horizon,w*x,h),fill=seam,width=max(1,w//350))
        street_furniture(draw,w,h,horizon,mode,street_mode,district)
        return
    edges={"road":(.45,.62,.29,.82),
           "road_right":(.64,.81,.58,1.03),
           "road_left":(.19,.36,-.03,.42)}
    a,b,c,d=edges.get(street_mode,edges["road"])
    draw.polygon([(w*a,horizon),(w*b,horizon),(w*d,h),(w*c,h)],fill="#656d73")
    for x,y in ((a,c),(b,d)):
        draw.line((w*x,horizon,w*y,h),fill="#dcd1b9",width=max(2,w//180))
    for t in (.12,.34,.65):
        y=horizon+(h-horizon)*t
        x=w*((a+b)/2+((c+d-a-b)/2)*t)
        draw.line((x,y,x+w*(c+d-a-b)*.018,y+h*.035*(1+t)),
                  fill="#e8dcb9",width=max(1,int(w*.006*t)))
    for t in (.15,.38,.70):
        y=horizon+(h-horizon)*t
        left=w*(a+(c-a)*t); right=w*(b+(d-b)*t)
        draw.line((0,y,left,y),fill="#979890",width=max(1,w//350))
        draw.line((right,y,w,y),fill="#979890",width=max(1,w//350))
    street_furniture(draw,w,h,horizon,mode,street_mode,district)


def pine(draw,x,y,height,fill):
    w=height*.38
    draw.rectangle((x-w*.07,y-height*.36,x+w*.07,y),fill="#71675e")
    for k in range(3):
        top=y-height+k*height*.22; half=w*(.42+.20*k)
        draw.polygon([(x,top),(x-half,top+height*.42),(x+half,top+height*.42)],fill=fill)


def park(draw,w,h,ground,words,mode):
    u=min(w,h)
    hills=("#a4bca7","#7fa58b","#91b087","#789b70") if mode=="day" else (
        "#7e948f","#677e80","#778f81","#5f7c74")
    if any(x in words for x in ("forest","woodland","mountain","alpine","woods")):
        draw.polygon([(0,ground*.83),(w*.12,ground*.46),(w*.25,ground*.69),
                      (w*.43,ground*.38),(w*.61,ground*.73),(w*.77,ground*.49),
                      (w,ground*.81),(w,ground),(0,ground)],fill="#8d9aa1" if mode=="day" else "#777c95")
    draw.ellipse((-w*.24,ground*.59,w*.65,ground*1.23),fill=hills[0])
    draw.ellipse((w*.37,ground*.64,w*1.23,ground*1.24),fill=hills[1])
    draw.rectangle((0,ground,w,h),fill=hills[2])
    draw.polygon([(0,ground+(h-ground)*.42),(w*.18,ground+(h-ground)*.13),
                  (w*.45,ground+(h-ground)*.43),(w*.73,ground+(h-ground)*.10),
                  (w,ground+(h-ground)*.38),(w,h),(0,h)],fill=hills[3])
    if any(x in words for x in ("park","path","trail","garden","forest")):
        pts=[(w*.47,ground),(w*.55,ground),(w*.62,ground+(h-ground)*.52),
             (w*.88,h),(w*.18,h),(w*.37,ground+(h-ground)*.52)]
        draw.polygon(pts,fill="#c4b696" if mode=="day" else "#a5a18e")
        draw.line(pts[:4],fill="#9d987b",width=max(1,w//280),joint="curve")
    forest=any(x in words for x in ("forest","woodland","mountain","alpine","woods"))
    for x,y,z in ((.10,.99,.28),(.88,.98,.30),(.96,1.02,.21)):
        cx=w*x; base=ground*y+(h-ground)*.28
        if forest:
            pine(draw,cx,base,u*z,"#557a6c" if mode=="day" else "#455f68")
        else:
            radius=u*z*.42; cy=base-u*z*.77
            draw.rectangle((cx-radius*.12,cy,cx+radius*.12,base),fill="#786957")
            for ox,oy,k in ((0,0,1),(-.54,.26,.7),(.50,.19,.82)):
                r=radius*k
                draw.ellipse((cx+ox*radius-r,cy+oy*radius-r,cx+ox*radius+r,cy+oy*radius+r),
                             fill="#648b6c")
            draw.ellipse((cx-radius*.70,cy-radius*.70,cx+radius*.20,cy-radius*.05),fill="#7fa082")
    for x,y,z in ((.05,.86,1),(.13,.96,1.5),(.92,.89,1),(.81,.98,1.5),(.24,.90,.7)):
        a,b=w*x,h*y; r=u*.010*z
        draw.line((a-r,b-r,a,b,a+r*.3,b-r*1.25),fill="#668d6c",width=max(1,round(u*.003)))


def coast(draw,w,h,ground,mode):
    sea="#78a8b7" if mode=="day" else "#596f89" if mode=="dusk" else "#354c65"
    sea_y=min(h*.46,ground-h*.04)
    draw.rectangle((0,sea_y,w,ground),fill=sea)
    draw.polygon([(0,sea_y),(w*.08,sea_y-h*.055),(w*.16,sea_y-h*.075),
                  (w*.29,sea_y),(w*.40,sea_y),(0,sea_y)],fill="#a4bdc1")
    for x,y,length in ((.14,.50,.16),(.61,.55,.20),(.29,.62,.20),(.74,.67,.13)):
        yy=min(ground-h*.025,h*y)
        draw.line((w*x,yy,w*(x+length),yy),fill="#c9d8d6",width=max(1,round(min(w,h)*.005)))
    shore=[(0,ground-h*.015),(w*.25,ground+h*.025),(w*.55,ground-h*.012),(w,ground+h*.03)]
    draw.polygon(shore+[(w,h),(0,h)],fill="#d5bb94" if mode=="day" else "#a99b8c")
    draw.line(shore,fill="#f3e8cd",width=max(1,round(min(w,h)*.011)),joint="curve")


def landmark(draw,w,h,ground,words):
    words=words.lower(); u=min(w,h); cx=w*.50
    if "eiffel" in words:
        top=max(h*.10,ground-h*.47); foot=u*.19; tower="#8c7865"
        for sign in (-1,1):
            draw.polygon([(cx+sign*foot,ground),(cx+sign*foot*.59,ground),
                          (cx+sign*foot*.22,ground-h*.19),(cx+sign*foot*.07,top),
                          (cx+sign*foot*.17,top),(cx+sign*foot*.46,ground-h*.19)],fill=tower)
        for dy,half in ((.11,.78),(.20,.47),(.31,.25),(.40,.11)):
            y=ground-h*dy; d=foot*half
            draw.rectangle((cx-d,y-u*.006,cx+d,y+u*.006),fill=tower)
        for dy,half in ((.04,.78),(.15,.55),(.24,.34),(.34,.17)):
            y=ground-h*dy; d=foot*half
            draw.line((cx-d,y,cx+d*.65,y-h*.07),fill="#b9a184",width=max(1,round(u*.005)))
            draw.line((cx+d,y,cx-d*.65,y-h*.07),fill="#b9a184",width=max(1,round(u*.005)))
        draw.line((cx,top,cx,top-h*.035),fill=tower,width=max(1,round(u*.007)))
    elif "castle" in words or "fortress" in words:
        l,r=cx-u*.32,cx+u*.32; top=ground-h*.23; dark="#857b6a"
        draw.rectangle((l,top,r,ground),fill="#b4a58c",outline=dark,width=max(1,round(u*.004)))
        for x in (l+u*.04,r-u*.04):
            a,b=x-u*.07,x+u*.07; tt=top-h*.09
            draw.rectangle((a,tt,b,ground),fill="#c1b29a",outline=dark,width=max(1,round(u*.004)))
            for k in range(3):
                xx=a+k*(b-a)/3
                draw.rectangle((xx,tt-u*.025,xx+(b-a)*.22,tt),fill="#c1b29a")
            draw.rounded_rectangle((x-u*.018,tt+h*.055,x+u*.018,tt+h*.11),radius=max(1,round(u*.01)),fill=dark)
        draw.rounded_rectangle((cx-u*.06,ground-h*.12,cx+u*.06,ground),radius=max(1,round(u*.04)),fill=dark)
        for k in range(6):
            x=l+(r-l)*(k+.5)/6
            draw.rectangle((x-u*.012,top+h*.035,x+u*.012,top+h*.08),fill=dark)
    elif "bridge" in words:
        y=ground-h*.13; dark="#7f7467"
        draw.rectangle((w*.07,y,w*.93,y+u*.04),fill="#9d8a78")
        for x in (.22,.50,.78):
            draw.rectangle((w*x-u*.013,y-h*.09,w*x+u*.013,ground),fill=dark)
        for x in (.22,.50):
            draw.arc((w*x,y-h*.11,w*(x+.28),y+h*.10),0,180,fill=dark,width=max(1,round(u*.009)))
        for x in (.28,.36,.44,.56,.64,.72):
            draw.line((w*x,y,w*x,y-h*.038),fill=dark,width=max(1,round(u*.004)))


def draw_background(image,setting,visual_type,ground_ratio=None,visual_intent="",suggested_assets=(),
                    street_mode="road"):
    w,h=image.size
    words=str(setting).lower()
    intent=str(visual_intent).lower()+" "+" ".join(str(x).lower() for x in (suggested_assets or ()))
    kind=setting_kind(words if words.strip() else intent)
    top,bottom,mode=sky_palette(words+" "+intent)
    ground=int(h*((.72 if kind in ("city","coast") else .70) if ground_ratio is None else ground_ratio))
    if kind=="indoor":
        room(image,ground,words or intent,mode)
        return kind
    gradient(image,top,bottom)
    draw=ImageDraw.Draw(image)
    sky(draw,w,h,mode)
    if kind=="city": city(draw,w,h,ground,mode,street_mode,words+" "+intent)
    elif kind=="coast": coast(draw,w,h,ground,mode)
    else: park(draw,w,h,ground,words or intent,mode)
    landmark(draw,w,h,ground,words+" "+intent)
    return kind
