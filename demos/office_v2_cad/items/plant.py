"""
The rubber plant (Ficus elastica) in front of wall 4, next to the menu boards (photos 16, 17, 51-53, 87, 89).
- pot: black nursery pot standing in a white, horizontally ribbed, tapered planter (wider at the foot)
- a single pale, knobbly trunk to the fork at about 1.09 m (triangulated from photos 16 + 89: (-0.04, 1.09, 1.83)),
  four main branches + three side shoots, tapered, with leaf scars
- about 75 leaves: thick, glossy, elliptic with an abrupt tip, pale midrib + fine parallel lateral veins, folded
  slightly along the midrib and arching down to the tip; paler matte undersides; alternate phyllotaxis,
  older leaves larger and drooping, the youngest near the tips small, upright and bronze-red; a red stipule
  sheath (the new growth) at every tip.
"""
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad.canvas import Canvas
from packages.room_runtime_cad.materials import height_tex, image_tex, mulberry32

from ._hd_gear_util import Batch, lathe, physical, rod, standard, tube
from ._lounge_geo import CatmullRom, _about, _outward, _unit
from ._patch_geo import part, sheet, tube_solid
from .pheasant import between

TAU = 2 * math.pi
P0 = (-0.08, 0, 1.9)  # pot centre on the floor
SOIL = 0.425

# skeleton in room coords (photo 16 looks south: image left = east (+x); photo 53 looks west: image right = north)
FORK = (-0.045, 1.09, 1.835)
BRANCHES = [  # points, r0, r1, leaves, t of the first leaf
    # 0 trunk
    ([(-0.08, SOIL - 0.01, 1.9), (-0.074, 0.62, 1.893), (-0.062, 0.86, 1.872), FORK], 0.0125, 0.0095, 0, 0.3),
    # 1 east, the long low arm (photo 16 left)
    ([FORK, (0.07, 1.22, 1.81), (0.26, 1.4, 1.75), (0.45, 1.55, 1.71), (0.57, 1.66, 1.69)], 0.0075, 0.0035, 16, 0.16),
    # 2 the leader, straight up
    ([FORK, (-0.025, 1.36, 1.82), (0.02, 1.66, 1.79), (0.045, 1.93, 1.76), (0.04, 2.07, 1.75)], 0.0075, 0.0033, 15, 0.32),
    # 3 west, up toward the menu boards (photo 16 right)
    ([FORK, (-0.12, 1.3, 1.8), (-0.24, 1.52, 1.73), (-0.33, 1.72, 1.67)], 0.0065, 0.003, 13, 0.2),
    # 4 north, out toward the room (photo 53 right, photo 89)
    ([(-0.047, 1.06, 1.838), (-0.02, 1.2, 1.72), (0.02, 1.36, 1.57), (0.05, 1.52, 1.47)], 0.006, 0.003, 11, 0.22),
    # side shoots: 5 off the east arm, 6 off the leader, 7 off the west arm
    ([(0.26, 1.4, 1.75), (0.31, 1.56, 1.84), (0.36, 1.75, 1.9)], 0.0045, 0.0028, 7, 0.25),
    ([(0.02, 1.66, 1.79), (-0.08, 1.78, 1.87), (-0.19, 1.9, 1.95)], 0.0045, 0.0028, 7, 0.25),
    ([(-0.24, 1.52, 1.73), (-0.3, 1.55, 1.86), (-0.4, 1.6, 1.98)], 0.004, 0.0025, 6, 0.2),
]


def leaf_canvases(young):
    """leaf pictures (color, bump): u across (0..1, midrib at 0.5, margins at the edges), v base (0) -> tip (1)"""
    W, H = 256, 512
    rand = mulberry32(9 if young else 4)

    def along(c, *stops):
        g = c.create_linear_gradient(0, H, 0, 0)
        for i, s in enumerate(stops):
            g.add_color_stop(i / (len(stops) - 1), s)
        c.fill_style = g

    def veins(c, color, width):  # fine parallel lateral veins, about 70 degrees off the midrib
        c.stroke_style, c.line_width = color, width
        for y in np.arange(-H * 0.2, H * 1.1, 7):
            for x in (W, 0):
                c.begin_path()
                c.move_to(W / 2, H - y)
                c.line_to(x, H - y - W * 0.2)
                c.stroke()

    def midrib(c, foot, tip):
        c.begin_path()
        for x, y in ((-foot, H), (foot, H), (tip, 0), (-tip, 0)):
            c.line_to(W / 2 + x, y)
        c.close_path()
        c.fill()

    c = Canvas(W, H)
    along(c, *(("#56602a", "#646a30", "#735f30") if young else ("#152619", "#1b301e", "#223a23")))
    c.fill_rect(0, 0, W, H)
    for _ in range(260):  # mottling
        rgb = "255,255,220" if rand() < 0.5 else "0,20,0"
        c.fill_style = f"rgba({rgb},{rand() * 0.022})"
        c.begin_path()
        c.ellipse(rand() * W, rand() * H, 6 + rand() * 20, 10 + rand() * 30, 0, 0, TAU)
        c.fill()
    veins(c, "rgba(210,190,120,0.08)" if young else "rgba(170,190,140,0.06)", 1.2)
    c.fill_style = "rgba(200,120,90,0.5)" if young else "rgba(160,170,110,0.45)"  # margin: a thin pale rim
    c.fill_rect(0, 0, 3, H)
    c.fill_rect(W - 3, 0, 3, H)
    along(c, *(("#b0503c", "#94704a") if young else ("#9ea283", "#5f7250")))  # midrib: pale (red-tinged on the young leaves)
    midrib(c, 5, 0.8)
    b = Canvas(W, H)
    b.fill_style = "#808080"
    b.fill_rect(0, 0, W, H)
    veins(b, "rgba(40,40,40,0.35)", 1.5)
    b.fill_style = "#e8e8e8"
    midrib(b, 6, 1)
    return image_tex(c.image.convert("RGB")), height_tex(np.asarray(b.image.convert("L")) / 255, 1.5, wrap=False)


def leaf_grids(L, Wd, fold, arch, twist, seed):
    """one leaf blade in its own frame: base at the origin, length along +y, upper side toward +z; the grids of both sides"""
    nu, nv = 12, 6
    u, v = np.arange(nu + 1)[:, None] / nu, np.arange(nv + 1)[None] / nv * 2 - 1
    # broad oval, widest just past the middle, blunt with a small abrupt point
    hw = (Wd / 2) * np.maximum(np.sin(math.pi * u ** 0.92), 0) ** 0.5 * np.where(u > 0.9, 1 - (u - 0.9) * 4, 1)
    hw[[0, -1]] = 0
    x, y = v * hw, u * L + 0 * v
    z = fold * np.abs(x) - arch * y * y / L + 0.002 * np.sin(u * 9 + seed) * np.abs(v) * (hw > 0)
    c, s = np.cos(twist * u), np.sin(twist * u)  # twist the blade a little about its midrib toward the tip
    top = np.dstack([x * c - z * s, y, x * s + z * c])
    n = np.cross(np.gradient(top, axis=1), np.gradient(top, axis=0))
    n[[0, -1]] = n[[1, -2]].mean(1, keepdims=True)
    return top, top - n / np.linalg.norm(n, axis=2, keepdims=True) * 0.0004  # underside: same sheet, 0.4 mm below


def stem(curve, r0, r1, segs, radial):
    """tapered tube along a curve (radius r0 -> r1), with small leaf-scar rings"""
    t, a = np.linspace(0, 1, segs + 1), np.arange(radial + 1) % radial / radial * TAU
    r = (r0 + (r1 - r0) * t) * (1 + 0.12 * np.maximum(0, np.sin(t * 60)) ** 8)
    _, N, B = curve.frames(t)
    rows = curve.point_at(t)[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * N[:, None] + np.sin(a)[None, :, None] * B[:, None])
    return tube_solid(between(rows, 2))


def build(ctx):
    rand = mulberry32(21)

    # ---- materials
    tops, unders = [], []
    for name, color, young in (("leaf", "#b9cca0", False), ("leaf-young", "#e6c9a5", True)):
        pic, bump = leaf_canvases(young)
        tops.append(physical(name, fit=False, map=pic, normal_map=bump, roughness=0.5, clearcoat=0.25, clearcoat_roughness=0.3, specular_intensity=0.6))
        unders.append(standard(f"{name}-under", fit=False, map=pic, normal_map=bump, normal_scale=0.8, color=color, roughness=0.7))
    bark = standard("bark", color="#9b9282", roughness=0.8)
    stipule = physical("stipule", color="#b3333c", roughness=0.4, clearcoat=0.6, clearcoat_roughness=0.3)
    planter_mat = physical("planter", color="#f1f0ec", roughness=0.35, clearcoat=0.3)
    pot_mat = physical("nursery-pot", color="#151517", roughness=0.45, clearcoat=0.25)
    soil_mat = standard("soil", color="#2c2219", roughness=1)

    # ---- pot
    r = lambda i: 0.151 - (0.012 + i / 26 * 0.305) / 0.32 * 0.045 + 0.0025  # 26 half waves: ribs 5 mm deep, each an arc
    rz = lambda i, dr=0.0: bd.Vector(0, -1000 * (r(i) + dr), 12 + i / 26 * 305)
    edges = [bd.Edge.make_three_point_arc(rz(i - 0.5), rz(i, 0.0025 if i % 2 else -0.0025), rz(i + 0.5)) for i in range(1, 26)]
    outline = [rz(25.5), (0, -100, 318), (0, -95, 310), (0, 0, 310), (0, 0, 4), (0, -148, 4), (0, -151, 12), rz(0.5)]
    edges += [bd.Edge.make_line(p, q) for p, q in zip(outline, outline[1:])]
    planter = _outward(bd.revolve(bd.Face(bd.Wire(edges)), bd.Axis.Z).solids()[0])
    pot = Batch("plant-pot")
    at = {"m": np.array([[1, 0, 0, P0[0]], [0, 1, 0, 0], [0, 0, 1, P0[2]], [0, 0, 0, 1.0]])}
    pot.add(planter, planter_mat, **at)
    nursery = lathe([(0, 0.3), (0.097, 0.3), (0.108, SOIL + 0.012), (0.112, SOIL + 0.016), (0.112, SOIL + 0.022), (0.104, SOIL + 0.022),
                     (0.1, SOIL + 0.005), (0.096, SOIL - 0.01), (0, SOIL - 0.01)], 40)
    rim = [e for e in nursery.edges() if abs(e.center().Z - 1000 * (SOIL + 0.022)) < 0.1 and e.is_closed]
    pot.add(nursery.fillet(2.8, rim), pot_mat, **at)  # upstream shades the lip as round
    pot.add(lathe([(0, SOIL - 0.012), (0.098, SOIL - 0.012), (0.1, SOIL), (0, SOIL)], 32), soil_mat, **at)

    # ---- branches + leaves
    plant = Batch("plant-foliage")
    up = np.array([0, 1.0, 0])
    stems, reds, blades = [], [], ([], [])
    phyllo = rand() * 6
    for bi, (pts, r0, r1, n, t0) in enumerate(BRANCHES):
        curve = CatmullRom(pts)
        stems.append(stem(curve, r0, r1, 18 if bi else 24, 7 if bi else 10))
        if not n:
            continue
        # red stipule sheath at the tip (the new growth)
        tip, h = curve.point_at(1), 0.04 + rand() * 0.025
        d = _unit(curve.tangent_at(1) + 0.6 * up)
        reds.append(rod(tip + d * (0.024 - h / 2), tip + d * (0.024 + h / 2), 0.0045, 0))
        for i in range(n):
            t = min(t0 + (1 - t0) * (i / (n - 0.4)), 0.985)
            at, tan = curve.point_at(t), curve.tangent_at(t)
            phyllo += 2.4  # about 137.5 degrees
            side = np.array([math.cos(phyllo), 0, math.sin(phyllo)])  # a horizontal direction around the stem
            side = _unit(side - tan * (side @ tan))
            age = 1 - i / n  # 1 = oldest (lowest)
            young = i >= n - 2
            # petiole: 3-5 cm, angled up and out from the stem
            p_dir = _unit(side * 0.85 + tan * 0.35 + up * (0.5 if young else 0.25))
            p_len = 0.025 if young else 0.035 + rand() * 0.02
            p_end = at + p_dir * p_len
            path = [at, at + p_dir * p_len * 0.5 + up * 0.004, p_end]
            stems.append(tube(path, 0.0022 if young else 0.003, step=12))
            if young:
                reds.append(tube(path, 0.0024, step=12))
            # blade: outward and drooping (older) / rising (young), upper side mostly up
            droop = 0.9 if young else 0.4 - age * 0.65 + (rand() - 0.5) * 0.4
            blade = _unit(side + tan * 0.25 + up * droop)
            normal = up - side * 0.25 - blade * (up @ blade)
            normal = _about(_unit(normal - blade * (normal @ blade)), blade, (rand() - 0.5) * 0.7)
            x = _unit(np.cross(blade, normal))
            frame = np.array([x, blade, _unit(np.cross(x, blade))])
            size = 0.45 + rand() * 0.25 if young else 0.8 + 0.35 * math.sin(math.pi * min(1, 0.3 + age)) + (rand() - 0.5) * 0.18
            L = 0.315 * size
            Wd = L * (0.52 + rand() * 0.08)
            fold, arch = (0.4, 0.02) if young else (0.07 + rand() * 0.08, 0.08 + rand() * 0.12)
            twist = (rand() - 0.5) * 0.5
            blades[young].append([g @ frame + p_end for g in leaf_grids(L, Wd, fold, arch, twist, rand() * 10)])
    for s in stems:
        plant.add(s, bark, name="plant-stems")
    for s in reds:
        plant.add(s, stipule, name="plant-new-growth")
    leaves = []
    for young, name in enumerate(("plant-leaves", "plant-young-leaves")):
        top, under = ([f for pair in blades[young] for f in sheet(pair[k], (6, 12), flip=k)] for k in (0, 1))
        leaves += [part(name, top, tops[young]), part(f"{name}-under", under, unders[young])]
    return bd.Compound(label="rubber-plant", children=[pot.build(), bd.Compound(label="plant-foliage", children=[*plant.build().children, *leaves])])
