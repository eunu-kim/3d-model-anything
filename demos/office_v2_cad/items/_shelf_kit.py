"""Kit of the built-in props (shelf props, skateboards, floor clutter). Shapes stand on y = 0, unlike those of _hd_gear_util."""
import functools
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad import materials as rm
from packages.room_runtime_cad.materials import canvas_tex  # noqa: F401

from . import _lounge_geo as geo
from ._hd_gear_util import Palette
from ._lounge_geo import Batch, box_uv, extruded, lathe, mat4, planar, rod, rrect  # noqa: F401

_plain = {}


def _as_drawn(m):
    """Upstream's Prop draws a plain finish darker (sRGB to linear twice) and with its roughness, metalness and coat in steps. Same look here."""
    p, v = m.pbr, m.pbr.values
    if geo._has_maps(m) or v.side or v.sheen or v.transmission or v.alpha_test or any(v.emissive or ()) or (v.opacity or 1) < 1:
        return m
    if id(m) not in _plain:
        metal, coat = v.metalness > 0.5, (v.clearcoat or 0) > 0.2
        color = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v.color]
        drawn = rm.tint(m, p.name, color=color, metalness=float(metal), roughness=max(0.05, math.floor(v.roughness * 5 + 0.5) / 5),
                        clearcoat=0.7 if coat else 0.0, clearcoat_roughness=0.2)
        _plain[id(m)] = (drawn, m)
    return _plain[id(m)][0]


class Prop(Batch):
    """One thing: Prop(name), add(...), done(pos, rot_y, rot)."""

    def add(self, shape, material, m=None, paint=None, name=None):
        return super().add(shape, _as_drawn(material), m, {k: _as_drawn(x) for k, x in (paint or {}).items()}, name)


def M(pos=(0, 0, 0), rot=(0, 0, 0), s=1):
    return mat4(pos, rot, s, order="YXZ")


def _stand(shape, h):
    return shape.moved(bd.Location((0, 0, h * 500)))


def rbox(w, h, d, r, seg=2):
    """Rounded box on y = 0, centred in x and z. `seg` has no effect."""
    return _stand(geo.rbox(w, h, d, r), h)


def box(w, h, d):
    return _stand(geo._box(w, h, d), h)


def cyl(rt, rb, h, seg=24, open=False):
    """Cylinder or cone on y = 0: see _lounge_geo.cyl."""
    return _stand(geo.cyl(rt, rb, h, seg, open), h)


def face(w, h, u0=0, v0=0, u1=1, v1=1):
    """Label facing -z, centred at (0, h/2): shows the part u0..u1, v0..v1 of the picture. No thickness: keep it 0.2 mm off what it sticks to."""
    f = bd.Face.make_rect(w * 1000, h * 1000, bd.Plane((0, 0, h * 500), x_dir=(-1, 0, 0), z_dir=(0, 1, 0)))
    return planar(f, lambda p: np.c_[u0 + (0.5 - p[:, 0] / w) * (u1 - u0), v0 + p[:, 1] / h * (v1 - v0)])


def tube(pts, r, radial=6, seg=0, closed=False):
    """See _lounge_geo.tube. `radial` and `seg` have no effect."""
    return geo.tube(pts, r, closed=closed)


def planar_xy(g, w, h, cx=0, cy=0, flip_u=False):
    """Picture from the front over a w x h rect centred at (cx, cy)."""
    def uv(p):
        u = (p[:, 0] - cx) / w + 0.5
        return np.c_[1 - u if flip_u else u, (p[:, 1] - cy) / h + 0.5]
    return planar(g, uv)


def planar_xz(g, w, d, cx=0, cz=0):
    """Picture from above over a w x d footprint: u along +x, v along -z."""
    return planar(g, lambda p: np.c_[(p[:, 0] - cx) / w + 0.5, 0.5 - (p[:, 2] - cz) / d])


def tex(name, srgb=True, repeat=0, aniso=8):
    """Texture textures/office-v2/shelf-props-<name>. `srgb` and `aniso` have no effect."""
    return rm.tex(f"office-v2/shelf-props-{name}", repeat or 1)


def pbr(set, repeat, diff=True, n_scale=1, name=None, **o):
    """The files <set>_diff, _nor, _rough at `repeat` tiles per metre."""
    maps = {"map": tex(f"{set}_diff.jpg", repeat=repeat)} if diff else {}
    return rm.pbr(name or set, **maps, normal_map=tex(f"{set}_nor.jpg", repeat=repeat), roughness_map=tex(f"{set}_rough.jpg", repeat=repeat),
                  normal_scale=n_scale, **o)


def label_mat(file, **o):
    """Material with the picture `file` once on a face."""
    return rm.pbr(file, map=tex(file), **{"roughness": 0.55, "fit": True, **o})


@functools.cache
def kit_materials():
    """The common materials: one object, however often it is called."""
    def phys(name, **p):
        return lambda: rm.pbr(name, **p)

    def metal(name, n_scale, **p):
        return lambda: pbr("metal", 6, diff=False, n_scale=n_scale, name=name, **p)

    return Palette({
        "silver": metal("silver", 0.15, color="#e6e4e0", metalness=1, roughness=0.14),
        "chrome": phys("chrome", color="#f0f0f0", metalness=1, roughness=0.06),
        "brushedAlu": metal("brushedAlu", 0.2, color="#c9ccd1", metalness=1, roughness=0.32),
        "pewter": metal("pewter", 0.6, color="#7a7266", metalness=0.9, roughness=0.5),
        "brass": metal("brass", 0.5, color="#b48a47", metalness=1, roughness=0.34),
        "oldBrass": metal("oldBrass", 0.8, color="#7c5c30", metalness=0.9, roughness=0.52),
        "steel": phys("steel", color="#9a9ea4", metalness=1, roughness=0.3),
        "whiteGloss": phys("whiteGloss", color="#f2f1ee", roughness=0.35, clearcoat=0.8, clearcoat_roughness=0.15),
        "whiteMatte": phys("whiteMatte", color="#ecebe7", roughness=0.6),
        "blackGloss": phys("blackGloss", color="#141416", roughness=0.3, clearcoat=0.7, clearcoat_roughness=0.2),
        "blackMatte": phys("blackMatte", color="#19191b", roughness=0.62),
        "rubber": phys("rubber", color="#111112", roughness=0.85),
        "cable": phys("cable", color="#141415", roughness=0.5, clearcoat=0.3),
        "whiteCable": phys("whiteCable", color="#e9e9e6", roughness=0.45),
        "clearBin": phys("clearBin", color="#dfe6ea", roughness=0.1, opacity=0.13, side=2, clearcoat=1, clearcoat_roughness=0.05, specular_intensity=1),
        "clearLid": phys("clearLid", color="#d9e1e6", roughness=0.12, opacity=0.2, side=2, clearcoat=1),
        "glass": phys("glass", color="#f4f8fa", roughness=0.03, opacity=0.16, side=2, specular_intensity=1),
        "oldwood": lambda: pbr("oldwood", 2.2, roughness=0.75, n_scale=0.8),
        "cardboard": lambda: pbr("cardboard", 3, roughness=1, n_scale=0.6),
        "metalMaps": lambda: pbr("metal", 6, diff=False, name="metalMaps"),
    })


_tints = {}


def tint(m, color, **o):
    """Copy of a material with another color, and other values in `o`. Equal calls give the same object."""
    key = (id(m), color, *sorted(o.items()))
    if key not in _tints:
        name = "-".join([m.pbr.name, color.lstrip("#"), *(str(v) for _, v in sorted(o.items()))])
        _tints[key] = (rm.tint(m, name, color=color, **o), m)
    return _tints[key][0]


def _strand(pts, r):
    """A tube that leaves out the points where the path turns too sharply for it."""
    while True:
        try:
            return geo.tube(pts, r, step=20)
        except ValueError:
            if len(pts) < 4:
                raise
            d = np.diff(np.array(pts), axis=0)
            n = np.linalg.norm(d, axis=1)
            worst = (d[1:] * d[:-1]).sum(1) / (n[1:] * n[:-1]) + np.minimum(n[1:], n[:-1]) / (20 * r)  # a short leg is as bad as a sharp turn
            del pts[int(np.argmin(worst)) + 1]


def tangle(rand, cx, cy, cz, w, h, d, n=6, r=0.0035):
    """Messy pile of cables filling a box (y up from cy), denser toward the bottom, with a few loose coils on top. One shape."""
    out = []
    for _ in range(n):
        x, y, z, pts = (rand() - 0.5) * w, rand() * h * 0.5, (rand() - 0.5) * d, []
        for i in range(10 + int(rand() * 8)):
            pts.append((cx + x + i * 1e-4, cy + r + y + (i % 2) * 2e-4, cz + z))
            x = max(-w / 2, min(w / 2, x + (rand() - 0.5) * w * 0.55))
            z = max(-d / 2, min(d / 2, z + (rand() - 0.5) * d * 0.55))
            y = max(0, min(h, y * 0.6 + rand() * rand() * h))
        out.append(_strand(pts, r * (0.8 + rand() * 0.5)))
    for _ in range(max(1, n // 4)):
        R, pts = min(w, d) * (0.18 + rand() * 0.12), []
        ox, oz, tilt = (rand() - 0.5) * (w - 2 * R), (rand() - 0.5) * (d - 2 * R), (rand() - 0.5) * 0.6
        for i in range(29):
            a = i / 28 * math.pi * 2 * 2.4
            rr = R * (0.85 + rand() * 0.25)
            pts.append((cx + ox + math.cos(a) * rr, cy + h * 0.7 + math.sin(a) * rr * tilt + i * 0.0006, cz + oz + math.sin(a) * rr))
        out.append(_strand(pts, r))
    return bd.Compound(out)
