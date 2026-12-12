"""The floor pile's anchor against the east wall (photos 21-24, 72-74, 83, 84, 13):
a 2006-2012 "cheese grater" Mac Pro (51.1 x 20.6 x 47.5 cm, front grille to the south) with a
23" aluminium Cinema Display (54.1 x 46 cm; top at y 0.93 in the scan) standing in the handle recess on top (screen toward the wall,
Apple logo + L-stand toward the room), a spare side panel leaning on the wall behind/north of
it, a white perforated basket full of white cables in front of it, and the white cables.

Positions from the scan: tower west face x 2.622, front z ~ 0.0; display top y ~ 0.93;
side panel against the wall z -0.92..-0.45, top 0.44.
"""
import functools
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad.helpers import group
from packages.room_runtime_cad.materials import DOUBLE, canvas_tex, height_tex, mulberry32, pbr, tint

from ._lounge_geo import Batch, CatmullRom, _box, apply, cyl, extruded, mat4, planar, rbox, rrect, tube_along

W, H, D = 0.206, 0.511, 0.475  # cMP outer dimensions
TX, TZ = 2.622 + W / 2, -0.005  # tower centre-x, front-face z
RECESS = 0.468  # floor of the handle recess on top


# ---- textures ----------------------------------------------------------------------------------

def apple_path(c, x, y, s):
    """Apple logo path in a 100 x 120 box (y down)"""
    P = lambda px, py: (x + px * s, y + py * s)
    c.begin_path()
    c.move_to(*P(50, 34))
    for a, b, e in (((40, 26), (8, 22), (7, 60)), ((6, 90), (27, 120), (39, 119)), ((45, 118), (47, 115), (51, 115)), ((55, 115), (58, 119), (63, 119)),
                    ((76, 119), (90, 98), (94, 85)), ((78, 77), (75, 52), (90, 44)), ((84, 32), (72, 27), (63, 29)), ((57, 30), (54, 34), (50, 34))):
        c.bezier_curve_to(*P(*a), *P(*b), *P(*e))
    c.close_path()
    c.fill()
    c.begin_path()
    c.move_to(*P(50, 28))
    c.bezier_curve_to(*P(49, 14), *P(59, 3), *P(71, 1))
    c.bezier_curve_to(*P(72, 14), *P(62, 26), *P(50, 28))
    c.fill()


def apple_logo_alpha():
    def draw(c, w, h):
        c.fill_style = "#000"
        c.fill_rect(0, 0, 128, 150)
        c.fill_style = "#fff"
        apple_path(c, 6, 10, 1.16)
    return canvas_tex(128, 150, draw)


def brushed_roughness(repeat):
    """fine brushed streaks for roughness (grey around 0.5)"""
    def draw(c, w, h):
        rand = mulberry32(5)
        c.fill_style = "#7a7a7a"
        c.fill_rect(0, 0, w, h)
        for _ in range(2600):
            y, v = rand() * h, 100 + rand() * 60
            c.fill_style = f"rgba({int(v)},{int(v)},{int(v)},0.35)"
            c.fill_rect(rand() * w - 100, y, 60 + rand() * 400, 1)
    return canvas_tex(512, 512, draw, repeat)


def draw_grille(c, x0, y0, x1, y1, ppm, bump=False):
    """Perforated grille: offset rows of round holes (3.5 mm pitch), dark behind. Drawn into a pixel rect; `ppm` pixels per metre."""
    pitch, r = 0.0035 * ppm, 0.00135 * ppm
    row_h = pitch * 0.866
    c.save()
    c.begin_path()
    c.rect(x0, y0, x1 - x0, y1 - y0)
    c.clip()
    c.fill_style = "#fff" if bump else "#c5c8cc"
    c.fill_rect(x0, y0, x1 - x0, y1 - y0)
    row, y = 0, y0 + row_h / 2
    while y < y1:
        x = x0 + pitch / 2 + (row % 2) * pitch / 2
        while x < x1:
            if not bump:  # lit lower lip of each hole (the grille is ~1 cm thick, drilled both sides)
                c.fill_style = "#e6e8ea"
                c.begin_path()
                c.arc(x, y + r * 0.35, r * 1.12, 0, math.pi * 2)
                c.fill()
            c.fill_style = "#000" if bump else "#17181a"
            c.begin_path()
            c.arc(x, y, r, 0, math.pi * 2)
            c.fill()
            x += pitch
        y += row_h
        row += 1
    c.restore()


def front_texture(bump):
    """Front of the tower (0.206 x 0.511): grille, two optical-bay doors, I/O strip bottom-left"""
    ppm = 2500
    w, h = round(W * ppm), round(H * ppm)

    def draw(c, w, h):
        Y = lambda m: h - m * ppm  # metres from the bottom -> px
        c.fill_style = "#fff" if bump else "#cfd2d5"
        c.fill_rect(0, 0, w, h)
        inset = 0.007 * ppm
        draw_grille(c, inset, Y(0.462), w - inset, Y(0.036), ppm, bump)
        for yb in (0.418, 0.384):  # optical bay doors: flat aluminium bars with a hairline gap
            c.fill_style = "#fff" if bump else "#d4d7da"
            c.fill_rect(0.012 * ppm, Y(yb + 0.026), w - 0.024 * ppm, 0.026 * ppm)
            c.fill_style = "#666" if bump else "#6d7075"
            c.fill_rect(0.012 * ppm, Y(yb + 0.013), w - 0.024 * ppm, 2)
            c.fill_style = "#999" if bump else "#a9acb0"
            c.fill_rect(0.012 * ppm, Y(yb + 0.026), w - 0.024 * ppm, 2)
            c.fill_rect(0.012 * ppm, Y(yb) - 2, w - 0.024 * ppm, 2)
        sx, sw = 0.013 * ppm, 0.017 * ppm  # front I/O strip (lower left): power, USB x2, FW400, FW800, headphone
        c.fill_style = "#fff" if bump else "#d0d3d6"
        c.fill_rect(sx, Y(0.16), sw, 0.115 * ppm)
        c.fill_style = "#000" if bump else "#141516"
        for py, pw, ph in ((0.148, 0.0045, 0.012), (0.127, 0.0045, 0.012), (0.108, 0.006, 0.01), (0.09, 0.006, 0.01), (0.073, 0.0035, 0.0035)):
            c.begin_path()
            c.round_rect(sx + sw / 2 - (pw * ppm) / 2, Y(py), pw * ppm, ph * ppm, 3)
            c.fill()
        c.fill_style = "#888" if bump else "#9ea1a5"
        c.begin_path()
        c.arc(sx + sw / 2, Y(0.058), 0.004 * ppm, 0, math.pi * 2)
        c.fill()
    return canvas_tex(w, h, draw)


def back_texture(bump):
    """Back of the tower: grille over the upper fans, PCI brackets, IEC inlet, PSU fan, ports"""
    ppm = 2000
    w, h = round(W * ppm), round(H * ppm)

    def draw(c, w, h):
        Y = lambda m: h - m * ppm
        X = lambda m: m * ppm  # metres from the left as seen from behind
        c.fill_style = "#fff" if bump else "#cdd0d3"
        c.fill_rect(0, 0, w, h)
        draw_grille(c, X(0.007), Y(0.462), w - X(0.007), Y(0.268), ppm, bump)
        c.fill_style = "#eee" if bump else "#bfc2c6"  # lower panel: slightly darker brushed plate
        c.fill_rect(X(0.012), Y(0.262), w - X(0.024), X(0.225))
        for i in range(4):  # PCI slot covers
            y = 0.232 - i * 0.022
            c.fill_style = "#ccc" if bump else "#a7aaae"
            c.fill_rect(X(0.07), Y(y), X(0.12), X(0.016))
            c.fill_style = "#000" if bump else "#2a2b2d"
            c.fill_rect(X(0.085), Y(y - 0.006), X(0.09), X(0.004))
        c.fill_style = "#000" if bump else "#1b1c1e"  # IEC power inlet + white plug
        c.begin_path()
        c.round_rect(X(0.02), Y(0.245), X(0.03), X(0.024), 5)
        c.fill()
        if not bump:
            c.fill_style = "#e9e9e7"
            c.begin_path()
            c.round_rect(X(0.024), Y(0.243), X(0.022), X(0.02), 5)
            c.fill()
        fx, fy, fr = X(0.06), Y(0.085), X(0.036)  # PSU fan: round perforated grille
        c.save()
        c.begin_path()
        c.arc(fx, fy, fr, 0, math.pi * 2)
        c.clip()
        draw_grille(c, fx - fr, fy - fr, fx + fr, fy + fr, ppm, bump)
        c.restore()
        c.stroke_style = "#777" if bump else "#8d9094"
        c.line_width = 3
        c.begin_path()
        c.arc(fx, fy, fr, 0, math.pi * 2)
        c.stroke()
        c.fill_style = "#000" if bump else "#151618"  # I/O column: USB, FW, ethernet, optical audio
        for i in range(9):
            y = 0.205 - i * 0.017
            big = i in (5, 6)
            c.fill_rect(X(0.172), Y(y), X(0.015 if big else 0.012), X(0.012 if big else 0.005))
        c.fill_style = "#bbb" if bump else "#dadcde"  # side-panel latch lever at the left edge
        c.fill_rect(X(0.014), Y(0.2), X(0.008), X(0.07))
    return canvas_tex(w, h, draw)


def side_panel_texture():
    """Inner face of the spare side panel: stamped border + plastic runners"""
    def draw(c, w, h):
        c.fill_style = "#c4c7cb"
        c.fill_rect(0, 0, w, h)
        c.stroke_style = "#e3e5e7"
        c.line_width = 10
        c.stroke_rect(26, 26, w - 52, h - 52)
        c.stroke_style = "#8f9296"
        c.line_width = 3
        c.stroke_rect(34, 34, w - 68, h - 68)
        c.fill_style = "#6e7176"
        c.fill_rect(60, 8, w - 120, 10)
        c.fill_rect(60, h - 18, w - 120, 10)
        c.fill_style = "rgba(0,0,0,0.07)"
        for i in range(40):
            c.fill_rect(40, 40 + i * 10, w - 80, 1)
    return canvas_tex(512, 470, draw)


def basket_alpha(perim, side_lens, hgt):
    """White perforated basket wall: dot rows + oval handle on the short ends (alpha)"""
    ppm = 700
    w, h = round(perim * ppm), round(hgt * ppm)

    def draw(c, w, h):
        c.fill_style = "#fff"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#000"
        u = 0
        for i, ln in enumerate(side_lens):
            x0, x1 = u * ppm, (u + ln) * ppm
            if i % 2 == 1:  # short end: oval handle near the top
                c.begin_path()
                c.ellipse((x0 + x1) / 2, h * 0.22, 0.045 * ppm, 0.013 * ppm, 0, 0, math.pi * 2)
                c.fill()
            y = h * 0.4
            while y < h * 0.92:
                x = x0 + 0.02 * ppm
                while x < x1 - 0.015 * ppm:
                    c.begin_path()
                    c.arc(x, y, 0.0034 * ppm, 0, math.pi * 2)
                    c.fill()
                    x += 0.014 * ppm
                y += 0.014 * ppm
            u += ln
    return canvas_tex(w, h, draw)


def relief(texture, strength=1.5):
    """Normal map of a picture's brightness (the bump map of the original)."""
    return height_tex(np.asarray(texture.image().convert("L"), float) / 255, strength, wrap=False)


# ---- geometry ----------------------------------------------------------------------------------

def rounded_face(pts, holes=()):
    """Polygon with per-corner fillet radius (a quadratic curve through each corner) as a face in the room x/y plane."""
    P = lambda p: (p[0] * 1000, 0, p[1] * 1000)
    n, ends = len(pts), []
    for i in range(n):
        (px, py, _), (x, y, r), (nx, ny, _) = pts[i - 1], pts[i], pts[(i + 1) % n]
        a, b = np.array([px - x, py - y]), np.array([nx - x, ny - y])
        rr = min(r, np.linalg.norm(a) / 2, np.linalg.norm(b) / 2)
        ends.append((np.array([x, y]) + a / np.linalg.norm(a) * rr, (x, y), np.array([x, y]) + b / np.linalg.norm(b) * rr))
    edges = []
    for i, (p1, c, p2) in enumerate(ends):
        q = ends[i - 1][2]
        if np.linalg.norm(p1 - q) > 1e-6:
            edges.append(bd.Edge.make_line(P(q), P(p1)))
        edges.append(bd.Bezier(P(p1), P(c), P(p2)))
    return bd.Face(bd.Wire(edges), holes)


def round_rect(w, h, r, cx=0, cy=0):
    return rounded_face([(cx - w / 2, cy - h / 2, r), (cx + w / 2, cy - h / 2, r), (cx + w / 2, cy + h / 2, r), (cx - w / 2, cy + h / 2, r)])


def hole_wire(x, y, r):
    return bd.Wire.make_circle(r * 1000, bd.Plane((x * 1000, 0, y * 1000), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))


def perimeter(w, l, r, segs=5):
    """rounded-rectangle perimeter (CCW from +x side) as (x, z) points"""
    pts = []
    for cx, cz, a0 in ((w / 2 - r, -l / 2 + r, -math.pi / 2), (w / 2 - r, l / 2 - r, 0), (-w / 2 + r, l / 2 - r, math.pi / 2), (-w / 2 + r, -l / 2 + r, math.pi)):
        for k in range(segs + 1):
            a = a0 + k / segs * math.pi / 2
            pts.append((cx + math.cos(a) * r, cz + math.sin(a) * r))
    return np.array([*pts, pts[0]])


def coil_pts(cx, y, cz, rx, rz, loops, seed, rot=0):
    """loose coil of cable lying on a surface: a few jittered loops"""
    rand = mulberry32(seed)
    n = round(loops * 10)
    pts = []
    for i in range(n + 1):
        a = i / 10 * math.pi * 2
        j = 1 + (rand() - 0.5) * 0.25
        lx, lz = math.cos(a) * rx * j, math.sin(a) * rz * j
        pts.append((cx + lx * math.cos(rot) - lz * math.sin(rot), y + i / n * 0.012 + rand() * 0.003, cz + lx * math.sin(rot) + lz * math.cos(rot)))
    return pts


def cable(b, pts, r, mat, name=None):
    b.add(tube_along(CatmullRom(pts, kind="catmullrom", tension=0.4), r), mat, name=name)


@functools.cache
def basket_wall(bw, bl, r, bh, flare=0.06):
    """Perforated wall: two skins 3 mm apart, as one solid with real thickness, open at top and bottom."""
    def solid(dw, dr, y0, y1):
        ring = lambda y: (bd.Plane.XY.offset(y * 1000) * bd.RectangleRounded((bw - dw) * (1 + flare * y / bh) * 1000, (bl - dw) * (1 + flare * y / bh) * 1000,
                                                                              (r - dr) * (1 + flare * y / bh) * 1000)).wire()
        return bd.Solid.make_loft([ring(y0), ring(y1)], ruled=True)
    s = solid(0, 0, 0, bh) - solid(0.006, 0.003, -0.002, bh + 0.002)
    path = perimeter(bw, bl, r)
    seg = np.diff(path, axis=0)
    seg_len = np.hypot(*seg.T)
    start = np.r_[0, np.cumsum(seg_len)]

    def uv(p):  # picture u runs along the path (x, z), v up the wall
        q = p[:, [0, 2]] / (1 + flare * p[:, 1:2] / bh)  # back to the foot of the wall
        t = np.clip(np.einsum("nsk,sk->ns", q[:, None] - path[:-1], seg) / seg_len ** 2, 0, 1)
        d = np.linalg.norm(q[:, None] - (path[:-1] + t[..., None] * seg), axis=2)
        i = d.argmin(axis=1)
        u = (start[i] + t[np.arange(len(q)), i] * seg_len[i]) / start[-1]
        if np.ptp(u) > 0.5:  # the side that ends where the path starts
            u[u < 0.5] += 1
        return np.c_[u, p[:, 1] / bh]
    return planar(s, uv)


def basket_rim(bw, bl, r, bh):
    """rolled rim: round rod around the top"""
    path = (bd.Plane.XY.offset(bh * 1000) * bd.RectangleRounded((bw * 1.06 - 0.003) * 1000, (bl * 1.06 - 0.003) * 1000, r * 1.06 * 1000)).wire()
    section = bd.Plane(path @ 0, z_dir=path % 0) * bd.Circle(4)
    return bd.Solid.sweep(section.face(), path)


@functools.cache
def materials():
    rough = brushed_roughness(3)
    alu = pbr("cmp-alu", color="#d9dbde", metalness=0.85, roughness=0.34, roughness_map=rough)
    front, back = (front_texture(False), front_texture(True)), (back_texture(False), back_texture(True))

    def decal(name, tx):
        return pbr(name, color="#ffffff", map=tx[0], normal_map=relief(tx[1]), metalness=0.8, roughness=0.38, fit=True)
    logo = pbr("apple-logo", color="#e2e4e7", metalness=0.9, roughness=0.2, alpha_map=apple_logo_alpha(), opacity=0.55, fit=True)
    side = pbr("cmp-side-panel-inner", map=side_panel_texture(), metalness=0.75, roughness=0.4, fit=True)
    plastic = pbr("basket", color="#e4e4e0", roughness=0.62, clearcoat=0.1, side=DOUBLE)
    wall = pbr("basket-wall", color="#e4e4e0", roughness=0.62, clearcoat=0.1, alpha_map=basket_alpha(2 * (0.225 + 0.305), [0.305 - 0.056, 0.225 - 0.056] * 2, 0.14),
               alpha_test=0.5, side=DOUBLE, fit=True)
    return dict(
        alu=alu, stand=tint(alu, "cmp-alu-stand", roughness=0.46),
        front=decal("cmp-grille-front", front), back=decal("cmp-grille-back", back), logo=logo, side=side,
        dark=pbr("cmp-dark", color="#0d0d0f", roughness=0.9),
        seam=pbr("cmp-seam", color="#7d8084", metalness=0.6, roughness=0.5),
        screen=pbr("acd-screen", color="#0a0b0d", roughness=0.55, clearcoat=0.12, clearcoat_roughness=0.5, emissive="#05070b"),
        cable=pbr("white-cable", color="#eeeeec", roughness=0.55),
        plastic=plastic, wall=wall,
        gadget=pbr("basket-gadget", color="#ececea", roughness=0.4, clearcoat=0.3),
        gadget_screen=pbr("basket-gadget-screen", color="#8e9296", roughness=0.3),
        pen=pbr("basket-pen", color="#1a1b1d", roughness=0.4),
    )


def build(_ctx):
    M = materials()
    outer = {}

    # ---- tower
    t = Batch("mac-pro-tower")
    tb, lb, tf, t_bot = 0.013, 0.072, 0.021, 0.03
    f, bk, top, bot = 0, -D, H, 0
    prof = rounded_face([
        (f, bot, 0.008), (f, top, 0.02), (-lb, top, 0.006), (-lb, H - tb, 0.005), (-tf, H - tb, 0.006),
        (-tf, RECESS, 0.012), (-D + tf, RECESS, 0.012), (-D + tf, H - tb, 0.006), (-D + lb, H - tb, 0.005),
        (-D + lb, top, 0.006), (bk, top, 0.02), (bk, bot, 0.008), (-D + lb, bot, 0.005), (-D + lb, tb, 0.005),
        (-D + tf, tb, 0.006), (-D + tf, t_bot, 0.01), (-tf, t_bot, 0.01), (-tf, tb, 0.006), (-lb, tb, 0.005), (-lb, bot, 0.005)])
    # side profile in (X = local z: 0 front -> -D back, Y = height); handles + feet are loops with the recess under the bars
    t.add(extruded(prof, W, 0.003), M["alu"], mat4((W / 2, 0, 0), (0, -math.pi / 2, 0)), name="cmp-shell")
    # front + back faces: textured plates just proud of the extrusion
    t.box(M["alu"], (W - 0.004, H - 0.006, 0.0005), (0, H / 2, 0.0004), paint={"front": M["front"]})
    t.box(M["alu"], (W - 0.004, H - 0.006, 0.0005), (0, H / 2, -D - 0.0004), math.pi, paint={"front": M["back"]})
    t.box(M["dark"], (W - 0.02, H - 0.1, 0.004), (0, H / 2, -0.012))  # dark interior visible through the grilles
    t.box(M["alu"], (0.056, 0.066, 0.0004), (-W / 2 - 0.0005, 0.29, -D / 2), -math.pi / 2, paint={"front": M["logo"]})  # Apple logo, west side
    for z in (-tf - 0.002, -D + tf + 0.002):  # panel seams
        t.box(M["seam"], (0.0015, RECESS - t_bot - 0.012, 0.0015), (-W / 2 - 0.0003, (RECESS + t_bot) / 2, z))
    outer["tower"] = t.done((TX, 0, TZ))

    # ---- 23" Cinema Display
    d = Batch("cinema-display")
    PW, PH, PT, DY = 0.541, 0.358, 0.024, 0.749  # panel; DY = panel centre height
    d.rounded(M["alu"], (PW, PH, PT), 0.0075, (0, 0, 0))  # panel (local: screen faces +z)
    d.box(M["screen"], (0.496, 0.31, 0.0008), (0, 0.006, PT / 2 + 0.0004))
    d.box(M["alu"], (0.045, 0.053, 0.0004), (0, 0.08, -PT / 2 - 0.0005), math.pi, paint={"front": M["logo"]})  # back: Apple logo, hinge housing
    hy, hz = -0.045, -PT / 2 - 0.013
    d.rounded(M["stand"], (0.12, 0.04, 0.016), 0.006, (0, hy, -PT / 2 - 0.006))
    d.cyl(M["stand"], 0.012, 0.118, (0, hy, hz), "x", 20)
    # stand: neck plate with the cable hole, leaning back to the foot
    foot_y = RECESS + 0.002 - DY
    B, T = np.array([0, foot_y + 0.008, -0.135]), np.array([0, hy, hz])
    L = float(np.linalg.norm(T - B))
    neck = rounded_face([(-0.064, 0, 0.004), (0.064, 0, 0.004), (0.052, L, 0.02), (-0.052, L, 0.02)], [hole_wire(0, L * 0.64, 0.02)])
    d.add(extruded(neck, 0.008, 0.002), M["stand"], mat4(B, (math.atan2(T[2] - B[2], T[1] - B[1]), 0, 0)) @ mat4((0, 0, -0.004)))
    d.add(extruded(rrect(0.17, 0.158, 0.02), 0.006, 0.002), M["stand"], mat4((0, foot_y + 0.002, -0.075), (-math.pi / 2, 0, 0)))  # foot plate
    disp_m = mat4((2.79, DY, TZ - D / 2 + 0.005), (0, math.pi / 2 + 0.15, 0))  # screen toward the east wall, back turned a little to the room
    hc = B + (T - B) * 0.64
    display_cable = [apply(disp_m, v) for v in ((0.035, hy + 0.012, -PT / 2 - 0.004), (0.015, hc[1] + 0.03, hc[2] + 0.02),
                                                 (0, hc[1], hc[2] + 0.004), (-0.004, hc[1] - 0.012, hc[2] - 0.03))]
    outer["display"] = d.done((2.79, DY, TZ - D / 2 + 0.005), rot_y=math.pi / 2 + 0.15)

    # ---- spare side panel
    s = Batch("mac-pro-side-panel")
    PL, PHh = 0.465, 0.43
    s.add(extruded(round_rect(PL, PHh, 0.006, 0, PHh / 2), 0.006, 0.0015), M["alu"], mat4((0.0015, 0, 0), (0, -math.pi / 2, 0)))  # plate normal -> +-x, length along z
    s.box(M["alu"], (0.0004, PHh - 0.004, PL - 0.004), (-0.0062, PHh / 2, 0), paint={"left": M["side"]})
    for z in (PL / 2 - 0.01, -PL / 2 + 0.01):  # folded lip around the inner edge
        s.box(M["alu"], (0.008, PHh - 0.02, 0.006), (-0.006, PHh / 2, z))
    outer["side_panel"] = s.done((2.846, 0.002, -0.69), rot=(0, 0, -0.055))  # top leans into the wall

    # ---- white cable basket
    k = Batch("cable-basket")
    BW_, BL, BH_, r = 0.225, 0.305, 0.14, 0.028
    k.add(basket_wall(BW_, BL, r, BH_), M["wall"])
    k.add(extruded(rrect(BW_, BL, r), 0.004), M["plastic"], mat4((0, 0, 0), (math.pi / 2, 0, 0)))  # floor (a 4 mm slab, top at 4 mm)
    k.add(basket_rim(BW_, BL, r, BH_), M["plastic"])
    k.rounded(M["plastic"], (0.075, 0.03, 0.075), 0.012, (0.05, 0.05, -0.08), rot_y=0.3)  # charger brick
    g_m = mat4((-0.03, 0.045, 0.03), (0.05, -0.12, 0.25))  # a small white gadget with a grey screen
    k.add(rbox(0.1, 0.075, 0.15, 0.012), M["gadget"], g_m)
    k.add(_box(0.035, 0.0004, 0.03), M["gadget_screen"], g_m @ mat4((0, 0.0385, -0.02)))
    k.add(cyl(0.004, 0.004, 0.13, 8), M["pen"], mat4((0.02, 0.11, 0.06), (1.1, 0.4, 0.2)))
    for i in range(4):
        cable(k, coil_pts(-0.02 + (i % 2) * 0.04, 0.03 + i * 0.022, -0.01 + (i - 1.5) * 0.04, 0.085, 0.12, 1.4, 11 + i, i * 0.7), 0.0028, M["cable"])
    cable(k, [(0.05, 0.1, 0.12), (0.08, BH_ + 0.02, 0.15), (0.12, BH_ - 0.01, 0.17), (0.13, 0.08, 0.17), (0.15, 0.01, 0.2)], 0.0025, M["cable"])  # cable ends over the rim
    outer["basket"] = k.done((2.45, 0, -0.14), rot_y=0.12)

    # ---- cables
    c = Batch("mac-pro-cables")
    zc = TZ - D / 2
    # display cable: out of the hinge, through the stand's hole, over the tower's west top edge and down to a coil
    cable(c, [*display_cable, (2.66, 0.55, zc + 0.05), (2.625, 0.49, zc + 0.09), (2.612, 0.42, zc + 0.12), (2.6, 0.2, zc + 0.08),
              (2.585, 0.04, zc - 0.02), (2.55, 0.008, zc - 0.1)], 0.0032, M["cable"])
    cable(c, coil_pts(2.5, 0.006, zc - 0.13, 0.09, 0.06, 2.3, 3, 0.4), 0.0032, M["cable"])
    # power cable from the IEC inlet at the back, down and out along the floor to the west
    cable(c, [(TX + 0.068, 0.233, TZ - D - 0.012), (TX + 0.068, 0.233, TZ - D - 0.03), (TX + 0.05, 0.15, TZ - D - 0.06), (TX - 0.02, 0.02, TZ - D - 0.07),
              (2.55, 0.006, TZ - D - 0.02), (2.45, 0.006, zc - 0.05), (2.42, 0.006, zc + 0.1)], 0.0035, M["cable"])
    c.rounded(M["cable"], (0.02, 0.022, 0.03), 0.004, (TX + 0.068, 0.233, TZ - D - 0.014))
    outer["cables"] = c.build()
    return group("mac-pro", list(outer.values()))
