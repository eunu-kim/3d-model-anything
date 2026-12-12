"""
The workstation: live-edge black-walnut slab on a black 3-stage standing-desk frame, two BenQ
RD280U programming monitors (28.2" 3:2, one landscape, one portrait) with the MoonHalo ring
glowing on their backs, on a black pole mount with articulated arms; the Apple Magic Keyboard
(Touch ID + numeric keypad, black keys) and a Logitech MX Master 3S; the boom-arm mic at the
west end.

Measured from the fused scan + photo projections (photos 13, 25, 26, 29, 88 projected onto the
desk plane): slab x 0.245..2.07, back edge z -0.865, live front edge z 0.155..0.172, top 0.825,
52 mm thick; legs at x 0.35 / 1.98. Landscape monitor top 1.42, portrait 0.90..1.52.
"""
import functools
import math

import build123d as bd
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.Geom import Geom_BSplineSurface
from OCP.collections import Array1_double, Array1_int, Array2_gp_Pnt
from OCP.gp import gp_Pnt
from scipy.interpolate import make_interp_spline

from packages.room_runtime_cad.materials import basic, canvas_tex, image_tex, pbr

from ._hd_gear_util import Batch, M, cyl, extruded, item, lathe, physical, planar, rbox, rod, rrect, standard, tex, tube
from ._lounge_geo import CatmullRom, _cad, _close, _outline_grid, _outward, _rows_face, _tag, apply

SLAB = {"x0": 0.245, "x1": 2.07, "back": -0.865, "top": 0.825, "thick": 0.052}
# texture frame of desk-slab-top.jpg
UVF = {"xa": 0.2, "xb": 2.11, "za": -0.9, "zb": 0.21}


def ease(t):
    return t * t * (3 - 2 * t)


def smooth(a, b, t):
    return ease(np.clip((t - a) / (b - a), 0, 1))


def live_z(x):
    """live front edge (room z of the top rim)"""
    base = 0.166 + 0.006 * np.sin(x * 5.3 + 0.9) + 0.0035 * np.sin(x * 13.1 + 2.2) + 0.0014 * np.sin(x * 41.0 + 0.4)
    return base - 0.012 * (1 - smooth(0, 0.16, x - SLAB["x0"])) - 0.01 * (1 - smooth(0, 0.16, SLAB["x1"] - x))


def hash2(i, j):
    """hashed lattice value, deterministic"""
    s = np.sin(i * 127.1 + j * 311.7) * 43758.5453
    return s - np.floor(s)


def vnoise(x, y):
    i, j = np.floor(x), np.floor(y)
    u, v = ease(x - i), ease(y - j)
    return (hash2(i, j) * (1 - u) + hash2(i + 1, j) * u) * (1 - v) + (hash2(i, j + 1) * (1 - u) + hash2(i + 1, j + 1) * u) * v - 0.5


@functools.cache
def noise_normal(size, scale, strength, seed, repeat=1):
    """tileable fine noise normal map (powder coat orange-peel, bead-blasted aluminium, plastic grain)"""
    h, amp, f = np.zeros((size, size)), 1.0, scale
    for _ in range(3):
        p = max(1, math.floor(size / f + 0.5))  # periodic: the lattice wraps at p
        X = np.arange(size) / size * p
        i = np.floor(X)
        u = ease(X - i)
        at = lambda a, b: hash2((a % p)[None, :] + seed * 17, (b % p)[:, None] + seed * 31)
        v = u[:, None]
        h += amp * ((at(i, i) * (1 - u) + at(i + 1, i) * u) * (1 - v) + (at(i, i + 1) * (1 - u) + at(i + 1, i + 1) * u) * v)
        amp, f = amp * 0.5, f * 2.3
    dx, dy = ((np.roll(h, -1, a) - np.roll(h, 1, a)) * strength for a in (1, 0))
    n = np.dstack([-dx, dy, np.ones_like(h)])
    return image_tex((n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5) * 255, repeat)


# ---------------------------------------------------------------------------------------------
# geometry helpers

def beam(a, b, w, h, r, up=(0, 1, 0)):
    """rounded box spanning a to b (its long axis), width w (horizontal-ish), height h: (shape, placement)"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    z = (b - a) / np.linalg.norm(b - a)
    x = np.cross(up, z)
    m = np.eye(4)
    m[:3, 0] = x / np.linalg.norm(x)
    m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(z, m[:3, 0]), z, (a + b) / 2
    return rbox(w, h, np.linalg.norm(b - a), r), m


def extrude(pts, depth, bevel=0.002):
    """a 2D profile (x, y) extruded by depth along z, centred on z; the bevel grows the outline, as in three"""
    face = bd.Plane.XZ * bd.offset(bd.make_face(bd.Polyline(*[(x * 1000, y * 1000) for x, y in pts], close=True)), bevel * 1000, kind=bd.Kind.INTERSECTION)
    return extruded(face.face(), depth, bevel).moved(bd.Location((0, depth * 500, 0)))


def plane(w, h):
    """PlaneGeometry: a picture without thickness, facing +z"""
    return bd.Face.make_rect(w * 1000, h * 1000, bd.Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))


def torus(R, r):
    """TorusGeometry: the ring stands in x/y"""
    return bd.Solid.make_torus(R * 1000, r * 1000, bd.Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))


def dome(r):
    """upper half of a ball, flat side at y = 0"""
    return bd.Solid.make_sphere(r * 1000, angle1=0, angle2=90)


def disc(r, r_in=0.0, t=0.0003):
    """flat disc or ring in x/y, front at z = 0"""
    s = bd.Circle(r * 1000) - bd.Circle(r_in * 1000) if r_in else bd.Circle(r * 1000)
    return extruded((bd.Plane.XZ * s).face(), t).moved(bd.Location((0, t * 1000, 0)))


# =============================================================================================
# SLAB

TS = np.array([0, 0.012, 0.035, 0.07, 0.12, 0.19, 0.28, 0.38, 0.48, 0.58, 0.68, 0.77, 0.85, 0.92, 0.965, 0.99, 1])


def slab_outline():
    """rows of x, z, live weight, kind (0 back, 1 live, 2 end), around the slab"""
    x0, x1, back = SLAB["x0"], SLAB["x1"], SLAB["back"]
    pts = []
    rNW, rNE, rF = 0.045, 0.012, 0.016

    def arc(cx, cz, r, a0, a1, n, w0, w1, k0, k1):
        for i in range(n + 1):
            t = i / n
            a = a0 + (a1 - a0) * t
            pts.append((cx + math.cos(a) * r, cz + math.sin(a) * r, w0 + (w1 - w0) * ease(t), k0 if t < 0.5 else k1))

    def line(ax, az, bx, bz, step, w, kind, z_of=None):
        n = math.ceil(math.hypot(bx - ax, bz - az) / step)
        for i in range(1, n):
            x = ax + (bx - ax) * i / n
            pts.append((x, z_of(x) if z_of else az + (bz - az) * i / n, w, kind))

    line(x0 + rNW, back, x1 - rNE, back, 0.02, 0, 0)  # back edge, west to east
    arc(x1 - rNE, back + rNE, rNE, -math.pi / 2, 0, 5, 0, 0, 0, 2)
    z_f1, z_f0 = float(live_z(x1 - rF)), float(live_z(x0 + rF))
    line(x1, back + rNE, x1, z_f1 - rF, 0.02, 0, 2)  # east end, back to front
    arc(x1 - rF, z_f1 - rF, rF, 0, math.pi / 2, 7, 0, 1, 2, 1)
    line(x1 - rF, 0, x0 + rF, 0, 0.005, 1, 1, live_z)  # live front edge, east to west
    arc(x0 + rF, z_f0 - rF, rF, math.pi / 2, math.pi, 7, 1, 0, 1, 2)
    line(x0, z_f0 - rF, x0, back + rNW, 0.02, 0, 2)  # west end, front to back
    arc(x0 + rNW, back + rNW, rNW, math.pi, 1.5 * math.pi, 8, 0, 0, 2, 0)
    return np.array(pts)


def slab_inset(x, w, t):
    """inward offset of the slab surface at outline weight w (live), depth fraction t (0 top, 1 bottom)"""
    th = SLAB["thick"]
    d = t * th
    root = lambda v: np.sqrt(np.maximum(0, v))
    # cut edges: 2 mm eased arris top and bottom
    cut = np.where(d < 0.002, 0.002 - root(0.002 ** 2 - (0.002 - d) ** 2), np.where(d > th - 0.0015, 0.0015 - root(0.0015 ** 2 - (d - th + 0.0015) ** 2), 0))
    r = 0.009 + 0.003 * vnoise(x * 9, 1.3)  # rounded rim
    rim = np.where(d < r, r - root(r * r - (r - d) ** 2), 0)
    under = (0.02 + 0.012 * vnoise(x * 3.1, 7.7) + 0.006 * np.sin(x * 8.3)) * smooth(0.22, 1.0, t) ** 1.25
    bumps = (0.0032 * vnoise(x * 55, t * 7) + 0.0022 * vnoise(x * 140, t * 16 + 4) + 0.0012 * vnoise(x * 400, t * 30)) * smooth(0.12, 0.35, t)
    g = vnoise(x * 18, 3.3)  # occasional deeper bark-scar gouges
    gouge = np.where(g > 0.28, (g - 0.28) * 0.03 * smooth(0.3, 0.6, t), 0)
    return cut * (1 - w) + (rim + under + bumps + gouge) * w


def spline_face(G, u):
    """Cubic surface through the grid G[k][i] (room metres), u: parameters of the columns, TS those of the rows.
    Neighbours that share a column share that edge exactly."""
    su = make_interp_spline(u, _cad(G).transpose(1, 0, 2), k=3)
    sv = make_interp_spline(TS, su.c.transpose(1, 0, 2), k=3)
    poles = Array2_gp_Pnt(1, len(u), 1, len(TS))
    for j, row in enumerate(sv.c):
        for i, p in enumerate(row):
            poles.SetValue(i + 1, j + 1, gp_Pnt(*map(float, p)))

    def knots(t):
        values, counts = np.unique(t, return_counts=True)
        K, C = Array1_double(1, len(values)), Array1_int(1, len(values))
        for n, (a, b) in enumerate(zip(values, counts)):
            K.SetValue(n + 1, float(a))
            C.SetValue(n + 1, int(b))
        return K, C

    (ku, cu), (kv, cv) = knots(su.t), knots(sv.t)
    return bd.Face(BRepBuilderAPI_MakeFace(Geom_BSplineSurface(poles, ku, kv, cu, cv, 3, 3), 1e-6).Face())


def slab_solid():
    o = slab_outline()
    n = len(o)
    d = np.roll(o, -1, 0)[:, :2] - np.roll(o, 1, 0)[:, :2]
    d /= np.linalg.norm(d, axis=1)[:, None]
    inward = np.c_[-d[:, 1], d[:, 0]]
    P = np.array([np.c_[o[:, 0] + inward[:, 0] * s, np.full(n, SLAB["top"] - t * SLAB["thick"]), o[:, 1] + inward[:, 1] * s]
                  for t in TS for s in [slab_inset(o[:, 0], o[:, 2], t)]])
    starts = [i for i in range(n) if o[i, 3] != o[i - 1, 3]]
    sides = []
    for a, b in zip(starts, starts[1:] + [starts[0] + n]):
        ids = np.arange(a, b + 1) % n
        u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(o[ids, :2], axis=0), axis=1))]
        sides.append((o[a % n, 3], spline_face(P[:, ids], u / u[-1])))
    level = lambda f, z: next(e for e in f.edges() if all(abs((e @ t).Z - z) < 0.01 for t in (0, 0.3, 0.7, 1)))
    caps = [bd.Face(bd.Wire([level(f, z) for _, f in sides])) for z in (1000 * SLAB["top"], 1000 * (SLAB["top"] - SLAB["thick"]))]
    s = _outward(bd.Solid(bd.Shell([*caps, *(f for _, f in sides)])))
    live = next(f for k, f in sides if k == 1).center()
    return _tag(s, edge=(min(range(len(s.faces())), key=lambda i: (s.faces()[i].center() - live).length),))


def slab_uv(p):
    """where the pictures of the slab lie: top and bottom by plan position, the live edge by length and depth"""
    w, h = UVF["xb"] - UVF["xa"], UVF["zb"] - UVF["za"]
    x, y, z = p.T
    t = (SLAB["top"] - y) / SLAB["thick"]
    u, v = (x - UVF["xa"]) / w, 1 - (z - UVF["za"]) / h
    if np.ptp(y) < 1e-5:
        return np.c_[u, v]
    if z.mean() > 0.1:
        return np.c_[u, 1 - t]
    if np.ptp(x) < 0.05:
        return np.c_[(z - UVF["za"]) / w + 0.13, 0.5 - t * SLAB["thick"] / h]
    return np.c_[u, v + (0.004 + t * 0.045) / h]


# =============================================================================================
# MONITOR (BenQ RD280U: 610.4 x 427.8 mm, 87 mm deep; screen 596 x 397)

MON = {"w": 0.6104, "h": 0.4278, "sw": 0.5962, "sh": 0.3975, "top": 0.007, "depth": 0.087}


def monitor_shell():
    """rear shell: a pillow that bulges from 13 mm at the rim to 37 mm deep, local z <= 0"""
    w, h = MON["w"], MON["h"]
    band = 0.01906  # out to here the rim's silver back (14.4 mm) covers the shell: start where they meet, so the line between them is straight
    X, Y = _outline_grid(w / 2 - band, h / 2 - band, 0.008, 0.012)
    near = lambda a, b: -0.006 * np.logaddexp(-a / 0.006, -b / 0.006)  # the smaller one, without a crease: a smooth surface waves along a crease
    depth = lambda x, y: 0.013 + 0.024 * ease(np.clip(near(w / 2 - np.abs(x), h / 2 - np.abs(y)) / 0.13, 0, 1))
    Z, mean = depth(X, Y), depth(*np.meshgrid(np.linspace(band - w / 2, w / 2 - band, 99), np.linspace(band - h / 2, h / 2 - band, 99))).mean()
    back, front = _rows_face(np.dstack([X, Y, -Z])), _rows_face(np.dstack([X, Y, 0 * X - 0.0125]))
    s, _ = _close(back, front, (w - 2 * band) * (h - 2 * band) * float(mean - 0.0125) * 1e9)
    return planar(s, lambda p: np.c_[0.5 - p[:, 0] / w, 0.5 + p[:, 1] / h])  # u across the back as seen from behind


# =============================================================================================

def label_tex(w, h, text, font, color, dy, bg=None):
    def draw(c, _w, _h):
        if bg:
            c.fill_style = bg
            c.fill_rect(0, 0, w, h)
        c.fill_style, c.font, c.text_align, c.text_baseline = color, font, "center", "middle"
        c.fill_text(text, w / 2, h / 2 + dy)
    return canvas_tex(w, h, draw)


def glow_texture():
    def draw(c, w, h):
        g = c.create_radial_gradient(w / 2, h / 2, w * 0.2, w / 2, h / 2, w / 2)
        for at, color in ((0, "rgba(255,255,255,1)"), (0.18, "rgba(255,252,246,0.75)"), (0.5, "rgba(255,248,238,0.22)"), (1, "rgba(255,248,238,0)")):
            g.add_color_stop(at, color)
        c.global_alpha, c.fill_style = 0.5, g  # the alpha holds the material's opacity too
        c.fill_rect(0, 0, w, h)
    return canvas_tex(256, 256, draw)


def build(ctx):
    top_map, top_nor = tex("desk-slab-top.jpg"), tex("desk-slab-top-nor.jpg")
    walnut_top = physical("walnutTop", map=top_map, normal_map=top_nor, normal_scale=0.2, roughness_map=tex("desk-slab-top-rough.jpg"), roughness=1,
                          clearcoat=0.35, clearcoat_roughness=0.3, specular_intensity=0.3)
    walnut_live = physical("walnutLive", map=tex("desk-slab-edge.jpg"), normal_map=tex("desk-slab-edge-nor.jpg"), normal_scale=1.4, roughness=0.62,
                           clearcoat=0.25, clearcoat_roughness=0.45)
    walnut_end = physical("walnutEnd", map=top_map, color="#9a8070", normal_map=top_nor, roughness=0.55, clearcoat=0.3, clearcoat_roughness=0.4)
    walnut_under = standard("walnutUnder", map=top_map, color="#b8a898", roughness=0.85)

    coat = noise_normal(256, 24, 1.6, 3, repeat=6)
    powder = physical("powder", color="#17171a", roughness=0.5, metalness=0.25, normal_map=coat, normal_scale=0.35, clearcoat=0.25, clearcoat_roughness=0.5)
    arm_black = physical("armBlack", color="#141416", roughness=0.42, metalness=0.3, normal_map=coat, normal_scale=0.25, clearcoat=0.35, clearcoat_roughness=0.35)
    plastic_black = physical("plasticBlack", color="#101012", roughness=0.55, clearcoat=0.1)
    rubber = standard("rubber", color="#0b0b0c", roughness=0.9)
    steel = standard("steel", color="#b9bcc1", roughness=0.32, metalness=1)
    cable = standard("cable", color="#0e0e10", roughness=0.55)
    red_cable = standard("redCable", color="#9c1418", roughness=0.5)

    top, thick, back = SLAB["top"], SLAB["thick"], SLAB["back"]
    root = []

    # ================================================================ SLAB + FRAME
    fb = Batch("desk-frame")
    fb.add(planar(slab_solid(), slab_uv), walnut_top, paint={"edge": walnut_live, "left": walnut_end, "right": walnut_end, "bottom": walnut_under}, name="desk-slab")
    BOT = top - thick  # underside of the slab (0.773)
    LEGS = (0.35, 1.98)
    ZC = -0.35  # frame centre line (front-back)
    # foot: tapered side profile, chamfered ends, 70 mm wide
    L, hC, hE = 0.72, 0.046, 0.026
    foot = extrude([(-L / 2 + 0.012, 0), (L / 2 - 0.012, 0), (L / 2, hE * 0.55), (L / 2 - 0.008, hE), (0.07, hC), (-0.07, hC), (-L / 2 + 0.008, hE), (-L / 2, hE * 0.55)], 0.07, 0.003)
    for lx in LEGS:
        fb.add(foot, powder, M(lx, 0.008, ZC, math.pi / 2))
        for dz in (-0.3, 0.3):
            fb.add(cyl(0.017, 0.019, 0.008, 20), rubber, M(lx, 0.004, ZC + dz))
            fb.add(cyl(0.006, 0.006, 0.01, 10), steel, M(lx, 0.012, ZC + dz))
        # 3 columns (widest on top, motor housing at the top): w (x), d (z), y0, y1
        for w, d, y0, y1 in ((0.05, 0.072, 0.048, 0.3), (0.056, 0.079, 0.29, 0.52), (0.063, 0.087, 0.51, BOT - 0.03)):
            fb.add(rbox(w, y1 - y0, d, 0.006), powder, M(lx, (y0 + y1) / 2, ZC))
            fb.add(rbox(w + 0.004, 0.012, d + 0.004, 0.004), plastic_black, M(lx, y1 - 0.004, ZC))  # bushing collar
        fb.add(rbox(0.07, 0.01, 0.11, 0.003), powder, M(lx, 0.058, ZC))  # column base plate on the foot
        fb.add(rbox(0.075, 0.03, 0.105, 0.006), powder, M(lx, BOT - 0.015, ZC))  # top housing + mounting plate
        # side bracket along z under the slab (C-channel look: flange + web)
        fb.add(rbox(0.05, 0.004, 0.66, 0.002), powder, M(lx, BOT - 0.002, ZC))
        for s in (-1, 1):
            fb.add(rbox(0.004, 0.028, 0.66, 0.0015), powder, M(lx + s * 0.023, BOT - 0.016, ZC))
        for dz in (-0.3, -0.1, 0.1, 0.3):
            fb.add(cyl(0.005, 0.005, 0.004, 10), steel, M(lx, BOT - 0.005, ZC + dz))  # screws
    # crossbar (rectangular tube) between the column tops
    x0, x1 = LEGS[0] + 0.04, LEGS[1] - 0.04
    fb.add(rbox(x1 - x0, 0.045, 0.055, 0.004), powder, M((x0 + x1) / 2, BOT - 0.055, ZC))
    # controller box under the crossbar + cables to the motors
    fb.add(rbox(0.19, 0.036, 0.085, 0.006), plastic_black, M(1.3, BOT - 0.098, ZC))
    fb.add(tube([(1.2, BOT - 0.1, ZC + 0.04), (0.9, BOT - 0.12, ZC + 0.05), (0.5, BOT - 0.1, ZC + 0.05), (x0, BOT - 0.05, ZC + 0.04)], 0.0035, step=4), cable)
    fb.add(tube([(1.4, BOT - 0.1, ZC + 0.04), (1.7, BOT - 0.12, ZC + 0.05), (x1, BOT - 0.05, ZC + 0.04)], 0.0035, step=4), cable)
    fb.add(tube([(1.3, BOT - 0.1, ZC - 0.04), (1.32, BOT - 0.2, ZC - 0.08), (1.36, 0.25, ZC - 0.1), (1.4, 0.012, ZC - 0.2), (1.5, 0.012, -0.8)], 0.004, step=4), cable)
    # hand controller at the front right under the edge (up/down + memory keys, LED display)
    kx, kz = 1.9, float(live_z(1.9)) - 0.035
    fb.add(rbox(0.13, 0.022, 0.055, 0.008), plastic_black, M(kx, BOT - 0.012, kz))
    display = basic("deskDisplay", map=label_tex(128, 48, "32.5", "bold 34px monospace", "#ff3b2a", 2, "#050505"), fit=True)
    fb.add(plane(0.03, 0.011), display, M(kx - 0.03, BOT - 0.012, kz + 0.0277))
    for k in range(4):
        fb.add(cyl(0.005, 0.005, 0.003, 12), rubber, M(kx + 0.005 + k * 0.014, BOT - 0.012, kz + 0.028, 0, math.pi / 2))
    root.append(fb.build("desk-slab-frame"))

    # ================================================================ MONITORS + POLE MOUNT
    mb = Batch("desk-monitors")
    Y = top
    shell_look = dict(roughness=0.42, metalness=0.1, normal_map=tex("desk-mon-back-nor.jpg"), normal_scale=0.28, clearcoat=0.2, clearcoat_roughness=0.35)
    shell_mat = physical("monShell", color="#b4b6ba", **shell_look)
    shell_stick = physical("monShellStickers", color="#d2d3d6", map=tex("desk-mon-back-stickers.jpg"), **shell_look)
    boss_mat = physical("monBoss", color="#b4b6ba", roughness=0.42, metalness=0.1, clearcoat=0.2, clearcoat_roughness=0.35)
    rim_mat = physical("monRim", color="#c9cbce", roughness=0.35, metalness=0.2)
    bezel = physical("bezel", color="#0a0a0b", roughness=0.35, clearcoat=0.4)
    recess = standard("monRecess", color="#3a3b3e", roughness=0.6, metalness=0.2)
    halo = basic("moonHalo")
    glow_mat = basic("haloGlow", "#fff4e8", alpha=glow_texture(), additive=True)
    screen = lambda file, name: standard(name, color="#050506", roughness=0.5, emissive="#ffffff", emissive_map=tex(file), emissive_intensity=1.05)
    logo_mat = standard("benqLogo", map=label_tex(256, 64, "BenQ", "bold 44px Helvetica, Arial, sans-serif", "rgba(120,122,126,1)", 2), opacity=0.999, roughness=0.3, metalness=0.4)
    front_logo = basic("benqFront", "#777777", alpha=label_tex(128, 32, "BenQ", "bold 22px Helvetica, Arial, sans-serif", "rgba(160,160,165,1)", 1))
    W, H = MON["w"], MON["h"]
    shell_geo = monitor_shell()
    # side band between the front and the shell; its bevel grows the outline
    rim_geo = extruded(rrect(W - 0.0004, H - 0.0004, 0.0082), 0.0144, 0.0012).moved(bd.Location((0, 14.4, 0)))
    bezel_geo = extruded(rrect(W, H, 0.008), 0.0003)
    # MoonHalo housing: an open dish with the diffuser ring in it
    boss = lathe([(0, -0.0365), (0.118, -0.0365), (0.121, -0.041), (0.118, -0.05), (0.1165, -0.05), (0.1185, -0.041), (0.1165, -0.0375), (0, -0.0375)], 64).moved(bd.Rot(X=90))

    def monitor(m, screen_mat, stickers, portrait):
        """one RD280U, local frame: origin = centre of the front face, +z toward the viewer, landscape"""
        mb.push(m @ M(rz=math.pi / 2) if portrait else m)
        mb.add(bezel_geo, bezel, M(0, 0, -0.0008))
        mb.add(rim_geo, rim_mat)
        scr = plane(MON["sw"], MON["sh"])
        if portrait:  # portrait content is authored upright: turned by 90 degrees so that it reads upright on the screen
            scr = planar(scr, lambda p: np.c_[0.5 - p[:, 1] / MON["sh"], p[:, 0] / MON["sw"] + 0.5])
        mb.add(scr, screen_mat, M(0, H / 2 - MON["top"] - MON["sh"] / 2, 0.0004))
        mb.add(plane(0.03, 0.0075), front_logo, M(0, -H / 2 + 0.011, 0.0006))
        mb.add(shell_geo, shell_stick if stickers else shell_mat)
        mb.add(boss, boss_mat)
        mb.add(disc(0.1125, 0.1, 0.002), halo, M(0, 0, -0.0515, math.pi))
        # the well shows its outside only, so that the light behind it stays visible
        mb.add(cyl(0.086, 0.086, 0.03, 48, True), recess, M(0, 0, -0.052, 0, math.pi / 2))
        # VESA plate + tilt head inside the well
        mb.add(rbox(0.1, 0.1, 0.008, 0.004), arm_black, M(0, 0, -0.04))
        for ax, ay in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            mb.add(cyl(0.004, 0.004, 0.004, 8), steel, M(ax * 0.045, ay * 0.045, -0.045, 0, math.pi / 2))
        mb.add(rbox(0.26, 0.022, 0.012, 0.004), recess, M(0, -H / 2 + 0.045, -0.024))  # I/O recess strip at the bottom of the back
        mb.add(plane(0.075, 0.019), logo_mat, M(0, -H / 2 + 0.085, -0.0335, math.pi))  # back logo
        mb.pop()

    # monitor poses (front-face centre, yaw); measured from the scan + photos 13/14/25/26/29/88
    wide_m, tall_m = M(1.16, 1.209, -0.39, 0.03, -0.03), M(0.67, 1.2, -0.27, 0.45, -0.02)
    monitor(wide_m, screen("desk-mon-wide.jpg", "screenWide"), False, False)
    monitor(tall_m, screen("desk-mon-tall.jpg", "screenTall"), True, True)
    glow = Batch("desk-halo-glow")  # glow decals on the shells around the halo
    for name, m in (("wide", wide_m), ("tall", tall_m)):
        glow.add(plane(0.5, 0.5), glow_mat, m @ M(0, 0, -0.0395, math.pi), name=name)

    # ---- pole mount: base plate on the desk, 35 mm pole, collars, articulated arms to both VESA heads
    PX, PZ, POLE_TOP = 1.27, -0.58, 1.335
    mb.add(extrude([(-0.075, 0), (0.075, 0), (0.06, 0.012), (-0.06, 0.012)], 0.11, 0.003), arm_black, M(PX + 0.02, Y, PZ + 0.01, 0.3))
    mb.add(cyl(0.032, 0.036, 0.03, 28), arm_black, M(PX, Y + 0.027, PZ))
    mb.add(cyl(0.0175, 0.0175, POLE_TOP - Y - 0.03, 24), arm_black, M(PX, (Y + 0.03 + POLE_TOP) / 2, PZ))
    mb.add(cyl(0.019, 0.019, 0.012, 24), plastic_black, M(PX, POLE_TOP + 0.006, PZ))
    flat = lambda v: np.array([v[0], 0, v[2]]) / math.hypot(v[0], v[2])

    def arm(y_collar, target, bend, seg_h, w=0.042, kr=0.028):
        p0 = np.array([PX, y_collar, PZ])
        mb.add(cyl(kr + 0.004, kr + 0.004, seg_h + 0.03, 28), arm_black, M(*p0))
        mb.add(cyl(0.012, 0.012, 0.008, 12), steel, M(PX + kr + 0.006, y_collar, PZ, 0, 0, math.pi / 2))  # lock knob
        # elbow: offset sideways from the midpoint
        d = flat(target - p0)
        e = (p0 + target) / 2 + np.array([-d[2], 0, d[0]]) * bend
        e[1] = y_collar
        v = np.array([target[0], y_collar, target[2]])
        shape, at = beam(p0, e, w, seg_h, 0.012)
        mb.add(shape, arm_black, at)
        mb.add(cyl(kr, kr, seg_h + 0.03, 28), arm_black, M(*e))
        mb.add(cyl(kr * 0.7, kr * 0.7, 0.008, 20), plastic_black, M(e[0], e[1] + seg_h / 2 + 0.019, e[2]))
        vb = v - flat(v - e) * 0.04
        shape, at = beam(e, vb, w * 0.9, seg_h * 0.85, 0.011)
        mb.add(shape, arm_black, at)
        # VESA head: vertical knuckle + tilt block into the monitor well
        mb.add(cyl(0.022, 0.022, 0.075, 24), arm_black, M(vb[0], y_collar + 0.01, vb[2]))
        shape, at = beam(vb, target, 0.035, 0.04, 0.008)
        mb.add(shape, arm_black, at)
        mb.add(rbox(0.02, 0.012, 0.03, 0.004), plastic_black, M((e[0] + PX) / 2, y_collar + seg_h / 2 + 0.006, (e[2] + PZ) / 2))  # cable clips

    v_wide, v_tall = apply(wide_m, (0, 0, -0.055)), apply(tall_m, (0, 0, -0.055))
    arm(v_wide[1], v_wide, 0.07, 0.05)
    arm(0.97, np.array([v_tall[0], 0.97, v_tall[2]]), -0.1, 0.07, 0.056, 0.034)  # the big gas-spring arm (photos 13/14)
    # the portrait VESA sits higher than the lower arm: vertical riser at its head
    b = v_tall - flat(v_tall - (PX, 0, PZ)) * 0.04
    mb.add(cyl(0.02, 0.02, v_tall[1] - 0.97 + 0.03, 24), arm_black, M(b[0], (v_tall[1] + 0.97) / 2, b[2]))
    shape, at = beam(b, v_tall, 0.035, 0.04, 0.008)
    mb.add(shape, arm_black, at)
    # tall black pole from the desk top to the ceiling behind the east end of the landscape monitor
    # (triangulated from photos 13/14/88 at (1.45, -0.52); a light/camera boom clamps to it near the top)
    october = ctx.revision == "october-7"
    tx, tz, pole_top = 1.45, -0.52, 1.80 if october else ctx.ceiling
    mb.add(cyl(0.045, 0.05, 0.012, 28), arm_black, M(tx, Y + 0.006, tz))
    mb.add(cyl(0.016, 0.016, pole_top - Y - 0.03, 20), arm_black, M(tx, (Y + pole_top) / 2, tz))
    mb.add(cyl(0.035, 0.035, 0.02, 24), rubber, M(tx, pole_top - 0.01, tz))
    mb.add(cyl(0.02, 0.02, 0.07, 20), arm_black, M(tx, Y + 0.05, tz))  # height-adjust collar
    if not october:
        mb.add(cyl(0.024, 0.024, 0.06, 20), arm_black, M(tx, 1.86, tz))
        shape, at = beam((tx, 1.86, tz), (tx - 0.22, 1.9, tz + 0.06), 0.022, 0.022, 0.006)
        mb.add(shape, arm_black, at)
    # monitor cables: from the I/O strips down the pole to the back edge
    wx, wy, wz = apply(wide_m, (0.05, -H / 2 + 0.045, -0.03))
    ux, uy, uz = apply(tall_m, (-H / 2 + 0.045, 0.02, -0.03))
    for k, off in ((0, 0), (1, 0.012)):
        mb.add(tube([(wx + off, wy, wz), (wx + 0.02 + off, wy - 0.08, wz - 0.06), (PX + 0.02, 1.05 - k * 0.02, PZ + 0.02), (PX + 0.025, Y + 0.12, PZ + 0.02),
                     (PX + 0.04, Y + 0.005, PZ - 0.06), (PX + 0.05 + off, Y + 0.004, back + 0.04), (PX + 0.05 + off, Y - 0.01, back - 0.012), (PX + 0.06 + off, 0.45, back - 0.02)], 0.0033, step=4), cable)
        mb.add(tube([(ux, uy + off, uz), (ux + 0.04, uy - 0.1, uz - 0.03), (0.85, 0.95, -0.6), (0.95, Y + 0.004, -0.72 - off), (1.0 + off, Y + 0.004, back + 0.03),
                     (1.0 + off, Y - 0.012, back - 0.012), (1.02 + off, 0.45, back - 0.02)], 0.0033, step=4), cable)
    root += [mb.build(), glow.build()]
    ctx.shadows.update({f"desk-halo-glow:{name}": [False, False] for name in ("wide", "tall")})

    root += [keyboard(Y), mouse(Y, steel), mic_boom(Y, arm_black, steel, rubber, red_cable)]
    return bd.Compound(label="desk-hd", children=root)


# ================================================================ KEYBOARD

# Apple extended layout: rows of (width in key units, legend)
ROWS = [
    [(1, s) for s in "esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 F13 ●".split()],
    [*((1, s) for s in "~1234567890-="), (2, "delete")],
    [(1.5, "tab"), *((1, s) for s in "QWERTYUIOP[]"), (1.5, "\\")],
    [(1.75, "caps"), *((1, s) for s in "ASDFGHJKL;'"), (2.25, "return")],
    [(2.25, "shift"), *((1, s) for s in "ZXCVBNM,./"), (2.75, "shift")],
    [(1.25, "ctrl"), (1.25, "opt"), (1.5, "⌘"), (6.5, ""), (1.5, "⌘"), (1.25, "opt"), (1.75, "")],
]
NAV_ROWS = [
    [(1, "F14"), (1, "F15"), (1, "F16")], [(1, "fn"), (1, "↖"), (1, "⇞")], [(1, "⌦"), (1, "↘"), (1, "⇟")], [],
    [(1, ""), (1, "▲"), (1, "")], [(1, "◀"), (1, "▼"), (1, "▶")],
]
NUM_ROWS = [
    [(1, "F17"), (1, "F18"), (1, "F19"), (1, "")], [(1, "clear"), (1, "="), (1, "/"), (1, "*")], [(1, "7"), (1, "8"), (1, "9"), (1, "−")],
    [(1, "4"), (1, "5"), (1, "6"), (1, "+")], [(1, "1"), (1, "2"), (1, "3"), (1, "")], [(2, "0"), (1, "."), (1, "")],
]


def keyboard(y):
    KW, KD = 0.4187, 0.1149
    bat = Batch("desk-keyboard")
    alu = physical("kbAlu", color="#c4c5c8", roughness=0.55, metalness=0.7, normal_map=noise_normal(128, 40, 0.6, 9), normal_scale=0.15)
    bottom = standard("kbBottom", color="#e9e9e7", roughness=0.5)
    # side profile (z, y): 4.1 mm at the front, 10.9 mm at the back (the 1.5 mm bevel grows the shape, so it is drawn inset)
    bv = 0.0015
    prof = [(-KD / 2 + bv, bv), (KD / 2 - bv, bv), (KD / 2 - bv, 0.0041 - bv), (KD / 2 - 0.005, 0.0046 - bv), (-KD / 2 + 0.004, 0.0107 - bv), (-KD / 2 + bv, 0.0103 - bv)]
    bat.add(extrude([(-z, h) for z, h in prof], KW, bv), alu, M(ry=math.pi / 2))
    bat.add(rbox(KW - 0.02, 0.001, KD - 0.02, 0.0005), bottom, M(0, -0.0003, 0))
    gap, margin = 0.0032, 0.0082
    keys = []  # x, z, w, d, legend
    row_d = (0.62, 1, 1, 1, 1, 1)
    P = (KW - 2 * margin) / (15 + 0.35 + 3 + 0.35 + 4)  # key pitch
    pitch_z = (KD - 2 * margin * 0.9) / sum(row_d)
    x_main = -KW / 2 + margin
    x_nav = x_main + (15 + 0.35) * P
    x_num = x_nav + (3 + 0.35) * P
    z_row = -KD / 2 + margin * 0.9
    for r, d in enumerate(row_d):
        d *= pitch_z

        def put(row, x, skip=()):
            """lay keys from left to right; the slots in skip stay empty"""
            for i, (w, legend) in enumerate(row):
                if i not in skip:
                    keys.append((x + w * P / 2, z_row + d / 2, w * P - gap, d - gap, legend))
                x += w * P

        put(ROWS[r], x_main)
        put(NAV_ROWS[r], x_nav, (0, 2) if r == 4 else ())
        put(NUM_ROWS[r], x_num, {4: (3,), 5: (2,)}.get(r, ()))  # the enter key spans the last two rows
        if r == 4:
            keys.append((x_num + 3.5 * P, z_row + d, P - gap, 2 * d - gap, "enter"))
        z_row += d

    def draw(c, w, h):
        c.fill_style = "#1b1b1d"
        c.fill_rect(0, 0, w, h)
        c.fill_style, c.text_align, c.text_baseline = "#e8e8ea", "center", "middle"
        for x, z, _w, _d, legend in keys:
            symbol = legend in tuple("⌘↖⇞⌦↘⇟")
            size = 34 if symbol else 15 if len(legend) > 2 else 17 if len(legend) == 2 else 24
            c.font = f"{size}px {'monospace' if symbol or legend in tuple('◀▶−') else 'Helvetica, Arial, sans-serif'}"  # Liberation has no such glyphs
            c.fill_text(legend, (x + KW / 2) / KW * w, (z + KD / 2) / KD * h)

    # one picture over all the keys: a flat face shows a metric picture from the part's own origin, so the picture starts there
    legends = np.asarray(canvas_tex(2048, 560, draw).image().convert("RGB"))
    legend_mat = pbr("kbLegends", map=image_tex(np.roll(legends, (-280, -1024), (0, 1)), (1 / KW, 1 / KD), jpeg=False), roughness=0.62)
    key_mat = standard("kbKeys", color="#1b1b1d", roughness=0.62)
    shapes = {}
    for x, z, w, d, _legend in keys:
        size = (round(w, 6), round(d, 6))
        if size not in shapes:
            shapes[size] = rbox(size[0], 0.0022, size[1], 0.0012)
        yk = 0.0046 + ((KD / 2 - 0.005 - z) / (KD - 0.009)) * (0.0107 - 0.0046)  # aluminium top under the key
        bat.add(shapes[size], key_mat, M(x, yk + 0.0009 - 0.0011, z), paint={"top": legend_mat})
    return item("desk-keyboard", 1.135, y, -0.112, 0.012, bat.build().children)


# ================================================================ MOUSE: Logitech MX Master 3S, graphite

PLAN = [(0, 62.4), (17, 60), (26, 50), (29, 32), (33, 12), (41.5, -6), (41, -27), (32, -47), (15, -60), (0, -62.4), (-15, -60), (-30, -49), (-38, -30), (-40.5, -10),
        (-36, 10), (-31, 30), (-27, 48), (-17, 59)]


def mouse_top(x, z):
    X, Z = x * 1000, z * 1000
    h = 51 * np.exp(-((Z + 14) / 62) ** 2 - ((X - 2) / 70) ** 2)
    h = h * (1 - 0.42 * smooth(24, 40, X) * (1 - smooth(20, 50, np.abs(Z + 5))))  # low thumb shelf
    return np.maximum(h, 26 - 0.1 * np.abs(X)) / 1000


def mouse(y, steel):
    """local frame: +z = front (buttons), +x = the mouse's LEFT (thumb side), +y up"""
    shell = physical("mouseShell", color="#1f2023", roughness=0.62, clearcoat=0.08, clearcoat_roughness=0.6)
    dark = standard("mouseDark", color="#101012", roughness=0.75)
    ring = CatmullRom([(x / 1000, 0, z / 1000) for x, z in PLAN], True).point_at(np.arange(97) / 96)
    ring[-1] = ring[0]
    g2 = lambda rho: np.maximum(0, 1 - rho ** 5) ** 0.42
    rows = []
    for a in np.linspace(0, math.pi / 2, 25):
        rho = math.sin(a)  # closer rows where the side turns down
        x, z = ring[:, 0] * rho, ring[:, 2] * rho
        rows.append(np.c_[x, np.maximum(0.0015, mouse_top(x, z) * g2(rho)) if rho < 1 else np.full(97, 0.0015), z])
    skin = _rows_face(np.array(rows))
    rim = next(e for e in skin.edges() if e.is_closed and e.length > 100)
    body = _outward(bd.Solid(bd.Shell([skin, bd.Face(bd.Wire([rim]))])))
    b = Batch("desk-mouse")
    b.add(body, shell)
    sole = bd.Face(bd.Wire([bd.Edge.make_spline([bd.Vector(970 * p[0], -970 * p[2], 0) for p in ring[:-1]], periodic=True)]))
    b.add(_outward(bd.Solid.extrude(sole, bd.Vector(0, 0, 0.6))), dark, M(0, 0.0012, 0))
    top = lambda z: float(mouse_top(0, z))
    # MagSpeed scroll wheel in its slot
    wz = 0.036
    wy = top(wz)
    b.add(rbox(0.012, 0.004, 0.03, 0.0015), dark, M(0, wy - 0.0012, wz))
    b.add(cyl(0.0105, 0.0105, 0.0078, 36), steel, M(0, wy - 0.007, wz, 0, 0, math.pi / 2))
    # button split (thin dark strip following the shell)
    seam = [(0, top(z) * float(g2(z / 0.0624)) + 0.00025, z) for z in (0.012 + k * 0.0027 for k in range(15)) if abs(z - wz) > 0.012]
    b.add(tube(seam, 0.0006), dark)
    # thumb wheel + back/forward buttons on the thumb side
    b.add(cyl(0.0115, 0.0115, 0.005, 28), dark, M(0.03, 0.021, 0.004, 0, 0.9, 0.35))
    b.add(rbox(0.004, 0.006, 0.012, 0.002), dark, M(0.036, 0.016, -0.014, 0.25))
    b.add(rbox(0.004, 0.006, 0.012, 0.002), dark, M(0.038, 0.016, -0.029, 0.25))
    b.add(rbox(0.007, 0.0025, 0.01, 0.001), dark, M(0, top(0.004) + 0.0006, 0.004))  # mode-shift button
    # the half turn points the front north (-z) and the thumb side west (-x)
    return item("desk-mouse", 1.4, y, -0.187, math.pi + 0.12, b.build().children)


# ================================================================ BOOM-ARM MIC (clamped to the west end)

def mic_boom(Y, arm_black, steel, rubber, red_cable):
    bb = Batch("desk-mic")
    v = lambda *p: np.array(p, float)
    bx, bz = 0.31, 0.09  # triangulated from photos 28 + 29
    # desk insert: round flange + clamp screw under the edge
    bb.add(cyl(0.04, 0.043, 0.012, 32), arm_black, M(bx, Y + 0.006, bz))
    bb.add(cyl(0.012, 0.014, 0.05, 20), arm_black, M(bx, Y + 0.037, bz))
    bb.add(cyl(0.02, 0.02, 0.018, 20), arm_black, M(bx, Y + 0.07, bz))
    pivot, elbow, tip = v(bx, Y + 0.085, bz), v(0.4, 1.38, 0.17), v(0.58, 0.935, 0.25)  # photos 28, 29, 88
    mic_pos = v(0.675, 0.8, 0.33)  # the grille is aimed up toward the chair (photo 28)
    lerp = lambda a, b, t: a + (b - a) * t

    def pair(a, b, sep):
        """two parallel square tubes of the RODE-style arm"""
        n = np.cross(b - a, (0, 1, 0))
        n = n / np.linalg.norm(n)
        for s in (-1, 1):
            shape, at = beam(a + n * s * sep / 2, b + n * s * sep / 2, 0.011, 0.011, 0.002, n)
            bb.add(shape, arm_black, at)
        return n

    n1, n2 = pair(pivot, elbow, 0.03), pair(elbow, tip, 0.028)
    for p, n, r in ((pivot, n1, 0.022), (elbow, n1, 0.03), (tip, n2, 0.02)):  # joint hubs (round plates)
        bb.add(rod(p - n * 0.0225, p + n * 0.0225, r), arm_black)
    # springs inside the channels
    bb.add(rod(lerp(pivot, elbow, 0.12), lerp(pivot, elbow, 0.55), 0.004), steel)
    bb.add(rod(lerp(elbow, tip, 0.15), lerp(elbow, tip, 0.5), 0.004), steel)
    # red XLR cable clipped along the arm
    off = v(0, 0.012, 0)
    bb.add(tube([mic_pos + (-0.01, -0.04, -0.05), tip + (0.02, -0.05, 0.02), lerp(tip, elbow, 0.3) + off, lerp(tip, elbow, 0.75) + off, elbow + (0, 0.03, 0),
                 lerp(elbow, pivot, 0.3) + off, lerp(elbow, pivot, 0.8) + off, v(bx - 0.03, Y + 0.08, bz + 0.02), v(bx - 0.05, Y - 0.02, bz + 0.06), v(0.24, 0.5, 0.12),
                 v(0.3, 0.02, 0.1)], 0.0032, step=4), red_cable)
    # dynamic end-address mic hanging in a yoke below the tip, grille facing up-south
    mic_m = M(*mic_pos, 0.21, -0.69)
    knee = tip + (0.03, -0.07, 0.03)
    bb.add(rod(tip, knee, 0.005), steel)
    bb.add(rod(knee, apply(mic_m, (0, 0.11, -0.044)), 0.006), arm_black)
    bb.push(mic_m)

    def mesh_pattern(c, w, h):
        c.fill_style = "#9a9ca1"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#2a2b2e"
        for y in range(2, h, 6):
            for x in range(2, w, 6):
                c.fill_rect(x + (y / 6 % 2) * 3, y, 3, 3)
    grille = standard("micGrille", map=canvas_tex(256, 256, mesh_pattern, 3), metalness=0.85, roughness=0.5)
    mic_body = physical("micBody", color="#161618", roughness=0.35, metalness=0.6, clearcoat=0.3)
    # body along local +z (front = grille): 52 mm body, silver mesh head
    lay = bd.Rot(X=90)  # the lathe's y becomes z
    bb.add(lathe([(0, -0.1), (0.016, -0.1), (0.02, -0.094), (0.024, -0.07), (0.026, -0.02), (0.028, 0.012), (0.03, 0.016), (0, 0.016)], 36).moved(lay), mic_body)
    bb.add(cyl(0.031, 0.031, 0.05, 36), grille, M(0, 0, 0.041, 0, math.pi / 2))
    bb.add(dome(0.031), grille, M(0, 0, 0.066, 0, math.pi / 2, 0, (1, 0.35, 1)))
    bb.add(torus(0.031, 0.0022), mic_body, M(0, 0, 0.017))  # grille collar
    bb.add(torus(0.031, 0.0018), mic_body, M(0, 0, 0.066))
    # shock mount cage: two rings joined by four rods, elastic cords to the body, bracket to the boom
    for z in (-0.012, -0.075):
        bb.add(torus(0.048, 0.0035), arm_black, M(0, 0, z))
    for k in range(4):
        a = k / 4 * math.pi * 2 + math.pi / 4
        c, d = math.cos(a) * 0.048, math.sin(a) * 0.048
        bb.add(rod((c, d, -0.012), (c, d, -0.075), 0.0028), arm_black)
        for z, s in ((-0.012, 1), (-0.075, -1)):
            bb.add(rod((c, d, z), (math.cos(a + s * 0.6) * 0.025, math.sin(a + s * 0.6) * 0.025, z - s * 0.012), 0.0012), rubber)
    bb.add(rbox(0.014, 0.05, 0.02, 0.004), arm_black, M(0, 0.07, -0.044))
    bb.add(cyl(0.008, 0.008, 0.03, 12), steel, M(0, 0.098, -0.044))
    bb.add(cyl(0.011, 0.012, 0.03, 16), mic_body, M(0, 0, -0.114, 0, math.pi / 2))  # XLR plug out of the back
    bb.pop()
    return bb.build("desk-mic-boom")
