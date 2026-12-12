"""Filament rack in the wing's south-west corner, between the two brass-knob doors: eight rows of white
3D-printed rails (each with an arm + screw plate to the south wall at its east end), clear Lock&Lock-style
food bins hanging from the rails by their lids, one 1 kg spool per bin (axis along x, so the nearest bin
of each row shows its flange to the room). Row contents read off photos 32-37, 98-103.
Footprint from the scan: x -2.88...-2.33, z -0.56...-0.32, floor to y 2.1.
"""
import functools
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad.helpers import group
from packages.room_runtime_cad.materials import DOUBLE, canvas_tex, height_tex, mulberry32, pbr

from ._lounge_geo import Batch, extruded, mat4, planar

# slot = 0 is nearest the room (east end); entries are (slot, flange, filament color, fill 0..1, label)
ROWS = [  # top -> bottom
    (2.075, [(1, "kraftPrint", "#1d2330", 0.8, None), (2, "kraft", "#3a2a20", 0.7, "pla")]),
    (1.815, [(0, "kraft", "#1a1a1c", 0.85, "white"), (1, "whitePerf", "#e8406a", 0.75, None), (2, "kraftPrint", "#e8731f", 0.85, None)]),
    (1.555, [(0, "whitePerf", "#f1f1ee", 0.9, None), (1, "black", "#26282c", 0.6, None), (2, "kraft", "#6b4a2e", 0.7, None),
             (3, "kraft", "#e3c21c", 0.35, None), (4, "clear", "#e9c928", 0.5, None)]),
    (1.295, [(0, "clear", "#2f8c8a", 0.45, "white"), (1, "kraft", "#8a5a33", 0.8, None), (2, "kraft", "#c9a47a", 0.8, "white"),
             (3, "kraft", "#9c6a3c", 0.6, None), (4, "kraft", "#e6c21e", 0.4, None)]),
    (1.035, [(0, "kraftPrint", "#e2661d", 0.85, "white"), (1, "kraft", "#7b5231", 0.8, "white"), (2, "kraft", "#9a6b40", 0.75, None),
             (3, "grey", "#8d9095", 0.6, None), (4, "kraft", "#2a2b2e", 0.5, None)]),
    (0.775, [(0, "blueWhite", "#1f3f9e", 0.8, "white"), (1, "kraft", "#8c5c34", 0.7, None), (2, "whitePerf", "#b7b9bc", 0.6, None),
             (3, "kraft", "#c8283a", 0.7, None), (4, "kraft", "#d8436a", 0.5, None)]),
    (0.515, [(0, "clear", "#dcdcd6", 0.05, None), (1, "kraft", "#9b6a3b", 0.75, None), (2, "kraft", "#e0741f", 0.85, None),
             (3, "black", "#1c1c1e", 0.6, None)]),
    (0.255, [(0, "grey", "#a9acb0", 0.85, None), (1, "kraft", "#e9c62a", 0.6, None), (2, "black", "#2b2d31", 0.7, None),
             (3, "kraft", "#6f7378", 0.5, None)]),
]

# bin (outer): x width, y height (incl. lid), z depth
BW, BH, BD = 0.104, 0.236, 0.212
X0 = -2.385  # centre x of slot 0
PITCH = 0.107
ZC = -0.452
SPOOL_R, SPOOL_W = 0.1, 0.066


def kraft_texture(print_, seed):
    def draw(c, w, h):
        r = mulberry32(seed)
        c.fill_style = "#b98d5e"
        c.fill_rect(0, 0, w, h)
        for _ in range(2600):  # fibres + mottling
            c.fill_style = f"rgba({'90,60,30' if r() > 0.5 else '230,200,160'},{0.05 + r() * 0.08})"
            c.fill_rect(r() * w, r() * h, 1 + r() * 3, 1)
        g = c.create_radial_gradient(w / 2, h / 2, 40, w / 2, h / 2, w / 2)
        g.add_color_stop(0, "rgba(0,0,0,0)")
        g.add_color_stop(1, "rgba(70,45,20,0.25)")
        c.fill_style = g
        c.fill_rect(0, 0, w, h)
        if print_:
            c.save()
            c.translate(w / 2, h / 2)
            c.fill_style = "rgba(40,28,20,0.85)"
            c.font = "bold 30px Arial, sans-serif"
            c.text_align = "center"
            words = ["CREALITY", "HYPER PLA", "1.75mm"] if seed % 2 else ["ERYONE", "PLA+", "1KG"]
            for k, wd in enumerate(words):
                c.save()
                c.rotate(-0.6 + k * 2.1)
                c.fill_text(wd, 0, -196)
                c.restore()
            c.stroke_style = "rgba(40,28,20,0.6)"
            c.line_width = 3
            c.begin_path()
            c.arc(0, 0, 150, 0.3, 1.2)
            c.stroke()
            c.restore()
        if seed % 3 == 0:  # a white price/spec sticker
            c.fill_style = "#f4f4f0"
            c.fill_rect(300, 110, 90, 50)
            c.fill_style = "#333"
            for k in range(4):
                c.fill_rect(308, 118 + k * 10, 50 + r() * 25, 3)
    return canvas_tex(512, 512, draw)


def blue_white_texture():
    def draw(c, w, h):
        c.fill_style = "#1d3f9a"
        c.fill_rect(0, 0, w, h)
        c.translate(w / 2, h / 2)
        c.fill_style = "#eef0f4"
        for k in range(4):
            c.begin_path()
            c.arc(0, 0, 240, k * (math.pi / 2) + 0.2, k * (math.pi / 2) + 1.2)
            c.arc(0, 0, 150, k * (math.pi / 2) + 1.2, k * (math.pi / 2) + 0.2, True)
            c.fill()
        c.fill_style = "#10182c"
        c.font = "bold 70px Arial Black, sans-serif"
        c.text_align = "center"
        c.fill_text("8", 110, 40)
    return canvas_tex(512, 512, draw)


def perf_alpha():
    def draw(c, w, h):
        c.fill_style = "#fff"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#000"
        cx, cy = w / 2, h / 2
        for y in range(8, h, 17):
            for x in np.arange(8 + ((y / 17) % 2) * 8, w, 17):
                if 90 < math.hypot(x - cx, y - cy) < 236:
                    c.begin_path()
                    c.arc(x, y, 5, 0, math.pi * 2)
                    c.fill()
    return canvas_tex(512, 512, draw)


def winding_normal():
    """One groove per filament turn (1.75 mm): 38 turns across the 66 mm drum, as a normal map one tile long."""
    t = np.arange(512) / 512 * 38
    row = np.round(255 * np.sin(np.pi * (t % 1)) ** 0.6) / 255
    return height_tex(np.tile(row[:, None], (1, 16)), strength=3.0, repeat=(1, 1 / (38 * 0.00175)))


def hygro_texture():
    def draw(c, w, h):
        c.fill_style = "#f2f2ef"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#9aa29a"
        c.fill_rect(22, 18, w - 44, h - 50)
        c.fill_style = "#1b1f1b"
        c.font = 'bold 64px "Courier New", monospace'
        c.fill_text("34", 40, 88)
        c.font = "bold 34px Arial"
        c.fill_text("%", 120, 88)
        c.font = '26px "Courier New", monospace'
        c.fill_text("22.1°", 140, 60)
    return canvas_tex(256, 160, draw)


# ---- geometry -------------------------------------------------------------------------------

def _disk(R, depth, holes=()):
    """Disk in the room x/y plane, z from 0 to depth, picture planar over the disk. holes: sketches in mm."""
    s = bd.Circle(R * 1000)
    for h in holes:
        s -= h
    return extruded((bd.Plane.XZ * s).face(), depth)


def _slot(a, r0, r1, hw):
    mid = (r0 + r1) / 2 * 1000
    return bd.Pos(mid * math.cos(a), mid * math.sin(a)) * bd.SlotCenterToCenter((r1 - r0) * 1000, 2 * hw * 1000, rotation=math.degrees(a))


def _round(x, y, r):
    return bd.Pos(x * 1000, y * 1000) * bd.Circle(r * 1000)


@functools.cache
def flange(kind, R, front):
    """Flat disk in the x=0 plane (normal +x) with holes; the room-facing spool of a row gets real cut-outs, the others a plain disk."""
    if not front:
        disk = _disk(R, 0.0025)
        return planar(disk, lambda p: np.c_[0.5 - p[:, 0] / (2 * R), p[:, 1] / (2 * R) + 0.5])
    holes = [_round(0, 0, 0.0265)]
    if kind in ("kraft", "kraftPrint"):
        holes += [_slot(0.4 + k * math.pi / 2, 0.052, 0.074, 0.0065) for k in range(4)]
        holes += [_round(0.085 * math.cos(1.2), 0.085 * math.sin(1.2), 0.003), _round(0.085 * math.cos(4.3), 0.085 * math.sin(4.3), 0.003)]
    elif kind in ("black", "grey"):
        holes += [_slot(k * math.pi / 3, 0.042, 0.08, 0.012) for k in range(6)]
    elif kind in ("blueWhite", "clear"):
        holes += [_slot(k * 2 * math.pi / 3 + 0.5, 0.045, 0.075, 0.016) for k in range(3)]
    disk = _disk(R, 0.0025 if kind in ("kraft", "kraftPrint") else 0.0018, holes)
    return planar(disk, lambda p: np.c_[p[:, 0] / (2 * R) + 0.5, p[:, 1] / (2 * R) + 0.5])


@functools.cache
def bin_body():
    """Rounded box, a hair narrower at the bottom (taper 3.5 % over its height)."""
    h = (BH - 0.02) * 1000
    ring = lambda k, z: (bd.Plane.XY.offset(z) * bd.RectangleRounded((BW - 0.004) * 1000 * k, (BD - 0.004) * 1000 * k, 12 * k)).wire()
    s = bd.Solid.make_loft([ring(0.965, -h / 2), ring(1, h / 2)], ruled=True)
    try:
        return s.fillet(12, [e for f in s.faces() if abs(f.normal_at().Z) > 0.999 for e in f.edges()])
    except Exception:  # the rim is hidden under the lid; sharp is the fallback
        return s


@functools.cache
def rail_profile():
    """Inverted-U channel the lid rims slide into (in the y-z plane), 50 mm wide."""
    p = [(-0.025, 0), (0.025, 0), (0.025, -0.016), (0.019, -0.016), (0.019, -0.006), (-0.019, -0.006), (-0.019, -0.016), (-0.025, -0.016)]
    return (bd.Plane.XZ * bd.Polygon(*[(x * 1000, y * 1000) for x, y in p], align=None)).face()


@functools.cache
def rail(length):
    return extruded(rail_profile(), length, 0.0015)


@functools.cache
def gusset():
    P = lambda x, y: (x * 1000, 0, y * 1000)
    wire = bd.Wire([bd.Edge.make_line(P(0, 0), P(0.1, 0)), bd.Bezier(P(0.1, 0), P(0.02, -0.01), P(0, -0.07)), bd.Edge.make_line(P(0, -0.07), P(0, 0))])
    return extruded(bd.Face(wire), 0.008)


@functools.cache
def materials():
    kraft, kraft_print = (pbr(n, map=kraft_texture(p, s), roughness=0.9, fit=True) for n, p, s in (("filament-kraft", False, 5), ("filament-kraft-print", True, 7)))
    clear = pbr("filament-flange-clear", color="#dfe6ea", roughness=0.15, opacity=0.35, side=DOUBLE)
    flange_mats = {
        "kraft": kraft, "kraftPrint": kraft_print,
        "black": pbr("filament-flange-black", color="#17181a", roughness=0.35, clearcoat=0.4),
        "grey": pbr("filament-flange-grey", color="#8f9398", roughness=0.4, clearcoat=0.3),
        "whitePerf": pbr("filament-flange-perf", color="#f0f0ec", roughness=0.45, alpha_map=perf_alpha(), alpha_test=0.5, side=DOUBLE, fit=True),
        "blueWhite": pbr("filament-flange-blue-white", map=blue_white_texture(), roughness=0.35, clearcoat=0.5, fit=True),
        "clear": clear,
    }
    return dict(
        white=pbr("filament-white", color="#f3f2ee", roughness=0.42, clearcoat=0.25, clearcoat_roughness=0.5),
        # milky clear PP: alpha-blended rather than transmissive so bins behind bins still show, with a clearcoat sheen
        bin=pbr("filament-bin", color="#e3e9ec", roughness=0.18, metalness=0, opacity=0.26, clearcoat=1, clearcoat_roughness=0.1, side=DOUBLE),
        lid=pbr("filament-lid", color="#edf1f3", roughness=0.25, opacity=0.55, clearcoat=0.8, side=DOUBLE),
        latch=pbr("filament-latch", color="#eef3f5", roughness=0.25, opacity=0.6, clearcoat=0.6),
        gasket=pbr("filament-gasket", color="#c9ccd0", roughness=0.6),
        flange=flange_mats,
        hub=pbr("filament-hub", color="#a47b4f", roughness=0.85),
        hub_perf=pbr("filament-hub-white", color="#f0f0ec", roughness=0.45),
        pla=pbr("filament-tag-pla", color="#f2a516", roughness=0.5),
        hygro=pbr("filament-hygrometer-face", map=hygro_texture(), roughness=0.4, fit=True),
        hygro_body=pbr("filament-hygrometer", color="#f2f2ef", roughness=0.45),
    )


@functools.cache
def filament(col):
    return pbr(f"filament-{col.lstrip('#')}", color=col, roughness=0.38, normal_map=winding_normal(), clearcoat=0.3, clearcoat_roughness=0.4, sheen=0.2)


def build(ctx):
    M = materials()
    rails = Batch("filament-rack-rails")
    rand = mulberry32(77)

    # ---- rails + wall arms
    for y, bins in ROWS:
        n = max(b[0] for b in bins) + 1
        x_east = X0 + BW / 2 + 0.03
        x_west = -2.872 if n >= 5 else X0 - (n - 1) * PITCH - BW / 2 - 0.01
        length = x_east - x_west
        rails.add(rail(round(length, 6)), M["white"], mat4((x_west, y + 0.018, ZC), (0, math.pi / 2, 0)))
        # arm from the rail's east end back to the south wall, with a curved gusset under it + screw plate
        rails.rounded(M["white"], (0.024, 0.02, -0.32 - (ZC - 0.02)), 0.003, (x_east - 0.015, y + 0.008, (ZC - 0.02 - 0.32) / 2))
        rails.add(gusset(), M["white"], mat4((x_east - 0.011, y - 0.002, -0.322), (0, -math.pi / 2, 0)))
        rails.rounded(M["white"], (0.05, 0.075, 0.006), 0.004, (x_east - 0.015, y - 0.02, -0.323))

    # ---- bins + spools
    bins_out, hygro_spot = [], None
    for ri, (y, bins) in enumerate(ROWS):
        front_slot = min(b[0] for b in bins)
        for slot, kind, fil, fill, label in bins:
            b = Batch()
            cx = X0 - slot * PITCH
            top = y - 0.001
            body_top, bottom = top - 0.02, top - BH
            b.add(bin_body(), M["bin"], mat4((cx, (body_top + bottom) / 2, ZC)))
            # rim flange + lid + gasket line
            b.box(M["bin"], (BW, 0.008, BD), (cx, body_top - 0.002, ZC))
            b.rounded(M["lid"], (BW + 0.006, 0.016, BD + 0.006), 0.007, (cx, top - 0.008, ZC))
            b.box(M["gasket"], (BW + 0.002, 0.002, BD + 0.002), (cx, body_top + 0.003, ZC))
            # four latches: hinged flaps hanging from the lid edge, slightly proud of the wall
            for lx, lz, axis, sign in ((cx + BW / 2 + 0.004, ZC, "x", 1), (cx - BW / 2 - 0.004, ZC, "x", -1),
                                       (cx, ZC + BD / 2 + 0.004, "z", 1), (cx, ZC - BD / 2 - 0.004, "z", -1)):
                size = (0.004, 0.03, 0.042) if axis == "x" else (0.04, 0.03, 0.004)
                b.box(M["latch"], size, (lx, body_top - 0.008, lz), 0, sign * 0.08 if axis == "z" else 0, -sign * 0.08 if axis == "x" else 0)
            # spool resting on the bin floor
            sy = bottom + 0.004 + SPOOL_R
            sz = ZC + (rand() - 0.5) * 0.008
            fm = M["flange"][kind]
            tilt = (rand() - 0.5) * 0.9
            for side in (-1, 1):
                b.add(flange(kind, SPOOL_R, slot == front_slot), fm,
                      mat4((cx + side * (SPOOL_W / 2) - (side > 0 and 0 or 0.0025), sy, sz), (tilt, math.pi / 2, 0)))
            hub = M["hub"] if kind.startswith("kraft") else M["flange"]["grey"] if kind == "clear" else M["hub_perf"] if kind == "whitePerf" else fm
            b.cyl(hub, 0.028, SPOOL_W, (cx, sy, sz), "x", 14, 0.028, True)  # hub tube
            if fill > 0.08:  # filament winding
                b.cyl(filament(fil), 0.03 + (SPOOL_R - 0.034) * fill, SPOOL_W - 0.004, (cx, sy, sz), "x", 28, open=True)
            # label clip on the bin's room-facing face (top right) / orange PLA tag
            if label == "white":
                b.rounded(M["white"], (0.004, 0.028, 0.04), 0.002, (cx + BW / 2 + 0.001, body_top - 0.05, ZC - BD / 2 + 0.035))
            if label == "pla":
                b.rounded(M["pla"], (0.004, 0.03, 0.045), 0.003, (cx + BW / 2 + 0.001, body_top - 0.03, ZC - BD / 2 + 0.035))
            if ri == 2 and slot == 0:
                hygro_spot = (cx + 0.01, top, ZC - 0.06)
            bins_out.append(b.build(f"filament-bin-{ri + 1}-{slot + 1}"))

    # two digital hygrometers: one standing on a lid, one inside the second-row front bin
    def hygrometer(p, rot_z):
        rails.box(M["hygro_body"], (0.012, 0.042, 0.062), p, 0, 0, rot_z)
        rails.box(M["hygro_body"], (0.0004, 0.038, 0.058), (p[0] + 0.0062, p[1], p[2]), 0, 0, rot_z, paint={"right": M["hygro"]})
        rails.box(M["hygro_body"], (0.03, 0.004, 0.05), (p[0] - 0.008, p[1] - 0.021, p[2]))
    hygrometer((hygro_spot[0], hygro_spot[1] + 0.025, hygro_spot[2]), 0.12)
    hygrometer((X0 + 0.02, ROWS[1][0] - BH + 0.03, ZC - 0.07), 0.05)

    out = group("filament-rack", [*bins_out, rails.build("filament-rack-rails")])
    for part in (p for sub in out.children for p in sub.children):  # clear parts do not cast shadows
        if (getattr(part.material.pbr, "opacity", None) or 1) < 1:
            ctx.shadows[part.label] = [False, True]
    ctx.attach_to_wall(6, out)  # hides with its wall; the item group gets nothing
    return None
