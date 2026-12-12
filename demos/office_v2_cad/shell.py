"""CAD counterpart of office-v2/shell.ts: walls, trim, doors, windows, ceiling, floor."""
import functools
import json
import math
from pathlib import Path

import build123d as bd

from packages.room_runtime_cad.helpers import (arc, box, box_span, cushion, cylinder, extrude, group, lathe, location, mesh, outline, place, sweep)
from packages.room_runtime_cad.materials import basic, canvas_tex, tint
from packages.room_runtime_cad.walls import UP, Opening, WallDef, wall_location, wall_parts, wall_point

from .materials import office_materials

scan = json.loads((Path(__file__).resolve().parents[2] / "data/demos/office-v2/scan.json").read_text())

# Measured from the v2 scan (depth-fused mesh, tools: measure_scan.mjs + ceiling map)
CEILING = 2.2
SOFFIT = 1.97

# Soffit boxes [x0, x1, z0, z1], bottom at SOFFIT, from the down-facing surface map
SOFFITS = [
    (-2.88, -1.08, -3.22, -2.06),  # deep soffit over the north half of the wing
    (-1.08, 0.83, -3.22, -2.56),  # along the north wall (over the lever door)
    (0.83, 2.88, -2.92, -2.6),  # north-east run
    (-0.51, 1.65, 0.62, 0.92),  # beam across the room
    (1.65, 2.88, 0.6, 1.25),  # wider box at the beam's east end
]

# The south row (by the built-ins and windows) was switched off in every photo (67-69: unlit lenses).
POT_LIGHTS_OFF = {10, 11, 12}
# Pot lights (x, z, role), triangulated from bright spots in upward photos; the last row is extrapolated.
# The role names what the light sits over (nearest item in the built room).
POT_LIGHTS = [
    (-1.96, -1.01, "wing-floor"), (-0.47, -2.05, "acoustic-panel"), (-0.47, -1.01, "softbox-aisle"), (0.82, -2.1, "coats"),
    (0.82, -1.0, "desk-monitors"), (2.11, -2.05, "lounge"), (2.11, -1.0, "grid-softbox"),
    (-0.46, 0.07, "softboxes"), (0.82, 0.07, "desk-mic"), (2.11, 0.07, "desk-east-end"),
    (0.3, 1.8, "unlit-west"), (1.6, 1.8, "unlit-middle"), (2.4, 1.8, "unlit-east"),
]

polygon = scan["polygon"]


def inside_room(x, z):
    hit = False
    for (x1, z1), (x2, z2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            hit = not hit
    return hit


def pot_height(x, z):
    return SOFFIT if any(a <= x <= b and c <= z <= d for a, b, c, d in SOFFITS) else CEILING


# What each scanned opening is, per wall index, in the scan's opening order (ids are unique per wall).
OPENING_IDS = {0: ["window-left", "window-right"], 1: ["door"], 3: ["door"], 6: ["door"]}  # 0: the two east windows, seen from inside


def _wall_def(w):
    """RoomPlan wall -> WallDef. The generic wall builder only makes the slabs here: baseboards and
    casings use this room's own (smaller, colonial) profiles, built in _trim() below."""
    u, n, origin, length = w["u"], w["n"], w["origin"], w["length"]

    def end_ext(at, sign):
        x, z = (origin[i] + u[i] * (at + sign * 0.08) - 0.02 * n[i] for i in (0, 2))
        return 0.0 if inside_room(x, z) else 0.15

    ids = OPENING_IDS.get(w["index"], [])
    if len(ids) != len(w["openings"]):
        raise ValueError(f"office-v2 wall {w['index']}: {len(w['openings'])} openings, {len(ids)} ids in OPENING_IDS")
    openings = [Opening(k, "rect", o["u0"], o["u1"], o["v0"], min(o["v1"], CEILING - 0.02)) for k, o in zip(ids, w["openings"])]
    return WallDef(f"office-v2-{w['index']}", tuple(origin), tuple(u), tuple(n), length, 0.15, openings, baseboard_gaps=[(-10, length + 10)],
                   height=CEILING, crown=False, ext=(end_ext(0, -1), end_ext(length, 1)))


WALLS = [_wall_def(w) for w in scan["walls"]]


def on_wall(obj, w, u, v, out=0.0):
    """Place obj on a wall: local +x along the wall, +y up, +z into the room."""
    return obj.moved(wall_location(w, u, v, out))


# --- trim: baseboards + casings -------------------------------------------------------------
# profiles are [s, t]: s = into the room (baseboard) / away from the opening (casing), t = up / off the wall

# 11.5 cm colonial-style baseboard with a rounded top (photos 91, 101-104)
BASE_T = 0.013
BASEBOARD = [
    (0, 0), (BASE_T, 0), (BASE_T, 0), (BASE_T, 0.088), (0.0127, 0.094), (0.0118, 0.099), (0.0102, 0.1035),
    (0.0082, 0.1075), (0.006, 0.1105), (0.0036, 0.1128), (0.0015, 0.1142), (0, 0.1148)]
# 7 cm casing: small quirk at the opening, a gently sloped face, a rounded back band (photos 6, 34, 69)
CASING_W = 0.07
CASING = [
    (-0.003, 0), (-0.003, 0.011), (-0.003, 0.011), (-0.0015, 0.0135), (0.0015, 0.0142), (0.004, 0.0135),
    (0.0045, 0.012), (0.05, 0.0145), (0.0515, 0.0145), (0.0522, 0.0158), (0.0545, 0.0182), (0.058, 0.0196),
    (0.062, 0.0199), (0.0655, 0.019), (0.068, 0.0168), (0.0695, 0.013), (0.07, 0.008), (0.07, 0), (0.07, 0)]


def _trim(i, w):
    m = office_materials()
    runs = []
    doors = sorted((o for o in w.openings if o.v0 == 0), key=lambda o: o.u0)
    # baseboard runs [u0, u1, out], split around door casings
    for a, b, out in ((0, 1.157, 0.057), (1.157, w.length, 0)) if i == 1 else ((0, w.length, 0),):
        start = a
        for o in doors:
            g0, g1 = o.u0 - CASING_W + 0.002, o.u1 + CASING_W - 0.002
            if g1 < a or g0 > b:
                continue
            if g0 - start > 0.01:
                runs.append((start, g0, out))
            start = g1
        if b - start > 0.01:
            runs.append((start, b, out))
    solids = []
    e0, e1 = w.ext
    for a, b, out in runs:
        # wrap outside corners: run past the end by the board's thickness
        ua, ub = -BASE_T if a == 0 and e0 > 0 else a, b + BASE_T if abs(b - w.length) < 1e-6 and e1 > 0 else b
        solids.append(sweep(BASEBOARD, [wall_point(w, ub, 0, out), wall_point(w, ua, 0, out)], UP))
    if i == 1:
        # return where wall 1 steps back at x = -1.72 (runs toward -n, board faces +u)
        solids.append(sweep(BASEBOARD, [wall_point(w, 1.157, 0, 0.057 + BASE_T), wall_point(w, 1.157, 0, 0)], UP))
    for o in w.openings:
        path = [wall_point(w, *p) for p in ((o.u0, o.v0), (o.u0, o.v1), (o.u1, o.v1), (o.u1, o.v0))]
        solids.append(sweep(CASING, path, w.n, closed=o.v0 != 0))
    return mesh(bd.Compound(solids), m.trim, "trim")


# --- doors + windows -----------------------------------------------------------------

# crisp arris at the stile, ogee down into a cove, a crisp step, then the raised panel's bevel up to the field
STICKING = [
    (0, 0), (0, 0), (0.0008, -0.0006), (0.002, -0.0022), (0.0033, -0.0048), (0.0048, -0.0074), (0.0066, -0.0094), (0.0088, -0.0106),
    (0.011, -0.011), (0.0122, -0.011), (0.0122, -0.011), (0.0135, -0.0104), (0.036, -0.0046), (0.037, -0.0042), (0.037, -0.0042), (0.04, -0.0042)]


@functools.cache
def _leaf(width, height, lever):
    """Solid door leaf with the panels cut into both faces."""
    t = 0.035
    w, h = width - 0.006, height - 0.008
    pw = w - 0.25
    panels = ((0.15, h * 0.37), (h * 0.45, h - 0.13)) if lever else ((0.13, h * 0.41), (h * 0.47, h * 0.54), (h * 0.6, h - 0.11))
    leaf = extrude(outline([(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]), t, None).moved(location((0, 0, -t / 2)))
    cutter = [(0, 0.001), (0, 0.001), *STICKING, (0.04, -0.0042), (0.04, 0.001), (0.04, 0.001)]
    tools = []
    for y0, y1 in panels:
        # counter-clockwise seen from +z -> the profile's left (s) points into the panel
        path = [(x, y, t / 2) for x, y in ((-pw / 2, y0), (pw / 2, y0), (pw / 2, y1), (-pw / 2, y1))]
        i = 0.0385
        tools += [sweep(cutter, path, (0, 0, 1), closed=True),
                  box_span((-pw / 2 + i, y0 + i, t / 2 - 0.0042), (pw / 2 - i, y1 - i, t / 2 + 0.001), None)]
    back = [s.moved(location(rot=(0, math.pi, 0))) for s in tools]
    return leaf.cut(*tools, *back).solid()


def door(width, height, lever, name):
    """
    Molded white panel door, closed. The lever door is 2-panel (short bottom, tall top); the
    brass-knob doors are 3-panel (bottom, narrow middle panel, tall top). Each panel is recessed
    with an ogee sticking and a raised bevelled field, like a molded hardboard door.
    All three have the handle at the wall's -u end of the opening (checked in photos).
    """
    m = office_materials()
    t = 0.035  # leaf thickness
    w, h = width - 0.006, height - 0.008
    metal = m.hinge_black if lever else m.hinge_brass
    parts = [mesh(_leaf(width, height, lever), m.door, "door-leaf")]

    forward = location(rot=(math.pi / 2, 0, 0))  # local y -> z
    hx, hy = -(w / 2 - 0.068), 0.97  # backset 6 cm (2 3/8")
    for s in (-1, 1):
        if lever:
            # matte black round rose + lever (photo 6): the lever points toward the hinge side
            hw = [
                lathe([(0, 0), (0.0305, 0), (0.031, 0.002), (0.0295, 0.0065), (0.026, 0.0095), (0.011, 0.011), (0.0095, 0.012), (0, 0.012)], metal, "rose").moved(forward),
                cylinder(0.0095, 0.05, (0, 0, 0), metal, radius_bottom=0.0105, name="neck").moved(location((0, 0, 0.012 + 0.025), (math.pi / 2, 0, 0))),
                cushion((0.118, 0.02, 0.013), (s * 0.052, 0, 0.055), 0.0055, metal, "lever")]
        else:
            # polished brass rose + ball knob (photos 34, 103)
            ball = [(max(0, r), y) for r, y in arc(0, 0.058, 0.028, -math.pi / 2 + 0.55, math.pi / 2, 12)]
            hw = [lathe([(0, 0), (0.032, 0), (0.0325, 0.002), (0.03, 0.006), (0.014, 0.009), (0.0105, 0.011), (0.0095, 0.03), (0.012, 0.034), *ball], metal, "knob").moved(forward)]
        parts.append(group("handle-front" if s > 0 else "handle-back", hw, location((hx, hy, s * t / 2), (0, 0 if s > 0 else math.pi, 0))))
    # latch bolt + strike plate on the edge
    parts.append(box((0.004, 0.06, 0.025), (-w / 2 - 0.001, hy, 0), metal, "latch"))
    for k, y in enumerate((0.18, h / 2 + 0.1, h - 0.18)):  # hinge knuckles on the hinge edge
        parts.append(cylinder(0.0065, 0.09, (w / 2 + 0.002, y, t / 2 - 0.004), metal, 16, name=f"hinge-{k + 1}"))
    return group(name, parts)


def _door_stop(w, o, door_out):
    """Door stop molding inside the jamb, just in front of the door leaf"""
    m = office_materials()
    d, depth = 0.012, 0.032
    out = door_out + 0.0175 + depth / 2 + 0.001
    piece = lambda sx, sy, u, v: on_wall(box((sx, sy, depth), (0, 0, 0), None), w, u, v, out)
    solids = [piece(d, o.v1, o.u0 + d / 2, o.v1 / 2), piece(d, o.v1, o.u1 - d / 2, o.v1 / 2), piece(o.u1 - o.u0, d, (o.u0 + o.u1) / 2, o.v1 - d / 2)]
    return mesh(bd.Compound(solids), m.trim, "door-stop-molding")


def slider(width, height, well_depth, name):
    """
    Basement slider window (photos 21, 69, 81): white vinyl frame at the back of a deep well lined
    with light pine jamb extensions, a picture-frame casing on the wall, and the garden outside.
    """
    m = office_materials()
    zf = -well_depth  # back of the well = outside face of the frame
    # pine jamb extensions (in front of the slab's opening faces)
    j, ins = 0.019, 0.002
    W, H = width - ins * 2, height - ins * 2
    depth = well_depth - 0.07
    parts = [box((W, j, depth), (0, -H / 2 + j / 2, -depth / 2), m.jamb_pine, f"{name}-jamb-sill"),
             box((W, j, depth), (0, H / 2 - j / 2, -depth / 2), m.jamb_pine, f"{name}-jamb-head")]
    for s, side in ((-1, "left"), (1, "right")):
        parts.append(box((j, H - 2 * j, depth), (s * (W / 2 - j / 2), 0, -depth / 2), m.jamb_pine, f"{name}-jamb-{side}"))

    # vinyl main frame: 5 cm face, 7 cm deep, filling the back of the well
    fw, fh = W - 2 * j + 0.004, H - 2 * j + 0.004
    fz, bar = zf + 0.035, 0.05

    def frame(w, h, cx, cz, b, d, label):
        piece = lambda sx, sy, x, y: cushion((sx, sy, d), (x, y, cz), 0.003, None)
        return mesh(bd.Compound([
            piece(w, b, cx, h / 2 - b / 2), piece(w, b, cx, -h / 2 + b / 2),
            piece(b, h - 2 * b, cx - w / 2 + b / 2, 0), piece(b, h - 2 * b, cx + w / 2 - b / 2, 0)]), m.vinyl, label)
    parts.append(frame(fw, fh, 0, fz, bar, 0.07, f"{name}-frame"))
    # two sashes on separate tracks, overlapping at the meeting stiles (left fixed outside, right slides inside)
    sw, sh = (fw - 2 * bar) / 2 + 0.025, fh - 2 * bar
    for side, cx, cz in (("fixed", -(fw - 2 * bar) / 4 + 0.0125, fz - 0.016), ("sliding", (fw - 2 * bar) / 4 - 0.0125, fz + 0.016)):
        parts.append(frame(sw, sh, cx, cz, 0.038, 0.024, f"{name}-sash-{side}"))
        parts.append(box((sw - 0.07, sh - 0.07, 0.003), (cx, 0, cz), m.glass, f"{name}-glass-{side}"))
    parts.append(box((0.012, 0.05, 0.018), (0, 0, fz + 0.035), m.vinyl, f"{name}-sash-lock"))  # on the meeting stile

    # the view: a photo of the real garden + window well, a little behind the glass (some parallax)
    back = 0.28
    vw, vh = W * 1.12, H * 1.12
    photo = tint(m.outside, f"outside-{name}", repeat=(1 / vw, 1 / vh))
    # the part's own origin is the photo's top left corner: there the texture starts
    view = extrude(outline([(-0.6, -vh - 0.6), (vw + 0.6, -vh - 0.6), (vw + 0.6, 0.6), (-0.6, 0.6)]), 0.001, photo, f"{name}-view")
    parts.append(place(view, (-vw / 2, vh / 2, zf - back - 0.001)))
    return group(name, [place(p, (0, height / 2, 0)) for p in parts])


# --- ceiling + floor ---------------------------------------------------------------------

@functools.cache
def _halo_material():
    """Soft glow real pot lights throw on the ceiling right around the trim (lens flare/scatter)"""
    def draw(c, _w, _h):
        g = c.create_radial_gradient(64, 64, 8, 64, 64, 64)
        g.add_color_stop(0, "rgba(255,244,225,0.5)")
        g.add_color_stop(0.3, "rgba(255,240,215,0.16)")
        g.add_color_stop(1, "rgba(255,240,215,0)")
        c.fill_style = g
        c.fill_rect(0, 0, 128, 128)
    glow = canvas_tex(128, 128, draw)
    return basic("pot-halo", map=glow, alpha=glow, additive=True)


def _ceiling():
    m = office_materials()
    # the slab lies above the ceiling plane; its top ends with the soffit boxes
    parts = [mesh(extrude(outline([(x, -z) for x, z in polygon]), 0.01, None).moved(location((0, CEILING, 0), (-math.pi / 2, 0, 0))), m.ceiling, "ceiling-slab")]
    for k, (x0, x1, z0, z1) in enumerate(SOFFITS):
        parts.append(box_span((x0, SOFFIT, z0), (x1, CEILING + 0.01, z1), m.ceiling, f"soffit-{k + 1}"))
    # 4" LED wafer: thin white flange with a rounded lip, the diffuser lens set just above it
    flange = [(0.064, -0.0022), (0.0655, -0.0048), (0.068, -0.0062), (0.08, -0.0064), (0.0835, -0.0058), (0.0855, -0.0038), (0.086, -0.0012), (0.086, 0),
              (0.086, 0), (0.064, 0), (0.064, 0), (0.064, -0.0022)]
    trims, lenses, off_lenses, halos = [], [], [], []
    for i, (x, z, role) in enumerate(POT_LIGHTS):
        y = pot_height(x, z)
        trims.append(place(lathe(flange, None), (x, y, z)))
        (off_lenses if i in POT_LIGHTS_OFF else lenses).append(cylinder(0.0645, 0.0022, (x, y - 0.0013, z), None))
        if i in POT_LIGHTS_OFF:
            continue
        face = bd.Face.make_rect(700, 700, bd.Plane((0, 0, 0), z_dir=(0, 0, -1)))
        halos.append(place(mesh(face, _halo_material(), f"ceiling-potlight-halo-{role}"), (x, y - 0.001, z)))
    parts += halos
    # unlit diffuser: a slightly warm, satin disc a shade darker than the ceiling (photo 69)
    parts.append(mesh(bd.Compound(off_lenses), m.pot_lens_off, "pot-lenses-off"))
    parts.append(mesh(bd.Compound(trims), m.pot_baffle, "pot-trims"))
    parts.append(mesh(bd.Compound(lenses), m.pot_lens, "pot-lenses"))
    return group("ceiling", parts)


def _floor():
    """Floor slab; its top is y = 0."""
    s = extrude(outline([(x, -z) for x, z in polygon]), 0.01, None).moved(location((0, -0.01, 0), (-math.pi / 2, 0, 0)))
    return mesh(s, office_materials().floor, "floor")


def build_shell():
    """(walls, ceiling, floor): walls is a list of (WallDef, list of parts), so that wall-mounted things can join their wall."""
    m = office_materials()
    walls = []
    for i, w in enumerate(WALLS):
        w.material = m.wall
        w.trim_material = m.jamb_pine  # the slab's opening faces: door jambs are overdrawn below, window wells are pine
        parts = wall_parts(w, m)
        for o in w.openings:
            u, width = (o.u0 + o.u1) / 2, o.u1 - o.u0
            if o.v0 == 0:
                out = -0.06
                parts.append(on_wall(door(width, o.v1, i == 1, "door"), w, u, 0, out))
                parts.append(_door_stop(w, o, out))
            else:
                parts.append(on_wall(slider(width, o.v1 - o.v0, 0.3, o.id), w, u, o.v0))
        parts.append(_trim(i, w))
        # door jambs: painted white liners over the slab's opening faces
        for o in w.openings:
            if o.v0 != 0:
                continue
            h, jt = o.v1, 0.004
            liner = lambda sx, sy, u, v: on_wall(box((sx, sy, w.thickness), (0, 0, 0), None), w, u, v, -w.thickness / 2)
            parts.append(mesh(bd.Compound([liner(jt, h, o.u0 + jt / 2 - 0.0005, h / 2), liner(jt, h, o.u1 - jt / 2 + 0.0005, h / 2),
                                           liner(o.u1 - o.u0, jt, (o.u0 + o.u1) / 2, h - jt / 2 + 0.0005)]), m.trim, "door-jamb"))
        walls.append((w, parts))
    # wall 1 is thicker west of x = -1.72 (face at z -3.164 vs -3.245; mesh + photos 0, 4)
    walls[1][1].append(box_span((-2.88, 0, -3.22), (-1.72, CEILING, -3.164), m.wall, "wall-step"))
    return walls, _ceiling(), _floor()
