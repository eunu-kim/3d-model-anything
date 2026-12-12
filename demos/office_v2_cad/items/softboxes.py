"""Photo/video lighting + the overhead camera:
- 90 cm 16-rib deep parabolic softbox with a fabric egg-crate grid (warm white) on an Amaran 150c, on a
  black 3-section light stand by the east window (photos 11, 14, 23, 24, 72, 79, 81, 82).
- NEEWER NS6P 66 cm 12-rib parabolic on an Amaran 150c set to deep blue, by wall 7, with a second (black,
  fan-cooled) Amaran COB + grey 55° reflector clamped low on the same stand, aimed at wall 8's prints
  (photos 42-45, 88, 96-102).
- the ceiling-mounted overhead camera box above the desk (photos 88, 95-97).

Amaran 150c (~225 x 130 x 122 mm): grey body with rounded top corners, handle slot through the rear,
perforated top band + bottom grille, black Bowens ring at the front, "amaran 150c" on both sides,
bottom bracket with the grey "amaran" lock lever and a 5/8" receiver on the stand spigot (photos 42, 81).
Softboxes: facetted parabolic shells whose fabric sags slightly between the ribs, silver interior,
light-grey rib piping, cream speed ring with rib sockets, recessed emissive diffuser.
"""
import functools
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad.helpers import cad_pt, group
from packages.room_runtime_cad.materials import basic, canvas_tex, pbr, tex

from ._lounge_geo import Batch, apply, cyl, extruded, lathe, mat4, planar, rbox, rod, tube
from ..parts.types import light


def v3(*a):
    return np.array(a, float)


def unit(v):
    return v / np.linalg.norm(v)


def frame_at(pos, d):
    """Matrix placing local +z along `d` at `pos` (local +y stays as close to world up as possible)."""
    z = unit(np.asarray(d, float))
    x = np.cross((0, 1, 0), z)
    x = unit(x) if np.linalg.norm(x) > 1e-9 else v3(1, 0, 0)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, pos
    return m


def at(*p):
    return mat4(p)


def plane_face(w, h):
    """PlaneGeometry: facing room +z, u along +x, v along +y (CAD: normal -y, v up)."""
    return bd.Face.make_rect(w * 1000, h * 1000, bd.Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))


def solid(s):
    return s if s.volume > 0 else bd.Solid(bd.Shell([-f for f in s.faces()]))


def ngon_solid(r_out, r_in, n, turn, z_lo, z_hi):
    """Flat n-gon plate (or ring) with vertices on the circles r_out and r_in, between room z_lo and z_hi."""
    def wire(r):
        return bd.Wire.make_polygon([cad_pt(r * math.cos(turn + 2 * math.pi * i / n), r * math.sin(turn + 2 * math.pi * i / n), z_lo) for i in range(n)], close=True)
    face = bd.Face(wire(r_out), [wire(r_in)] if r_in else [])
    return solid(bd.Solid.extrude(face, bd.Vector(0, -(z_hi - z_lo) * 1000, 0)))


def layered(profile, d0, d1, seg=40):
    """Thin lathe wall between the offsets d0 and d1 (metres, positive away from the axis) of an open (radius, y) profile."""
    P = np.array(profile, float)
    t = np.gradient(P, axis=0)
    n = np.c_[t[:, 1], -t[:, 0]] / np.hypot(*t.T)[:, None]
    ring = list(map(tuple, P + n * d1)) + list(map(tuple, (P + n * d0)[::-1]))
    return lathe(ring + [ring[0]], seg)


# ------------------------------------------------------------------------------------------ materials


@functools.cache
def make_materials():
    # "amaran" with "150c" right-aligned under its end, laid out to fill the canvas (the decal plane is sized to match)
    def amaran_draw(c, w, h):
        c.fill_style = "#f4f4f2"
        c.text_baseline = "alphabetic"
        c.font = '600 230px "Avenir Next", "Helvetica Neue", Arial, sans-serif'
        wa = c.measure_text("amaran").width
        s = (w - 20) / wa
        c.save()
        c.translate(10, 0)
        c.scale(s, s)
        c.fill_text("amaran", 0, 158)
        c.font = '700 104px "Avenir Next", "Helvetica Neue", Arial, sans-serif'
        w1 = c.measure_text("150").width
        c.font = '700 82px "Avenir Next", "Helvetica Neue", Arial, sans-serif'
        w2 = c.measure_text("c").width
        c.fill_text("c", wa - w2, 258)
        c.font = '700 104px "Avenir Next", "Helvetica Neue", Arial, sans-serif'
        c.fill_text("150", wa - w2 - w1 - 4, 258)
        c.restore()

    def neewer_draw(c, w, h):
        c.clear_rect(0, 0, w, h)
        c.fill_style = "#eeeeec"
        c.text_align = "center"
        c.font = '800 118px "Avenir Next", "Helvetica Neue", Arial, sans-serif'
        c.fill_text("NEEWER", w / 2, 128)
        c.font = "400 40px Arial"
        c.fill_text("®", w / 2 + 250, 60)
        c.font = '700 78px "Avenir Next", "Helvetica Neue", Arial, sans-serif'
        c.fill_text("NS6P", w / 2, 230)

    # perforation: dark dots (alpha) for the top band + the bottom grille
    def dots(cols, rows, r, stagger):
        def draw(c, w, h):
            c.clear_rect(0, 0, w, h)
            c.fill_style = "#0c0c0d"
            for j in range(rows):
                for i in range(cols):
                    x = ((i + (0.5 if stagger and j % 2 else 0) + 0.5) / cols) * w
                    y = ((j + 0.5) / rows) * h
                    c.begin_path()
                    c.ellipse(x, y, r, r * (w / cols) / (h / rows) * (rows / cols) * 2, 0, 0, math.pi * 2)
                    c.fill()
        return canvas_tex(512, 256, draw)

    def face_tex(stops):
        def draw(c, w, h):
            s = w
            g = c.create_radial_gradient(s / 2, s / 2, s * 0.05, s / 2, s / 2, s * 0.5)
            for at_, col in stops:
                g.add_color_stop(at_, col)
            c.fill_style = g
            c.fill_rect(0, 0, s, s)
        return canvas_tex(256, 256, draw)

    # honeycomb softbox face: warm cream, hot centre
    warm_face = face_tex([(0, "#fffaf0"), (0.75, "#fff1d8"), (1, "#f3d5a6")])
    # blue-gelled face: hot white core (the camera clips it) falling off to saturated blue at the rim
    blue_face = face_tex([(0, "#f4f6ff"), (0.72, "#dfe4ff"), (0.9, "#7f8cff"), (1, "#2f3cff")])

    # grid wall glow: bright where the cell wall meets the diffuser, dimmer at its front edge (v: 0 back -> 1 front)
    def glow_draw(c, w, h):
        g = c.create_linear_gradient(0, h, 0, 0)
        g.add_color_stop(0, "#fff3dc")
        g.add_color_stop(0.6, "#b9a58a")
        g.add_color_stop(1, "#4a4239")
        c.fill_style = g
        c.fill_rect(0, 0, w, h)

    grid_glow = canvas_tex(4, 128, glow_draw)
    amaran_text, neewer_text = canvas_tex(1024, 360, amaran_draw), canvas_tex(1024, 256, neewer_draw)
    top_dots, grille_dots = dots(28, 6, 5, True), dots(44, 14, 4, True)
    fab_diff, fab_nor = tex("office-v2/decor-softfab_diff.jpg", 12), tex("office-v2/decor-softfab_nor.jpg", 12)
    std = lambda name, color, **p: pbr(name, color=color, fit=True, **p)
    return dict(
        amaran=std("amaran-grey", "#474949", metalness=0.25, roughness=0.55),
        amaran_dark=std("amaran-black", "#1a1b1c", metalness=0.3, roughness=0.55),
        amaran_lever=std("amaran-lever", "#8d8f8e", metalness=0.5, roughness=0.42),
        amaran_text=basic("amaran-text", "#b8b8b6", map=amaran_text, alpha=amaran_text),
        top_dots=basic("amaran-dots", "#ffffff", map=top_dots, alpha=top_dots),
        grille=basic("amaran-grille", "#ffffff", map=grille_dots, alpha=grille_dots),
        lens=std("cob-lens", "#000000", emissive="#fff6ea", emissive_intensity=3),
        reflector=std("reflector", "#45474a", metalness=0.6, roughness=0.42, side=2),
        reflector_in=std("reflector-in", "#cfd1d4", metalness=0.9, roughness=0.25),
        fabric=pbr("softbox-fabric", color="#111113", map=fab_diff, normal_map=fab_nor, normal_scale=0.6, roughness=0.8, sheen=0.25,
                   sheen_roughness=0.6, sheen_color="#3a3b40"),
        silver=std("softbox-silver", "#c7c8cb", metalness=0.85, roughness=0.4),
        piping=std("softbox-piping", "#707276", roughness=0.55, metalness=0.2),
        ring=std("speed-ring", "#a9a497", roughness=0.6),
        neewer_text=basic("neewer-text", "#c9c9c7", map=neewer_text, alpha=neewer_text, side=2),
        warm_face=pbr("grid-face", color="#000000", emissive="#ffffff", emissive_map=warm_face, emissive_intensity=5, roughness=1, fit=True),
        blue_face=pbr("blue-face", color="#000000", emissive="#ffffff", emissive_map=blue_face, emissive_intensity=3, roughness=1, fit=True),
        blue_rim=basic("blue-rim", "#3346ff"),
        grid_wall=pbr("grid-wall", color="#262422", roughness=0.9, emissive="#ffffff", emissive_map=grid_glow, emissive_intensity=1.6, fit=True, side=2),
        stand=std("stand-alu", "#161618", metalness=0.6, roughness=0.4, clearcoat=0.3, clearcoat_roughness=0.35),
        knob=std("stand-knob", "#0e0e0f", roughness=0.6),
        rubber=std("rubber", "#101011", roughness=0.85),
        steel=std("steel", "#b8bbbf", metalness=1, roughness=0.3),
        clamp=std("clamp", "#55585c", metalness=0.7, roughness=0.45),
        cable=std("cable", "#121213", roughness=0.55),
        red_strap=std("red-strap", "#c8242c", roughness=0.7),
        pink_wire=std("pink-wire", "#d4336b", roughness=0.5),
        cam_body=std("cam-body", "#0b0b0c", roughness=0.55, clearcoat=0.15),
        glass=std("cam-glass", "#0a0c12", roughness=0.05, metalness=0.2, clearcoat=1),
    )


class Mats(dict):
    __getattr__ = dict.__getitem__


# ------------------------------------------------------------------------------------------ Amaran 150c


def side_outline(L, H, rt, rb, slot):
    """Side profile of the Amaran body in the x/y plane (x = distance behind the front section), as a face with the handle slot."""
    P = lambda x, y: (1000 * x, 0, 1000 * y)
    L_ = bd.Edge.make_line
    A = lambda a, m, b: bd.Edge.make_three_point_arc(P(*a), P(*m), P(*b))
    k = (1 - math.sqrt(0.5))
    outer = [
        L_(P(0, -H / 2 + rb), P(0, H / 2 - rt)),
        A((0, H / 2 - rt), (rt * k, H / 2 - rt * k), (rt, H / 2)),
        L_(P(rt, H / 2), P(L - rt, H / 2)),
        A((L - rt, H / 2), (L - rt * k, H / 2 - rt * k), (L, H / 2 - rt)),
        L_(P(L, H / 2 - rt), P(L, -H / 2 + rb)),
        A((L, -H / 2 + rb), (L - rb * k, -H / 2 + rb * k), (L - rb, -H / 2)),
        L_(P(L - rb, -H / 2), P(rb, -H / 2)),
        A((rb, -H / 2), (rb * k, -H / 2 + rb * k), (0, -H / 2 + rb)),
    ]
    sx0, sx1, sy, sr = slot
    cx = sx0 + sr
    hole = [
        L_(P(sx0, -sy + sr), P(sx0, sy - sr)),
        A((sx0, sy - sr), (cx, sy), (sx1, sy - sr)),
        L_(P(sx1, sy - sr), P(sx1, -sy + sr)),
        A((sx1, -sy + sr), (cx, -sy), (sx0, -sy + sr)),
    ]
    return bd.Face(bd.Wire(outer), [bd.Wire(hole)])


def amaran150c(b, M, m, with_text=True):
    """Amaran 150c in its local frame: Bowens front at z=0 looking +z, body back to z~-0.225, top at y~+0.065.
    Returns the local position of the 5/8" receiver's bottom (where the stand spigot goes)."""
    L, H, W, F = 0.2, 0.128, 0.122, 0.028  # body length behind the black front section
    b.push(m)
    # side profile (s = distance behind the front section, y), rounded top corners, handle slot at the rear
    # (upstream draws it smaller and lets the bevel grow it by bs: the true outline and slot are given here)
    bs = 0.008 * 0.85
    sx0, sx1 = L - 0.043, L - 0.006 - 2 * bs
    body = extruded(side_outline(L, H, 0.03 + bs, 0.01 + bs, (sx0, sx1, 0.045 - bs, (sx1 - sx0) / 2)), W, 0.0075)
    # shape (s, y, extrude) -> (x = extrude - W/2, y, z = -F - s)
    b.add(body, M.amaran, mat4((-W / 2, 0, -F), (0, math.pi / 2, 0)))
    # black front: Bowens ring + collar
    front = lathe([(0.0, -F), (0.06, -F), (0.061, -F + 0.004), (0.061, -0.008), (0.056, -0.004), (0.052, 0), (0.036, 0), (0.034, -0.01), (0, -0.012)], 40)
    b.add(front, M.amaran_dark, mat4(rot=(math.pi / 2, 0, 0)))
    # the bayonet release button on top of the front section
    b.add(rbox(0.024, 0.012, 0.018, 0.004), M.amaran_dark, at(0, H / 2 - 0.004, -F - 0.012))
    # perforated top band + bottom grille (decals)
    b.add(plane_face(0.075, 0.13), M.top_dots, mat4((0, H / 2 + 0.0008, -F - 0.08), (-math.pi / 2, 0, 0)))
    b.add(plane_face(0.1, 0.16), M.grille, mat4((0, -H / 2 - 0.0008, -F - 0.1), (math.pi / 2, 0, 0)))
    if with_text:
        for side in (-1, 1):
            # reads front->back on the right side (+x), back->front on the left
            b.add(plane_face(0.096, 0.0338), M.amaran_text, mat4((side * (W / 2 + 0.0008), 0, -F - 0.098), (0, side * math.pi / 2, 0)))
    # bottom bracket: grey block, "amaran" lock lever, 5/8" receiver + knob
    by = -H / 2
    b.add(rbox(0.04, 0.032, 0.05, 0.006), M.amaran_lever, at(0, by - 0.014, -F - 0.105))
    b.add(rbox(0.1, 0.02, 0.014, 0.007), M.amaran_lever, mat4((0, by - 0.022, -F - 0.105), (0, 0.35, 0)) @ at(0.045, 0, 0) if False else
          mat4((0, 0, 0), (0, 0.35, 0)) @ at(0.045, by - 0.022, -F - 0.105))
    b.add(cyl(0.016, 0.018, 0.055, 16), M.amaran_dark, at(0, by - 0.058, -F - 0.105))
    b.add(cyl(0.009, 0.009, 0.03, 10), M.knob, mat4((-0.03, by - 0.06, -F - 0.105), (0, 0, math.pi / 2)))
    b.add(cyl(0.016, 0.016, 0.012, 14), M.knob, mat4((-0.046, by - 0.06, -F - 0.105), (0, 0, math.pi / 2)))
    # power connector at the bottom rear
    b.add(cyl(0.008, 0.008, 0.04, 10), M.amaran_dark, at(0.035, by - 0.02, -F - L + 0.03))
    b.pop()
    return v3(0, by - 0.086, -F - 0.105)


def amaran_cob(b, M, m):
    """Black fan-cooled Amaran COB with the grey 55° reflector (the low light on the Neewer stand)"""
    b.push(m)
    head = lathe([(0, -0.16), (0.05, -0.16), (0.062, -0.152), (0.066, -0.13), (0.066, -0.03), (0.058, -0.012), (0.05, 0), (0.034, 0), (0, -0.01)], 36)
    b.add(head, M.amaran_dark, mat4(rot=(math.pi / 2, 0, 0)))
    # fan vents: dark slots along the back half of the head
    for k in range(20):
        phi = k / 20 * math.pi * 2
        b.box(M.rubber, (0.006, 0.003, 0.04), (math.cos(phi) * 0.0655, math.sin(phi) * 0.0655, -0.11), rot_z=phi - math.pi / 2)
    b.add(cyl(0.05, 0.05, 0.001, 28), M.rubber, mat4((0, 0, -0.161), (math.pi / 2, 0, 0)))
    b.add(cyl(0.03, 0.03, 0.001, 20), M.lens, mat4((0, 0, 0.0015), (math.pi / 2, 0, 0)))
    # reflector: spun aluminium bowl with a rolled lip
    refl = [(0.052, 0), (0.06, 0.02), (0.075, 0.06), (0.092, 0.1), (0.098, 0.118), (0.101, 0.121), (0.102, 0.124)]
    rot = mat4(rot=(math.pi / 2, 0, 0))
    b.add(layered(refl, 0.0003, 0.0013), M.reflector, rot)
    b.add(layered(refl, -0.0007, 0.0003), M.reflector_in, rot)
    b.pop()


# ------------------------------------------------------------------------------------------ softbox


def softbox(b, M, m, R, depth, n, face, grid=False):
    """Parabolic softbox shell, face centre at the origin looking +z, speed ring at z = -depth"""
    r0, NT = 0.085, 10
    turn = math.pi / n

    def rib(k, t):
        a = k / n * 2 * math.pi + turn
        r = r0 + (R - r0) * math.sqrt(t)
        return v3(math.cos(a) * r, math.sin(a) * r, -depth * (1 - t))

    def sag(t):  # the fabric sags slightly inward between the ribs; the front rim stays straight
        return max(0.0002, 0.011 * (R / 0.45) * max(0.0, math.sin(math.pi * min(1, t * 1.15))) ** 0.6)

    def wire(t, d=0.0, dz=0.0):
        pts = []
        for k in range(n + 1):
            p = rib(k % n, t)
            r = math.hypot(p[0], p[1]) - d / math.cos(turn)
            pts.append(v3(p[0] / math.hypot(p[0], p[1]) * r, p[1] / math.hypot(p[0], p[1]) * r, p[2] + dz))
        edges = []
        for A, B in zip(pts, pts[1:]):
            P = (A + B) / 2
            P[:2] -= P[:2] / np.hypot(*P[:2]) * sag(t)
            edges.append(bd.Edge.make_three_point_arc(cad_pt(A), cad_pt(P), cad_pt(B)))
        return bd.Wire(edges)

    ts = np.linspace(0, 1, NT + 1)

    def body(d):
        return solid(bd.Solid.make_loft([wire(t, d) for t in ts]))

    def cutter(d):  # the same body, open at both ends
        s = body(d)
        for t, sign in ((0, -1), (1, 1)):
            s = s.fuse(solid(bd.Solid.extrude(bd.Face(wire(t, d)), bd.Vector(0, -sign * 10, 0) * -1 if False else bd.Vector(0, -sign * 10, 0))))
        return s.solids()[0] if len(s.solids()) == 1 else s

    outer, mid = body(0.0), body(0.0015)
    cloth = outer - cutter(0.0015)
    liner = mid - cutter(0.0025)
    b.push(m)
    b.add(cloth, M.fabric)
    b.add(liner, M.silver)
    # rib piping
    for k in range(n):
        pts = []
        for i in range(9):
            P = rib(k, i / 8)
            pts.append(P + P * v3(1, 1, 0) / np.hypot(P[0], P[1]) * 0.003)
        b.add(tube(pts, 0.0026, 16, 5), M.piping)
        # rib tip where it hooks the front rim
        tip = rib(k, 1)
        b.add(bd.Sphere(6), M.rubber, at(tip[0], tip[1], tip[2] - 0.004))
    # front rim: fabric binding band round the face polygon
    b.add(ngon_solid(R * 1.004, R * 0.955, n, turn, 0.0005, 0.002), M.fabric)
    # diffuser, recessed a little
    b.add(ngon_solid(R * 0.96, None, n, turn, -0.013, -0.012), face)
    # speed ring: cream ring with a socket per rib + the Bowens collar
    z = -depth
    ring = lathe([(0.06, z - 0.045), (0.1, z - 0.045), (0.104, z - 0.04), (0.104, z - 0.005), (0.095, z), (0.075, z + 0.005), (0.06, z + 0.005)], 40)
    b.add(ring, M.ring, mat4(rot=(math.pi / 2, 0, 0)))
    for k in range(n):
        a = k / n * 2 * math.pi + turn
        b.add(rbox(0.03, 0.016, 0.026, 0.004), M.ring, mat4((0, 0, -depth - 0.02), (0, 0, a)) @ at(0.108, 0, 0))
    if grid:
        egg_crate(b, M, R * 0.955, n)
    b.pop()


def egg_crate(b, M, R, n):
    """fabric egg-crate grid over the face: two families of strips at +-45°, each wall sagging between crossings"""
    cell, z0, depth, sag_d, steps = 0.058, -0.011, 0.05, 0.012, 5
    thick = 0.0006

    def inside(x, y):  # inside the n-gon (inscribed radius R cos(pi/n))
        seg = 2 * math.pi / n
        local = (math.atan2(y, x) - math.pi / n) % seg - seg / 2
        return math.hypot(x, y) * math.cos(local) <= R * math.cos(math.pi / n)

    @functools.cache
    def wall(xs, hs):
        """a strip of wall between heights hs at positions xs along it, thickness centred; the glow runs up the wall"""
        poly = [cad_pt(x, 0, -thick / 2) for x in (xs[0], xs[-1])] + [cad_pt(x, h, -thick / 2) for x, h in zip(xs[::-1], hs[::-1])]
        s = solid(bd.Solid.extrude(bd.Face(bd.Wire.make_polygon(poly, close=True)), bd.Vector(0, -thick * 1000, 0)))
        return planar(s, lambda p: np.c_[np.full(len(p), 0.5), np.clip(p[:, 1] / np.interp(p[:, 0], xs, hs), 0, 1)])

    S = math.sqrt(0.5)
    hs_full = tuple(depth - sag_d * math.sin(math.pi * q / steps) for q in range(steps + 1))
    xs_full = tuple(cell * q / steps for q in range(steps + 1))
    cnt = math.ceil(R / cell)
    for fam in (0, 1):
        d2, n2 = ((S, S), (-S, S)) if fam else ((S, -S), (S, S))
        for k in range(-cnt, cnt + 1):
            for j in range(-cnt, cnt):
                P = [np.array(n2) * k * cell + np.array(d2) * (j + q / steps) * cell for q in range(steps + 1)]
                ok = [inside(*p) for p in P]
                pieces = [(0, steps)] if all(ok) else [(q, q + 1) for q in range(steps) if ok[q] and ok[q + 1]]
                for q0, q1 in pieces:
                    xs = tuple(x - xs_full[q0] for x in xs_full[q0:q1 + 1])
                    pose = np.eye(4)
                    pose[:3, 0], pose[:3, 1], pose[:3, 2], pose[:3, 3] = (*d2, 0), (0, 0, 1), (d2[1], -d2[0], 0), (*P[q0], z0)
                    b.add(wall(xs, hs_full[q0:q1 + 1]), M.grid_wall, pose)


# ------------------------------------------------------------------------------------------ light stand


def light_stand(b, M, x, z, top_y, leg_r, rot, hub_y=0.5):
    """3-section black light stand: legs to radius leg_r from a hub at hub_y, braces, T-knobs, rubber feet"""
    P = lambda y: v3(x, y, z)
    s1 = min(top_y - 0.05, hub_y + 0.72)
    s2 = min(top_y - 0.02, s1 + 0.62)
    b.add(rod(P(hub_y - 0.16), P(s1), 0.0145), M.stand)
    b.add(rod(P(s1 - 0.1), P(s2), 0.0118), M.stand)
    b.add(rod(P(s2 - 0.1), P(top_y), 0.0095), M.stand)
    # joint collars + T-knobs
    for y, r in ((s1, 0.0175), (s2, 0.0145)):
        b.add(cyl(r, r, 0.045, 14), M.knob, at(x, y - 0.02, z))
        kd = v3(math.cos(rot + 1), 0, math.sin(rot + 1))
        end = P(y - 0.02) + kd * 0.035
        b.add(rod(P(y - 0.02), end, 0.004), M.knob)
        b.add(rod(end + v3(0, -0.012, 0), end + v3(0, 0.012, 0), 0.006), M.knob)
    # spigot
    b.add(cyl(0.008, 0.008, 0.05, 12), M.steel, at(x, top_y + 0.02, z))
    # hub + leg collar
    b.add(cyl(0.022, 0.022, 0.07, 14), M.knob, at(x, hub_y, z))
    b.add(cyl(0.02, 0.02, 0.05, 14), M.knob, at(x, hub_y - 0.28, z))
    for k in range(3):
        a = rot + k * math.pi * 2 / 3
        d = v3(math.cos(a), 0, math.sin(a))
        foot = P(0.018) + d * leg_r
        top = P(hub_y + 0.01) + d * 0.026
        b.add(rod(top, foot, 0.0095), M.stand)
        mid = (top + foot) / 2
        b.add(rod(P(hub_y - 0.28) + d * 0.022, mid, 0.0055), M.stand)
        b.add(bd.Sphere(8), M.knob, at(*mid))
        b.add(cyl(0.014, 0.016, 0.022, 12), M.rubber, at(foot[0], 0.011, foot[2]))
    # the leg-lock knob on the hub
    b.add(cyl(0.012, 0.012, 0.03, 12), M.knob, mat4((x + 0.035, hub_y, z), (0, 0, math.pi / 2)))


# ------------------------------------------------------------------------------------------ build


def build(ctx):
    M = Mats(make_materials())
    cables = Batch("light-cables")
    parts = []

    def add_spot(name, color, intensity, pos, d, angle, penumbra, keep=False):
        p = v3(*pos) + d * 0.06
        ctx.add_light(light("SpotLight", name, color, intensity, p.tolist(), look=(p + d * 3).tolist(), angle=math.radians(angle),
                            penumbra=penumbra, distance=0, decay=2), keep)

    def add_point(name, color, intensity, pos, distance, decay=2):
        ctx.add_light(light("PointLight", name, color, intensity, [float(v) for v in pos], distance=distance, decay=decay))

    # --- grid softbox (90 cm, 16 ribs, honeycomb) on an Amaran 150c, warm white, east of the desk
    b = Batch("grid-softbox")
    # face centre triangulated from photos 11, 14, 24; aim from the face's foreshortening in 11 (near edge-on) and 24 (near frontal)
    F = v3(1.93, 1.68, -0.86)
    d = unit(v3(-0.62, -0.2, 0.76))
    depth = 0.34
    softbox(b, M, frame_at(F, d), 0.45, depth, 16, M.warm_face, True)
    A = F + d * (-depth - 0.045)
    mA = frame_at(A, d)
    recv = apply(mA, amaran150c(b, M, mA))
    light_stand(b, M, recv[0], recv[2], recv[1] - 0.005, 0.4, 0.6, 0.52)
    parts.append(group("grid-softbox-stand", b.build().children))
    # power cord: from the connector down the pole, across the floor to the east wall
    c0 = apply(mA, v3(0.035, -0.064 - 0.02, -0.028 - 0.2 + 0.03))
    cables.add(tube([c0, v3(recv[0] + 0.02, recv[1] - 0.2, recv[2] + 0.01), v3(recv[0] + 0.025, 1.0, recv[2] + 0.012), v3(recv[0] + 0.03, 0.5, recv[2] + 0.01),
                     v3(recv[0] + 0.2, 0.012, recv[2] + 0.3), v3(2.8, 0.01, -0.5), v3(2.86, 0.3, -0.62)], 0.0035, 60, 6), M.cable)
    # the red velcro cable tie hanging off the cord (photos 81, 82)
    cables.add(b_box := rbox(0.02, 0.16, 0.003, 0.0009), M.red_strap, at(c0[0], c0[1] - 0.06, c0[2]) @ mat4(rot=(0, 0, 0.35)) @ at(0, -0.08, 0))
    add_spot("grid-softbox-spot", "#ffe3c4", 3.5, F, d, 70, 0.85)
    add_point("grid-softbox-glow", "#ffe8cc", 1.2, F + d * 0.25, 3)  # softbox body/spill

    # --- NEEWER NS6P parabolic on an Amaran 150c set to deep blue, by wall 7, + the low reflector light
    b = Batch("neewer-softbox")
    # the Amaran's front ring (-0.679, 1.491, 0.046) triangulated from photos 42 + 102; the axis from the face's
    # foreshortening in photos 96-100 (hot disc w/h ~ 0.65-0.75 seen from the north-east -> aimed ~ due east, 6° down)
    d = unit(v3(1, -0.1, 0.03))
    depth = 0.27
    F = v3(-0.679, 1.491, 0.046) + d * (depth + 0.045)
    mF = frame_at(F, d)
    softbox(b, M, mF, 0.33, depth, 12, M.blue_face)
    # saturated blue glow ring just inside the rim (the camera sees the gel's real color at the edges)
    b.add(ngon_solid(0.316, 0.285, 12, math.pi / 12, -0.0065, -0.0055), M.blue_rim, mF)
    # NEEWER / NS6P printed along one side panel (the one facing the room / the door, photos 42, 102)
    n_, R0, R1 = 12, 0.085, 0.33
    best, best_dot = 0, -2
    for k in range(n_):
        ang = (k + 0.5) / n_ * math.pi * 2 + math.pi / n_
        dd = unit(mF[:3, :3] @ v3(math.cos(ang), math.sin(ang), 0)) @ unit(v3(0.2, -0.1, -1))  # toward the door side (photo 102)
        if dd > best_dot:
            best_dot, best = dd, ang

    def at_(t):
        r = (R0 + (R1 - R0) * math.sqrt(t)) * math.cos(math.pi / n_) - 0.006
        return v3(math.cos(best) * r, math.sin(best) * r, -depth * (1 - t))

    t = 0.5
    mid = at_(t)
    x_axis = unit(at_(t - 0.05) - at_(t + 0.05))  # front -> back
    radial = v3(math.cos(best), math.sin(best), 0)
    z_axis = unit(radial - x_axis * (radial @ x_axis))
    y_axis = np.cross(z_axis, x_axis)
    mt = np.eye(4)
    mt[:3, 0], mt[:3, 1], mt[:3, 2], mt[:3, 3] = x_axis, y_axis, z_axis, mid + z_axis * 0.004
    b.add(plane_face(0.19, 0.047), M.neewer_text, mF @ mt)
    A = F + d * (-depth - 0.045)
    mA = frame_at(A, d)
    recv = apply(mA, amaran150c(b, M, mA))
    light_stand(b, M, recv[0], recv[2], recv[1] - 0.005, 0.36, 0.25, 0.46)
    # second light: black COB + grey reflector on a clamp, low on the same pole, aimed down at wall 8 + the prints:
    # that's why wall 8 reads near-white next to the deep-blue wall 7 (photos 44, 45, 96-98)
    # triangulated from photos 44, 45, 102; the reflector opens down toward the corner (photo 44)
    Rp = v3(-0.8, 0.86, 0.14)
    rd = unit(v3(-0.25, -0.85, 0.45))
    amaran_cob(b, M, frame_at(Rp, rd))
    pole = v3(recv[0], 0.84, recv[2])
    b.add(rod(pole, Rp - rd * 0.08, 0.007), M.clamp)
    b.add(rbox(0.045, 0.05, 0.04, 0.006), M.clamp, at(*pole))
    b.add(rod(pole + v3(0.02, 0, 0.02), pole + v3(0.07, -0.01, 0.06), 0.004), M.steel)
    b.add(rod(pole + v3(0.07, -0.03, 0.06), pole + v3(0.07, 0.01, 0.06), 0.005), M.steel)
    parts.append(group("neewer-softbox-stand", b.build().children))
    lens = Rp + rd * 0.02
    add_spot("neewer-cob-spot", "#fff1e0", 9, lens + rd * 0.1, rd, 50, 0.6)  # from the reflector mouth
    # power cords down to the outlet on wall 7
    c0 = apply(mA, v3(0.035, -0.064 - 0.02, -0.028 - 0.2 + 0.03))
    cables.add(tube([c0, v3(recv[0] - 0.03, recv[1] - 0.3, recv[2] + 0.02), v3(recv[0] - 0.05, 1.0, recv[2]), v3(-1.02, 0.5, 0.1), v3(-1.06, 0.3, 0.09)], 0.0035, 40, 6), M.cable)
    cables.add(tube([Rp - rd * 0.16, v3(Rp[0] - 0.12, 0.6, Rp[2] - 0.02), v3(-1.0, 0.35, 0.12), v3(-1.06, 0.3, 0.1)], 0.0035, 30, 6), M.cable)
    # the blue wash: survives the light budget
    add_spot("neewer-blue-spot", "#2f45ff", 75, F, d, 52, 0.75, keep=True)
    # the RGB head leaks out of the speed ring + through the fabric: deep blue on wall 7, the floor and wall 4's panel edge
    add_point("neewer-spill", "#2b3dff", 3.5, (-0.8, 0.95, 0.12), 2.6)
    add_point("neewer-front", "#3a4cff", 4, F + d * 0.35, 3.5)  # wide near-field wrap of the big face

    # --- ceiling-mounted overhead camera box above the desk (photos 88, 95-97)
    b = Batch("ceiling-camera")
    top = v3(0.5, ctx.ceiling, -0.86)
    b.add(cyl(0.035, 0.035, 0.01, 20), M.cam_body, at(top[0], top[1] - 0.005, top[2]))
    elbow = v3(0.5, 2.1, -0.86)
    b.add(rod(top + v3(0, -0.01, 0), elbow, 0.011), M.cam_body)
    b.add(bd.Sphere(16), M.cam_body, at(*elbow))
    # camera housing: a matte black box, lens down toward the desk
    Pc = v3(0.45, 2.0, -0.84)
    b.add(rod(elbow, Pc + v3(0.01, 0.05, 0), 0.01), M.cam_body)
    b.push(mat4(Pc, (0.35, -0.9, 0.2)))
    b.add(rbox(0.17, 0.095, 0.115, 0.012), M.cam_body)
    b.add(cyl(0.026, 0.028, 0.035, 20), M.cam_body, at(0.03, -0.064, 0.02))
    b.add(cyl(0.02, 0.02, 0.001, 20), M.glass, at(0.03, -0.0825, 0.02))
    b.add(cyl(0.006, 0.006, 0.03, 8), M.cam_body if False else M.cable, mat4((-0.05, -0.03, -0.07), (math.pi / 2, 0, 0)))
    b.pop()
    parts.append(group("ceiling-camera", b.build().children))
    cables.add(tube([v3(Pc[0], Pc[1] + 0.03, Pc[2] - 0.05), v3(0.47, 2.1, -1.0), v3(0.5, ctx.ceiling - 0.004, -1.2), v3(0.56, ctx.ceiling - 0.004, -1.45)], 0.0025, step=2), M.pink_wire)

    parts.append(group("light-cables", cables.build().children))
    return bd.Compound(label="softboxes", children=parts)
