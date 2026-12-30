"""Anatomical proportions shared by drawing and staging.

The authoring rig uses a 390-unit coordinate system. A monotone remap
allocates a smaller head and longer legs without disconnecting joints.
The default remains intentionally stylised, not a photorealistic skeleton.
"""
from __future__ import annotations
import hashlib


def anatomical_y(y,head_ratio=.61,hip=211):
    # The original rig has chin at 124, shoulder at 150 and hip at 252.
    nodes=((0,0),(124,124*head_ratio),(150,105),(252,hip),(390,390))
    for (a,b),(c,d) in zip(nodes,nodes[1:]):
        if y<=c:
            return b+(y-a)*(d-b)/(c-a)
    return 390+y-390


def body_profile(name):
    d=hashlib.sha256(str(name).encode("utf8")).digest()
    return {"head_ratio":(.59,.62,.65)[d[19]%3],
            "head_width":(.72,.76,.80)[d[20]%3],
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
    return [(-1,-33-22*stride,20*max(0,stride)**1.5),
            (1,33-22*stride,20*max(0,-stride)**1.5)]


def torso_dimensions(profile,build):
    """Half widths in authoring coordinates, before the profile's x mapping."""
    # Deltoids belong to the arms. The chest outline no longer draws a second
    # swollen shoulder around them.
    return {"neck":13.5,"joint":38*build,"shoulder":44*build,
            "chest":42*build,"waist":35*build,"hem":38*build}
