"""
HD south-wall built-in cabinetry (wall 2, z = 3.22): carcasses, shelves, pilasters with raised
panels, the arched valance, crown, counters, raised-panel doors (the east pair open, cherry
laminate inside, tan melamine carcass), brass knobs + cup hinges, the HOT x TIPS neon and the LED
strips + their lights. Positions are the same as the old parts/builtins cabinetry (the shelf
heights the props sit on are documented at the top of that file):

  x -0.51..0.10  WEST unit: one-door base cabinet (counter top 0.85), shelves 1.13 / 1.51 / 1.79
  x  0.10..0.26  pilaster
  x  0.26..1.55  CENTER arched bay: neon cubby floor 0.995, top shelf 1.61, lower shelves
  x  1.55..1.72  pilaster
  x  1.72..2.88  EAST unit: two-door base (open), counter 0.855, shelves 1.13 / 1.50 / 1.83

Painted wood = a physical material with a procedural roller-stipple/brush normal + roughness map;
every board has rounded edges so they catch a crisp highlight.
"""
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad import materials as rm
from packages.room_runtime_cad.helpers import arc, cad_pt, extrude, group, outline, sweep
from packages.room_runtime_cad.materials import Canvas, image_tex, mulberry32

from ..parts.types import light
from ._hd_gear_util import physical
from ._lounge_geo import Batch, CatmullRom, cyl, lathe, mat4, planar, rbox, rod, tube_along

# ---------------------------------------------------------------- geometry helpers

_SHAPES = {}


def span(b, mat, lo, hi, r=0.003, steps=2):
    """Board between two corners with small rounded edges. `steps` has no effect: the edge is a true round."""
    size = [h - l for l, h in zip(lo, hi)]
    rr = min(r, *(v * 0.45 for v in size))
    key = (*(round(v, 6) for v in size), round(rr, 6))
    if key not in _SHAPES:
        _SHAPES[key] = rbox(*size, rr)
    return b.add(_SHAPES[key], mat, mat4([(l + h) / 2 for l, h in zip(lo, hi)]))


def flat(b, mat, lo, hi):
    return b.box(mat, [h - l for l, h in zip(lo, hi)], [(l + h) / 2 for l, h in zip(lo, hi)])


def raised_field(x0, x1, y0, y1, zf, bevel, h):
    """Raised field: base rect on the face plane z=zf, top rect inset by `bevel`, raised `h` toward -z."""
    b1, h1 = bevel * 0.35, h * 0.55  # two-step bevel: steep near the frame, flatter toward the field (reads like a real cove-raised panel)
    rings = [(0, zf + 0.002), (b1, zf - h1), (bevel, zf - h)]
    wires = [bd.Wire.make_polygon([cad_pt(x, y, z) for x, y in ((x0 + i, y0 + i), (x1 - i, y0 + i), (x1 - i, y1 - i), (x0 + i, y1 - i))], close=True)
             for i, z in rings]
    return bd.Solid.make_loft(wires, ruled=True)


def rect_molding(x0, x1, y0, y1, zf, profile):
    """Closed molding around a rectangle on a -z facing plane at z=zf; profile [s inward, t toward the room]."""
    return sweep(profile, [(x1, y0, zf), (x0, y0, zf), (x0, y1, zf), (x1, y1, zf)], (0, 0, -1), closed=True)


# small ogee sticking profile for panel frames (s inward, t out of the face)
STICKING = [(0, 0), (0, 0.0045), (0.0015, 0.006), (0.004, 0.0062), (0.0065, 0.0052), (0.0085, 0.0032), (0.011, 0.0014), (0.014, 0.0004), (0.017, 0)]

# ---------------------------------------------------------------- textures


def paint_maps(seed=7):
    """Satin paint over wood: fine roller stipple (orange peel) + faint brush drag + a few dust nibs, as normal/roughness/albedo maps."""
    N = 512
    rand = mulberry32(seed)

    def noise():
        return np.array([rand() for _ in range(N * N)]).reshape(N, N) - 0.5

    def blur(src, r, horiz):
        axis = 1 if horiz else 0
        return sum(np.roll(src, -k, axis) for k in range(-r, r + 1)) / (2 * r + 1)

    peel = noise()  # orange peel: blurred white noise
    peel = blur(blur(peel, 2, True), 2, False)
    peel = blur(blur(peel, 1, True), 1, False)
    drag = blur(noise(), 1, False)  # roller/brush drag: noise stretched along x
    for _ in range(3):
        drag = blur(drag, 12, True)
    lap = noise()  # broad roller lap marks
    for _ in range(2):
        lap = blur(blur(lap, 20, True), 20, False)
    hgt = peel * 2.0 + drag * 1.0  # (lap marks only in albedo/roughness)
    for _ in range(40):  # dust nibs
        cx, cy = int(rand() * N), int(rand() * N)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                d = math.hypot(dx, dy)
                if d <= 2:
                    hgt[(cy + dy) % N, (cx + dx) % N] += 0.05 * (1 - d / 2.2)
    dx = np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)
    dy = np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)
    ln = np.sqrt(dx * dx + dy * dy + 1)
    nor = np.dstack([(-dx / ln * 0.5 + 0.5) * 255, (dy / ln * 0.5 + 0.5) * 255, (1 / ln) * 0.5 * 255 + 127.5])
    rough = np.clip((0.9 + peel * 0.9 + lap * 1.2) * 220, 0, 255)  # slightly glossier where the film is thicker
    alb = np.clip(243 + lap * 60 + drag * 30, 0, 255)
    rep = 2.4  # one tile is about 0.42 m: ~0.8 mm per texel
    return image_tex(nor, rep, jpeg=False), image_tex(rough, rep, jpeg=False), image_tex(np.dstack([alb] * 3), rep, jpeg=False)


def glow(name, image, color="#ffffff", intensity=1.0, additive=True, **values):
    """A drawn RGBA picture as a lit decal: the picture colors the emission, its alpha is the transparency."""
    rgba = np.asarray(image, float)
    return rm.basic(name, color, intensity, map=image_tex(rgba[..., :3]), alpha=image_tex(rgba), additive=additive, fit=True, **values)


def drawn(w, h, draw):
    c = Canvas(w, h)
    draw(c, w, h)
    return c.image


# ---------------------------------------------------------------- neon glyphs (units of cap height, baseline y=0)


def ell_arc(cx, cy, rx, ry, a0, a1, n=16):
    ang = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    return [(cx + math.cos(a) * rx, cy + math.sin(a) * ry) for a in ang]


# glyph: (width, [(points, closed)])
GLYPHS = {
    "x": (0.46, [([(0, 0.22), (0.46, 0.68)], False), ([(0, 0.68), (0.46, 0.22)], False)]),
    "H": (0.6, [([(0, 0), (0, 1)], False), ([(0.6, 0), (0.6, 1)], False), ([(0, 0.5), (0.6, 0.5)], False)]),
    "O": (0.66, [(ell_arc(0.33, 0.67, 0.33, 0.33, 0, 180, 14) + ell_arc(0.33, 0.33, 0.33, 0.33, 180, 360, 14), True)]),
    "T": (0.7, [([(0, 1), (0.7, 1)], False), ([(0.35, 1), (0.35, 0)], False)]),
    "I": (0.34, [([(0.17, 0), (0.17, 1)], False), ([(0, 1), (0.34, 1)], False), ([(0, 0), (0.34, 0)], False)]),
    "P": (0.56, [([(0, 0), (0, 1)], False), ([(0, 1), *ell_arc(0.3, 0.74, 0.26, 0.26, 90, -90, 14), (0, 0.48)], False)]),
    "S": (0.6, [(ell_arc(0.3, 0.75, 0.29, 0.25, 25, 270, 18) + ell_arc(0.3, 0.25, 0.3, 0.25, 90, -155, 18)[1:], False)]),
}
SIGN = "xHOTxTIPSx"
CONDENSE = {"H": 0.87, "O": 0.88, "T": 0.94, "P": 0.9, "S": 0.9, "I": 0.95}


def neon_layout(H, gap):
    """Lay out the sign: strokes in meters, x from 0 (left as seen from the room), baseline y=0."""
    out, x = [], 0.0
    for ch in SIGN:
        w, strokes = GLYPHS[ch]
        k = CONDENSE.get(ch, 1)  # the sign's letters are a little narrower than a geometric sans
        for pts, closed in strokes:
            out.append(([(x + a * k * H, b * H) for a, b in pts], closed, ch == "x"))
        x += w * k * H + gap
    return out, x - gap


def knob(b, mat, p):
    """Mushroom cabinet knob on a -z facing surface at p."""
    if "knob" not in _SHAPES:
        _SHAPES["knob"] = lathe([(0, 0), (0.008, 0), (0.0085, 0.002), (0.005, 0.006), (0.0045, 0.012), (0.009, 0.016), (0.0135, 0.021), (0.014, 0.025),
                                 (0.012, 0.028), (0.006, 0.0295), (0, 0.03)], 24)
    b.add(_SHAPES["knob"], mat, mat4(p, (-math.pi / 2, 0, 0)))  # lathe axis +y -> -z (out of the face)


# ---------------------------------------------------------------- build


def build(ctx):
    B = Batch("builtins-cabinetry-mesh")
    G = Batch("builtins-cabinetry-glow")  # glows (no collider, no shadows)

    # ---- materials
    nor, rough, alb = paint_maps()
    base = dict(map=alb, normal_map=nor, normal_scale=0.2, roughness_map=rough, clearcoat=0.18, clearcoat_roughness=0.42)
    paint = rm.pbr("cabinet-paint", **{**base, "color": "#374157", "roughness": 0.5})
    paint_inside = rm.pbr("cabinet-paint-inside", **{**base, "color": "#2e3544", "roughness": 0.6, "clearcoat": 0.08})
    cubby_back = rm.pbr("cubby-back", **{**base, "color": "#171a21", "roughness": 0.75, "clearcoat": 0.05})
    counter = rm.pbr("cabinet-counter", **{**base, "color": "#30363f", "roughness": 0.42, "clearcoat": 0.35, "clearcoat_roughness": 0.3})

    def sheet(name, repeat, rotation=0):
        return {k: rm.tex(f"office-v2/builtins-cabinetry-{name}_{f}.jpg", repeat, rotation)
                for k, f in (("map", "diff"), ("normal_map", "nor"), ("roughness_map", "rough"))}

    # door backs: reddish cherry-look laminate (photos 18/19); carcass interior: tan maple melamine
    door_inner = rm.pbr("door-inner", **sheet("sapele", 2.8, 90), color="#7a4232", roughness=0.45, clearcoat=0.3, clearcoat_roughness=0.35, normal_scale=0.4)
    melamine = rm.pbr("melamine", **sheet("cherry", 1.1), color="#e4c7a2", roughness=0.62, normal_scale=0.25)
    brass = rm.pbr("brass-knob", color="#c49a55", metalness=1, roughness=0.28, clearcoat=0.3)
    nickel = rm.pbr("nickel", color="#c9cbce", metalness=1, roughness=0.3)
    hinge_cap = rm.pbr("hinge-cap", color="#8a8c90", metalness=0.2, roughness=0.5)
    alu = rm.pbr("cabinet-alu", color="#b8bbc0", metalness=0.9, roughness=0.35)

    ZW = 3.2  # back panel face

    # ================================================================= carcass
    flat(B, paint_inside, (-0.51, 0, ZW), (2.88, 2.2, 3.22))  # back panel
    span(B, paint_inside, (-0.49, 0, 2.6), (0.1, 0.08, 2.63), 0.002, 1)  # recessed toe kicks
    span(B, paint_inside, (1.72, 0, 2.62), (2.86, 0.08, 2.65), 0.002, 1)

    # ---- pilasters: body, plinth with ogee cap, full-height raised panel in a stuck frame
    plinth_cap = [(-0.008, 0), (0, 0), (0.002, 0.001), (0.003, 0.003), (0.002, 0.005), (0, 0.006), *arc(0, 0.014, 0.008, -math.pi / 2, -math.pi, 6)[1:]]
    for x0, x1 in ((0.1, 0.26), (1.55, 1.72)):
        span(B, paint, (x0, 0.12, 2.56), (x1, 2.1, 3.2), 0.004)
        span(B, paint, (x0 - 0.008, 0, 2.548), (x1 + 0.008, 0.13, 2.64), 0.003)  # plinth block, 8 mm proud
        # ogee cap on top of the plinth: front + short returns
        cap_path = [(x0 - 0.008, 0.13, 2.64), (x0 - 0.008, 0.13, 2.548), (x1 + 0.008, 0.13, 2.548), (x1 + 0.008, 0.13, 2.64)]
        B.add(sweep(plinth_cap, cap_path, (0, 1, 0)), paint)
        # face panel: stuck frame + raised field
        px0, px1, py0, py1 = x0 + 0.032, x1 - 0.032, 0.2, 2.04
        B.add(rect_molding(px0, px1, py0, py1, 2.56, STICKING), paint)
        B.add(raised_field(px0 + 0.006, px1 - 0.006, py0 + 0.006, py1 - 0.006, 2.56, 0.022, 0.006), paint)

    # ---- WEST unit (x -0.51..0.10)
    x0, x1 = -0.51, 0.1
    span(B, paint, (x0, 0.08, 2.585), (x1, 0.81, 3.2), 0.003)  # base carcass
    # raised-panel door, knob upper right (photos 15/16)
    d0, d1, dy0, dy1 = x0 + 0.035, x1 - 0.012, 0.1, 0.775
    span(B, paint, (d0, dy0, 2.563), (d1, dy1, 2.585), 0.003)
    B.add(rect_molding(d0 + 0.065, d1 - 0.065, dy0 + 0.07, dy1 - 0.07, 2.563, STICKING), paint)
    B.add(raised_field(d0 + 0.071, d1 - 0.071, dy0 + 0.076, dy1 - 0.076, 2.563, 0.03, 0.007), paint)
    knob(B, brass, (x1 - 0.06, 0.665, 2.563))
    span(B, counter, (x0, 0.81, 2.545), (x1, 0.85, 3.2), 0.005)  # counter (eased front edge)
    span(B, paint, (x0, 0.85, 2.6), (x0 + 0.03, 2.1, 3.2), 0.003)  # upper side against wall 4 + its face edge
    span(B, paint, (x0, 0.85, 2.585), (x0 + 0.05, 2.1, 2.61), 0.003)
    for y in (1.1, 1.48, 1.76):
        span(B, paint, (x0 + 0.03, y, 2.61), (x1, y + 0.03, 3.2), 0.002, 1)
        span(B, paint, (x0 + 0.03, y - 0.01, 2.595), (x1, y + 0.03, 2.615), 0.003)  # front edge band
    span(B, paint, (x0, 2.03, 2.585), (x1, 2.1, 3.2), 0.003)  # top rail

    # ---- CENTER bay (x 0.26..1.55)
    AS, AR = 1.94, 0.165  # arch spring + rise (photo 17)
    x0, x1, xm = 0.26, 1.55, 0.96
    xc = (x0 + x1) / 2

    def shelf(a, b, y, t=0.03, band=0.01):
        span(B, paint, (a, y, 2.58), (b, y + t, 3.2), 0.002, 1)
        span(B, paint, (a, y - band, 2.563), (b, y + t, 2.583), 0.004)  # thick front edge band, eased

    shelf(x0, x1, 0.05, 0.03)
    span(B, paint_inside, (x0, 0, 2.6), (x1, 0.05, 2.63), 0.002, 1)
    shelf(x0, x1, 0.96, 0.035)
    shelf(x0, x1, 1.57, 0.04)
    span(B, paint, (xm - 0.015, 0.08, 2.58), (xm + 0.015, 0.96, 3.2), 0.002, 1)  # lower divider
    span(B, paint, (xm - 0.02, 0.08, 2.563), (xm + 0.02, 0.96, 2.583), 0.003)
    shelf(xm + 0.015, x1, 0.47)
    shelf(xm + 0.015, x1, 0.76)
    shelf(x0, xm - 0.015, 0.31)
    shelf(x0, xm - 0.015, 0.53)
    shelf(x0, xm - 0.015, 0.76)
    # neon cubby face-frame stiles (photos 57/63)
    span(B, paint, (x0, 0.995, 2.563), (x0 + 0.03, 1.57, 2.6), 0.003)
    span(B, paint, (x1 - 0.03, 0.995, 2.563), (x1, 1.57, 2.6), 0.003)
    flat(B, cubby_back, (x0, 0.995, 3.194), (x1, 1.57, 3.2))  # dark back behind the neon
    span(B, paint_inside, (x0, AS + AR, 2.6), (x1, AS + AR + 0.02, 3.2), 0.002, 1)  # flat ceiling of the top cubby, seen through the arch

    # arched valance: extruded with eased edges
    w = x1 - x0
    # elliptical arch with a short straight spring at each end (photo 17)
    arch = [((math.cos(i / 40 * math.pi) * w) / 2, AS + math.sin(i / 40 * math.pi) * AR) for i in range(41)]
    shape = [(xc - w / 2, AS), (xc - w / 2, 2.18), (xc + w / 2, 2.18), (xc + w / 2, AS), *((xc + x, y) for x, y in arch[1:-1])]
    val = extrude(outline(shape, soft=0.3), 0.055, paint)
    # eased edges on the straight rims only: the arch meets each side in a zero-width sliver that no chamfer survives
    val = val.chamfer(3, None, [e for e in val.edges() if e.geom_type == bd.GeomType.LINE and e.bounding_box().size.Z < 1e-3 and e.length > 100])
    B.add(val, paint, mat4((0, 0, 2.545)))
    # applied half-round bead following the arch, 3.5 cm above its edge
    bead = [(c * 0.006, s * 0.005) for c, s in arc(0, 0, 1, 0, math.pi, 8)]
    bead_path = []
    for x, y in arch:
        a = math.atan2((y - AS) / AR, x / (w / 2))
        bead_path.append((xc + x + math.cos(a) * 0.035 * 0.5, y + math.sin(a) * 0.035 + 0.004, 2.545))
    B.add(sweep(bead, bead_path, (0, 0, -1)), paint)

    # ---- EAST unit (x 1.72..2.88)
    x0, x1, xm = 1.72, 2.88, 2.28
    # base cabinet interior: tan melamine box, doors open
    flat(B, melamine, (x0, 0.08, 3.17), (x1, 0.8, 3.2))
    for lo, hi in (((x0, 0.08, 2.6), (x1, 0.1, 3.2)), ((x0, 0.78, 2.6), (x1, 0.8, 3.2)), ((x0, 0.08, 2.6), (x0 + 0.02, 0.8, 3.2)),
                   ((x1 - 0.04, 0.08, 2.6), (x1 - 0.02, 0.8, 3.2)), ((xm - 0.01, 0.08, 2.6), (xm + 0.01, 0.8, 3.2))):
        span(B, melamine, lo, hi, 0.002, 1)
    # painted face frame
    for lo, hi in (((x0, 0.08, 2.58), (x0 + 0.05, 0.81, 2.6)), ((x1 - 0.06, 0.08, 2.58), (x1, 0.81, 2.6)), ((xm - 0.025, 0.08, 2.58), (xm + 0.025, 0.81, 2.6)),
                   ((x0, 0.08, 2.58), (x1, 0.125, 2.6)), ((x0, 0.76, 2.58), (x1, 0.81, 2.6))):
        span(B, paint, lo, hi, 0.003)
    span(B, counter, (x0, 0.81, 2.54), (x1, 0.855, 3.2), 0.005)  # counter, projecting to z 2.54
    # uppers (front z 2.82)
    span(B, paint, (x1 - 0.04, 0.855, 2.82), (x1, 2.1, 3.2), 0.002, 1)
    span(B, paint, (x1 - 0.055, 0.855, 2.8), (x1, 2.1, 2.822), 0.003)
    span(B, paint, (xm - 0.013, 0.855, 2.82), (xm + 0.013, 2.1, 3.2), 0.002, 1)
    span(B, paint, (xm - 0.025, 0.855, 2.8), (xm + 0.025, 2.1, 2.822), 0.003)
    for y in (1.1, 1.47, 1.8):
        span(B, paint, (x0, y, 2.82), (x1 - 0.04, y + 0.03, 3.2), 0.002, 1)
        span(B, paint, (x0, y - 0.01, 2.803), (x1 - 0.04, y + 0.03, 2.823), 0.003)
    span(B, paint, (x0, 2.03, 2.8), (x1, 2.1, 3.2), 0.003)  # top rail

    # doors: both hinged on their east edge; A (x 2.305..2.82) ~92 deg, B (x 1.775..2.255) ~78 deg: its navy face shows from the
    # north (photos 84/86), its cherry back from the west (18/19)
    doors = []
    for hx, wd, ang, side in ((2.82, 0.515, 92, "east"), (2.255, 0.48, 78, "west")):
        D = Batch(f"cabinet-door-{side}")
        T, H = 0.02, 0.63
        # local: hinge edge at x=0, door spans x -wd..0, front face z=0 (-z), back z=T
        span(D, paint, (-wd, 0, 0), (0, H, T), 0.003)
        D.add(rect_molding(-wd + 0.065, -0.065, 0.07, H - 0.07, 0, STICKING), paint)
        D.add(raised_field(-wd + 0.071, -0.071, 0.076, H - 0.076, 0, 0.03, 0.007), paint)
        # the laminate on the door back faces +z (the cabinet side when closed); its grain is per metre (about 1.4 tiles across the door upstream)
        D.box(door_inner, (wd - 0.006, H - 0.006, 0.0006), (-wd / 2, H / 2, T + 0.0003))
        knob(D, brass, (-wd + 0.045, 0.56, 0))
        # concealed cup hinges: cap on the door back + arm to the side panel
        for hy in (0.08, H - 0.08):
            D.add(cyl(0.018, 0.018, 0.003, 20), hinge_cap, mat4((-0.028, hy, T + 0.0015), (math.pi / 2, 0, 0)))
            span(D, nickel, (-0.05, hy - 0.007, T + 0.002), (-0.012, hy + 0.007, T + 0.012), 0.002, 1)
            span(D, nickel, (-0.014, hy - 0.02, T + 0.004), (-0.004, hy + 0.02, T + 0.035), 0.0015, 1)
        doors.append(D.done((hx, 0.13, 2.56), rot_y=-math.radians(ang)))

    # ---- shelf-pin holes on the adjustable-shelf side panels (photo 55)
    hole_mat = rm.pbr("shelf-pin", color="#0c0d10", roughness=0.9, side=rm.DOUBLE)
    hole = bd.Face(bd.Wire.make_polygon([cad_pt(0.0028 * math.cos(k * math.pi / 4), 0.0028 * math.sin(k * math.pi / 4), 0) for k in range(8)], close=True))  # 8-sided decal as upstream
    for x, d, zs in ((-0.48, 1, (2.65, 3.14)), (0.1, -1, (2.65, 3.14)),  # west unit
                     (1.72, 1, (2.87, 3.14)), (2.267, -1, (2.87, 3.14)), (2.293, 1, (2.87, 3.14)), (2.84, -1, (2.87, 3.14))):  # east uppers
        for z in zs:
            y = 0.92
            while y < 2.02:
                B.add(hole, hole_mat, mat4((x + d * 0.0004, y, z), (0, d * math.pi / 2, 0)))
                y += 0.032

    # ---- crown + frieze along the top (front z 2.545 west/center, 2.80 east)
    # bottom bead, cove, fillet, ovolo, top fascia (s = out from the frieze, t = up; hangs from y 2.2)
    crown = [(0, -0.088), (0.008, -0.088), *arc(0.008, -0.082, 0.006, -math.pi / 2, math.pi / 2, 6)[1:], (0.012, -0.076),
             *arc(0.042, -0.076, 0.03, math.pi, math.pi / 2, 8)[1:], (0.047, -0.046), *arc(0.047, -0.024, 0.022, -math.pi / 2, 0, 7)[1:],
             (0.073, -0.024), (0.073, -0.012), (0.078, -0.012), (0.078, -0.01), (0, -0.01)]
    B.add(sweep(crown, [(-0.51, 2.2, 2.545), (1.72, 2.2, 2.545), (1.72, 2.2, 2.8), (2.88, 2.2, 2.8)], (0, 1, 0)), paint)
    # frieze boards behind the crown
    for lo, hi in (((-0.51, 2.1, 2.545), (0.1, 2.2, 2.585)), ((0.1, 2.1, 2.545), (0.26, 2.2, 2.56)), ((0.26, 2.17, 2.545), (1.55, 2.2, 2.585)),
                   ((1.55, 2.1, 2.545), (1.72, 2.2, 2.56)), ((1.72, 2.1, 2.8), (2.88, 2.2, 2.83))):
        span(B, paint, lo, hi, 0.002, 1)
    # RGB LED tape hidden on top of the crown's fascia, washing the ceiling (peach/pink/violet in photos 51, 68, blue in 15/45)
    led_top = rm.basic("led-top", "#c28cff", 2.5)
    G.box(led_top, (2.2, 0.003, 0.008), (0.6, 2.1915, 2.475))
    G.box(led_top, (1.14, 0.003, 0.008), (2.3, 2.1915, 2.73))

    def decal(material, w, h, pos, rot, order="XYZ", mirror_u=False):
        """Plane of room xy facing +z (u = +x, v = +y), then turned: the picture stays in the plane's own frame."""
        f = bd.Face.make_rect(w * 1000, h * 1000, bd.Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))
        planar(f, lambda p: np.c_[(0.5 - p[:, 0] / w) if mirror_u else (p[:, 0] / w + 0.5), p[:, 1] / h + 0.5])
        G.add(f, material, mat4(pos, rot, order=order))

    # the strip's wash on the ceiling: a soft gradient just under the ceiling (faces down only, so it vanishes from the dollhouse view)
    def wash_draw(c, w, h):
        gx = c.create_linear_gradient(0, 0, w, 0)  # u=0 is the east end once the plane is flipped to face down
        for at, col in ((0, "#ff8fb8"), (0.25, "#ff78c0"), (0.6, "#b77cff"), (1, "#ff9a86")):  # east: pink, center: violet, west: peach
            gx.add_color_stop(at, col)
        c.fill_style = gx
        c.fill_rect(0, 0, w, h)
        c.global_composite_operation = "destination-in"
        gy = c.create_linear_gradient(0, h, 0, 0)  # v=0 (canvas bottom) sits at the cabinet
        for at, col in ((0, "rgba(0,0,0,1)"), (0.25, "rgba(0,0,0,0.55)"), (0.6, "rgba(0,0,0,0.15)"), (1, "rgba(0,0,0,0)")):
            gy.add_color_stop(at, col)
        c.fill_style = gy
        c.fill_rect(0, 0, w, h)

    # plane: x -0.51..2.88, z 2.8 (cabinet) -> 0.8 (into the room); texture v=0 at the cabinet side
    wash = glow("ceiling-wash", drawn(512, 128, wash_draw), "#ffffff", 1.6)
    decal(wash, 3.39, 2.0, (1.185, 2.197, 1.8), (-math.pi / 2, 0, math.pi), "ZYX")  # faces down, v=0 stays at +z, u=0 moves to the east end

    # ================================================================= LED strip under the top shelf of the neon cubby
    # aluminum channel tucked behind the top shelf's edge band, opal diffuser facing down
    span(B, alu, (0.29, 1.559, 2.584), (1.52, 1.57, 2.603), 0.001, 1)

    def diffuser_draw(c, w, h):
        c.fill_style = "#fff7b0"
        c.fill_rect(0, 0, w, h)
        for x in range(4, w, 8):
            g = c.create_radial_gradient(x, h / 2, 0, x, h / 2, 6)
            g.add_color_stop(0, "#ffffff")
            g.add_color_stop(1, "rgba(255,255,230,0)")
            c.fill_style = g
            c.fill_rect(x - 6, 0, 12, h)

    # color setRGB(3.4, 3.6, 0.6) times the picture
    diffuser = rm.basic("led-diffuser", "#f1ff2b", 3.6, map=image_tex(np.asarray(drawn(512, 8, diffuser_draw).convert("RGB")), jpeg=False), fit=True)
    decal(diffuser, 1.22, 0.013, (0.905, 1.5585, 2.5935), (math.pi / 2, 0, 0))

    # the strip's glow on the cubby ceiling (underside of the top shelf), fading toward the back
    def ceil_draw(c, w, h):
        g = c.create_linear_gradient(0, 0, 0, h)
        for at, col in ((0, "rgba(240,250,60,1)"), (0.35, "rgba(225,235,50,0.55)"), (1, "rgba(200,210,40,0)")):
            g.add_color_stop(at, col)
        c.fill_style = g
        c.fill_rect(0, 0, w, h)

    decal(glow("cubby-ceiling-glow", drawn(16, 128, ceil_draw), additive=False), 1.23, 0.58, (0.905, 1.5695, 2.9), (math.pi / 2, math.pi, 0), "YXZ")  # x first, then y: faces down

    # the strip also floods the cubby's side walls (bright lime near the top-front corner, photos 57/63)
    def side_draw(c, w, h):
        g = c.create_radial_gradient(0, 0, 0, 0, 0, w * 1.15)
        for at, col in ((0, "rgba(225,240,60,0.85)"), (0.45, "rgba(200,220,60,0.35)"), (1, "rgba(160,190,60,0)")):
            g.add_color_stop(at, col)
        c.fill_style = g
        c.fill_rect(0, 0, w, h)

    side_glow = glow("cubby-side-glow", drawn(128, 128, side_draw), opacity=0.6)
    # canvas (0,0) = top-left = top-front corner of each side wall
    decal(side_glow, 0.59, 0.575, (0.2605, 1.2825, 2.895), (0, math.pi / 2, 0), mirror_u=True)  # west wall of the cubby, faces +x; u runs toward the front (-z): mirror
    decal(side_glow, 0.59, 0.575, (1.5495, 1.2825, 2.895), (0, -math.pi / 2, 0))  # east wall, faces -x; u=0 at the front
    # light from the strip onto the cubby floor and props
    # (one wide spot centred on the strip, not one per half: every forward light costs every lit pixel)
    ctx.add_light(light("SpotLight", "cubby-wash", "#e8e8a0", 4, (0.95, 1.54, 2.62), look=(0.95, 0.95, 2.75), distance=2.4, angle=1.05, penumbra=0.7, decay=2),
                  keep=True)  # paler + dimmer: photo 62

    # ================================================================= HOT x TIPS neon
    H, gap, r = 0.118, 0.029, 0.0062
    strokes, width = neon_layout(H, gap)
    cx, y0, zT = 0.9, 1.43 - H / 2 - 0.005, 3.165  # tube centerline plane

    def to_world(p, z=zT):
        return (cx - (p[0] - width / 2), y0 + p[1], z)

    core_y = rm.basic("neon-core-yellow", "#fff10e", 3.6)  # the room's tone mapping caps yellow saturation: HDR clips to a pale yellow-white core, blooms yellow
    core_w = rm.basic("neon-core-white", "#ddeeff", 7.5)
    # glass envelope: glossy, faintly tinted, lit from within
    glass_y = rm.pbr("neon-glass-yellow", color="#101004", emissive="#ffe600", emissive_intensity=1.7, roughness=0.1, clearcoat=0.6, clearcoat_roughness=0.04, opacity=0.94)
    glass_w = rm.pbr("neon-glass-white", color="#101214", emissive="#e6eeff", emissive_intensity=1.5, roughness=0.1, clearcoat=0.6, clearcoat_roughness=0.04, opacity=0.94)
    ball = {}
    for pts, closed, white in strokes:
        p = [to_world(q) for q in pts]
        for rad, mat in ((r * 0.42, core_w if white else core_y), (r, glass_w if white else glass_y)):
            G.add(rod(p[0], p[1], rad) if len(p) == 2 else tube_along(CatmullRom(p, closed), rad, 12), mat)
            if not closed:
                for q in (p[0], p[-1]):
                    ball.setdefault(rad, bd.Solid.make_sphere(rad * 1000))
                    G.add(ball[rad], mat, mat4(q))
    # clear acrylic backer + chrome standoffs + the thin feed wire strung across the letters (photos 59/62/63)
    # (the clear acrylic backer is practically invisible in the photos: only its standoffs show)
    foot, post = cyl(0.0055, 0.0055, 0.004, 14), cyl(0.003, 0.003, 0.03, 8)
    for sx, sy in ((0.02, H + 0.014), (0.3, H + 0.014), (0.55, -0.014), (0.62, H + 0.014), (0.86, -0.014), (width - 0.02, H + 0.014)):
        p = to_world((sx, sy))
        B.add(foot, nickel, mat4((p[0], p[1], zT - 0.001), (math.pi / 2, 0, 0)))
        B.add(post, nickel, mat4((p[0], p[1], zT + 0.015), (math.pi / 2, 0, 0)))
    wire_mat = rm.pbr("neon-wire", color="#9aa0a8", roughness=0.3, metalness=0.4)
    wire = [to_world(((i / 24) * width, H * 0.47 + math.sin(i * 1.7) * 0.003), zT + r * 0.9) for i in range(25)]
    B.add(tube_along(CatmullRom(wire), 0.0007), wire_mat)

    # glow: halo just behind the tubes + wide spill on the dark back panel (canvas-drawn blurred strokes)
    M, ppm = 0.12, 900

    def halo(blurs, lw):
        def draw(c, w, h):
            c.clear_rect(0, 0, w, h)
            c.line_cap = c.line_join = "round"
            for blur, alpha, col in blurs:
                c.save()
                c.filter_blur = blur
                c.global_alpha = alpha
                for pts, closed, white in strokes:
                    c.stroke_style = "#e8f0ff" if white else col
                    c.line_width = lw
                    c.begin_path()
                    for i, (x, y) in enumerate(pts):
                        (c.line_to if i else c.move_to)((x + M) * ppm, (H + M - y) * ppm)
                    if closed:
                        c.close_path()
                    c.stroke()
                c.restore()
        return drawn(round((width + 2 * M) * ppm), round((H + 2 * M) * ppm), draw)

    near = glow("neon-halo-near", halo([(30, 0.7, "#f0f030"), (12, 0.9, "#f4f860")], 14), "#fffa0d", 1.3)  # color setRGB(1.3, 1.25, 0.05)
    spill = glow("neon-halo-spill", halo([(80, 0.9, "#e8f020"), (34, 0.7, "#f0f040")], 22), "#ccff29", 0.5)  # color setRGB(0.4, 0.5, 0.08)
    hw, hh, hcy = width + 2 * M, H + 2 * M, y0 + H / 2
    decal(near, hw, hh, (cx, hcy, zT + r + 0.001), (0, math.pi, 0))
    decal(spill, hw * 1.15, hh * 1.4, (cx, hcy, ZW - 0.0035), (0, math.pi, 0))
    ctx.add_light(light("PointLight", "neon-glow", "#e2f040", 0.5, (0.9, 1.35, 3.08), distance=1.0, decay=2))

    ctx.attach_to_wall(2, group("builtins-cabinetry", [B.build(), G.build(), *doors]))
