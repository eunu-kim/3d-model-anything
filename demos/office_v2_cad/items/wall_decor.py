import functools
import math

import build123d as bd
import numpy as np

from demos.office_v2_cad.items._lounge_geo import Batch, extruded, rbox, rrect, tube
from demos.office_v2_cad.items._hd_gear_util import M, physical, planar, tex
from demos.office_v2_cad.parts.types import PartContext
from packages.room_runtime_cad.helpers import mesh, sweep
from packages.room_runtime_cad.materials import DOUBLE, pbr

# Small wall things:
# - the two framed corn-meal sacks on wall 8 ("Log Cabin" self-rising meal mix above, "Fresh Ground bolted white
#   corn meal, Gregory's Mill" below). The art is the real print: each rectified from the posed photos onto the
#   wall plane, SIFT-registered and composited (Log Cabin: photos 41 + 40 + 42; Fresh Ground: photo 102 + 43/44),
#   the parts hidden behind the Neewer softbox in every photo filled from the mirrored mat / plain paper.
#   Frames: thin walnut-stained moulding with a rounded face and a white bevel-cut mat.
# - switch plates + outlets (Decora style) on wall 7 (smart dimmer, paddle switch, duplex with two plugs)
#   and on the east wall (coax, duplexes).


@functools.cache
def plate_geo(w, h, t, r=0.003, bevel=0.0022):
    """plate with a softly bevelled front edge, back at z=0"""
    s = extruded(rrect(w, h, r + bevel), t)
    front = [e for f in s.faces() if f.normal_at().Y < -0.999 for e in f.edges()]
    f = s.fillet(bevel * 1000, front)
    vars(f).update({k: v for k, v in vars(s).items() if k.startswith("_kit_")})
    return f


def quad(p0, c, p1, n=6):
    return [((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * c[0] + t * t * p1[0], (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * c[1] + t * t * p1[1])
            for t in np.linspace(0, 1, n + 1)[1:]]


@functools.cache
def frame_moulding(fw, fh, face, depth):
    """profile swept round the rectangle: rounded outer face, flat back, rebate on the inside (four mitred bars)"""
    prof = [(0, 0), (face, 0), (face, 0), (face, depth * 0.55), *quad((face, depth * 0.55), (face, depth), (face * 0.45, depth)),
            *quad((face * 0.45, depth), (0.001, depth), (0, depth * 0.7))]
    path = [(-fw / 2, -fh / 2, 0), (fw / 2, -fh / 2, 0), (fw / 2, fh / 2, 0), (-fw / 2, fh / 2, 0)]  # counter-clockwise: the profile's s runs inward
    return sweep(prof, path, (0, 0, 1), closed=True)


@functools.cache
def ground_hole(r):
    return extruded((bd.Plane.XZ * bd.Face(bd.Wire([bd.CenterArc((0, 0), 1000 * r, 180, 180), bd.Line((1000 * r, 0), (-1000 * r, 0))]))), 0.0004)


@functools.cache
def hex_nut(r, h):
    return bd.Rot(X=90) * (bd.Pos(0, 0, -500 * h) * bd.extrude(bd.RegularPolygon(1000 * r, 6), 1000 * h))


def build(ctx: PartContext):
    log_cabin, fresh_ground = "decor-print-logcabin.jpg", "decor-print-freshground.jpg"

    # ------------------------------------------------------------------ framed prints on wall 8
    wood = physical("print-frame", color="#5a321c", roughness=0.42, clearcoat=0.35, clearcoat_roughness=0.4, side=DOUBLE)
    # glazing: a faint reflective sheet (no transmission pass: it's expensive and the art sits right behind it)
    glass = pbr("print-glass", color="#ffffff", roughness=0.05, opacity=0.1, specular_intensity=1)
    backing = physical("print-back", color="#3b2a1f", roughness=0.9)
    FW, FH, FACE, DEPTH = 0.42, 0.555, 0.018, 0.024
    moulding = frame_moulding(FW, FH, FACE, DEPTH)
    aw, ah = FW - 2 * FACE + 0.004, FH - 2 * FACE + 0.004
    for i, (file, v) in enumerate(((log_cabin, 1.67), (fresh_ground, 1.03))):
        b = Batch(f"corn-meal-print-{i}")
        b.box(backing, (FW - 0.01, FH - 0.01, 0.006), (0, 0, 0.003))  # backing board edge (dark) visible from the side
        art = planar(extruded(rrect(aw, ah, 0.0001), 0.0004), lambda p: np.c_[p[:, 0] / aw + 0.5, p[:, 1] / ah + 0.5])
        b.add(art, physical(f"print-art-{i}", map=tex(file), roughness=0.75), M(z=0.0078))
        b.add(extruded(rrect(aw, ah, 0.0001), 0.0004), glass, M(z=0.0118))
        b.add(moulding, wood)
        ctx.on_wall(8, b.build(), 0.27, v, 0)

    # ------------------------------------------------------------------ switches + outlets
    white = physical("plate-white", color="#f3f2ee", roughness=0.32, clearcoat=0.4, clearcoat_roughness=0.3)
    slot = physical("plate-slot", color="#1c1c1e", roughness=0.6)
    plug = physical("plug", color="#141416", roughness=0.5)
    chrome = physical("coax", color="#d0d2d6", metalness=1, roughness=0.22)
    led = physical("dimmer-led", color="#000000", emissive="#6f8dff", emissive_intensity=2.5)

    def plate(role, wall, u, v, kind, plugs=0):
        b = Batch(f"plate-{role}")  # role: what the plate serves or sits beside
        add = lambda shape, m, x=0, y=0, z=0, **rot: b.add(shape, m, M(x, y, z, **rot))
        if kind == "smart":
            # smart dimmer: a thick glossy white slab with a touch strip + LED column (photos 42, 43, 102)
            add(plate_geo(0.074, 0.118, 0.006, 0.004), white)
            add(rbox(0.056, 0.1, 0.012, 0.004), white, 0, 0, 0.009)
            for k in range(4):
                b.cyl(led, 0.0012, 0.0002, (0, 0.022 - k * 0.012, 0.0151), axis="z", seg=8)
            b.box(slot, (0.008, 0.0015, 0.001), (0, -0.04, 0.0152))
        elif kind == "rocker":
            add(plate_geo(0.07, 0.115, 0.006), white)
            add(rbox(0.034, 0.066, 0.008, 0.002), white, 0, 0, 0.007, rx=0.06)
        elif kind == "duplex":
            add(plate_geo(0.07, 0.115, 0.006), white)
            for y in (-0.021, 0.021):
                add(rbox(0.034, 0.028, 0.006, 0.005), white, 0, y, 0.007)
                for x in (-0.006, 0.006):
                    b.box(slot, (0.002, 0.007, 0.001), (x, y + 0.003, 0.0102))
                add(ground_hole(0.0025), slot, 0, y - 0.006, 0.0100)
            b.cyl(white, 0.003, 0.002, (0, 0, 0.0065), axis="z", seg=12)
        else:
            add(plate_geo(0.07, 0.115, 0.006), white)
            for y in (-0.02, 0.02):
                b.cyl(chrome, 0.0055, 0.018, (0, y, 0.014), axis="z", seg=16)
                add(hex_nut(0.0075, 0.004), chrome, 0, y, 0.008)
        for i in range(plugs):
            y = 0.021 if i == 0 else -0.021
            add(rbox(0.022, 0.026, 0.024, 0.004), plug, 0, y, 0.022)
            b.add(tube([(0, y - 0.012, 0.028), (0.003, y - 0.05, 0.034), (0.008, -v * 0.5, 0.04), (0.012, -v + 0.012, 0.045)], 0.0032, 6), plug)
        ctx.on_wall(wall, b.build(), u, v, 0)

    plate("softbox-dimmer", 7, 0.545, 1.62, "smart")  # photos 42, 43, 96, 102
    plate("softbox-switch", 7, 0.545, 1.28, "rocker")
    plate("softbox-duplex", 7, 0.52, 0.29, "duplex", 2)  # the stand's lights plug in here (photo 44)
    plate("bass-trap-coax", 0, 3.448, 0.27, "coax")  # photos 20-22
    plate("bass-trap-duplex", 0, 3.548, 0.28, "duplex", 1)
    plate("acoustic-panel-duplex", 0, 3.838, 0.25, "duplex", 1)
    plate("lounge-duplex", 0, 0.328, 0.35, "duplex", 1)  # behind the lounge chair (photos 9-11)
    return None
