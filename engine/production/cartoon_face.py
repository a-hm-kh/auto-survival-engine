"""Original face geometry for the deterministic cartoon drawing rig."""
from __future__ import annotations
import hashlib
import math


def head_contour(face,jaw_shape):
    """Continuous oval cranium, cheeks, rounded jaw and modest chin."""
    jaw=face*(.65,.77,.88)[jaw_shape]
    chin=face*(.22,.30,.39)[jaw_shape]
    return [
        ((0,5),(-face*.61,3),(-face*.94,17),(-face*.98,46)),
        ((-face*.98,46),(-face*1.02,71),(-face*.90,88),(-jaw,103)),
        ((-jaw,103),(-jaw*.76,113),(-chin,120),(0,122)),
        ((0,122),(chin,120),(jaw*.76,113),(jaw,103)),
        ((jaw,103),(face*.90,88),(face*1.02,71),(face*.98,46)),
        ((face*.98,46),(face*.94,17),(face*.61,3),(0,5)),
    ]


def facial_outline(skin):
    """Darkened local skin color, less harsh than a black face outline."""
    rgb=[int(skin[i:i+2],16) for i in (1,3,5)]
    target=(50,43,46)
    return "#"+"".join(f"{round(v*.48+t*.52):02x}" for v,t in zip(rgb,target))


def eye_layout(face,shape,mood,turn=0):
    """Paired feature proportions, relative to face width rather than fixed pixels."""
    spacing=face*(.405,.43,.415)[shape]
    width=face*(.215,.225,.235)[shape]
    opening=face*(.092,.105,.115)[shape]
    if mood=="surprised":
        opening*=1.34
    elif mood=="angry":
        opening*=.74
    elif mood=="happy":
        opening*=.88
    return [(sign*spacing+turn,width,opening) for sign in (-1,1)]


def nose_curve(shape,eyes,turn):
    length=(14,17,19)[shape]
    width=(3.1,4.0,4.8)[shape]
    return ((turn+1,eyes+4),(turn-1,eyes+length*.55),
            (turn-width,eyes+length),(turn+width*.72,eyes+length+1))


def mouth_expression(mood,gesture,phase,width):
    """Corners and opening vary continuously for speaking; no binary mouth switch."""
    width=width*.88
    if mood=="happy":
        return width,-3.5,5.0
    if mood=="surprised":
        return width*.57,0,9.0
    if mood=="sad":
        return width*.78,3.8,.9
    if mood=="angry":
        return width*.84,1.3,1.7
    if mood=="worried":
        return width*.72,2.0,3.0
    if gesture=="talk":
        pulse=(.5+.5*math.sin(phase*math.tau*2.1))**1.4
        return width*(.72+.19*pulse),-.5,.8+6.3*pulse
    return width,-.5,.65


def hairline_segments(face,style):
    """One coherent hair mass with four genuinely different hairlines."""
    f=face
    top=[
        ((-f*.98,57),(-f*1.13,32),(-f*.91,1),(-f*.43,-5)),
        ((-f*.43,-5),(-f*.13,-10),(f*.14,-10),(f*.45,-5)),
        ((f*.45,-5),(f*.93,1),(f*1.10,31),(f*.98,57)),
    ]
    variants=[
        [((f*.98,57),(f*.82,34),(f*.54,22),(f*.27,20)),
         ((f*.27,20),(-f*.17,39),(-f*.39,21),(-f*.69,30)),
         ((-f*.69,30),(-f*.86,35),(-f*.88,48),(-f*.98,57))],
        [((f*.98,57),(f*.88,38),(f*.82,25),(f*.61,28)),
         ((f*.61,28),(f*.46,19),(f*.33,34),(f*.14,28)),
         ((f*.14,28),(-f*.05,22),(-f*.22,35),(-f*.42,28)),
         ((-f*.42,28),(-f*.70,20),(-f*.88,33),(-f*.98,57))],
        [((f*.98,57),(f*.94,31),(f*.75,16),(f*.35,14)),
         ((f*.35,14),(f*.05,34),(-f*.44,35),(-f*.75,30)),
         ((-f*.75,30),(-f*.91,36),(-f*.92,49),(-f*.98,57))],
        [((f*.98,57),(f*.86,43),(f*.75,31),(f*.53,26)),
         ((f*.53,26),(f*.28,20),(f*.11,25),(0,16)),
         ((0,16),(-f*.14,27),(-f*.49,23),(-f*.70,32)),
         ((-f*.70,32),(-f*.87,39),(-f*.91,49),(-f*.98,57))],
    ]
    return top+variants[style]


def feature_profile(name):
    """Persistent small facial differences without changing skin or wardrobe."""
    d=hashlib.sha256(str(name).encode("utf8")).digest()
    return {"eye_y":(58.5,60.,61.5)[d[27]%3],
            "eye_width":(.95,1.,1.05)[d[28]%3],
            "mouth_y":(96.,98.,100.)[d[29]%3],
            "nose_width":(.9,1.,1.1)[d[30]%3],
            "brow_height":(11.5,12.5,13.5)[d[31]%3]}


def face_turn(look_to,held,gesture):
    # Mild off-axis feature placement only; deliberately not a full profile.
    return .10 if held or look_to else .065 if gesture in ("point","talk") else 0.


def turned_eyes(face,shape,mood,turn,profile):
    data=eye_layout(face,shape,mood,face*turn*.72)
    return [(x,w*profile["eye_width"]*(1+sign*turn*.72),
             opening*(1+sign*turn*.35))
            for sign,(x,w,opening) in zip((-1,1),data)]


def view_yaw(composition,look_to=False,held=False):
    text=str(composition).lower()
    if "three-quarter" in text or "three quarter" in text or "3/4 view" in text:
        return .32
    return .14 if look_to else .12 if held else 0.


def projected_head(face,jaw_shape,yaw):
    """Compress the far cheek, move the chin toward the view direction."""
    segs=head_contour(face,jaw_shape)
    if not yaw:
        return segs
    def p(x,y):
        amount=max(0,min(1,(y-36)/86))
        return (x*(1-yaw*.38 if x>0 else 1-yaw*.10)+face*yaw*.27*amount,y)
    return [tuple(p(x,y) for x,y in seg) for seg in segs]


def view_eyes(face,shape,mood,yaw,profile):
    """Near eye remains readable; far eye is foreshortened in the turn."""
    data=eye_layout(face,shape,mood,face*yaw*.62)
    return [(x,w*profile["eye_width"]*(1-yaw*(.63 if sign==1 else .12)),
             opening*(1-yaw*(.37 if sign==1 else .06)))
            for sign,(x,w,opening) in zip((-1,1),data)]
