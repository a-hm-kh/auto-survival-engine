"""A.6 metric calibration for the rich world, preserving approved toy anatomy.

200 nominal toy units represent a 1.75 m adult. Measurements are design
targets for ordinary compact urban scenes, not universal building codes.
"""
import numpy as np
from .character_mesh import Mesh,unit

UNITS_PER_METRE=200./1.75
ADULT_M=1.75
ROAD_CENTER=-80.
LANE_WIDTH=360. # 3.15 m
ROAD_MIN=ROAD_CENTER-LANE_WIDTH
ROAD_MAX=ROAD_CENTER+LANE_WIDTH
FRONT_LANE=ROAD_CENTER+LANE_WIDTH/2
BACK_LANE=ROAD_CENTER-LANE_WIDTH/2
CURB=10.
SIDEWALK_WIDTH=240. # 2.10 m clear design width
ROAD_SHIFT=180.
CAR_SCALE=(1.18,1.04,1.0)
CAR_WHEEL_RADIUS=35.
TREE_SCALE=(1.95,2.6,1.95)
STREET_LAMP_HEIGHT=675. # ~5.9 m
QUEUE_SPACING=600.

def metres(units):
    return units/UNITS_PER_METRE

def affine(parts,factors,origin=(0.,0.,0.),offset=(0.,0.,0.)):
    """Scale a coherent asset about its anchor, with inverse-transpose normals."""
    f=np.asarray(factors,dtype=float)
    if np.any(f<=0):raise ValueError("positive scale required")
    o=np.asarray(origin,dtype=float)
    return [Mesh((m.vertices-o)*f+o+np.asarray(offset),unit(m.normals/f),
                 m.triangles,m.color,m.material) for m in parts]

def road_z(z):
    # Widen the road without deforming any object on either sidewalk.
    if z<=-260.:return z-ROAD_SHIFT
    if z>=100.:return z+ROAD_SHIFT
    return ROAD_CENTER+(z-ROAD_CENTER)*2.

def road_anchor(point):
    x,y,z=point
    return (x,y,road_z(z))

def bounds(parts):
    v=np.concatenate([m.vertices for m in parts])
    return v.min(axis=0),v.max(axis=0)
