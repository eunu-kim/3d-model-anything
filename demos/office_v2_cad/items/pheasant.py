"""
Taxidermy ring-necked pheasants on a weathered split log, on the rug at the desk's east end
(photos 74-77, 84, 85). A cock stands on the log looking north toward the prompter bin: iridescent
green/purple head with red face wattles and a white neck ring, copper/bronze body with
scalloped mantle, black-tipped golden flanks, grey-green rump, maroon rump plumes and a long barred tail
sweeping south over the log end to the rug. A mottled hen crouches against his right (east) side.

Scan: bird+log blob x 1.95..2.17, z 0.72..1.15, top y = 0.43 (the cock's head).
Plumage textures: textures/office-v2/pheasant-*.jpg|png, drawn procedurally from the photos'
palette (feather rows, scallops, spear tips, barred tail).
"""
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad.canvas import Canvas
from packages.room_runtime_cad.materials import height_tex, image_tex, mulberry32

from ._hd_gear_util import Batch, M, cyl, physical, planar, standard, tex, tube
from ._lounge_geo import CatmullRom, _about, _outward, _rows_face, _tag, _unit, loft, mat4
from .desk import plane

TAU = 2 * math.pi


def keyed(keys):
    """piecewise-smooth interpolation through (t, value) keys"""
    T, V = np.array(keys, float).T

    def at(t):
        i = int(np.clip(np.searchsorted(T, t), 1, len(T) - 1))
        s = float(np.clip((t - T[i - 1]) / (T[i] - T[i - 1]), 0, 1))
        return V[i - 1] + (V[i] - V[i - 1]) * (s * s * (3 - 2 * s))
    return at


def between(G, n):
    """The rows of a grid with n - 1 straight steps between two neighbours: a smooth face through them keeps to the facets."""
    return np.concatenate([np.stack([G[:-1] + (G[1:] - G[:-1]) * t / n for t in range(n)], 1).reshape(-1, *G.shape[1:]), G[-1:]])


class Loft:
    """A soft body lofted along a curve with elliptical (top/bottom-asymmetric) cross-sections.
    u = angle / 2 pi (0 belly, 0.25 right side, 0.5 back, 0.75 left side), v = t along the curve."""

    def __init__(self, pts, rx, top, bot):
        self.curve, self.rx, self.top, self.bot = CatmullRom(pts), keyed(rx), keyed(top), keyed(bot)

    def frame(self, t):
        """centre, tangent, side, up"""
        T = _unit(self.curve.tangent_at(t))
        side = np.cross(T, (0, 1, 0))
        side = _unit(side) if side @ side > 1e-6 else np.array([-1.0, 0, 0])
        return self.curve.point_at(t), T, side, _unit(np.cross(side, T))

    def point(self, t, a, out=0.0):
        c, _, side, up = self.frame(t)
        s, k = math.sin(a), -math.cos(a)  # a = 0: belly, pi: back
        power = lambda v: math.copysign(abs(v) ** 0.9, v)
        return c + side * (self.rx(t) + out) * power(s) + up * ((self.bot if k < 0 else self.top)(t) + out) * power(k)

    def solid(self, n_t, n_a, t0=0.0, t1=1.0):
        rows = np.array([[self.point(t, a) for a in np.arange(n_a + 1) / n_a * TAU] for t in np.linspace(t0, t1, n_t + 1)])
        rows[:, -1] = rows[:, 0]
        side = _rows_face(rows, linear=True)
        return _outward(bd.Solid(bd.Shell([side, *(bd.Face(bd.Wire([e])) for e in side.edges() if e.is_closed)])))


def feather_strip(pts, width, n, roll=0.0, fold=0.18):
    """A tapered feather along a path, folded slightly along the shaft: its two vanes. v runs from the base to the tip."""
    path, rows = CatmullRom(pts), []
    for s in np.linspace(0, 1, n + 1):
        p, T = path.point_at(s), _unit(path.tangent_at(s))
        side = np.cross(T, (0, 1, 0))
        side = _about(_unit(side) if side @ side > 1e-6 else np.array([1.0, 0, 0]), T, roll)
        w = max(width(s), 3e-4)
        rows.append([p - side * w / 2, p + _unit(np.cross(side, T)) * w * fold, p + side * w / 2])
    rows = np.array(rows)
    rows = np.concatenate([rows[:-4], between(rows[-4:], 4)])  # the tip narrows within one step
    return _rows_face(rows[:, :2]), _rows_face(rows[:, 1:])


def feather_card(length, width, curl):
    """Grid of one feather card: base at the origin, tip along +z, slightly cupped and curling toward -y (the body)."""
    x, z = np.meshgrid(np.linspace(-width / 2, width / 2, 5), np.linspace(0, length, 6))
    return np.dstack([x, -curl * z * z - 0.25 * np.abs(x) ** 3 / width, z])


def feather_cards(body, specs, rand):
    """Lay feather cards on a loft surface, pointing tailward, for both sides (a mirrored): (face, variant) pairs."""
    out = []
    for side in (1, -1):
        for t, a, lift_off, length, w, variant, lift in specs:
            a = a if side > 0 else TAU - a
            p = body.point(t, a, lift_off)
            n = _unit(body.point(t, a, lift_off + 0.01) - p)
            back = -body.frame(t)[1]
            back = _about(_unit(back - n * (back @ n)), n, (rand() - 0.5) * 0.12)  # a little random splay
            x = _unit(np.cross(n, back))
            up = _unit(np.cross(back, x))
            card = feather_card(length * (0.95 + rand() * 0.1), w, 0.5)
            axes = np.array([x, _about(up, x, -lift), _about(back, x, -lift)])  # the tip lifted off the body
            out.append((_rows_face(card @ axes + p, linear=True), variant))
    return out


def wing_specs(scale, tertials, with_scap):
    """Folded-wing feather layout: long tertials/primaries low on the side, coverts and scapulars above.
    (t, a, out, length, width, variant, lift); variant = column of the picture: 0 tertial, 1 covert, 2 scapular, 3 primary"""
    out = []
    for i in range(tertials):
        k = i / (tertials - 1)
        out.append((0.5 - 0.12 * k, math.pi * (0.8 - 0.26 * k), 0.003 + 0.004 * k, (0.2 - 0.05 * k) * scale, 0.042 * scale, 3 if k > 0.75 else 0, 0.1 + 0.05 * k))
    for r in range(4):
        for i in range(6):
            out.append((0.76 - r * 0.055 - (i % 2) * 0.02, math.pi * (0.57 + i * 0.048 + r * 0.012), 0.005 + r * 0.0015, (0.06 - r * 0.004) * scale, 0.032 * scale, 1, 0.03))
    if with_scap:
        for r in range(2):
            for i in range(4):
                out.append((0.72 - r * 0.1 - i * 0.02, math.pi * (0.9 - i * 0.035), 0.004, 0.07 * scale, 0.042 * scale, 2, 0.04))
    return out


def head_textures():
    """Pictures for the cock's neck + head loft (u around: 0 = front of the neck; v = t along the curve):
    bottle-green / violet feathers, the white ring (open at the front), red facial wattles around the eyes; and where it is iridescent."""
    W = H = 256
    col, ir = Canvas(W, H), Canvas(W, H)
    c, q = col, ir
    rand = mulberry32(5)
    y = lambda v: (1 - v) * H  # canvas row for loft t
    g = c.create_linear_gradient(0, y(0.1), 0, y(1))
    for at, color in ((0, "#1c1026"), (0.35, "#101a2a"), (0.6, "#0e2a1e"), (1, "#16301c")):  # violet lower neck to bottle green head
        g.add_color_stop(at, color)
    c.fill_style = g
    c.fill_rect(0, 0, W, H)
    q.fill_style = "#fff"
    q.fill_rect(0, 0, W, H)
    for _ in range(2200):  # tiny feather scallops
        x, yy = rand() * W, rand() * H
        c.fill_style = "rgba(0,0,0,0.25)" if rand() < 0.5 else "rgba(90,140,120,0.12)"
        c.begin_path()
        c.ellipse(x, yy, 2.2, 1.4, 0, 0, math.pi)
        c.fill()
    # white collar, broken at the front of the neck (u near 0 / 1)
    c.fill_style = "#ebe5d8"
    c.begin_path()
    us = np.arange(0.07, 0.9301, 0.01)
    for u in us:
        c.line_to(u * W, y(0.45 + 0.012 * math.sin(u * 20)))
    for u in us[::-1]:
        c.line_to(u * W, y(0.385 + 0.01 * math.cos(u * 17)))
    c.fill()
    q.fill_style = "#000"
    q.fill_rect(0, y(0.46), W, y(0.375) - y(0.46))
    for u0 in (0.25, 0.75):  # red wattles around each eye (eye at t 0.8, u 0.25 / 0.75)
        for ctx2, fill in ((c, "#a8141a"), (q, "#000")):
            ctx2.fill_style = fill
            ctx2.begin_path()
            ctx2.ellipse((u0 + (0.012 if u0 < 0.5 else -0.012)) * W, y(0.795), 0.1 * W, 0.08 * H, 0, 0, TAU)
            ctx2.fill()
        for _ in range(90):  # warty skin
            c.fill_style = "rgba(60,0,0,0.35)" if rand() < 0.5 else "rgba(255,90,80,0.25)"
            a, r = rand() * TAU, math.sqrt(rand())
            c.fill_rect(u0 * W + math.cos(a) * r * 0.09 * W, y(0.8) + math.sin(a) * r * 0.08 * H, 2, 2)
    return np.asarray(col.image.convert("RGB")), np.asarray(ir.image.convert("RGB"))


LOG = {"len": 0.46, "w": 0.105, "h": 0.078, "cz": -0.02, "y": 0.078}


def log_solid():
    """split beam: squarish section, flat bottom, slightly tapered, with ragged ends; the pictures lie as on a cylinder"""
    n2 = lambda x, y: np.sin(x * 12.9 + y * 3.1) * 0.5 + np.sin(x * 31.7 - y * 7.3) * 0.25 + np.sin(y * 17 + x * 5) * 0.25
    L, w, h = LOG["len"], LOG["w"], LOG["h"]
    th = np.arange(29) / 28 * TAU
    ca, sa = np.sin(th), -np.cos(th)
    a, rows = np.arctan2(sa, ca), []
    for z in np.linspace(-L / 2, L / 2, 15):
        size = (1 - 0.12 * (z / L + 0.5)) * (1 + 0.05 * n2(a * 2, z * 8) + 0.02 * n2(a * 9, z * 30))
        sx, sy = (np.sign(v) * np.abs(v) ** 0.55 * d * size for v, d in ((ca, w), (sa, h)))
        sy = np.where(sy < -h * 0.82, -h * 0.82 - (sy + h * 0.82) * 0.15, sy)  # sits flat
        sy = sy - np.where(sa > 0.8, 0.012 * np.exp(-(ca * 6) ** 2) * (0.6 + 0.4 * math.sin(z * 20)), 0)  # a split running along the top
        end = abs(z) > L / 2 - 1e-4
        zz = z + (math.copysign(1, z) * (0.015 * n2(sx * 40, sy * 40) - 0.01 * sy / h) if end else 0 * sx)
        rows.append(np.c_[sx, sy + LOG["y"], zz + LOG["cz"]])
    rows = np.array(rows)
    rows[:, -1] = rows[:, 0]
    rows = between(between(rows, 2).swapaxes(0, 1), 3).swapaxes(0, 1)
    middle = lambda z: np.array([0, LOG["y"], z + LOG["cz"]])
    ends = [_rows_face([m + (ring - m) * r for r in (1, 0.67, 0.33, 0)], linear=True) for ring, m in ((rows[0], middle(-L / 2)), (rows[-1], middle(L / 2)))]
    s = _outward(bd.Solid(bd.Shell([_rows_face(rows, linear=True), *ends])))

    def uv(p):
        S, R = np.meshgrid(np.linspace(0, 1, 33), np.linspace(1, 0, 9))
        if np.ptp(p[:, 2]) > 0.2:
            return np.c_[S.ravel(), 1 - R.ravel()]
        sign = 1 if p[:, 2].mean() > 0 else -1
        return np.c_[(0.5 + 0.5 * R * np.cos(S * TAU)).ravel(), (0.5 + 0.5 * sign * R * np.sin(S * TAU)).ravel()]
    return _tag(planar(s, uv), edge=(max(range(3), key=lambda i: s.faces()[i].area),))


def pixels(file):
    im = tex(file).image()
    return np.asarray(im.convert("RGBA" if "A" in im.mode else "RGB"))


def bump(rgb, strength):
    """normal map of a picture used as a bump map (its red channel, linear)"""
    return height_tex((rgb[..., 0] / 255.0) ** 2.2, strength)


def build(ctx):
    rand = mulberry32(17)

    # ---- materials
    cock_px, hen_px, log_px = (pixels(f"pheasant-{n}.jpg") for n in ("cock", "hen", "log"))
    above = lambda px, t: px[: round(px.shape[0] * (1 - t))]  # the part of a picture that a loft from t to 1 shows

    def plumage(name, px, color, sheen="#a0703c"):
        return physical(name, map=image_tex(px), normal_map=bump(px, 1.2), color=color, roughness=0.8, sheen=0.25, sheen_roughness=0.6, sheen_color=sheen)

    cock_mat = plumage("cockPlumage", cock_px, "#e0c4b4")
    hen_mat = plumage("henPlumage", hen_px, "#9c8a74", "#9a8060")
    hen_head_mat = plumage("henHead", above(hen_px, 0.1), "#8e7a62")
    feathers = pixels("pheasant-feathers.png")
    q = feathers.shape[1] // 4
    wing = lambda name, color: [standard(f"{name}{i}", map=image_tex(feathers[:, i * q:(i + 1) * q]), color=color, alpha_test=0.5, side=2, roughness=0.82) for i in range(4)]
    wing_mats, hen_wing_mats = wing("cockWing", "#ffffff"), wing("henWing", "#c8ac84")

    def vanes(name, file, **look):
        px = pixels(file)
        half = px.shape[1] // 2
        return [physical(f"{name}{side}", map=image_tex(part), side=2, roughness=0.72, sheen=0.3, **look) for side, part in (("Left", px[:, :half]), ("Right", px[:, half:]))]

    tail_mats = vanes("tail", "pheasant-tail.jpg", sheen_color="#a08060")
    hen_tail_mats = vanes("henTail", "pheasant-tail.jpg", sheen_color="#a08060", color="#b89a78")
    plume_mats = vanes("plume", "pheasant-plume.jpg", sheen_color="#802030", color="#8a6468")
    # iridescent bottle-green / violet head and neck (red wattles + white collar painted in)
    head_px, ir_px = (above(px, 0.12) for px in head_textures())
    head_mat = physical("cockHead", map=image_tex(head_px), iridescence_map=image_tex(ir_px).uri, normal_map=bump(head_px, 0.6),
                        roughness=0.42, metalness=0.1, iridescence=0.9, iridescence_ior=1.6, iridescence_thickness_range=(320, 520),
                        sheen=0.5, sheen_roughness=0.4, sheen_color="#2a1650", clearcoat=0.2, clearcoat_roughness=0.45)
    beak_mat = physical("beak", color="#cdbf98", roughness=0.35, clearcoat=0.6)
    eye_mat = physical("eye", color="#2a1606", roughness=0.05, clearcoat=1)
    log_mat = standard("log", map=image_tex(log_px), normal_map=bump(log_px, 3), roughness=0.92)
    log_end = standard("logEnd", map=tex("pheasant-logend.jpg"), roughness=0.9)
    paper_mat = standard("paperTag", color="#efeadf", roughness=0.9, side=2)
    string_mat = standard("twine", color="#d8cdb4", roughness=0.9)
    eye = bd.Solid.make_sphere(3.6)

    def lay(b, faces, mats, name):
        for f, m in zip(faces, mats):
            b.add(f, m, name=name)

    # ============================================================ LOG (local: +z = toward the birds' heads)
    lb = Batch("pheasant-log")
    lb.add(log_solid(), log_end, M(ry=0.05), paint={"edge": log_mat}, name="pheasant-log")
    # paper tag tied to the front-left (west) corner with twine
    lb.add(plane(0.036, 0.055), paper_mat, mat4((LOG["w"] + 0.006, 0.07, 0.13), (0.1, math.pi / 2 + 0.25, 0.25)))
    lb.add(tube([(LOG["w"] * 0.85, 0.15, 0.12), (LOG["w"] + 0.012, 0.13, 0.125), (LOG["w"] + 0.01, 0.1, 0.13)], 0.0012), string_mat)

    # ============================================================ COCK
    cb = Batch("pheasant-cock")
    cb.push(M(0, 0.012, 0, s=1.08))  # a big, fluffed taxidermy cock
    body = Loft([(0, 0.305, -0.2), (0, 0.29, -0.13), (0, 0.272, -0.02), (0, 0.272, 0.08), (0, 0.292, 0.155), (0, 0.325, 0.2)],
                rx=[(0, 0.024), (0.1, 0.055), (0.32, 0.087), (0.58, 0.095), (0.8, 0.084), (0.93, 0.058), (1, 0.03)],
                top=[(0, 0.022), (0.15, 0.052), (0.4, 0.07), (0.7, 0.068), (0.9, 0.05), (1, 0.027)],
                bot=[(0, 0.022), (0.2, 0.06), (0.45, 0.082), (0.7, 0.094), (0.86, 0.08), (0.96, 0.05), (1, 0.028)])
    cb.add(body.solid(44, 40), cock_mat, name="pheasant-cock-body")
    neck = Loft([(0, 0.295, 0.135), (0, 0.34, 0.175), (0, 0.378, 0.197), (0, 0.402, 0.212), (0, 0.408, 0.236), (0, 0.4, 0.258)],
                rx=[(0, 0.038), (0.25, 0.03), (0.5, 0.026), (0.68, 0.024), (0.86, 0.019), (1, 0.008)],
                top=[(0, 0.045), (0.25, 0.034), (0.5, 0.029), (0.7, 0.03), (0.88, 0.021), (1, 0.006)],
                bot=[(0, 0.05), (0.25, 0.037), (0.5, 0.03), (0.7, 0.025), (0.88, 0.017), (1, 0.006)])
    cb.add(neck.solid(40, 28, 0.12, 1), head_mat, name="pheasant-cock-head")
    for s in (1, -1):
        cb.add(eye, eye_mat, M(*neck.point(0.8, (math.pi / 2 if s > 0 else math.pi * 1.5) + s * 0.12, -0.0015)))
    # ivory beak, slightly hooked
    hook = CatmullRom([(0, -3.5 * z * z, z - 0.013) for z in np.linspace(0, 0.026, 7)])
    c, T, *_ = neck.frame(0.985)
    cb.add(loft(hook, lambda t: (0.0075 * (1.02 - t), 0.0064 * (1.02 - t), 2), 8), beak_mat, M(*(c + T * 0.008), rx=0.35))
    for f, v in feather_cards(body, wing_specs(1, 8, True), rand):  # folded wings over the flanks
        cb.add(f, wing_mats[v], name=f"pheasant-cock-wings-{v}")

    # long barred tail: central pair longest, fanned slightly, drooping over the log end to the rug
    base = body.frame(0.03)[0]
    for yaw, L, W, layer, role in (  # feather length + the side it leans to
            (-0.09, 0.3, 0.03, 0, "short-west"), (0.08, 0.32, 0.03, 0, "short-east"), (-0.045, 0.4, 0.034, 1, "mid-west"),
            (0.04, 0.41, 0.034, 1, "mid-east"), (-0.012, 0.56, 0.036, 2, "long-west"), (0.016, 0.52, 0.036, 2, "long-east")):
        pts = []
        for s in np.arange(7) / 6:
            # rises a touch off the rump, then droops (hangs over the log end)
            y = base[1] + 0.012 * layer + 0.03 * s - 0.55 * s ** 1.7 * L * 0.9
            pts.append((base[0] + math.sin(yaw) * L * s, max(0.02 + 0.004 * layer, y), base[2] + 0.01 - math.cos(yaw) * L * s))
        width = lambda s: W * (0.6 + 5 * s if s < 0.08 else 1 - 0.8 * s ** 2.2) * ((1 - s) * 4 if s > 0.95 else 1)
        lay(cb, feather_strip(pts, width, 30, yaw * 0.8), tail_mats, f"pheasant-tail-{role}")
    # maroon rump plumes and chestnut lateral coverts hanging down both sides of the tail base
    for i in range(18):
        s = 1 if i % 2 else -1
        t = 0.03 + rand() * 0.22
        a = math.pi * (0.6 + rand() * 0.3) if s > 0 else math.pi * (1.4 - rand() * 0.3)
        p, L = body.point(t, a, 0.003), 0.1 + rand() * 0.14
        side = body.frame(t)[2] * s * (0.004 + rand() * 0.01)
        pts = [p, p + (side[0] * 0.6, -L * 0.45, -L * 0.3), p + (side[0], -L * 0.85, -L * 0.45)]
        W = 0.012 + rand() * 0.01
        lay(cb, feather_strip(pts, lambda u: W * (1 - 0.8 * u * u), 8, s * 0.5, 0.12), plume_mats, None)

    # ============================================================ HEN (crouched against his right side, head up toward the bin)
    hb = Batch("pheasant-hen")
    hb.push(mat4((-0.075, -0.045, 0.05), (-0.18, -0.1, 0.1)))
    hen = Loft([(0, 0.29, -0.16), (0, 0.27, -0.08), (0, 0.255, 0.02), (0, 0.265, 0.1), (0, 0.29, 0.15)],
               rx=[(0, 0.02), (0.12, 0.045), (0.4, 0.068), (0.65, 0.07), (0.88, 0.055), (1, 0.024)],
               top=[(0, 0.018), (0.2, 0.042), (0.5, 0.055), (0.8, 0.045), (1, 0.022)],
               bot=[(0, 0.02), (0.25, 0.055), (0.55, 0.07), (0.8, 0.066), (1, 0.024)])
    hb.add(hen.solid(32, 32), hen_mat, name="pheasant-hen-body")
    hen_neck = Loft([(0, 0.275, 0.11), (0, 0.315, 0.155), (0, 0.35, 0.18), (0, 0.37, 0.2), (0, 0.372, 0.226), (0, 0.364, 0.245)],
                    rx=[(0, 0.034), (0.3, 0.025), (0.6, 0.02), (0.75, 0.02), (0.9, 0.015), (1, 0.006)],
                    top=[(0, 0.034), (0.3, 0.025), (0.6, 0.021), (0.78, 0.022), (0.9, 0.016), (1, 0.005)],
                    bot=[(0, 0.036), (0.3, 0.027), (0.6, 0.02), (0.78, 0.018), (0.9, 0.013), (1, 0.005)])
    hb.add(hen_neck.solid(20, 20, 0.1, 1), hen_head_mat, name="pheasant-hen-head")
    for a in (math.pi / 2 + 0.1, math.pi * 1.5 - 0.1):
        hb.add(eye, eye_mat, M(*hen_neck.point(0.8, a, 0.0025)))
    c, T, *_ = hen_neck.frame(0.98)
    hb.add(cyl(0, 0.006, 0.018, 8), standard("henBeak", color="#8f8676", roughness=0.5), M(*(c + T * 0.005), rx=math.pi / 2 + 0.3))
    for f, v in feather_cards(hen, wing_specs(0.8, 7, False), rand):
        hb.add(f, hen_wing_mats[v], name=f"pheasant-hen-wings-{v}")
    base = hen.frame(0.03)[0]
    for yaw, L, W in ((-0.12, 0.2, 0.028), (0.1, 0.21, 0.028), (-0.03, 0.25, 0.03), (0.04, 0.24, 0.03)):
        pts = [(base[0] + math.sin(yaw) * L * s, max(0.03, base[1] + 0.01 - 0.5 * s ** 1.6 * L), base[2] - math.cos(yaw) * L * s) for s in np.arange(6) / 5]
        lay(hb, feather_strip(pts, lambda s: W * (1 - 0.75 * s * s), 16, yaw), hen_tail_mats, None)

    # ---- place: head toward the prompter bin (NNE), tail sweeping SSW over the rug
    whole = bd.Compound(label="pheasant", children=[lb.build(), cb.build(), hb.build()])
    return whole.moved(bd.Location((2050, -960, 0), (0, 0, math.degrees(math.atan2(0.5, -0.87)))))
