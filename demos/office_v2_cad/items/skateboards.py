import math

import build123d as bd
import numpy as np

from demos.office_v2_cad.items._lounge_geo import Batch, grid_geo, mat4, planar
from demos.office_v2_cad.items._shelf_kit import canvas_tex, pbr, tex
from demos.office_v2_cad.parts.types import PartContext
from packages.room_runtime_cad.materials import mulberry32
from packages.room_runtime_cad.materials import pbr as plain_pbr

# The two black Syntax decks leaning on the east unit's counter (x ~ 1.83, counter top 0.855),
# against the pilaster / face frame (photos 17, 18, 64-67, 84-86; scan: graphic face z 2.62 at
# the tail -> 2.70 near the nose).
#
# Real popsicle-deck geometry: 32" x 8.1" 7-ply maple, 14.25" wheelbase, mellow concave and
# ~20 deg kicktails, rounded rails with the ply stripes, black grip tape on the hidden (wall) face,
# the yellow distressed "Syntax." graphic with its gray drop shadow on the room face
# (texture drawn from photos 65/84, see shelf-props-deck.jpg). No trucks (bare decks: the bolt
# holes show in the photos).

L = 0.813  # length
W = 0.206  # width
T = 0.0115  # thickness
S0 = 0.215  # where the kicks start (just outside the truck holes at +-0.181)
KR = 0.12  # kick bend radius
KA = math.radians(20)  # kick angle
E = 0.1  # length of the rounded nose/tail planform
CONCAVE = 0.011


def kick(s):
    """kick rise at |s| (toward the grip side, +z)"""
    d = abs(s) - S0
    if d <= 0:
        return 0
    b = KR * math.sin(KA)
    if d < b:
        return KR - math.sqrt(KR * KR - d * d)
    return KR * (1 - math.cos(KA)) + (d - b) * math.tan(KA)


def mid(x, s):
    """mid-surface offset toward +z"""
    q = 2 * x / W
    fade = 1 - 0.5 * min(1, max(0, (abs(s) - S0) / (L / 2 - S0)))
    return kick(s) + CONCAVE * fade * q * q


def outline(n=240):
    """planform (straight sides, superellipse nose and tail) as a closed loop of n even steps, clockwise seen from the room"""
    k, a = 2.3, np.linspace(0, math.pi / 2, 400)
    end = np.c_[W / 2 * np.cos(a).clip(0) ** (2 / k), L / 2 - E + E * np.sin(a) ** (2 / k)]  # right side -> nose tip
    half = np.vstack([end * (1, -1), end])[np.r_[399:-1:-1, 400:800]]  # tail tip -> right side -> nose tip
    P = np.vstack([half, half[-2::-1] * (-1, 1)])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    at = np.linspace(0, s[-1], n + 1)
    return np.c_[np.interp(at, s, P[:, 0]), np.interp(at, s, P[:, 1])], s[-1]


def deck_geometry():
    """graphic (room face, -z), grip (+z), half-round rail: upstream's three groups, one face each"""
    loop, _ = outline()
    ring = bd.Wire([bd.Edge.make_spline([bd.Vector(1000 * x, 0, 1000 * s) for x, s in loop[:-1]], periodic=True)])
    cutter = bd.Solid.extrude(bd.Face(ring), bd.Vector(0, -400, 0)).moved(bd.Location((0, 200, 0)))

    def sheet(side):
        def f(u, v):
            x, s = (u - 0.5) * W * 1.02, (v - 0.5) * L * 1.02
            return (x, s, mid(x, s) + side * T / 2)
        cut = (grid_geo(10, 60, f, uv="metric", flip=side < 0) & cutter).faces()
        assert len(cut) == 1 and 0.9 < cut[0].area / (W * L * 0.97e6) < 1.1
        return cut[0]
    d = np.roll(loop[:-1], -1, 0) - np.roll(loop[:-1], 1, 0)
    out = np.c_[d[:, 1], -d[:, 0]] / np.hypot(*d.T)[:, None]
    out = np.vstack([out, out[:1]])

    def rail(u, v):
        i, a = round(u * 240), (v - 0.5) * math.pi
        (x, s), (ox, os) = loop[i], out[i]
        bulge = math.cos(a) * T * 0.42
        return (x + ox * bulge, s + os * bulge, mid(x, s) + math.sin(a) * T / 2)
    front = planar(sheet(-1), lambda p: np.c_[0.5 - p[:, 0] / W, p[:, 1] / L + 0.5])
    return front, sheet(1), grid_geo(240, 8, rail)


def ply_texture():
    # 7-ply maple rail: pale maple veneers with thin darker glue lines, a dyed ply in the middle
    def draw(c, w, h):
        plies = ["#e8d2ae", "#e2c9a2", "#e9d4b2", "#d8b98e", "#e9d4b2", "#e2c9a2", "#e8d2ae"]
        for i in range(7):
            c.fill_style = plies[i]
            c.fill_rect(0, i * h / 7, w, h / 7 + 1)
            c.fill_style = "rgba(90,60,35,0.55)"
            c.fill_rect(0, (i + 1) * h / 7 - 1.5, w, 2)
        # top/bottom lines: the grip tape and the graphic's black overspray
        c.fill_style = "#1c1c1d"
        c.fill_rect(0, 0, w, 6)
        c.fill_style = "#121213"
        c.fill_rect(0, h - 5, w, 5)
        rnd = mulberry32(5)
        for _ in range(400):
            c.fill_style = f"rgba(120,90,60,{rnd() * 0.12})"
            c.fill_rect(rnd() * w, rnd() * h, 1 + rnd() * 6, 1)
    return canvas_tex(64, 256, draw, repeat=(round(outline()[1] * 3), 1))


def build(ctx: PartContext):
    grip = pbr("grip", 6, color="#232324", roughness=0.95, n_scale=1.4, name="grip")  # upstream: 6 tiles per metre
    deck_mat = plain_pbr("deck-graphic", map=tex("deck.jpg"), color="#d9d9d9", roughness=0.5, clearcoat=0.2, clearcoat_roughness=0.4, fit=True)
    rail_mat = plain_pbr("deck-ply", map=ply_texture(), roughness=0.6, fit=True)
    parts = list(zip(deck_geometry(), (deck_mat, grip, rail_mat)))

    # [x, y, z of the graphic face at the tail, tilt back, roll (top toward -x), yaw]
    decks = [
        # rear deck: a little lower and west, tucked behind
        (1.845, 0.855, 2.64, 0.28, 0.15, 0.0),
        # front deck (the one whose graphic reads in every photo)
        (1.87, 0.857, 2.62, 0.295, 0.14, -0.05),
    ]
    for i, (x, y, z, tilt, roll, yaw) in enumerate(decks):
        b = Batch(f"syntax-deck-{i}")
        # local: length +y (nose up), graphic toward -z; lift so the tail tip sits on the counter
        for geo, mat in parts:
            b.add(geo, mat, mat4((0, L / 2, -kick(L / 2) + T / 2)))
        ctx.attach_to_wall(2, b.done((x, y, z), rot=(tilt, yaw, roll)))
    return None
