"""Helpers for the hd-gear item files: placement, slabs, textures and the shared materials. Shapes are centred, unlike those of _shelf_kit."""
import functools
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad import materials as rm
from packages.room_runtime_cad.materials import LazyPalette, canvas_tex  # noqa: F401

from ._lounge_geo import Batch, box_uv, cyl, extruded, lathe, mat4, planar, rbox, rod, rrect, tube  # noqa: F401


def M(x=0, y=0, z=0, ry=0, rx=0, rz=0, s=1):
    return mat4((x, y, z), (rx, ry, rz), s, order="YXZ")


def slab(w, d, t, r, bevel=0.002, curve=6):
    """Rounded slab lying flat: w (x) by d (z), y from 0 to t, rims rounded; its top shows a picture once. `curve` has no effect."""
    s = extruded(rrect(w, d, max(r, 0.0005)), t, max(0, min(bevel, t / 2 - 0.0002)))
    return planar_uv(s.moved(bd.Rot(X=-90)), w, d)


def planar_uv(g, w, d, x0=0, z0=0):
    """Picture from above over a w x d footprint centred at (x0, z0): u along +x, v along -z."""
    return planar(g, lambda p: np.c_[(p[:, 0] - x0) / w + 0.5, 0.5 - (p[:, 2] - z0) / d])


def tex(name, srgb=True, repeat=0):
    """Texture textures/office-v2/<name>. `srgb` has no effect: the map slot decides."""
    return rm.tex(f"office-v2/{name}", repeat or 1)


def item(name, x, y, z, ry=0, children=()):
    """Labelled group placed in room coords. children: parts, such as Batch.build().children."""
    return bd.Compound(label=name, children=list(children)).moved(bd.Location((1000 * x, -1000 * z, 1000 * y), (0, 0, math.degrees(ry))))


def physical(name, **p):
    """Material by explicit values: see pbr() in packages/room_runtime_cad/materials.py. Pictures fit each face, as the UVs of three's shapes do;
    box_uv(shape) turns them into metres."""
    p.pop("anisotropy", None)  # it needs tangents
    return rm.pbr(name, **{"fit": True, **p})


standard = physical


class Palette(LazyPalette):
    """Materials made on first use: mats.alu_dark is the one labelled aluDark."""

    def __getattr__(self, name):
        head, *rest = name.split("_")
        camel = head + "".join(x.capitalize() for x in rest)
        return super().__getattr__(name) if name.startswith("_") or camel == name else getattr(self, camel)


@functools.cache
def gear_materials():
    """Shared material set: one object, however often it is called."""
    def phys(name, **p):
        return lambda: physical(name, **p)

    def mapped(name, rough=None, nor=None, repeat=1, **p):
        def make():
            maps = {"roughness_map": rough, "normal_map": nor}
            return physical(name, **p, **{k: tex(f"desk-gear-{f}.jpg", repeat=repeat) for k, f in maps.items() if f})
        return make

    brushed = dict(rough="brushed_rough", nor="brushed_nor", repeat=4, normal_scale=0.15, metalness=1)
    return Palette({
        "alu": mapped("alu", **brushed, color="#c9ccd1", roughness=0.34, clearcoat=0.2, clearcoat_roughness=0.4),
        "aluDark": mapped("aluDark", **brushed, color="#5f6268", roughness=0.38),
        "chrome": phys("chrome", color="#d8dade", metalness=1, roughness=0.12),
        "steel": phys("steel", color="#bfc2c6", metalness=1, roughness=0.3),
        "blackPlastic": phys("blackPlastic", color="#141416", roughness=0.55, clearcoat=0.15, clearcoat_roughness=0.6),
        "blackGloss": phys("blackGloss", color="#0c0c0e", roughness=0.2, clearcoat=0.8, clearcoat_roughness=0.15),
        "blackMatte": phys("blackMatte", color="#101012", roughness=0.85),
        "rubber": mapped("rubber", nor="rubber_nor", repeat=6, color="#111113", roughness=0.9, normal_scale=0.4),
        "whitePlastic": phys("whitePlastic", color="#cdcdc9", roughness=0.42, clearcoat=0.3, clearcoat_roughness=0.4),
        "cable": phys("cable", color="#121213", roughness=0.55),
        "whiteCable": phys("whiteCable", color="#cfcfcc", roughness=0.5),
        "blueCable": phys("blueCable", color="#3d86d8", roughness=0.45),
        "orangeCable": phys("orangeCable", color="#ef6b24", roughness=0.5),
        "redCable": phys("redCable", color="#b3141b", roughness=0.5),
        "glassDark": phys("glassDark", color="#0b0d12", roughness=0.05, metalness=0.2, clearcoat=1),
        "nylon": mapped("nylon", nor="nylon_nor", repeat=10, color="#1a1b1e", roughness=0.82, normal_scale=0.6),
    })
