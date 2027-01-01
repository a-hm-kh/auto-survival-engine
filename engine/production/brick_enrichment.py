"""Group A: molded streetscape, greenery and interior details."""
import math
import numpy as np
from .brick_assets import tile,molded,building,book
from .brick_geometry import cylinder,stud,rx,rz
from .character_mesh import ellipsoid,loft,mix

def profile(scene):
    value=scene.get("brick_environment","classic")
    if value not in ("classic","rich"):
        raise ValueError("brick_environment must be classic or rich")
    return value

def planter(x,y,z,flowers=False):
    out=[molded((60,18,38),"#b58c69",(x,y+9,z),2.),
         tile((52,2,30),"#76634c",(x,y+18,z))]
    for i in (-1,0,1):
        xx=x+i*17
        if flowers:
            out.append(cylinder(2.6,18,"#64874f",(xx,y+27,z),bevel=.5,segments=8))
            out.append(ellipsoid((xx,y+38,z),(9,5,9),
                "#d5a54b" if i==0 else "#bd6265","plastic",rings=7,segments=12))
        else:
            out.append(ellipsoid((xx,y+29+4*(i==0),z),(15,15,14),
                "#729c59","plastic",rings=9,segments=14))
    return out

def pine(x,y,z,height):
    out=[cylinder(12,height*.45,"#8b7054",(x,y+height*.225,z),bevel=2.,segments=12)]
    for i in range(3):
        low=y+height*(.25+i*.17);h=height*.42;r=height*(.22-i*.045)
        out.append(loft([(low,x,z,r*.68,r*.68),(low+h*.12,x,z,r,r),
            (low+h*.62,x,z,r*.50,r*.50),(low+h,x,z,.4,.4)],
            mix("#50795b","#a8bc76",i*.08),"plastic",20,2))
    return out

def bin_(x,y,z):
    return [molded((30,52,30),"#637e80",(x,y+26,z),4.),
            molded((34,7,34),"#465d66",(x,y+55,z),2.),
            tile((18,8,1),"#263c43",(x,y+46,z+15.5))]

def sign(x,y,z):
    return [molded((20,6,20),"#78848a",(x,y+3,z),1.),
            cylinder(3.6,225,"#687d83",(x,y+112.5,z),bevel=.8,segments=10),
            molded((58,38,5),"#497d93",(x,y+217,z),3.),
            tile((27,5,1),"#f0ead6",(x-3,y+217,z+3.1)),
            tile((13,4,1),"#f0ead6",(x+10,y+221,z+3.2),rz(-.6)),
            tile((13,4,1),"#f0ead6",(x+10,y+213,z+3.2),rz(.6))]

def city_fronts(night):
    # Same facade elevations/door sizes, but real shop widths and deep
    # footprints. Keep the front faces fixed as the buildings grow rearward.
    out=building(560,2,"#c3a58c",(-640,0,-662),"shop",night,depth=480.)
    out+=building(580,3,"#b1c7c4",(0,0,-684),"office",night,depth=600.)
    out+=building(520,2,"#c19b83",(640,0,-566),"shop",night,depth=456.)
    z=-379.
    out.append(molded((138,13,42),"#456f80",(0,257,z+16),2.))
    out.append(molded((136,24,6),"#d6d9c9",(0,284,z+3),2.))
    for i in range(5):
        out.append(tile((12,8,1),"#597d87",((i-2)*20,284,z+6.5)))
    for x in (-96,96):
        out.append(molded((74,9,30),"#e5d6be",(x,410,z+13),1.4))
        for xx in np.linspace(x-33,x+33,5):
            out.append(tile((3,32,3),"#546873",(xx,430,z+26)))
        out.append(molded((74,5,5),"#546873",(x,447,z+26),1.))
    for x,h,c in ((-920,960,"#9aaeb4"),(-310,1100,"#9aaeb4"),(310,850,"#a8b9b5"),(920,1050,"#b0b4ae")):
        out.append(tile((510,h,320),c,(x,h/2,-1250)))
        out.append(tile((518,12,328),"#758c96",(x,h+6,-1250)))
        for y in range(370,int(h)-30,92):
            for dx in (-68,0,68):
                out.append(tile((34,55,2),"#e2c785" if night else "#7797a6",(x+dx,y,-1089)))
    # Varied deep city blocks, with facade detail even in the far rows.
    from .brick_assets import place
    for x,h,c,z,angle in ((-1550,1180,"#7295a9",-1840,.18),(-930,1340,"#b58e75",-1940,-.12),
                         (-310,1080,"#82a49e",-1870,.08),(310,1390,"#768fae",-2040,-.17),
                         (930,1120,"#c1a27d",-1870,.20),(1550,1225,"#829e9b",-1950,-.12)):
        parts=[tile((450,h,340),c,(0,h/2,0)),
               tile((462,14,352),mix(c,"#536879",.25),(0,h+7,0))]
        for yy in range(90,h-40,112):
            for dx in (-80,0,80):
                parts.append(tile((43,62,2),"#eaca7b" if night else "#4b798f",(dx,yy,170.8)))
            parts.append(tile((2,62,62),"#eaca7b" if night else "#5c8596",(226,yy,0)))
        out+=place(parts,(x,0,z),angle)
    for x,z,h in ((-1800,-2750,1480),(-900,-2900,1750),(0,-2850,1500),(910,-2980,1680),(1840,-2800,1400)):
        out.append(tile((740,h,480),"#7796a4",(x,h/2,z)))
        for yy in range(150,h-50,180):
            for dx in (-155,0,155):
                out.append(tile((68,88,2),"#e0b96b" if night else "#557f91",(x+dx,yy,z+241)))
    return out

def fountain(x,y,z):
    return [cylinder(57,12,"#c5bd9f",(x,y+6,z),bevel=2.,segments=28),
            cylinder(49,5,"#719fb4",(x,y+13,z),bevel=1.,segments=28),
            cylinder(12,43,"#c9bfa5",(x,y+33,z),bevel=2.,segments=16),
            cylinder(30,7,"#d6cfb8",(x,y+57,z),bevel=1.4,segments=24),
            cylinder(24,3,"#80adbf",(x,y+62,z),bevel=.6,segments=24),
            cylinder(4,23,"#a9cbd3",(x,y+74,z),bevel=.8,segments=10)]

def art(x,y,z,w=100,h=78):
    return [molded((w,h,5),"#9d8061",(x,y,z),2.),
            tile((w-10,h-10,2),"#f0e9d7",(x,y,z+3.2)),
            tile((w*.31,h*.30,1),"#72959d",(x-w*.16,y-h*.1,z+4.8),rz(-.14)),
            tile((w*.31,h*.30,1),"#c1a36b",(x+w*.16,y+h*.1,z+4.8),rz(.14))]

def clock(x,y,z):
    out=[cylinder(27,5,"#657b83",(x,y,z),rx(math.pi/2),bevel=1.,segments=24),
         cylinder(23,2,"#f2ead8",(x,y,z+3),rx(math.pi/2),bevel=.45,segments=24)]
    for a in np.arange(12)*math.tau/12:
        out.append(tile((2.4,4.6,.8),"#65717a",(x+19*math.sin(a),y+19*math.cos(a),z+4.5),rz(-a)))
    out.append(tile((3,15,1),"#405461",(x-4,y+5,z+5),rz(.55)))
    out.append(tile((2.4,19,1),"#405461",(x+6,y-5,z+5.1),rz(1.)))
    return out

def cabinet(x,y,z,color):
    out=[molded((116,78,48),color,(x,y+39,z),3.),
         molded((120,7,52),mix(color,"#eee4d3",.19),(x,y+81,z),1.5)]
    for s in (-1,1):
        out.append(molded((52,65,3),mix(color,"#e4d2b6",.12),(x+s*27,y+40,z+25),1.))
        out.append(tile((4,16,4),"#596b71",(x+s*7,y+40,z+29)))
    return out

def distant_landscape(kind):
    """Overlapping terrain and tree bands, solid colors at all distances."""
    out=[]
    # Broad molded hills sit partly below the ground; silhouettes overlap.
    for x,z,rx_,h,rz_,c in (
        (-950,-1700,830,290,430,"#719856"),(0,-1940,890,390,500,"#638d50"),
        (980,-1710,850,320,450,"#77a05c"),(-1550,-2600,1150,480,600,"#5b884c"),
        (100,-2900,1450,580,650,"#688f55"),(1550,-2700,1100,470,580,"#56814e")):
        out.append(ellipsoid((x,-45,z),(rx_,h,rz_),c,"plastic",rings=10,segments=24))
    for row,z in enumerate((-1090,-1460,-2050)):
        for i in range(-5,6):
            x=i*(220+row*55)+(row%2)*115
            h=190+((i+7)*71+row*43)%150
            out+=pine(x,-2,z+((i+6)%3)*55,h)
    return out

def additions(kind,night):
    g=[]
    def add(parts,shadow=True):g.append((parts,shadow))
    if kind=="street":
        add(planter(-195,.7,-323));add(planter(175,.7,-322,True))
        add(bin_(-120,.7,-299));add(sign(310,.7,-330))
        add(planter(-185,.7,125,True));add(planter(184,.7,128))
    elif kind=="house":
        add(planter(-10,0,-325));add(planter(735,0,-390,True))
        add(planter(-191,.7,126,True));add(planter(176,.7,127))
        add(bin_(385,.7,125))
        for x,z,h in ((-850,-1000,450),(0,-1040,480),(790,-1050,460),(1090,-900,445)):
            add(pine(x,0,z,h),False)
        for x,h in ((-800,420),(0,455),(830,440)):
            add([tile((480,h,320),"#b8b5a0",(x,h/2,-1470))],False)
        add(distant_landscape(kind),False)
        for x,z in ((-360,-276),(380,-306)):
            add([molded((54,43,6),"#e6d6b9",(x,350,z+4),2.),
                 tile((42,31,2),"#7899a7",(x,350,z+8))],False)
    elif kind=="park":
        for x,z,h in ((-235,-465,270),(65,-500,310),(340,-510,280)):
            add(pine(x,-2,z,h))
        add(fountain(0,-2,-122))
        add(planter(-125,-2,-205));add(planter(145,-2,-210))
        add(planter(-125,-2,25,True));add(planter(130,-2,25,True))
        add(bin_(314,-2,12))
        for x,z,h in ((-550,-780,330),(-300,-710,280),(-60,-900,340),(230,-760,300),(510,-810,350)):
            add(pine(x,-2,z,h),False)
        add(distant_landscape(kind),False)
    else:
        add(clock(0,330,-272),False)
        if kind=="office":
            add(art(-105,220,-273,92,65),False);add(art(105,220,-273,92,65),False)
            add(cabinet(20,.6,-240,"#839b9c"))
            add(book((15,85.1,-239),"#bd7053"),False)
        elif kind=="living_room":
            add(art(-110,232,-273,140,92),False);add(art(115,225,-273,82,95),False)
            add(cabinet(65,.6,-235,"#ad8b6d"))
            add([molded((60,36,5),"#465966",(65,104,-234),2.),
                 tile((50,27,1),"#849ba3",(65,104,-230.7))],False)
            add(planter(-280,.6,-63))
        else:
            add(art(-180,333,-273,72,64),False);add(art(180,333,-273,72,64),False)
            add(cabinet(0,.6,-230,"#a9b7a4"))
            add(book((-25,85.1,-229),"#d6aa54")+book((21,85.1,-229),"#698e9e"),False)
    return g


def foreground_details(kind):
    """Low planted accents outside the cast's movement corridor."""
    if kind=="park":
        return planter(-245,-.4,385,True)+planter(245,-.4,395,True)
    if kind in ("street","house"):
        return planter(-245,.7,660,True)+planter(245,.7,670,True)
    return []
