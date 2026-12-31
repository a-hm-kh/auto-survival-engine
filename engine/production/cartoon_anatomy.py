"""Anatomical proportions shared by drawing and staging.

The authoring rig uses a 390-unit coordinate system. A monotone remap
allocates a smaller head and longer legs without disconnecting joints.
The default remains intentionally stylised, not a photorealistic skeleton.
"""
from __future__ import annotations
import hashlib


def anatomical_y(y,head_ratio=.61,hip=211):
    # The original rig has chin at 124, shoulder at 150 and hip at 252.
    # Enlarged stylized heads need extra neck clearance. Default profiles
    # (ratio <= .66) preserve the previous coordinate map exactly.
    shoulder=105+max(0.,head_ratio-.66)*100
    nodes=((0,0),(124,124*head_ratio),(150,shoulder),(252,hip),(390,390))
    for (a,b),(c,d) in zip(nodes,nodes[1:]):
        if y<=c:
            return b+(y-a)*(d-b)/(c-a)
    return 390+y-390


def body_profile(name):
    d=hashlib.sha256(str(name).encode("utf8")).digest()
    return {"head_ratio":(.62,.645,.66)[d[19]%3],
            "head_width":(.64,.68,.72)[d[20]%3],
            "hip":(205,211,217)[d[21]%3],
            "waist":(.82,.94,1.0)[d[22]%3],
            "shoulder":(.89,.95,1.0)[d[23]%3],
            "leg_width":(.83,.94,1.0)[d[24]%3],
            "stance":(.88,.95,1.0)[d[25]%3],
            "height":(.89,.95,1.0,1.045,1.09)[d[26]%5]}


def stature_factors(names):
    return [body_profile(n)["height"] for n in names]


def body_x(x,y,part,profile):
    if part=="head":
        return x*profile["head_width"]
    if part=="torso":
        weight=max(0,min(1,(y-165)/78))
        return x*(profile["shoulder"]*(1-weight)+profile["waist"]*weight)
    return x


def gait(phase):
    """Continuous alternating gait, with at least one grounded foot."""
    import math
    angle=phase*math.tau*1.25
    stride=math.cos(angle)
    # Rounded swing arc avoids a hard corner at the lift transition.
    # A frontal walking view compresses the sagittal stride. Large lateral
    # swings read as crossed or deformed knees, not forward movement.
    return [(-1,-31-11*stride,11*max(0,stride)**1.5),
            (1,31-11*stride,11*max(0,-stride)**1.5)]


def torso_dimensions(profile,build):
    """Half widths in authoring coordinates, before the profile's x mapping."""
    # Deltoids belong to the arms. The chest outline no longer draws a second
    # swollen shoulder around them.
    return {"neck":13.5,"joint":38*build,"shoulder":44*build,
            "chest":42*build,"waist":35*build,"hem":38*build}


def rig_y(y,profile):
    return anatomical_y(y,profile["head_ratio"],profile["hip"])


def _unit(a,b):
    import math
    dx,dy=b[0]-a[0],b[1]-a[1]
    n=math.hypot(dx,dy)
    return (dx/n,dy/n) if n>1e-8 else (0.,1.)


def two_bone(root,target,upper,lower,hint):
    """Analytic 2D IK; lengths fixed; select elbow on the hinted side.

    Clamp unreachable goals and excessive folding rather than distorting limbs.
    """
    import math
    ux,uy=_unit(root,target)
    distance=math.dist(root,target)
    d=max(math.sqrt(upper*upper+lower*lower+2*upper*lower*math.cos(math.radians(145))),
          min(distance,(upper+lower)*.994))
    end=(root[0]+ux*d,root[1]+uy*d)
    along=(upper*upper-lower*lower+d*d)/(2*d)
    perpendicular=math.sqrt(max(0,upper*upper-along*along))
    center=(root[0]+ux*along,root[1]+uy*along)
    choices=[(center[0]-uy*perpendicular,center[1]+ux*perpendicular),
             (center[0]+uy*perpendicular,center[1]-ux*perpendicular)]
    elbow=min(choices,key=lambda p:math.dist(p,hint))
    return root,elbow,end


def arm_pose(profile,build,gesture,phase=0,held=False,point_down=False,breath=0):
    import math
    d=torso_dimensions(profile,build)
    joint=body_x(d["joint"],158-breath,"torso",profile)
    shoulder_y=rig_y(158-breath,profile)
    # About 31% of total body height, with the wrist near the upper thigh.
    upper=62; lower=56
    targets=[(-joint-9,shoulder_y+117),(joint+9,shoulder_y+117)]
    hints=[(-49,shoulder_y+61),(49,shoulder_y+61)]
    beat=math.sin(phase*math.tau*1.35)
    if held:
        targets[1]=(85,rig_y(178,profile)); hints[1]=(75,shoulder_y+50)
    elif gesture=="wave":
        targets[1]=(77+7*math.sin(phase*math.tau*1.15),shoulder_y-45)
        hints[1]=(90,shoulder_y+20)
    elif gesture=="point":
        targets[1]=(108,shoulder_y+54) if point_down else (123,shoulder_y+4)
        hints[1]=(76,shoulder_y+52) if point_down else (90,shoulder_y+40)
    elif gesture=="talk":
        targets=[(-79,shoulder_y+27+8*beat),(79,shoulder_y+22-8*beat)]
        hints=[(-81,shoulder_y+59),(81,shoulder_y+59)]
    elif gesture=="walk":
        step=math.cos(phase*math.tau*1.25)
        targets=[(-48-9*step,shoulder_y+109+7*step),(48-9*step,shoulder_y+109-7*step)]
        hints=[(-49,shoulder_y+60),(49,shoulder_y+60)]
    elif gesture=="think":
        targets=[(-16,shoulder_y+71),(27,rig_y(120,profile))]
        hints=[(-73,shoulder_y+55),(90,shoulder_y+14)]
    return [two_bone((sign*joint,shoulder_y),target,upper,lower,hint)
            for sign,target,hint in zip((-1,1),targets,hints)]


def tapered_segments(points,radii):
    """Tapered segment quadrilaterals and circular joins with no miter spikes."""
    polygons=[]
    for a,b,ra,rb in zip(points,points[1:],radii,radii[1:]):
        ux,uy=_unit(a,b); nx,ny=-uy,ux
        polygons.append(((a[0]+nx*ra,a[1]+ny*ra),
                         (b[0]+nx*rb,b[1]+ny*rb),
                         (b[0]-nx*rb,b[1]-ny*rb),
                         (a[0]-nx*ra,a[1]-ny*ra)))
    return polygons


def joint_angle(a,e,w):
    import math
    u=_unit(e,a); v=_unit(e,w)
    return math.degrees(math.acos(max(-1,min(1,u[0]*v[0]+u[1]*v[1]))))


def wrist_frame(elbow,wrist,sign=1):
    ux,uy=_unit(elbow,wrist)
    # Across-palm axis, mirrored for the opposite hand.
    return (ux,uy),(sign*-uy,sign*ux)


def hand_point(elbow,wrist,sign,across,along):
    u,n=wrist_frame(elbow,wrist,sign)
    return (wrist[0]+n[0]*across+u[0]*along,
            wrist[1]+n[1]*across+u[1]*along)


def leg_pose(profile,build,sign,end,lift,hip_shift=0):
    hip=(sign*21*build*profile["waist"]+hip_shift,profile["hip"]-3)
    ankle=(end*profile["stance"],rig_y(372-lift,profile))
    # Adjust the authored lengths to the actual hip-to-ankle distance in
    # the standing rig; the same length is used throughout the gait.
    import math
    standing=rig_y(372,profile)-(profile["hip"]-3)
    lateral=32*profile["stance"]-21*build*profile["waist"]
    length=math.hypot(standing,lateral)/.994
    upper=length*.52; lower=length*.48
    # Extended standing legs; a tiny bend remains instead of locking the knee.
    # In motion, increased stride can require a small reach accommodation.
    length=max(length,math.dist(hip,ankle)/.994)
    upper=length*.52; lower=length*.48
    root,knee,ankle=two_bone(hip,ankle,upper,lower,
                            (sign*34+hip_shift,profile["hip"]+standing*.51))
    return root,knee,ankle


def balance_shift(gesture,phase):
    """Small lateral weight transfer, not an independent floating body."""
    import math
    return 3.5*math.cos(phase*math.tau*1.25) if gesture=="walk" else 0.
