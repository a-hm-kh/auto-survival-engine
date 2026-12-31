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


def draw_metric_city(draw,w,h,mode,street_mode,district,projection):
    from .cartoon_architecture import facade, traditional_house, tint
    colors=("#b9b8ab","#a8b9bc","#c7b69c","#a3aeb6","#c1ac9d")
    # Far continuous block at a real depth. This replaces percentage-based
    # miniature buildings with a real storey height relative to the people.
    for i,(l,t,r,b,k,height) in enumerate(rear_facades(w,h,projection,district)):
        if r<0 or l>w:
            continue
        color=colors[i%len(colors)]
        if mode!="day":
            color=tint(color,"#33455d",.48 if mode=="night" else .21)
        if district in ("historic","residential"):
            traditional_house(draw,l,t,r,b,k*.52,color,mode,district=="historic")
        else:
            facade(draw,l,t,r,b,k*.65,color,mode,"glass" if i%2 else "stone")
    base=projection["base"]
    paving="#b9b4a7" if mode=="day" else "#777c86"
    draw.rectangle((0,base,w,h),fill=paving)
    draw_metric_ground(draw,w,h,base,mode,street_mode,projection)
    draw_metric_side_walls(draw,w,h,mode,district,projection)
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


def draw_metric_side_walls(draw,w,h,mode,district,projection):
    """Longitudinal facade planes, windows and sills converge to one vanishing point."""
    from .cartoon_architecture import tint
    axis=projection.get("street_axis")
    if axis is None or projection.get("close"):
        return
    far_depth=projection["focal"]/max(1,pixels_per_metre(projection["base"],projection))
    height=6.3 if district in ("historic","residential","industrial") else 12.6
    # Draw the two walls along the actual roadway. Keep the buildings behind
    # cast depth; the rear edge starts at the far block.
    for side in (-1,1):
        x=axis+side*(LANE+SIDEWALK)
        z_near=far_depth*.71
        color=("#c1ae98" if side==-1 else "#a6b7ba")
        if mode!="day":
            color=tint(color,"#34465b",.40 if mode=="night" else .18)
        vertices=side_wall_vertices(x,z_near,far_depth,height,projection)
        if min(p[0] for p in vertices)>w or max(p[0] for p in vertices)<0:
            continue
        draw.polygon(vertices,fill=color)
        def wall(za,zb,ya,yb,fill):
            draw.polygon([project(x,ya,za,projection),project(x,ya,zb,projection),
                          project(x,yb,zb,projection),project(x,yb,za,projection)],fill=fill)
        for floor in range(round(height/STOREY)):
            y=floor*STOREY
            wall(z_near,far_depth,y,y+.10,tint(color,"#636b6f",.36))
            z=z_near+.50
            while z+1.10<far_depth:
                wall(z,z+1.10,y+1.0,y+2.40,tint(color,"#354b5a",.40))
                wall(z+.10,z+1.0,y+1.12,y+2.30,"#8ba7b1" if mode=="day" else "#b7b091")
                wall(z+.50,z+.56,y+1.12,y+2.30,tint(color,"#e1d5c1",.54))
                z+=1.85
        wall(z_near,far_depth,height-.15,height,tint(color,"#efe3ce",.38))
