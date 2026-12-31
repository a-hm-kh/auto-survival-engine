"""A-Rebuild: original spatial character model and connected joint poses.

A separate model from the old illustrated rig. Real 3D surfaces and depth,
with deterministic CPU rendering and no paid services or third-party models.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import math
import numpy as np
from PIL import Image
from .character_mesh import Mesh,unit,mix,ellipsoid,loft,swept,patch,grid_mesh,rasterize,rotation_y

@dataclass(frozen=True)
class Body:
    shoulder: float
    hip: float
    waist: float
    head: float
    depth: float
    upper_arm: float=57.
    forearm: float=52.
    thigh: float=75.
    shin: float=72.

def identity(name):
    d=hashlib.sha256(str(name).encode()).digest()
    feminine=any(x in str(name).lower().split() for x in ("ava","mira","lina","sara","layla","woman"))
    return {
      "body":Body((34.,36.,38.)[d[0]%3] if feminine else (37.,39.,41.)[d[0]%3],
                  (28.,30.,32.)[d[1]%3] if feminine else (27.,29.,30.)[d[1]%3],
                  (22.,24.,25.)[d[2]%3],(35.,36.,37.)[d[3]%3],(17.,18.,19.)[d[4]%3]),
      "skin":("#e9b18c","#c98e6b","#f2c3a1","#a66d50","#dc9d78")[d[5]%5],
      "hair":("#593328","#352b29","#71452e","#272e34","#9d6941")[d[6]%5],
      "cloth":("#477eaa","#965746","#597e68","#c7923e","#76668d","#48888a")[d[7]%6],
      "pants":("#354855","#46464e","#555545")[d[8]%3],
      "iris":("#466b78","#62432c","#52654d")[d[9]%3],
      "long":feminine or d[10]%5==0,
      "outfit":"business" if "business" in name.lower() else "student" if "student" in name.lower() else
               "jacket" if feminine or d[11]%2==0 else "shirt",
      "glasses": "glasses" in name.lower() or d[12]%9==0
    }

def solve_limb(root,target,upper,lower,hint):
    """Two bone IK in XYZ, constant bone lengths, with stable bend plane."""
    root=np.array(root,dtype=float); target=np.array(target,dtype=float)
    axis=unit(target-root)
    length=np.clip(np.linalg.norm(target-root),abs(upper-lower)+1.,(upper+lower)*.996)
    wrist=root+axis*length
    along=(upper*upper-lower*lower+length*length)/(2*length)
    off=math.sqrt(max(0.,upper*upper-along*along))
    normal=np.asarray(hint,dtype=float)-axis*np.dot(hint,axis)
    if np.linalg.norm(normal)<1e-6:
        normal=np.cross(axis,(0.,0.,1.))
    if np.linalg.norm(normal)<1e-6:
        normal=np.cross(axis,(1.,0.,0.))
    return root,root+axis*along+unit(normal)*off,wrist

def pose(body,gesture="rest",phase=0.,held=False):
    arms=[]; legs=[]
    stride=math.cos(phase*math.tau*1.25)
    for sign in (-1,1):
        root=(sign*body.shoulder,275.,0.)
        target=(sign*(body.shoulder+5),168.,5.)
        hint=(sign*.5,0.,1.)
        if held and sign==1:
            target=(55.,238.,39.); hint=(1.,-1.,0.)
        elif gesture=="wave" and sign==1:
            target=(68.+5*math.sin(phase*math.tau),310.,16.); hint=(1.,-1.,.25)
        elif gesture=="point" and sign==1:
            target=(107.,264.,21.); hint=(0.,-1.,.5)
        elif gesture=="talk":
            target=(sign*65.,220.+sign*5*math.sin(phase*math.tau),35.); hint=(sign,-1.,.15)
        elif gesture=="think" and sign==1:
            target=(23.,314.,40.); hint=(1.,-1.,.1)
        elif gesture=="walk":
            target=(sign*(body.shoulder+5),173.,-sign*stride*22)
        arms.append(solve_limb(root,target,body.upper_arm,body.forearm,hint))
        swing=sign*stride if gesture=="walk" else 0.
        # One sole remains exactly grounded throughout the gait.
        lift=10*max(0.,swing)**1.6
        ankle=(sign*20.,14.+lift,swing*22)
        legs.append(solve_limb((sign*17.,158.,0.),ankle,body.thigh,body.shin,(0.,0.,1.)))
    return arms,legs

def tube_model(points,radii,color,material="skin",segments=22):
    return swept([(*p,r,r*.85) for p,r in zip(points,radii)],color,material,segments,3)

def limb_model(a,b,c,color,radii,material):
    # A shared elbow/knee ring and tangent ensure a continuous curved surface.
    return tube_model([a,a+(b-a)*.18,a+(b-a)*.75,b,
                       b+(c-b)*.28,b+(c-b)*.78,c],
                      radii,color,material)

def hand_model(elbow,wrist,sign,shape,skin):
    u=unit(wrist-elbow)
    side=unit(np.cross(u,(0.,0.,1.)))
    if np.linalg.norm(side)<.1:
        side=np.array((1.,0.,0.))
    front=unit(np.cross(side,u))
    basis=np.stack((side,u,front),axis=1)
    palm=wrist+u*7.5
    result=[ellipsoid(palm,(7.,10.,4.8),skin,basis=basis)]
    for i,length in enumerate((11.,14.,15.,12.)):
        off=(i-1.5)*3.25
        root=palm+u*6.5+side*off
        if shape=="wave" or (shape=="point" and i==0):
            end=root+u*length+side*off*.17+front*1.
            mid=root+(end-root)*.55
        else:
            end=root+u*(length*.55)+front*(5.5 if shape=="grip" else 4.)
            mid=root+u*(length*.55)+front*1.7
        result.append(tube_model([root,mid,end,end+u*.7],[2.05,1.85,1.45,.25],skin,segments=12))
    thumb=palm-side*sign*5-u*2
    tip=thumb-side*sign*4.5+u*5+front*2
    result.append(tube_model([thumb,(thumb+tip)*.5,tip,tip+u*.8],[3.,2.7,2.,.3],skin,segments=14))
    return result

def profile_z(rows,x,y):
    a=np.asarray(rows)
    rx=max(.5,np.interp(y,a[:,0],a[:,3]))
    rz=np.interp(y,a[:,0],a[:,4]); center=np.interp(y,a[:,0],a[:,2])
    return center+rz*math.sqrt(max(.02,1-(x/rx)**2))

def surface_strip(rows,left,right,y0,y1,color,material,offset=.7,steps=22):
    grid=[]
    for t in np.linspace(0,1,steps):
        y=y0+(y1-y0)*t
        l=left(t);r=right(t)
        grid.append([(x,y,profile_z(rows,x,y)+offset) for x in np.linspace(l,r,12)])
    return patch(grid,color,material)

def face_model(identity,mood,gesture,phase):
    skin,hair=identity["skin"],identity["hair"]
    h=identity["body"].head
    rows=[(303,0,-1,.1,.1),(308,0,4,13,13),(316,0,3,25,24),
          (329,0,0,h*.96,29),(346,0,-1,h,31),(361,0,-3,h*.96,30),
          (375,0,-4,h*.72,25),(383,0,-5,h*.37,14),(386,0,-5,.1,.1)]
    out=[loft(rows,skin,segments=44,steps=4)]
    for sign in (-1,1):
        out.append(ellipsoid((sign*(h-1),340.,-1.),(7.,12.,7.),skin))
        out.append(ellipsoid((sign*(h+3),341.,3.),(3.4,7.,3.4),mix(skin,"#b36b63",.22)))
    blink=2.82<phase%3.7<2.98
    open_y=(11.2 if mood=="surprised" else 8.5 if mood=="angry" else 9.4)
    if blink: open_y=.7
    for sign in (-1,1):
        x=sign*15.2; y=350.
        z=profile_z(rows,x,y)
        angle=sign*.24
        basis=rotation_y(angle); forward=basis[:,2]
        center=np.array([x,y,z-.7])
        # Soft orbital rim; eye projects only a few units above facial surface.
        out.append(ellipsoid(center,(11.4,open_y+1.7,4.3),mix(skin,"#966350",.12),basis=basis))
        if not blink:
            eye=center+forward*.8
            out.append(ellipsoid(eye,(10.2,open_y,4.5),"#fff5e7","eye",basis=basis))
            iris=eye+forward*4.0+np.array([.8,0.,0.])
            out.append(ellipsoid(iris,(5.9,6.4,1.65),identity["iris"],"eye",basis=basis))
            out.append(ellipsoid(iris+forward*1.45,(3.7,4.0,.75),"#22282a","eye",basis=basis))
            out.append(ellipsoid(iris+forward*2.1+np.array([-1.8,2.3,0.]),(1.5,1.55,.45),"#fffdf5","eye",basis=basis,rings=9,segments=16))
            out.append(ellipsoid(iris+forward*2.05+np.array([1.9,-1.8,0.]),(.65,.65,.3),"#f8fbff","eye",basis=basis,rings=8,segments=12))
        # Sculpted eyebrow; curved across the orbital plane.
        brow_y=364.+(2.5 if mood=="surprised" else -1.5 if mood=="angry" else 0.)
        brow=[]
        for t in np.linspace(-1,1,7):
            xx=x+t*10
            yy=brow_y+2.5*(1-t*t)+sign*t*(1.5 if mood=="angry" else .7)
            brow.append((xx,yy,profile_z(rows,xx,yy)+1.8))
        out.append(tube_model(brow,[.35,1.5,2.0,2.05,1.7,1.1,.3],hair,"hair",16))
    # Anatomical nose bridge and tip, each partially embedded into the head.
    out.append(ellipsoid((0,343,30.),(4.8,9.5,5.8),skin))
    out.append(ellipsoid((0,336,33.5),(6.4,5.4,6.8),mix(skin,"#d58367",.11)))
    for sign in (-1,1):
        out.append(ellipsoid((sign*3.8,333.6,36.1),(2.,1.25,1.65),mix(skin,"#8e5046",.43)))
    smile=mood=="happy"
    opening=3.8 if smile else 5.8 if mood=="surprised" else 1.0
    if gesture=="talk":
        opening=1.8+4.*(.5+.5*math.sin(phase*math.tau*2.1))
    mw=12.7 if smile else 10.5
    def mouth_grid(teeth=False):
        g=[]
        for t in np.linspace(-1,1,29):
            x=mw*t*(.87 if teeth else 1.)
            y=321.8+(3.2 if smile else -1.1 if mood=="sad" else .5)*t*t
            arch=math.sqrt(max(.001,1-t*t))
            top=y+opening*.38*arch
            bottom=y-opening*.66*arch
            if teeth:
                bottom=top-opening*.42*arch
                top-=.25
            g.append([(x,yy,profile_z(rows,x,yy)+(1.25 if teeth else .95)) for yy in np.linspace(bottom,top,5)])
        return g
    out.append(patch(mouth_grid(),mix(skin,"#713d38",.75),"mouth"))
    if opening>3.0 and mood!="surprised":
        out.append(patch(mouth_grid(True),"#fff1dc","teeth"))
    lip=[]
    for t in np.linspace(-1,1,9):
        x=mw*t
        y=321.5+(3.2 if smile else .5)*t*t-opening*.68*math.sqrt(max(0,1-t*t))
        lip.append((x,y,profile_z(rows,x,y)+.8))
    out.append(tube_model(lip,[.18,.6,.85,1.,1.,1.,.85,.6,.18],mix(skin,"#ba7164",.30),segments=12))
    if identity["glasses"]:
        frame="#35343b"
        for sign in (-1,1):
            x=sign*15.2
            ring=[]
            for t in np.linspace(0,math.tau,33):
                xx=x+12.6*math.cos(t); yy=350+12*math.sin(t)
                ring.append((xx,yy,profile_z(rows,xx,yy)+7.3))
            out.append(tube_model(ring,[1.45]*len(ring),frame,"leather",10))
        out.append(tube_model([(-3.5,351.,35.5),(0,353.,37.),(3.5,351.,35.5)],[1.3]*3,frame,"leather",12))
    return out

def hair_model(ident):
    """Continuous scalp shell with sculpted swept locks, not flat lines."""
    h=ident["body"].head; color=ident["hair"]
    grid=[]
    n=48
    for t in np.linspace(.001,1,23):
        ring=[]
        for a in np.arange(n)*math.tau/n:
            front=math.sin(a)
            end=1.55-.34*front
            p=t*end
            x=(h+3)*math.sin(p)*math.cos(a)
            y=350+41*math.cos(p)
            z=-5+34*math.sin(p)*math.sin(a)
            ring.append((x,y,z))
        grid.append(ring)
    grid=np.asarray(grid)
    normal=unit((grid-np.array((0,350,-5)))/np.array(((h+3)**2,41**2,34**2)))
    out=[grid_mesh(grid,normal,color,"hair")]
    # Sculpted broad locks follow a common swept direction.
    for j in range(5):
        x=-26+j*7.2
        points=[(x-5,368,20-j*.8),(x-6,378,20-j*.3),(x+3,389-j*.8,13),
                (x+16,391-j*.9,2),(x+22,383,-7)]
        out.append(swept([(*p,r,r*.70) for p,r in zip(points,(.5,5.8,6.0,4.3,.4))],
                         mix(color,"#c59165",.045+(j%2)*.035),"hair",20,3))
    if ident["long"]:
        for sign in (-1,1):
            for j in range(3):
                x=sign*(h-3+j*4)
                pts=[(sign*(h-7),365,-8-j*3),(x,349,-12-j*3),
                     (x+sign*2,325,-14-j*3),(x-sign*2,305,-10-j*3),
                     (x+sign*4,288+j*4,-6-j*3)]
                out.append(swept([(*p,r,r*.85) for p,r in zip(pts,(5.,9.,10.,8.,.8))],
                                 mix(color,"#a96f49",.04*j),"hair",22,3))
    return out

def body_model(ident,arms,legs,gesture,held):
    b=ident["body"]; skin=ident["skin"]; cloth=ident["cloth"]; pants=ident["pants"]
    jacket=ident["outfit"] in ("business","student","jacket")
    shirt="#e9e3d8" if jacket else cloth
    outer=("#567c9a" if ident["outfit"]=="student" else cloth)
    out=[]
    # Pelvis, waist, ribcage and sloping shoulders are one continuous loft.
    torso=[(152,0,0,.2,.2),(157,0,0,b.hip*.78,b.depth*.78),
           (174,0,0,b.hip,b.depth),(199,0,0,b.waist,b.depth*.80),
           (224,0,0,b.waist+3,b.depth*.89),(253,0,1,b.shoulder*.87,b.depth),
           (272,0,0,b.shoulder,b.depth*.88),(284,0,-1,b.shoulder*.76,b.depth*.62),
           (291,0,0,13,10),(294,0,0,.2,.2)]
    out.append(loft([(137,0,0,.3,.3),(148,0,0,b.hip*.85,15),
                     (166,0,0,b.hip,17),(177,0,0,b.hip*.93,14),(179,0,0,.3,.3)],
                     pants,"cloth",32,3))
    for sign,(a,k,w) in zip((-1,1),legs):
        out.append(limb_model(a,k,w,pants,[15.,15.,11.5,10.2,11.,8.2,7.9],"cloth"))
        # Rounded toe box and separate sole, anchored to the ankle.
        x,y,z=w
        out.append(ellipsoid((x,y-10.6,z+8),(10.2,3.4,18.5),"#303136","leather"))
        out.append(ellipsoid((x,y-5.6,z+7),(10.,8.1,17.4),"#494344","leather"))
        out.append(ellipsoid((x,y-3.6,z-1),(9.3,9.2,10.),"#494344","leather"))
    out.append(loft(torso,outer if jacket else shirt,"cloth",40,4))
    # Cylindrical neck sinks into the clavicle and supports the head.
    out.append(loft([(278,0,-1,11.,10.),(289,0,0,10.4,9.7),(308,0,0,10.5,10.),
                     (315,0,0,8.,8.)],skin,material="skin",segments=28,steps=3))
    for sign,(a,e,w) in zip((-1,1),arms):
        out.append(limb_model(a,e,w,skin,[10.2,10.4,8.6,7.6,8.1,5.8,5.1],"skin"))
        if jacket:
            cuff=e+(w-e)*.83
            out.append(limb_model(a,e,cuff,outer,[12.,12.4,10.5,9.3,9.7,7.6,7.3],"cloth"))
            out.append(tube_model([cuff-(w-e)*.07,cuff,cuff+(w-e)*.02],
                                  [7.6,7.7,7.5],mix(outer,"#343c47",.16),"cloth"))
        else:
            cuff=a+(e-a)*.53
            out.append(tube_model([a,a+(e-a)*.18,cuff,cuff+(e-a)*.025],
                                  [11.7,12.2,10.2,10.0],shirt,"cloth"))
        shape="grip" if held and sign==1 else gesture if sign==1 else "rest"
        out.extend(hand_model(e,w,sign,shape,skin))
    if jacket:
        out.append(surface_strip(torso,lambda t:-9-3*(1-t),lambda t:9+3*(1-t),
                                 161,289,shirt,"cloth",.8))
        for sign in (-1,1):
            def l(t):
                return min(sign*(9+3*(1-t)),sign*(15+5*t))
            def r(t):
                return max(sign*(9+3*(1-t)),sign*(15+5*t))
            out.append(surface_strip(torso,l,r,165,285,mix(outer,"#ffffff",.07),"cloth",1.15))
        if ident["outfit"] in ("business","student"):
            tie="#485d78" if ident["outfit"]=="student" else "#66514c"
            out.append(surface_strip(torso,lambda t:-(2.8+2.6*(1-t)),lambda t:2.8+2.6*(1-t),
                                     194,281,tie,"cloth",1.8))
            out.append(ellipsoid((0,283,profile_z(torso,0,283)+1.2),(4.6,4.5,2.2),tie,"cloth"))
    # Shaped collar wings and subtle placket details.
    for sign in (-1,1):
        g=[]
        for t in np.linspace(0,1,9):
            y=277+12*t; x=sign*(6+6*t)
            g.append([(xx,y,profile_z(torso,xx,y)+1.3) for xx in np.linspace(x-4*(1-t),x+4*(1-t),7)])
        out.append(patch(g,mix(shirt,"#ffffff",.08),"cloth"))
    if not jacket:
        for y in (195,218,241,263):
            out.append(ellipsoid((0,y,profile_z(torso,0,y)+.8),(1.4,1.4,.9),mix(shirt,"#f5f0de",.5),"cloth",rings=8,segments=12))
    if held:
        a,e,w=arms[1]
        # A real solid phone in front of the gripping palm.
        out.append(ellipsoid(w+np.array((4.,11.,8.)),(10.,17.,2.7),"#263541","leather",rings=12,segments=20))
        out.append(ellipsoid(w+np.array((4.,11.,10.1)),(8.8,15.5,.75),"#7297ad","eye",rings=12,segments=20))
    return out

def character_model(name,mood="neutral",gesture="rest",phase=0.,held=False):
    ident=identity(name)
    arms,legs=pose(ident["body"],gesture,phase,held)
    return body_model(ident,arms,legs,gesture,held)+face_model(ident,mood,gesture,phase)+hair_model(ident)

def view_angle(composition,facing=1):
    text=str(composition).lower()
    if "rear view" in text: return math.pi
    if "profile view" in text: return math.pi*.5*facing
    if "front view" in text: return 0.
    if "three-quarter" in text or "three quarter" in text: return math.radians(38)*facing
    return math.radians(18)*facing

def render_character(image,actor,name,mood,phase,composition,mode,key,facing=1):
    meshes=character_model(name,mood,actor["gesture"],phase,actor.get("held_phone",False))
    s=actor["scale"]; cx=actor["cx"]; floor=actor["floor"]
    # Render within a clipped local rectangle, bounding memory even in closeups.
    l=max(0,math.floor(cx-160*s)); r=min(image.width,math.ceil(cx+160*s))
    t=max(0,math.floor(floor-410*s)); b=min(image.height,math.ceil(floor+12*s))
    if l>=r or t>=b:
        return
    ratio=min(1.,2.8/s)
    w=max(1,round((r-l)*ratio)); h=max(1,round((b-t)*ratio))
    layer,_=rasterize(meshes,w,h,s*ratio,(cx-l)*ratio,(floor-t)*ratio,
                     view_angle(composition,facing),key,mode)
    if layer.size!=(r-l,b-t):
        layer=layer.resize((r-l,b-t),Image.Resampling.LANCZOS)
    image.paste(layer,(l,t),layer)
