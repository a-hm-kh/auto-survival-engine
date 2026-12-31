"""Rigid, original construction-toy character, with printed expressions.

No human anatomy, skinning or IK. Each hinge has a fixed shared anchor and
bounded rotation. Dimensions are in toy units, independent of render size.
"""
from __future__ import annotations
import hashlib
import math
import numpy as np
from .brick_geometry import box,cylinder,print_disk,print_line,print_polygon,transform,rx,ry,rz
from .character_mesh import ellipsoid,loft,mix

HEIGHT=200.
PALETTES=("#377c9e","#c56a42","#487c68","#7d6ea4","#d6a83e","#b94f57")
PANTS=("#344f67","#394750","#506052","#65535b")
SKINS=("#f3bc53","#d99855","#e7bd91","#ae744e")
INK="#26323c"

def identity(name):
    d=hashlib.sha256(str(name).encode("utf-8")).digest()
    return {"body":PALETTES[d[0]%len(PALETTES)],"pants":PANTS[d[1]%len(PANTS)],
            "head":SKINS[d[2]%len(SKINS)],"hair":("#483831","#654330","#303a43")[d[3]%3],
            "hat":"cap" if "cap" in str(name).lower() or "worker" in str(name).lower() else "hair",
            "uniform":"work" if "worker" in str(name).lower() else "business" if "business" in str(name).lower() else "casual",
            "glasses":"glasses" in str(name).lower()}

def arm_pose(sign,gesture="rest",phase=0.):
    # Rigid shoulder and elbow share the same hinge plane.
    plane=0.; shoulder=sign*8.; elbow=sign*8.
    if sign==1 and gesture=="wave":
        shoulder=sign*55.;elbow=sign*(82+9*math.sin(phase*math.tau))
    elif sign==1 and gesture=="point":
        plane=-math.pi/2;shoulder=sign*72.;elbow=sign*12.
    elif gesture=="talk":
        plane=-sign*math.pi/3;shoulder=sign*35.;elbow=sign*48.
    elif gesture=="walk":
        plane=-sign*math.pi/2;shoulder=sign*(14*math.cos(phase*math.tau));elbow=sign*9.
    a=np.array((sign*35.,124.,0.))
    rot=ry(plane)@rz(math.radians(shoulder))
    e=a+rot@np.array((0.,-26.,0.))
    lower=rot@rz(math.radians(elbow))
    w=e+lower@np.array((0.,-24.,0.))
    return a,e,w,rot,lower,abs(elbow)

def _arm(sign,gesture,phase,p):
    a,e,w,upper,lower,_=arm_pose(sign,gesture,phase)
    body=p["body"]; hand=p["head"]
    out=[
       # Axle occupies the shoulder socket and extends inside the torso.
       cylinder(10.,15.,body,a,rotation=rx(math.pi/2),bevel=1.7),
       # Molded shoulder cap overlaps the fixed socket and rigid upper arm.
       box((21.,21.,23.),body,6.,a+upper@np.array((0,-2,0)),upper),
       box((20.,30.,22.),body,4.,a+upper@np.array((0,-12,0)),upper),
       cylinder(9.,23.,body,e,rotation=upper@rx(math.pi/2),bevel=1.4),
       box((19.,26.,20.),body,3.8,e+lower@np.array((0,-11,0)),lower),
       cylinder(6.5,5.,hand,w,rotation=lower,bevel=.9)
    ]
    # An original two-jaw toy grip. The palm and jaws remain one rigid assembly.
    palm=w+lower@np.array((0,-6.,0))
    out.append(box((15.,10.,17.),hand,3.,palm,lower))
    for s in (-1,1):
        out.append(box((6.5,11.,14.),hand,2.4,w+lower@np.array((s*6,-13.,0)),lower))
        out.append(box((7.,5.,14.),hand,1.8,w+lower@np.array((s*4.8,-17.,0)),lower))
    return out

def _legs(p,gesture,phase):
    out=[]
    stride=math.sin(phase*math.tau)
    for sign in (-1,1):
        angle=math.radians(15*max(0.,sign*stride)) if gesture=="walk" else 0.
        anchor=np.array((sign*16.,63.,0.))
        rot=rx(-angle)
        out.append(cylinder(9.5,27.,p["pants"],anchor,rz(math.pi/2),bevel=1.2))
        out.append(box((27.,49.,30.),p["pants"],3.2,anchor+rot@np.array((0,-25.,0)),rot))
        # A thick toy sole and short forward toe; no organic feet.
        out.append(box((28.,12.,41.),"#303b44",2.6,anchor+rot@np.array((0,-57.,5.)),rot))
        out.append(box((27.,11.,38.),p["pants"],2.8,anchor+rot@np.array((0,-49.,4.)),rot))
    # A planted leg is always vertical. Shift only if a rotated sole would penetrate.
    low=min(float(m.vertices[:,1].min()) for m in out)
    if low<0:
        out=[transform(m,(0,-low,0)) for m in out]
    return out,max(0.,-low)

def _face(mood,phase,gesture,glasses):
    z=26.18; out=[]
    blink=2.82<phase%3.7<2.98
    for x in (-12.,12.):
        if blink:
            out.extend(print_line([(x-4,166),(x+4,166)],2.2,INK,z))
        else:
            out.append(print_disk(x,166,3.8,5.2,INK,z))
            out.append(print_disk(x-1,168,1.1,1.3,"#ffffff",z+.08))
        brow_y=176.+(2. if mood=="surprised" else 0.)
        slope=(1.8 if x<0 else -1.8) if mood=="angry" else 0.
        out.extend(print_line([(x-5,brow_y-slope),(x,brow_y+1),(x+5,brow_y+slope)],2.2,INK,z))
    if mood=="surprised" or (gesture=="talk" and math.sin(phase*math.tau*2)>0):
        out.append(print_disk(0,151,4.4,5.1,INK,z))
    else:
        happy=mood=="happy"
        curve=[(x,153+(3.6 if happy else -2.5 if mood=="sad" else .8)*(x/9)**2)
               for x in np.linspace(-9,9,9)]
        out.extend(print_line(curve,2.7,INK,z))
    if glasses:
        for x in (-12.,12.):
            pts=[(x-8,158),(x+8,158),(x+8,174),(x-8,174),(x-8,158)]
            out.extend(print_line(pts,2.4,INK,z+.15))
        out.extend(print_line([(-4,166),(4,166)],2.,INK,z+.15))
    return out

def _garment(p):
    z=19.2; out=[]
    # Bonded graphic panels, not free-floating patches.
    if p["uniform"]=="business":
        out.append(print_polygon([(-17,129),(17,129),(8,92),(-8,92)],"#f1eadc",z))
        out.append(print_polygon([(-3.5,119),(3.5,119),(5,99),(0,94),(-5,99)],"#536d89",z+.1))
        out.append(print_polygon([(-4,124),(4,124),(3.5,119),(-3.5,119)],"#536d89",z+.1))
        for s in (-1,1):
            out.extend(print_line([(s*22,128),(s*9,109),(s*19,95)],1.3,"#233d50",z+.1))
    elif p["uniform"]=="work":
        for y in (100,111):
            out.append(print_polygon([(-28,y),(28,y),(28,y+4),(-28,y+4)],"#e9dc9b",z))
        out.extend(print_line([(0,80),(0,130)],1.5,"#42535a",z+.1))
    else:
        out.extend(print_line([(0,79),(0,129)],1.6,"#d4e2df",z))
        for s in (-1,1):
            x=s*17
            out.extend(print_line([(x-6,105),(x+6,105),(x+6,96),(x-6,96),(x-6,105)],1.4,"#d4e2df",z))
        # Printed shirt neckline, pocket flaps and zipper trim.
        out.append(print_polygon([(-10,128),(10,128),(5,119),(-5,119)],"#e4d5be",z+.08))
        for s in (-1,1):
            out.extend(print_line([(s*11,128),(s*6,120),(s*18,122)],1.7,"#e4d5be",z+.12))
            out.extend(print_line([(s*17-6,102),(s*17+6,102)],1.1,"#e4d5be",z+.12))
        for y in (88,101,114):
            out.append(print_disk(0,y,1.4,1.4,"#f3e1bd",z+.14,12))
    return out

def model(name,mood="happy",gesture="rest",phase=0.):
    p=identity(name)
    out,lift=_legs(p,gesture,phase)
    core=[
        box((59.,16.,36.),p["pants"],3.,(0,68.,0)),
        box((66.,58.,38.),p["body"],5.,(0,104.,0)),
        cylinder(11.,11.,p["head"],(0,136.5,0),bevel=1.8),
        box((56.,50.,52.),p["head"],11.8,(0,163.,0)),
    ]
    # Rounded molded toy headwear, distinct from the rectangular head.
    if p["hat"]=="cap":
        cap="#d6a83e"
        core.extend([loft([(181,0,-1,28,25),(184,0,-1,30,27),
                           (190,0,-1,28,25),(196,0,-1,19,18),
                           (199,0,-1,.2,.2)],cap,"plastic",32,3),
                     box((50.,5.,23.),mix(cap,"#55442b",.14),2.,(0,183.,29.)),
                     box((57.,5.,53.),cap,2.,(0,182.,-1.))])
    else:
        hair=p["hair"]
        core.extend([box((59.,22.,55.),hair,10.,(0,185.,-4.)),
                     box((57.,25.,14.),hair,6.,(0,173.,-21.)),
                     box((15.,20.,47.),hair,6.5,(-23.,176.,-4.)),
                     box((15.,14.,47.),hair,5.5,(23.,179.,-4.))])
        # Broad, continuous molded front sweep. The three lobes are sunk
        # into the cap, so the hair reads as one removable plastic piece.
        for j in range(3):
            core.append(ellipsoid((-10.+j*6.,183.+j*2.,20.-j*2.),
                        (20.,5.2,9.2),mix(hair,"#a17c59",.045*j),
                        "plastic",basis=rz(-.13),rings=12,segments=24))
    core+=_face(mood,phase,gesture,p["glasses"])+_garment(p)
    for sign in (-1,1):
        core+=_arm(sign,gesture,phase,p)
    out.extend(transform(m,(0,lift,0)) for m in core)
    return out
