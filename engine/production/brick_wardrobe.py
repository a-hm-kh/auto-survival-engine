"""Stage 1.1: fitted molded cap and original garment decals.

The cap follows the rounded rectangular head, with a single closed curved
visor. Decals stay inside the planar front of the existing torso (no body
geometry or pose changes). Pure local geometry, no external assets.
"""
from __future__ import annotations
import math
import numpy as np
from .character_mesh import grid_mesh,unit,mix
from .brick_geometry import print_polygon,print_disk,print_line

CAP_COLOR="#d6a83e"
TORSO_PRINT_Z=19.14

def cap_crown(color=CAP_COLOR):
    """Broad fitted base, smooth dome and closed top."""
    rings=((180.,29.,27.),(181.,30.,28.),(183.,30.4,28.3),
           (186.,29.8,27.8),(189.,28.3,26.4),(192.,25.8,24.3),
           (195.,21.5,20.2),(197.5,15.,14.5),(199.,7.5,7.2),(199.5,.05,.05))
    grid=[]
    for y,rx,rz in rings:
        power=.55+.45*(y-180.)/19.5
        ring=[]
        for a in np.arange(48)*math.tau/48:
            ca,sa=math.cos(a),math.sin(a)
            ring.append((rx*math.copysign(abs(ca)**power,ca),y,
                         rz*math.copysign(abs(sa)**power,sa)-.6))
        grid.append(ring)
    g=np.asarray(grid)
    du=np.gradient(g,axis=0);dv=np.roll(g,-1,axis=1)-np.roll(g,1,axis=1)
    n=unit(np.cross(du,dv))
    radial=g-np.array((0.,180.,-.6))
    n=np.where((np.sum(n*radial,axis=-1)<0)[:,:,None],-n,n)
    return grid_mesh(g,n,color,"plastic")

def cap_visor(color=CAP_COLOR):
    """One shaped visor, joined to the crown, with real thickness and curved lip."""
    grid=[]
    for v in np.linspace(0,1,9):
        row=[]
        for u in np.linspace(-1,1,37):
            q=math.sqrt(max(0.,1-u*u))
            # Inner edge is embedded into the fitted crown. The outer edge
            # extends forward rather than forming a square shelf at the sides.
            x=u*(26.+2.*v)
            z=(15.+6.*q)*(1-v)+(18.+24.*q)*v
            y=183.1-1.7*u*u-v*(.25+.70*q)
            row.append((x,y,z))
        grid.append(row)
    top=np.asarray(grid)
    bottom=top-np.array((0.,2.15,0.))
    du=np.gradient(top,axis=0);dv=np.gradient(top,axis=1)
    n=unit(np.cross(du,dv))
    n=np.where((n[:,:,1]<0)[:,:,None],-n,n)
    parts=[grid_mesh(top,n,color,"plastic",wrap=False),
           grid_mesh(bottom,-n,mix(color,"#665135",.10),"plastic",wrap=False)]
    rim=np.concatenate((top[0],top[1:,-1],top[-1,-2::-1],top[-2:0:-1,0]))
    # Continuous side wall closes the top and underside around the perimeter.
    tangent=np.roll(rim,-1,axis=0)-np.roll(rim,1,axis=0)
    normals=unit(np.cross(tangent,np.array((0.,-1.,0.))))
    radial=rim-np.array((0.,182.,23.))
    normals=np.where((np.sum(normals*radial,axis=-1)<0)[:,None],-normals,normals)
    parts.append(grid_mesh(np.stack((rim,rim-np.array((0.,2.15,0.)))),
                           np.stack((normals,normals)),mix(color,"#665135",.07),"plastic"))
    return parts

def cap_meshes(color=CAP_COLOR):
    return [cap_crown(color),*cap_visor(color)]

def garment(p):
    """Coherent printed outfit designs; all pigments are bonded to the torso."""
    z=TORSO_PRINT_Z;out=[]
    body=p["body"]
    dark=mix(body,"#24343e",.55)
    light=mix(body,"#e9e9dd",.32)
    seam=mix(body,"#24343e",.34)
    def poly(points,color,level=0):
        out.append(print_polygon(points,color,z+level*.055))
    def line(points,width,color,level=1):
        out.extend(print_line(points,width,color,z+level*.055))
    def dot(x,y,r,color,level=2):
        out.append(print_disk(x,y,r,r,color,z+level*.055,12))
    def rect(x0,y0,x1,y1,color,level=0):
        poly([(x0,y0),(x1,y0),(x1,y1),(x0,y1)],color,level)
    if p["uniform"]=="business":
        shirt="#f1eadc"; tie="#536d89"
        poly([(-17,127),(17,127),(9,83),(-9,83)],shirt)
        for s in (-1,1):
            poly([(s*26,127),(s*15,127),(s*5,104),(s*19,114)],dark,1)
            poly([(s*19,114),(s*5,104),(s*10,86),(s*24,109)],seam,1)
            poly([(s*3,126),(s*13,126),(s*6,117)],"#fff8eb",2)
            line([(s*23,88),(s*16,88)],1.1,light,2)
        poly([(-3.7,119),(3.7,119),(5,91),(0,86),(-5,91)],tie,3)
        poly([(-4.2,123),(4.2,123),(2.8,118),(-2.8,118)],mix(tie,"#24343e",.18),4)
        rect(-25,112,-15,114,light,3)
        dot(0,84,1.1,"#d9c8ab",4)
    elif p["uniform"]=="work":
        # Hi-vis panels: two continuous vertical bands, two horizontal
        # bands, and a centered zipper; actual uniform keeps its base color.
        for s in (-1,1):
            rect(s*18-3,89,s*18+3,126,light)
            rect(s*18-1.6,89,s*18+1.6,126,"#eee0a2",1)
        for y in (91,101):
            rect(-26,y,26,y+4,"#d6c67e",2)
            rect(-26,y+1.4,26,y+2.6,"#f5e7b2",3)
        line([(0,82),(0,127)],1.8,dark,4)
        line([(0,118),(0,123)],2.5,"#c3c9c4",5)
        rect(-12,111,-4,116,mix(body,"#e1dfcf",.50),4)
        line([(-11,113.5),(-5,113.5)],.65,dark,5)
        for s in (-1,1):
            line([(s*7,126),(s*3,121)],1.4,light,5)
    else:
        # Casual open jacket: inner shirt, narrow lapels, sewn pockets
        # and a restrained seam color instead of thick white linework.
        poly([(-10,127),(10,127),(8,82),(-8,82)],"#e8dcc6")
        for s in (-1,1):
            poly([(s*11,127),(s*22,125),(s*10,113),(s*7,119)],light,1)
            line([(s*10,113),(s*9,84)],1.1,dark,2)
            x=s*19
            rect(x-5,94,x+5,104,seam,1)
            rect(x-4.2,95,x+4.2,103,mix(body,"#ffffff",.08),2)
            rect(x-5,102.5,x+5,104.5,light,3)
            dot(x,101,1.0,"#dfd5c1",4)
            line([(s*25,86),(s*13,86)],.95,seam,2)
            line([(s*24,119),(s*24,108)],.9,seam,2)
        for y in (89,101,113):
            dot(0,y,1.15,mix(body,"#27343b",.36),3)
    return out
