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
