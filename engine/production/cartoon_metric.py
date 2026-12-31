"""Metric 2.5D reference geometry for urban and interior scenes.

Screen-space camera uses metres for all world dimensions. Characters are
1.72 m reference height; identity stature is separate from depth. A level
pinhole camera is used for the architectural plane (stylised, not 3D meshes).
"""
from __future__ import annotations
import math

HUMAN=1.72
RIG=390
DOOR=2.12
STOREY=3.15
LANE=3.1
SIDEWALK=1.9
TABLE=.76


def pixels_per_metre(row,projection):
    return max(0.,(row-projection["horizon"])/projection["eye_m"])


def metres_to_pixels(metres,row,projection):
    return metres*pixels_per_metre(row,projection)


def ground_row(depth,projection):
    return projection["horizon"]+projection["eye_m"]*projection["focal"]/depth


def project(x,height,depth,projection):
    k=projection["focal"]/max(.05,depth)
    return (projection["vx"]+x*k,projection["horizon"]+(projection["eye_m"]-height)*k)


def metric_stage(w,h,actors,camera,composition="",bubble=False):
    """Re-stage full-body urban actors on a single metric ground plane."""
    if not actors:
        return actors,None
    eye=1.55 if camera not in ("low_angle","high_angle","overhead") else (
        .90 if camera=="low_angle" else 2.0)
    horizon=h*(.45 if camera=="low_angle" else .36 if camera in ("high_angle","overhead") else .43)
    max_ratio=.31 if camera=="wide" else .40 if camera in ("high_angle","overhead") else .43
    max_scale=h*max_ratio/RIG
    lead=max(a["scale"]/a.get("stature",1) for a in actors)
    factor=min(1.,max_scale/lead)
    # Align all feet to the shared eye height and pixels-per-metre relation.
    # Preserve lateral centres and depth ordering. Tight pose envelopes shrink
    # about the original centre; actors cannot overlap more than before.
    output=[]
    for a in actors:
        s=a["scale"]*factor
        ref=s/a.get("stature",1)
        floor=horizon+eye*(RIG*ref/HUMAN)
        cx=a["cx"]
        x0,_,x1,_=a["bounds"]
        output.append({**a,"scale":s,"floor":floor,"horizon":horizon,
                       "bounds":(cx+(x0-cx)*factor,floor-412*s,cx+(x1-cx)*factor,floor+11*s)})
    return output,metric_projection(w,h,output,camera,composition,horizon,eye)


def metric_projection(w,h,actors,camera,composition="",horizon=None,eye=1.55):
    close=camera in ("close_up","medium_close_up","extreme_close_up")
    if horizon is None:
        horizon=h*(.44 if close else .43)
    ref=max((a["scale"]/a.get("stature",1) for a in actors),default=h*.001)*RIG/HUMAN
    # A close-up has its own focal framing; it is not shrunk to an establishing shot.
    if close:
        rear=horizon+min(h*.23,eye*ref*.24)
    else:
        rear=horizon+eye*ref*.56
    rear=max(horizon+2,min(h*.82,rear))
    return {"vx":w*.5,"horizon":horizon,"base":rear,"reference":ref*HUMAN/RIG,
            "eye":eye*RIG/HUMAN,"eye_m":eye,"focal":h*.88,
            "metric":True,"close":close}


def rear_facades(w,h,projection,district):
    """A continuous rear block; projected widths and heights share world units."""
    base=projection["base"]
    k=max(1.,pixels_per_metre(base,projection))
    heights={"modern":(12.6,15.75,9.45,18.9),"historic":(9.45,6.3,9.45),
             "residential":(6.3,6.3,6.3),"industrial":(6.3,9.45,6.3)}[district]
    # Lay out real-sized building widths, clipping at screen edges.
    width_m=4.8 if district in ("historic","residential") else 5.8
    bw=width_m*k
    count=max(1,math.ceil(w/bw)+2)
    result=[]
    for i in range(count):
        left=(i-1)*bw
        height=heights[i%len(heights)]
        result.append((left,base-height*k,left+bw*.98,base,k,height))
    return result


def city_depth_planes(projection,district):
    # Keep the near calibrated row for side walls and lamps. The distant
    # skyline sits much farther back and does not block the street axis.
    horizon=projection["horizon"]
    near=projection["base"]
    ratio=.23 if district=="modern" else .34
    far=horizon+(near-horizon)*ratio
    return near,far


def draw_metric_city(draw,w,h,mode,street_mode,district,projection,surface=None):
    from .cartoon_architecture import facade, traditional_house, tint
    colors=("#b9b8ab","#a8b9bc","#c7b69c","#a3aeb6","#c1ac9d")
    near,far=city_depth_planes(projection,district)
    far_projection={**projection,"base":far}
    axis=projection.get("street_axis")
    # Atmospheric perspective: distant buildings are smaller because they
    # stand on a more distant ground row, not because their metres shrink.
    # Do not place an impassable front wall across the street corridor.
    k=max(1.,pixels_per_metre(far,projection))
    palette=("#a4b6be","#b6bab4","#acb8bd","#c0b8a9")
    for i,(l,t,r,b,k,height) in enumerate(rear_facades(w,h,far_projection,district)):
        if r<0 or l>w:
            continue
        if axis is not None:
            a,z=road_edges(far,axis,projection)
            if l<z and r>a:
                continue
        color=palette[i%len(palette)]
        if mode!="day":
            color=tint(color,"#34465c",.52 if mode=="night" else .23)
        if district in ("historic","residential"):
            traditional_house(draw,l,t,r,b,k*.46,color,mode,district=="historic",surface=surface)
        else:
            facade(draw,l,t,r,b,k*.50,color,mode,"glass" if i%2 else "stone",surface=surface)
        draw_metric_openings(draw,l,t,r,b,k,height,mode,color)
    paving="#b9b4a7" if mode=="day" else "#777c86"
    if surface is not None:
        from .cartoon_volume import paint_plane
        paint_plane(surface,[(0,far),(w,far),(w,h),(0,h)],paving,-1,mode)
    else:
        draw.rectangle((0,far,w,h),fill=paving)
    draw_metric_ground(draw,w,h,far,mode,street_mode,far_projection)
    draw_metric_side_walls(draw,w,h,mode,district,projection,surface)
    if axis is None:
        # Near flanking buildings at the edge of the plaza, with visible
        # sky between them. The central actor still has the same metres.
        k=pixels_per_metre(near,projection)
        height=6.3 if district in ("historic","residential","industrial") else 9.45
        bw=k*3.8
        for i,(l,r) in enumerate(((-bw+w*.12,w*.12),(w*.88,w*.88+bw))):
            color=colors[i]
            if mode!="day":
                color=tint(color,"#34465c",.48 if mode=="night" else .22)
            if district in ("historic","residential"):
                traditional_house(draw,l,near-height*k,r,near,k*.44,color,mode,district=="historic",surface=surface)
            else:
                facade(draw,l,near-height*k,r,near,k*.50,color,mode,"stone",surface=surface)
            draw_metric_openings(draw,l,near-height*k,r,near,k,height,mode,color)
    draw_metric_lamps(draw,w,h,mode,projection)


def street_axis(w,actors,projection,street_mode):
    """Road centre in world metres; protect the actor's entire foot sweep."""
    if street_mode=="plaza":
        return None
    if not actors:
        return 0.
    actor=actors[0]
    k=max(1,pixels_per_metre(actor["floor"],projection))
    x=(actor["cx"]-projection["vx"])/k
    foot=82*actor["scale"]/k
    # The pedestrian is on the opposite side of the nearest curb.
    side=1 if street_mode=="road_right" else -1
    return x+side*(foot+.45+LANE)


def road_edges(row,axis,projection):
    k=pixels_per_metre(row,projection)
    x=projection["vx"]+axis*k
    return (x-LANE*k,x+LANE*k)


def draw_metric_ground(draw,w,h,base,mode,street_mode,projection):
    from .cartoon_architecture import tint
    paving="#b9b4a7" if mode=="day" else "#777c86"
    seam=tint(paving,"#656d73",.24)
    axis=projection.get("street_axis")
    near_depth=projection["focal"]*projection["eye_m"]/max(1,h-projection["horizon"])
    far_depth=projection["focal"]*projection["eye_m"]/max(1,base-projection["horizon"])
    if axis is None:
        # Paving grid at 1.2 m intervals (not fixed screen percentages).
        k=max(1.,pixels_per_metre(h,projection))
        start=math.floor(-w/(2*k*1.2))-2
        end=math.ceil(w/(2*k*1.2))+2
        for i in range(start,end+1):
            x=i*1.2
            p0=project(x,0,far_depth,projection);p1=project(x,0,near_depth,projection)
            draw.line((p0,p1),fill=seam,width=max(1,w//440))
    else:
        a,b=road_edges(base,axis,projection); c,d=road_edges(h,axis,projection)
        road="#69737b" if mode=="day" else "#424e5d"
        draw.polygon([(a,base),(b,base),(d,h),(c,h)],fill=road)
        for side in (-1,1):
            x=axis+side*LANE
            outer=x+side*.14
            draw.polygon([project(x,0,far_depth,projection),project(outer,0,far_depth,projection),
                          project(outer,0,near_depth,projection),project(x,0,near_depth,projection)],
                         fill="#dfd3bc" if mode=="day" else "#90918e")
        z=near_depth+.45
        while z<far_depth:
            end=min(z+1.3,far_depth)
            corners=[project(axis+dx,0,zz,projection) for dx,zz in
                     ((-.055,z),(.055,z),(.055,end),(-.055,end))]
            draw.polygon(corners,fill="#e8dfc4" if mode=="day" else "#c1bdad")
            z+=2.8
    z=near_depth+.65
    while z<far_depth:
        yy=ground_row(z,projection)
        if axis is None:
            draw.line((0,yy,w,yy),fill=seam,width=max(1,w//450))
        else:
            l,r=road_edges(yy,axis,projection)
            draw.line((0,yy,max(0,min(w,l)),yy),fill=seam,width=max(1,w//450))
            draw.line((max(0,min(w,r)),yy,w,yy),fill=seam,width=max(1,w//450))
        z+=1.4


def draw_metric_lamps(draw,w,h,mode,projection):
    # Street furniture is four metres tall, with 0.14 m poles and a real base.
    axis=projection.get("street_axis")
    b=projection["base"]; k=pixels_per_metre(b,projection)
    far_depth=projection["focal"]/max(1,k)
    for side in (-1,1):
        z=far_depth*.78
        x=(axis+side*(LANE+.48)) if axis is not None else side*w/(pixels_per_metre(ground_row(z,projection),projection)*2)*.80
        bx,by=project(x,0,z,projection)
        tx,ty=project(x,3.7,z,projection)
        arm=project(x+side*.46,3.7,z,projection)
        if not (-w*.10<bx<w*1.10 and 0<by<h):
            continue
        size=projection["focal"]/z
        dark="#576369" if mode=="day" else "#39465b"
        draw.line([(bx,by),(tx,ty),arm],fill=dark,width=max(2,round(size*.085)),joint="curve")
        r=size*.12
        draw.rounded_rectangle((arm[0]-r,arm[1]-r*.5,arm[0]+r,arm[1]+r*.5),
                               radius=max(1,round(r*.30)),fill="#ddd7bf" if mode=="day" else "#f2d496",outline=dark)


def side_wall_vertices(x,z_near,z_far,height,projection):
    return (project(x,0,z_near,projection),project(x,0,z_far,projection),
            project(x,height,z_far,projection),project(x,height,z_near,projection))


def draw_metric_side_walls(draw,w,h,mode,district,projection,surface=None):
    """Longitudinal facade planes, windows and sills converge to one vanishing point."""
    from .cartoon_architecture import tint
    axis=projection.get("street_axis")
    if axis is None or projection.get("close"):
        return
    near,far=city_depth_planes(projection,district)
    far_depth=projection["focal"]/max(1,pixels_per_metre(far,projection))
    near_depth=projection["focal"]/max(1,pixels_per_metre(near,projection))
    height=6.3 if district in ("historic","residential","industrial") else 9.45
    # Actual longitudinal blocks frame the street, with a far opening.
    # The near wall remains behind the foreground actor.
    for side in (-1,1):
        x=axis+side*(LANE+SIDEWALK)
        z_near=near_depth*.78
        color=("#c1ae98" if side==-1 else "#a6b7ba")
        if mode!="day":
            color=tint(color,"#34465b",.40 if mode=="night" else .18)
        vertices=side_wall_vertices(x,z_near,far_depth,height,projection)
        if min(p[0] for p in vertices)>w or max(p[0] for p in vertices)<0:
            continue
        draw.polygon(vertices,fill=color)
        def wall(za,zb,ya,yb,fill,material=None):
            pts=[project(x,ya,za,projection),project(x,ya,zb,projection),
                 project(x,yb,zb,projection),project(x,yb,za,projection)]
            if material and surface is not None:
                from .cartoon_volume import paint_plane
                paint_plane(surface,pts,fill,-side,mode,material)
            else:
                draw.polygon(pts,fill=fill)
        # Vertical structural breaks indicate independent buildings.
        z=z_near
        i=0
        while z<far_depth:
            end=min(far_depth,z+4.8)
            wall(z,end,0,height,tint(color,"#ded6c5" if i%2 else "#7d8d97",.14),"stone")
            wall(z,min(end,z+.13),0,height,tint(color,"#5d6970",.33))
            z=end;i+=1
        for floor in range(round(height/STOREY)):
            y=floor*STOREY
            wall(z_near,far_depth,y,y+.10,tint(color,"#636b6f",.36))
            z=z_near+.50
            while z+1.10<far_depth:
                wall(z,z+1.10,y+1.0,y+2.40,tint(color,"#354b5a",.40))
                wall(z+.10,z+1.0,y+1.12,y+2.30,"#8ba7b1" if mode=="day" else "#b7b091","glass")
                wall(z+.50,z+.56,y+1.12,y+2.30,tint(color,"#e1d5c1",.54))
                z+=1.85
        wall(z_near,far_depth,height-.15,height,tint(color,"#efe3ce",.38))


def opening_dimensions(row,projection):
    k=pixels_per_metre(row,projection)
    return {"door_h":DOOR*k,"door_w":.92*k,"window_h":1.18*k,"window_w":1.24*k,
            "table_h":TABLE*k,"storey":STOREY*k}


def draw_metric_openings(draw,l,t,r,b,k,height,mode,color):
    from .cartoon_architecture import tint
    # Replace arbitrary miniature lower floors with measured entrances.
    bw=r-l; ground_top=b-STOREY*k
    dark=tint(color,"#394857",.51); trim=tint(color,"#e7d9c0",.45)
    sw=max(1,round(k*.035))
    draw.rectangle((l+bw*.04,ground_top,r-bw*.04,b),fill=tint(color,dark,.16))
    x=l+bw*.50
    dh=DOOR*k; dw=.92*k
    draw.rectangle((x-dw*.5,b-dh,x+dw*.5,b),fill=dark)
    draw.rectangle((x-dw*.43,b-dh+k*.06,x+dw*.43,b-k*.04),fill="#839ca2" if mode=="day" else "#c8b98f")
    draw.ellipse((x+dw*.25-sw,b-.95*k-sw,x+dw*.25+sw,b-.95*k+sw),fill=trim)
    for sign in (-1,1):
        cx=x+sign*bw*.28
        ww=min(1.24*k,bw*.24); wh=1.18*k
        y=b-.86*k-wh
        draw.rectangle((cx-ww/2,y,cx+ww/2,y+wh),fill=dark,outline=trim,width=sw)
        draw.rectangle((cx-ww*.43,y+sw,cx+ww*.43,y+wh-sw),fill="#91b0b8" if mode=="day" else "#e4c791")
        draw.line((cx,y,cx,y+wh),fill=trim,width=sw)
        draw.line((cx-ww/2,y+wh*.55,cx+ww/2,y+wh*.55),fill=trim,width=sw)


def metric_room_projection(w,h,actors,camera,composition=""):
    if not actors or camera in ("close_up","medium_close_up","extreme_close_up"):
        return None
    # Rear wall lies at ~70% of the closest full-height actor's magnification.
    lead=max(actors,key=lambda a:a["floor"])
    k=lead["scale"]/lead.get("stature",1)*RIG/HUMAN
    eye=1.48
    horizon=lead["floor"]-eye*k
    base=horizon+eye*k*.70
    if base<h*.20 or base>h*.90 or horizon<0:
        return None
    return {"vx":w*.50,"horizon":horizon,"base":base,"reference":k*HUMAN/RIG,
            "eye":eye*RIG/HUMAN,"eye_m":eye,"focal":h*.88,
            "metric_room":True}


def draw_room_scale_cues(image,projection,words,mode):
    """A full-sized door and grounded cabinet/desk on a calibrated rear wall."""
    from PIL import ImageDraw
    from .cartoon_architecture import tint
    w,h=image.size
    d=ImageDraw.Draw(image)
    base=projection["base"]
    k=pixels_per_metre(base,projection)
    if k<=0:
        return
    cool=any(word in words for word in ("office","classroom","library"))
    wall="#d1d9d3" if cool else "#ddc7ae"
    if mode=="night":
        wall=tint(wall,"#60718a",.40)
    dim=opening_dimensions(base,projection)
    # Clear a bounded wall patch before painting a door. On narrow views
    # retain the window on the left and place the doorway on the right.
    dw=dim["door_w"]; dh=dim["door_h"]
    cx=w*.94
    if dw>w*.28:
        # The camera crop may show only part of a physically wide doorway.
        cx=w+dw*.12
    l=cx-dw/2;r=cx+dw/2;t=base-dh
    d.rectangle((l-k*.10,t-k*.10,r+k*.10,base),fill=wall)
    frame=tint(wall,"#665d51",.48); leaf=tint(wall,"#9a8163",.45)
    sw=max(1,round(k*.04))
    d.rectangle((l,t,r,base),fill=frame)
    d.rectangle((l+sw*2,t+sw*2,r-sw*2,base),fill=leaf)
    d.rectangle((l+k*.14,t+k*.16,r-k*.14,base-k*.13),outline=tint(leaf,frame,.40),width=sw)
    handle_x=l+dw*.79; handle_y=base-.98*k
    d.ellipse((handle_x-sw,handle_y-sw,handle_x+sw,handle_y+sw),fill="#d8c59d",outline=frame)
