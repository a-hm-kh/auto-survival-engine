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
            "hip":(205,211,217)[d[21]%3]}
