import math

import build123d as bd
import numpy as np
from PIL import Image

from demos.office_v2_cad.items._lounge_geo import Batch, CatmullRom, box_uv, grid_from_points, mat4, planar
from demos.office_v2_cad.items._shelf_kit import (M, Prop, box, canvas_tex, cyl, extruded, face, kit_materials, label_mat, lathe, planar_xy,
                                                  rbox, rrect, tangle, tex, tint, tube)
from demos.office_v2_cad.parts.types import PartContext
from packages.room_runtime_cad.helpers import cad_pt, sphere
from packages.room_runtime_cad.materials import basic, image_tex, mulberry32, pbr, textured, tex as rtex

# Props in the south built-ins' CENTER arched bay (x 0.26...1.55) and WEST unit (x -0.51...0.10),
# photos 17, 54-63. Shelf heights (items/builtins-cabinetry):
#   center: neon cubby floor 0.995, top shelf 1.61; lower right column (x 0.975...1.55) 0.50 / 0.79,
#           lower left column (x 0.26...0.945) 0.34 / 0.56 / 0.79, base 0.08
#   west:   counter 0.85, shelves 1.13 / 1.51 / 1.79
# Labels are rectified photo crops (textures/office-v2/shelf-props-*).

Y1 = 0.995  # neon cubby floor
Y2 = 1.61  # top shelf
PI = math.pi


def phys(name, **p):
    return pbr(name, **p)


def poly_face(pts):
    """flat face in the room x/y plane (extruded() takes it along +z)"""
    return bd.Face(bd.Wire.make_polygon([(1000 * x, 0, 1000 * y) for x, y in pts], close=True))


def grown(pts, d):
    """flat face inside a closed outline pushed out by d: upstream's bevels add to the outline"""
    P = np.array(pts, float)
    Q = np.roll(P, -1, 0)
    P = P if (P[:, 0] * Q[:, 1] - P[:, 1] * Q[:, 0]).sum() > 0 else P[::-1]
    n = np.roll(P, -1, 0) - P
    n = np.c_[n[:, 1], -n[:, 0]] / np.hypot(*n.T)[:, None]
    m = np.roll(n, 1, 0)
    return poly_face(P + d * (n + m) / np.maximum(1 + (n * m).sum(1), 0.2)[:, None])


def dome(r, sx, sy, sz, deg=90):
    """open cap of a sphere scaled per room axis, pole toward room -z"""
    s = bd.Rot(X=-90) * bd.Solid.make_sphere(1000 * r, angle1=90 - deg, angle2=90)
    return bd.scale(max(s.faces(), key=lambda f: f.area), by=(sx, sz, sy))


def soft(pts, k=0.4):
    """profile with rounded corners: upstream's lathes are shaded smooth over every corner"""
    P = np.array(pts, float)
    out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        a, c = b + (a - b) * k, b + (c - b) * k
        out += [(1 - s) ** 2 * a + 2 * s * (1 - s) * b + s * s * c for s in np.linspace(0, 1, 6)]
    return [tuple(q) for q in (*out, P[-1])]


def disc(r):
    """round label facing -z, centred at 0"""
    return planar(bd.Face(bd.Wire.make_circle(1000 * r, bd.Plane((0, 0, 0), x_dir=(-1, 0, 0), z_dir=(0, 1, 0)))),
                  lambda p: np.c_[0.5 - p[:, 0] / (2 * r), p[:, 1] / (2 * r) + 0.5])


def rod(a, b, r, seg=8):
    return tube([a, b], r, seg)


def skin(rings):
    """smooth open face through closed rings of points, front side out"""
    G = np.array(rings, float)
    f = grid_from_points(G.shape[1] - 1, len(G) - 1, G.reshape(-1, 3), uv="metric")
    i = len(G) // 2
    at = G[i, 0]
    out = cad_pt(tuple(at)) - cad_pt(tuple(G[i, :-1].mean(0)))
    return f if f.normal_at(cad_pt(tuple(at))).dot(out) > 0 else box_uv(-f)


def loft_rings(pts, ra, rb, seg=14, steps=0, up=(0, 1, 0)):
    """organic loft: elliptical rings (radii ra in the "side" direction, rb in the "up" direction) swept
    through `pts` (Catmull-Rom smoothed); ends are closed by the radii going to ~0"""
    c, n = CatmullRom(pts), steps or max(6, len(pts) * 4)

    def interp(arr, t):  # catmull-rom on the radii too, clamped positive
        f = t * (len(arr) - 1)
        i = min(len(arr) - 2, int(f))
        k = f - i
        a, b, c_, d = arr[max(0, i - 1)], arr[i], arr[i + 1], arr[min(len(arr) - 1, i + 2)]
        return max(0.0004, 0.5 * (2 * b + (-a + c_) * k + (2 * a - 5 * b + 4 * c_ - d) * k * k + (-a + 3 * b - 3 * c_ + d) * k ** 3))
    out, th = [], np.linspace(0, 2 * PI, seg + 1)[:, None]
    for i in range(n + 1):
        tg = c.tangent_at(i / n)
        side = np.cross(tg, up)
        side = side / np.linalg.norm(side) if side @ side > 1e-6 else np.array([1.0, 0, 0])
        upv = np.cross(side, tg)
        out.append(c.point_at(i / n) + np.cos(th) * interp(ra, i / n) * side + np.sin(th) * interp(rb, i / n) * upv)
    for ring in out:
        ring[-1] = ring[0]
    return out


def loft(pts, ra, rb, seg=14, steps=0, up=(0, 1, 0)):
    return skin(loft_rings(pts, ra, rb, seg, steps, up))


def build(ctx: PartContext):
    K = kit_materials()
    r_ = mulberry32(77)
    rand = lambda a=0, b=1: a + r_() * (b - a)

    canada = label_mat("canada.jpg", roughness=0.7)
    madcss = tex("madcss.png")
    wes = label_mat("wes.jpg", roughness=0.9, sheen=0.4, sheen_color="#444444", sheen_roughness=0.8)
    onair = label_mat("onair.jpg", roughness=0.28, clearcoat=0.8, clearcoat_roughness=0.1)
    fuji = label_mat("fuji.jpg", roughness=0.3, clearcoat=1)
    cd = label_mat("cd.jpg", roughness=0.25, clearcoat=1)
    rack = label_mat("rack.jpg", roughness=0.42, metalness=0.25, clearcoat=0.2)
    tuffy_a = label_mat("tuffy-a.jpg", roughness=0.6)
    tuffy_b = label_mat("tuffy-b.jpg", roughness=0.6)
    glassbox = label_mat("glassbox.jpg", roughness=0.5)

    # fine-grained oak retinted for the antique pieces (the worn-plank set reads as boards at this scale)
    oak = dict(map=rtex("oak_diff.jpg", 7), normal_map=rtex("oak_nor.jpg", 7), roughness_map=rtex("oak_rough.jpg", 7))  # one set of picture objects: each tint shares them

    def grain(color, rough=0.55):
        return pbr(f"grain-{color}", color=color, roughness=rough, clearcoat=0.35, clearcoat_roughness=0.5, **oak)
    walnut_old = grain("#5e301a")
    drawer_wood = grain("#7a3e22")
    crate_wood = tint(K.oldwood, "#a0765a")
    bowl_wood = grain("#a8683a", 0.6)
    black_plastic = K.black_matte
    silver_plastic = phys("silverPlastic", color="#d4d5d8", metalness=0.55, roughness=0.32, clearcoat=0.4)
    grille = phys("grille", color="#1a1a1c", roughness=0.8, metalness=0.3)
    cone = phys("speakerCone", color="#2a2a2c", roughness=0.75)
    vane = phys("hornVane", color="#c4c6cc", metalness=0.15, roughness=0.4, clearcoat=0.4)

    def perf_draw(c, w, h):
        c.fill_style = "#c9cbd0"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#2a2b2e"
        for y in range(2, h, 4):
            for x in range(2, w, 4):
                c.fill_rect(x, y, 2, 2)
    perf_grille = phys("perfGrille", map=canvas_tex(128, 128, perf_draw, 3), metalness=0.6, roughness=0.4, fit=True)

    # ============================================================== neon cubby floor (y 0.995)
    # boombox: vintage silver stereo with detachable speakers (photos 62-64, 17, 58); all three pieces 0.33 tall
    H = 0.33

    def speaker(name, cx, cz, rot, w, D, mesh_grille):
        p = Prop(name)
        f = -D / 2
        p.add(rbox(w, H, D, 0.01, 3), silver_plastic)
        p.add(rbox(w - 0.012, H - 0.012, 0.004, 0.004), silver_plastic, M((0, 0.006, f - 0.001)))
        # tweeter: chrome ring, dark perforated dome, pairs of vertical slots either side
        p.add(lathe(soft([(0.036, 0), (0.038, 0.003), (0.035, 0.006), (0.031, 0.005)]), 32), K.chrome, M((0, 0.255, f - 0.002), (-PI / 2, 0, 0)))
        p.add(lathe([(0.031, 0.004), (0.022, 0.006), (0.01, 0.009), (0.001, 0.01)], 24), grille, M((0, 0.255, f - 0.002), (-PI / 2, 0, 0)))
        for s in (-1, 1):
            for dx, sw in ((0.064, 0.009), (0.08, 0.005)):
                p.add(box(sw, 0.078, 0.003), black_plastic, M((s * dx * (w / 0.21), 0.216, f - 0.0015)))
        # woofer: chrome surround, black cone (lathe) + dust cap
        wr = min(0.088, w * 0.42)
        wm = M((0, 0.112, f - 0.001), (-PI / 2, 0, 0))
        p.add(lathe(soft([(wr + 0.004, 0), (wr + 0.006, 0.004), (wr + 0.002, 0.008), (wr - 0.006, 0.006)]), 48), K.chrome, wm)
        p.add(lathe([(wr - 0.006, 0.005), (wr - 0.02, 0.0), (wr * 0.45, -0.024), (0.02, -0.03), (0.001, -0.026)], 40), cone, wm)
        p.add(lathe([(0.021, -0.029), (0.016, -0.021), (0.001, -0.018)], 20), cone, wm)
        if mesh_grille:
            p.add(disc(wr - 0.004), perf_grille, M((0, 0.112, f - 0.007)))
        else:
            # the two trapezoid horn vanes standing in front of the woofer + the half-disc between their feet
            for s in (-1, 1):
                p.add(extruded(grown([(-0.028, 0), (0.028, 0), (0.017, 0.185), (-0.017, 0.185)], 0.002), 0.032, 0.002), vane, M((s * 0.036, 0.018, f - 0.032)))
            p.add(lathe([(0.001, 0), (0.052, 0), (0.052, 0.006), (0.001, 0.006)], 32, -PI / 2, PI), K.chrome, M((0, 0.018, f - 0.004), (-PI / 2, 0, 0)))
        return p.done((cx, Y1, cz), rot)
    rot_l = 0.32
    # left speaker: centre = front-edge centre (1.398, 2.881) + half its depth along the turned +z
    ctx.attach_to_wall(2, speaker("boombox-speaker-left", 1.398 + 0.075 * math.sin(rot_l), 2.881 + 0.075 * math.cos(rot_l), rot_l, 0.21, 0.15, False))
    ctx.attach_to_wall(2, speaker("boombox-speaker-right", 0.9, 3.072, 0.05, 0.2, 0.14, True))
    # centre unit: tuner window, 4 knobs, cassette door with window, piano keys on top
    c = Prop("boombox-deck")
    cw, D = 0.3, 0.14
    f = -D / 2
    c.add(rbox(cw, H, D, 0.008, 3), silver_plastic)

    def dial_draw(g, w, h):
        g.fill_style = "#16171b"
        g.fill_rect(0, 0, w, h)
        g.fill_style = "#d8d0b8"
        g.font = "15px Arial"
        for i, t in enumerate(("FM", "MW", "SW", "LW")):
            g.fill_text(t, 8, 22 + i * 21)
            for k in range(44):
                g.fill_rect(44 + k * 10.3, 12 + i * 21, 1.5, 4 if k % 4 else 8)
        g.fill_style = "#e8402a"
        g.fill_rect(250, 4, 4, h - 8)
    c.add(rbox(cw - 0.03, 0.058, 0.006, 0.003), phys("tunerBezel", color="#8e9096", metalness=0.6, roughness=0.35), M((0, 0.222, f - 0.001)))
    c.add(face(cw - 0.05, 0.042), phys("dial", map=canvas_tex(512, 96, dial_draw), roughness=0.15, clearcoat=1, clearcoat_roughness=0.08, fit=True), M((0, 0.23, f - 0.0045)))
    for k in range(4):
        x = -0.09 + k * 0.058
        c.add(cyl(0.014, 0.015, 0.012, 24), K.chrome, M((x, 0.18, f - 0.001), (-PI / 2, 0, 0)))
        c.add(cyl(0.011, 0.012, 0.012, 24), black_plastic, M((x, 0.18, f - 0.013), (-PI / 2, 0, 0)))
        c.add(box(0.004, 0.009, 0.002), K.white_matte, M((x, 0.186, f - 0.025)))
    c.add(box(cw - 0.02, 0.004, 0.003), black_plastic, M((0, 0.155, f - 0.0015)))
    c.add(box(0.05, 0.005, 0.003), phys("deckRed", color="#c8302a", roughness=0.4), M((0.09, 0.145, f - 0.0015)))
    c.add(rbox(0.24, 0.125, 0.008, 0.004), silver_plastic, M((0, 0.012, f - 0.002)))
    c.add(face(0.15, 0.05), phys("cassetteWindow", color="#101012", roughness=0.05, clearcoat=1, clearcoat_roughness=0.05), M((0, 0.06, f - 0.0065)))
    for k in range(6):
        c.add(box(0.032, 0.008, 0.028), K.black_matte if k == 2 else K.chrome, M((-0.085 + k * 0.034, H - 0.004, f + 0.03)))
    ctx.attach_to_wall(2, c.done((1.15 + 0.07 * math.sin(0.33), Y1, 2.965 + 0.07 * math.cos(0.33)), 0.33))

    def put(p, pos, rot=0, rx=None):
        _o = p.done(pos, rot, rx)
        ctx.attach_to_wall(2, _o)

    # FUJI DR cassette (in its clear case) standing on the left speaker + the gray pocket radio beside it
    p = Prop("fuji-dr-cassette")
    p.add(box(0.109, 0.07, 0.017), K.glass)
    p.add(face(0.106, 0.067), fuji, M((0, 0.0015, -0.0086)))
    p.add(box(0.1, 0.064, 0.012), phys("cassette-card", color="#2a3c8c", roughness=0.4), M((0, 0.003, 0)))
    put(p, (1.445, Y1 + 0.33, 2.93), 0.3)
    r = Prop("pocket-radio")
    r.add(rbox(0.105, 0.062, 0.034, 0.006), phys("radioGray", color="#6b6d70", roughness=0.45, metalness=0.2))
    r.add(cyl(0.018, 0.018, 0.003, 20), grille, M((-0.024, 0.032, -0.018), (-PI / 2, 0, 0)))
    r.add(box(0.04, 0.048, 0.003), black_plastic, M((0.026, 0.008, -0.018)))
    r.add(rod((0.047, 0.062, 0), (0.047, 0.075, 0), 0.003), K.chrome)
    put(r, (1.3, Y1 + 0.33, 2.97), 0.25)

    # turned wooden bowl with white gadgets + retro game boxes in front of the boombox
    p = Prop("wooden-bowl")
    p.add(lathe(soft([(0.001, 0), (0.08, 0.002), (0.13, 0.03), (0.162, 0.075), (0.156, 0.079), (0.124, 0.044), (0.075, 0.013), (0.001, 0.011)]), 40), bowl_wood)
    put(p, (1.31, Y1, 2.775))
    bank = Prop("white-gadget")
    bank.add(rbox(0.1, 0.055, 0.035, 0.01), K.white_gloss)
    put(bank, (1.28, Y1 + 0.03, 2.76), 0.25, (0.35, 0.25, 0.1))

    def game_box(name, path, w, h, d, pos, rot):
        bx = Prop(name)
        bx.add(box(w, h, d), phys(f"{name}-side", color="#2a2a2c", roughness=0.6))
        bx.add(face(w, h), phys(f"{name}-art", map=tex(path), roughness=0.45, clearcoat=0.3, clearcoat_roughness=0.3, fit=True), M((0, 0, -d / 2 - 0.0005)))
        put(bx, pos, 0, rot)
    game_box("game-box-keypad", "game-a.jpg", 0.07, 0.125, 0.022, (1.375, Y1 + 0.035, 2.785), (-0.62, 0.35, 0.42))
    game_box("game-box-badge-kit", "game-b.jpg", 0.15, 0.108, 0.035, (1.215, Y1 + 0.035, 2.8), (-0.5, -0.2, -0.25))

    # Tuffy toy box + black retro game box leaning on the cubby's east side wall
    t = Prop("tuffy-box")
    t.add(box(0.07, 0.155, 0.07), phys("tuffySide", color="#e0b88a", roughness=0.6))
    t.add(face(0.07, 0.155), tuffy_a, M((0, 0, -0.0355)))
    t.add(face(0.07, 0.155), tuffy_b, M((0.0355, 0, 0), (0, -PI / 2, 0)))
    put(t, (1.475, Y1, 2.78), 0.35)
    g = Prop("game-box-large")
    g.add(box(0.035, 0.29, 0.23), phys("gameBoxBlack", color="#161618", roughness=0.45, clearcoat=0.3))
    put(g, (1.515, Y1 + 0.01, 2.93), 0, (0, 0, 0.1))
    ra = Prop("game-box-red")  # the red-art box leaning in front of it (photo 63 crop)
    ra.add(box(0.2, 0.125, 0.02), phys("gameRedSide", color="#3a1614", roughness=0.5))
    ra.add(face(0.2, 0.125), phys("gameRedArt", map=tex("game-c.jpg"), roughness=0.4, clearcoat=0.3, fit=True), M((0, 0, -0.0105)))
    put(ra, (1.485, Y1 + 0.005, 2.84), 0, (-0.12, PI / 2 - 0.35, 0))

    # gumball machine (photos 62/63/17): 0.19 x 0.335 tall, front at z ~ 2.70. Walnut posts + ledge, black cap, glass hopper
    # full of gumballs, lower front = photo-62 crop with a real chrome wing crank on top of it.
    p = Prop("gumball-machine")
    W, D = 0.187, 0.15
    f = -D / 2
    HB, HL, HG, HC = 0.139, 0.012, 0.15, 0.034  # base, ledge, glass, cap heights (sum 0.335)
    post = 0.012
    hopper_glass = tint(K.glass, "#e8eef0", opacity=0.07)
    for s in (-1, 1):
        p.add(box(post, HB, D), walnut_old, M((s * (W / 2 - post / 2), 0, 0)))
    p.add(box(W - 2 * post, HB, 0.01), walnut_old, M((0, 0, D / 2 - 0.005)))
    p.add(box(W - 2 * post, 0.006, D), walnut_old)
    p.add(face(W - 2 * post, HB), phys("gumFront", map=tex("gumball-front.jpg"), color="#a0a0a0", roughness=0.78, metalness=0, fit=True), M((0, 0, f + 0.004)))
    cy, cx = HB * (1 - 140 / 296), -0.012  # wing crank where the photo shows it
    p.add(cyl(0.011, 0.012, 0.012, 20), K.chrome, M((cx, cy, f + 0.003), (-PI / 2, 0, 0)))
    q = np.linspace(0, 1, 9)[:-1]
    ends = [((-0.028, 0), (-0.01, 0.006), (0, 0.004)), ((0, 0.004), (0.01, 0.006), (0.028, 0)), ((0.028, 0), (0.01, -0.004), (0, -0.004)), ((0, -0.004), (-0.01, -0.004), (-0.028, 0))]
    wing = [tuple((1 - t) ** 2 * np.array(a) + 2 * t * (1 - t) * np.array(b) + t * t * np.array(c_)) for a, b, c_ in ends for t in q]
    p.add(extruded(grown(wing, 0.001), 0.006), K.chrome, M((cx, cy, f - 0.014)))
    p.add(rbox(W + 0.008, HL, D + 0.008, 0.003), walnut_old, M((0, HB, 0)))
    yg = HB + HL
    for s in (-1, 1):
        for zz in (-1, 1):
            p.add(box(post, HG, post), walnut_old, M((s * (W / 2 - post / 2), yg, zz * (D / 2 - post / 2))))
    p.add(face(W - 2 * post, HG - 0.004), hopper_glass, M((0, yg + 0.002, D / 2 - 0.004), (0, PI, 0)))  # glass back too
    p.add(face(W - 2 * post, HG - 0.004), hopper_glass, M((0, yg + 0.002, f + 0.004)))
    p.add(face(D - 2 * post, HG - 0.004), hopper_glass, M((W / 2 - 0.004, yg + 0.002, 0), (0, -PI / 2, 0)))
    p.add(face(D - 2 * post, HG - 0.004), hopper_glass, M((-W / 2 + 0.004, yg + 0.002, 0), (0, PI / 2, 0)))
    p.add(rbox(W + 0.014, HC, D + 0.014, 0.004), phys("gumCap", color="#1c1a17", metalness=0.6, roughness=0.42), M((0, yg + HG, 0)))
    p.add(cyl(0.009, 0.01, 0.006, 16), K.chrome, M((0, yg + HG + HC, -0.01)))  # lock nut

    def sticker_draw(c, w, h):  # red round "1c" sticker on the front glass
        c.fill_style = "#c8321e"
        c.begin_path()
        c.arc(32, 32, 30, 0, 7)
        c.fill()
        c.fill_style = "#2a1a10"
        c.font = "bold 26px Arial"
        c.fill_text("1¢", 14, 42)
    p.add(disc(0.016), phys("sticker", map=canvas_tex(64, 64, sticker_draw), roughness=0.5, fit=True), M((0, yg + HG - 0.03, f + 0.0035)))
    cols = ["#9a2c26", "#b8923a", "#34529a", "#bdb8ae", "#34724a", "#a85a2a", "#62346e"]
    gmats = [phys(f"gumball-{i}", color=c_, roughness=0.3, clearcoat=0.6) for i, c_ in enumerate(cols)]
    ball = sphere(0.0085, (0, 0, 0), None)
    for i in range(84):  # 84 balls in 7 muted colours heaped in the lower 55% of the hopper (photo 62)
        x, z = rand(-W / 2 + 0.02, W / 2 - 0.02), rand(f + 0.02, D / 2 - 0.02)
        y = yg + 0.009 + (i // 17) * 0.015 + rand(0, 0.005) - abs(x) * 0.1
        p.add(ball, gmats[i % 7], M((x, y, z)))
    put(p, (1.025, Y1, 2.70 + D / 2), 0.04)

    # polished silver loving cup ("Cycle Trophy", photos 58/61): tall conical cup, knopped stem, two ears
    p = Prop("silver-loving-cup")
    p.add(lathe(soft([(0.001, 0), (0.056, 0), (0.058, 0.004), (0.055, 0.012), (0.045, 0.02), (0.03, 0.032), (0.018, 0.05), (0.015, 0.075), (0.022, 0.085), (0.015, 0.095),
                 (0.016, 0.115), (0.03, 0.135), (0.046, 0.17), (0.058, 0.22), (0.068, 0.27), (0.074, 0.3), (0.077, 0.302), (0.078, 0.307), (0.074, 0.307), (0.07, 0.29),
                 (0.062, 0.24), (0.048, 0.18), (0.02, 0.14), (0.001, 0.135)], 0.3), 48), K.silver)
    for s in (-1, 1):
        p.add(tube([(s * 0.064, 0.262, 0), (s * 0.088, 0.262, 0), (s * 0.086, 0.222, 0), (s * 0.052, 0.19, 0)], 0.0045, 8), K.silver)
    put(p, (0.79, Y1, 2.86), 0.3)

    # card-catalog drawer box (2 x 2, lower row pulled out) + ON AIR light box + the bits on top
    W, H, D = 0.37, 0.275, 0.28
    p = Prop("card-catalog")
    p.add(box(0.012, H, D), drawer_wood, M((-W / 2 + 0.006, 0, 0)))
    p.add(box(0.012, H, D), drawer_wood, M((W / 2 - 0.006, 0, 0)))
    p.add(rbox(W + 0.006, 0.012, D + 0.004, 0.003), drawer_wood, M((0, H - 0.012, 0)))
    p.add(box(W, 0.012, D), drawer_wood)
    p.add(box(W, H, 0.008), drawer_wood, M((0, 0, D / 2 - 0.004)))
    p.add(box(0.012, H - 0.024, 0.012), drawer_wood, M((0, 0.012, -D / 2 + 0.006)))
    p.add(box(W - 0.024, 0.01, 0.012), drawer_wood, M((0, H / 2 - 0.005, -D / 2 + 0.006)))
    pull = phys("pull", color="#2a2622", metalness=0.85, roughness=0.45)
    card_label = phys("cardLabel", color="#d9ccb0", roughness=0.8)
    frame_geo = extruded(bd.Face(bd.Wire.make_polygon([(-28, 0, -12), (28, 0, -12), (28, 0, 12), (-28, 0, 12)], close=True),
                                 [bd.Wire.make_polygon([(-23, 0, -8), (-23, 0, 8), (23, 0, 8), (23, 0, -8)], close=True)]), 0.002, 0)

    def drawer(cx, cy, out):
        dw, dh = W / 2 - 0.02, H / 2 - 0.02
        z0 = -D / 2 - out
        p.add(rbox(dw, dh, 0.014, 0.002), drawer_wood, M((cx, cy, z0 + 0.007)))
        if out > 0.005:
            p.add(box(dw - 0.01, dh - 0.02, 0.008), drawer_wood, M((cx, cy + 0.002, z0 + 0.1)))
            for s in (-1, 1):
                p.add(box(0.006, dh - 0.03, 0.12), drawer_wood, M((cx + s * (dw / 2 - 0.005), cy + 0.002, z0 + 0.07)))
        p.add(frame_geo, pull, M((cx, cy + dh * 0.62, z0 - 0.0005), (0, PI, 0)))  # label-holder frame
        p.add(face(0.046, 0.016), card_label, M((cx, cy + dh * 0.62 - 0.008, z0 - 0.0002)))
        p.add(lathe([(0.001, 0), (0.018, 0), (0.018, 0.004), (0.012, 0.012), (0.001, 0.012)], 16, 0, PI), pull, M((cx, cy + dh * 0.38, z0 - 0.0002), (-PI / 2, 0, PI)))  # cup pull
    drawer(-W / 4 - 0.002, H / 2 + 0.008, 0)
    drawer(W / 4 + 0.002, H / 2 + 0.008, 0.004)
    drawer(-W / 4 - 0.002, 0.018, 0.035)
    drawer(W / 4 + 0.002, 0.018, 0.022)
    put(p, (0.51, Y1, 2.93), -0.04)
    o = Prop("on-air-sign")  # black steel case, red acrylic front with silver letters
    o.add(rbox(0.3, 0.155, 0.1, 0.005), phys("onairCase", color="#141414", roughness=0.4, metalness=0.5))
    o.add(face(0.285, 0.14), onair, M((0, 0.0075, -0.0505)))
    put(o, (0.53, Y1 + H, 2.97), -0.04)

    sb = Prop("print-box")  # sushi-print box standing behind, left of the sign
    Batch.add(sb, box(0.12, 0.14, 0.09), phys("printBox", color="#f1ece4", roughness=0.6))  # upstream's UVs in metres reach only a plain corner of the picture
    put(sb, (0.69, Y1 + H, 3.02), 0.1)
    k_ = 1.2  # tape measure (chrome + black rubber, belt clip), scaled 1.2
    tm = Prop("tape-measure")
    tm.add(rbox(0.07 * k_, 0.068 * k_, 0.036 * k_, 0.016 * k_), K.chrome)
    tm.add(cyl(0.029 * k_, 0.029 * k_, 0.038 * k_, 28), phys("tmRubber", color="#1d1d20", roughness=0.75), M((0.006 * k_, 0.036 * k_, 0.019 * k_), (PI / 2, 0, 0)))
    tm.add(box(0.03 * k_, 0.028 * k_, 0.006 * k_), black_plastic, M((-0.012 * k_, 0.022 * k_, -0.02 * k_)))
    tm.add(box(0.012 * k_, 0.008 * k_, 0.02 * k_), phys("tmBlade", color="#e0c030", metalness=0.5, roughness=0.4), M((-0.034 * k_, 0.006 * k_, 0)))
    put(tm, (0.385, Y1 + H, 2.86), 0.5, (0, 0.5, 0))
    bb_ = Prop("black-ball")
    bb_.add(sphere(0.028, (0, 0.028, 0), None), K.black_gloss)
    put(bb_, (0.61, Y1 + H, 2.85))
    fx = Prop("fedex-pill")
    fx.add(rbox(0.05, 0.014, 0.03, 0.007), K.white_gloss)
    put(fx, (0.67, Y1 + H, 2.83), 0.3)
    ks = Prop("switch-tester")
    key_mat = [phys("keyA", color="#79c28a", roughness=0.35, opacity=0.85), K.white_gloss, phys("keyC", color="#f2f2f2", opacity=0.6, roughness=0.1)]
    for k in range(5):
        ks.add(rbox(0.018, 0.016, 0.018, 0.003), key_mat[k % 3], M(((k % 3) * 0.02 - 0.02, 0, (k // 3) * 0.02)))
    put(ks, (0.53, Y1 + H, 2.86), 0.2)

    # tempered-glass box + gold picture frame leaning in the west corner of the cubby
    g = Prop("tempered-glass-box")
    g.add(box(0.17, 0.25, 0.022), phys("glassboxBody", color="#e3b43a", roughness=0.5))
    g.add(face(0.17, 0.25), glassbox, M((0, 0, -0.0115)))
    put(g, (0.33, Y1 + 0.005, 2.86), 0, (-0.2, 0.35, -0.16))
    fr = Prop("gold-frame")
    fr.add(box(0.2, 0.25, 0.015), K.brass)
    fr.add(face(0.17, 0.22), phys("frameArt", color="#e8d9a8", roughness=0.8), M((0, 0.015, -0.008)))
    put(fr, (0.36, Y1, 3.05), 0, (-0.3, 0.2, -0.05))

    # LED work light (face up, the glare in photos 17/62/63), black flood light, IR remote, blue-lit box
    w = Prop("led-work-light")
    w.add(rbox(0.13, 0.016, 0.09, 0.004), black_plastic)
    w.add(box(0.11, 0.0004, 0.07), basic("ledPanel", "#fff2da", 3), M((0, 0.016, 0)))  # no point light: emissive reads the same
    put(w, (1.2, Y1 + 0.01, 2.67), 0.3, (0.25, 0.3, 0))
    fl = Prop("black-flood-light")
    fl.add(rbox(0.14, 0.105, 0.03, 0.006), black_plastic)
    for k in range(7):
        fl.add(box(0.13, 0.004, 0.018), black_plastic, M((0, 0.012 + k * 0.013, 0.022)))  # heatsink fins
    fl.add(tube([(-0.075, 0.05, 0), (-0.08, -0.005, 0.01), (0.08, -0.005, 0.01), (0.075, 0.05, 0)], 0.004, 6), K.black_matte)  # U bracket
    fl.add(face(0.12, 0.085), phys("floodLens", color="#dddddd", roughness=0.1, clearcoat=1), M((0, 0.0095, -0.0155)))
    put(fl, (0.87, Y1 + 0.01, 2.66), PI, (-0.2, PI + 0.1, 0))
    rm = Prop("ir-remote")  # 44-key RGB LED remote: rounded white body, keypad = rectified crop of photo 58
    rm.add(rbox(0.052, 0.009, 0.125, 0.0045, 3), K.white_gloss)
    rm.add(box(0.047, 0.0004, 0.119), phys("remoteKeys", map=tex("remote.jpg"), roughness=0.35, clearcoat=0.5, clearcoat_roughness=0.2, fit=True), M((0, 0.0092, 0), (0, PI, 0)))
    put(rm, (0.72, Y1, 2.69), 0.9)
    bl = Prop("blue-led-box")
    bl.add(rbox(0.09, 0.035, 0.06, 0.004), black_plastic)
    for k in range(6):
        bl.add(box(0.08, 0.012, 0.004), black_plastic, M((0, 0.035, -0.024 + k * 0.01)))
    bl.add(box(0.085, 0.004, 0.004), basic("blueLed", "#2a78ff", 1.4), M((0, 0.004, -0.031)))
    put(bl, (0.86, Y1, 2.96), 0.2)

    # ============================================================== top shelf (y 1.61)
    gb = Prop("cream-box")
    gb.add(box(0.21, 0.2, 0.15), tint(K.cardboard, "#f0dcd2"))
    gb.add(box(0.215, 0.03, 0.155), tint(K.cardboard, "#f6e8e2"), M((0, 0.175, 0)))
    put(gb, (1.41, Y2, 3.08), 0.08)

    # pink octopus plush (fleece: sheen), one big eye, drooping tentacles over the WES sign
    fleece = textured("#e8487e", "wool", 8, diffuse=False, normal_scale=0.6, roughness=0.9, sheen=1, sheen_color="#ff9fc0", sheen_roughness=0.5, name="fleece")
    # photos 17/18/62/63: a tall rounded-cone mantle leaning to the west (+x), one huge eye low on its front,
    # a skirt of thick tapering arms: two draped forward over the WES sign, the east one raised and curled
    o = Prop("pink-octopus")
    prof = [(0.001, 0), (0.05, 0.002), (0.07, 0.016), (0.078, 0.038), (0.076, 0.062), (0.068, 0.088), (0.056, 0.113), (0.043, 0.136), (0.03, 0.156), (0.019, 0.171), (0.009, 0.181), (0.001, 0.185)]
    r5 = mulberry32(5)
    bumps = [r5() * 6 for _ in range(3)]
    mantle = []
    for pr, y in prof:
        a = -np.linspace(0, 2 * PI, 33)
        k = 1 + 0.035 * np.sin(a * 3 + bumps[0] + y * 20) + 0.02 * np.sin(a * 5 + bumps[1])
        # lean: shear the upper mantle toward +x, flatten front-to-back a little
        mantle.append(np.c_[np.cos(a) * pr * k + (y / 0.185) ** 2 * 0.06, np.full(33, y), np.sin(a) * pr * k * 0.88])
        mantle[-1][-1] = mantle[-1][0]
    o.add(skin(mantle), fleece, M((0, 0.02, 0)))
    eye_rot = (0.12, -0.12, 0)
    o.add(dome(0.034, 1.2, 0.95, 0.34, 75.6), phys("eyeWhite", color="#f4f0ec", roughness=0.55), M((0.004, 0.085, -0.062), eye_rot))
    o.add(dome(0.019, 0.85, 1.05, 0.3, 81), phys("pupil", color="#121212", roughness=0.25, clearcoat=0.8, clearcoat_roughness=0.1), M((0.016, 0.086, -0.0715), eye_rot))
    o.add(disc(0.004), phys("eyeGlint", color="#ffffff", roughness=0.2), M((0.022, 0.093, -0.0785), eye_rot))

    def tent(pts, r0, r1=None):
        r1 = r1 or r0 * 0.22
        c_, rings, th = CatmullRom(pts), [], np.linspace(0, 2 * PI, 9)[:, None]
        _, N, B = c_.frames(np.linspace(0, 1, 23))
        for i in range(23):
            k = r0 + (r1 - r0) * (i / 22) ** 0.8
            rings.append(c_.point_at(i / 22) + k * (np.cos(th) * N[i] + np.sin(th) * B[i]))
            rings[-1][-1] = rings[-1][0]
        d = np.diff([q[:-1].mean(0) for q in rings], axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        turn = (d[1:] * d[:-1]).sum(1)
        k = int(turn.argmin()) + 1 if turn.min() < 0.8 else 22  # a smooth face cannot follow the knee of the tight curl
        o.add(skin(rings[:k + 1]), fleece)
        if k < 22:
            o.add(skin(rings[k:]), fleece)
        o.add(sphere(r1, pts[-1], None), fleece)
    arms = [
        # front pair draping over the WES sign
        [(-0.02, 0.025, -0.045), (-0.03, 0.0, -0.1), (-0.035, -0.045, -0.13), (-0.028, -0.085, -0.125), (-0.012, -0.095, -0.11)],
        [(0.025, 0.025, -0.045), (0.04, 0.0, -0.1), (0.05, -0.05, -0.125), (0.06, -0.09, -0.115), (0.078, -0.092, -0.1)],
        # west arms splaying down-left
        [(0.05, 0.02, -0.03), (0.1, 0.005, -0.06), (0.13, -0.03, -0.08), (0.14, -0.07, -0.07), (0.125, -0.085, -0.055)],
        [(0.06, 0.02, 0.01), (0.115, 0.01, 0.0), (0.15, -0.02, -0.02), (0.17, -0.02, -0.05)],
        # the raised east arm, curling up and back in at the tip (photo 18)
        [(-0.055, 0.03, -0.02), (-0.1, 0.05, -0.05), (-0.13, 0.1, -0.06), (-0.125, 0.145, -0.045), (-0.1, 0.155, -0.04), (-0.095, 0.135, -0.045)],
        [(-0.06, 0.02, 0.015), (-0.11, 0.0, 0.01), (-0.14, -0.035, -0.02), (-0.135, -0.07, -0.045)],
        # back arms resting on the box behind
        [(0.02, 0.02, 0.045), (0.05, 0.005, 0.1), (0.085, 0.0, 0.13)],
        [(-0.025, 0.02, 0.045), (-0.06, 0.005, 0.1), (-0.1, 0.0, 0.12)],
    ]
    for i, a in enumerate(arms):
        tent(a, 0.022 if i < 2 else 0.019)
    put(o, (1.41, Y2 + 0.08, 2.9), -0.25)

    wes_frame = grain("#c98a50")  # WES letter board in a thin tan frame, leaning back
    w = Prop("wes-sign")
    w.add(box(0.175, 0.108, 0.018), phys("wesBack", color="#1c1d1c", roughness=0.9))
    w.add(face(0.165, 0.098), wes, M((0, 0.005, -0.0095)))
    for x, y, bw, bh in ((0, 0, 0.175, 0.006), (0, 0.102, 0.175, 0.006), (-0.0845, 0, 0.006, 0.108), (0.0845, 0, 0.006, 0.108)):
        w.add(box(bw, bh, 0.022), wes_frame, M((x, y, 0)))
    put(w, (1.36, Y2, 2.735), 0.12, (-0.12, 0.12, 0))

    # MARCH MadCSS die-cut sign (photo crop with alpha), foam-core with a black back, leaning back
    R = 0.118
    m = Prop("madcss-sign")
    front = phys("madcss", map=madcss, alpha_test=0.5, roughness=0.45, clearcoat=0.3, fit=True)
    back = phys("madcssBack", color="#000000", map=madcss, alpha_test=0.5, roughness=0.8, fit=True)
    m.add(face(2 * R, 2 * R), front, M((0, 0, -0.003)))
    m.add(face(2 * R, 2 * R), back, M((0, 0, 0.003), (0, PI, 0)))
    c_ = 2 * R * 0.97
    m.add(cyl(c_ / 2, c_ / 2, 0.005, 48, True), back, M((0, R, -0.0025), (PI / 2, 0, 0)))
    # the picture lies a quarter turn round on the ends, so its cut-out leaves black teeth beside the front
    turned = np.asarray(madcss.image().convert("RGBA"))[::-1].transpose(1, 0, 2)
    ends = phys("madcssEnds", color="#000000", map=image_tex(Image.fromarray(turned)), alpha_test=0.5, roughness=0.8, fit=True)
    m.add(disc(c_ / 2), ends, M((0, R, -0.0025)))
    m.add(disc(c_ / 2), ends, M((0, R, 0.0025), (0, PI, 0)))
    put(m, (1.2, Y2 + 0.002, 2.84), 0, (-0.1, 0.06, 0))

    # big black open-back over-ears on a tall weighted stand (dual spring-steel rails + leather suspension strap, oval cups
    # with thick pads): the dark arcs between MadCSS and the bill in photos 17/59/61/62; scaled 1.15
    k_ = 1.15
    hp = Prop("headphones")

    def hm(pos, rot=(0, 0, 0)):
        return M(tuple(k_ * v for v in pos), rot, k_)
    stand = phys("hpStand", color="#1d1d20", metalness=0.7, roughness=0.4)
    leather_pad = phys("earpad", color="#161618", roughness=0.5, clearcoat=0.35, clearcoat_roughness=0.45)
    cup_mat = phys("hpCup", color="#121214", roughness=0.38, metalness=0.3, clearcoat=0.5, clearcoat_roughness=0.25)
    rail = phys("hpRail", color="#b8bcc2", metalness=1, roughness=0.22)
    hp.add(lathe(soft([(0.001, 0), (0.062, 0), (0.066, 0.004), (0.066, 0.012), (0.06, 0.018), (0.012, 0.02), (0.001, 0.02)]), 40), stand, hm((0, 0, 0)))
    hp.add(rod((0, 0.018 * k_, 0), (0, 0.3 * k_, 0), 0.0075 * k_, 16), stand)
    cradle = [(math.cos(PI * (0.3 + 0.4 * i / 12)) * 0.055 * k_, (0.262 + math.sin(PI * (0.3 + 0.4 * i / 12)) * 0.05) * k_, 0) for i in range(13)]
    hp.add(bd.scale(tube(cradle, 0.011 * k_, 10, 24), by=(1, 1.6, 1)), leather_pad)
    Rc, cyc = 0.1, 0.218
    a0, a1 = 0.32, PI - 0.32
    arc = np.linspace(a0, a1, 28)
    strap_pts = [((Rc - 0.006) * math.cos(a), (Rc - 0.006) * math.sin(a)) for a in arc] + [((Rc - 0.012) * math.cos(a), (Rc - 0.012) * math.sin(a)) for a in arc[::-1]]
    hp.add(extruded(grown(strap_pts, 0.0015), 0.035, 0.0015), leather_pad, hm((0, cyc, -0.0175)))
    for zz in (-0.013, 0.013):
        pts = [(math.cos(a) * (Rc + 0.004) * k_, (cyc + math.sin(a) * (Rc + 0.004)) * k_, zz * k_) for a in np.linspace(-0.12, PI + 0.12, 25)]
        hp.add(tube(pts, 0.0028 * k_, 6, 24), rail)
    for sx in (-1, 1):
        ex, ey = sx * (Rc + 0.004) * math.cos(-0.12), cyc + (Rc + 0.004) * math.sin(-0.12)
        hp.add(rbox(0.012, 0.024, 0.036, 0.004), cup_mat, hm((ex, ey - 0.02, 0)))  # yoke
        hp.add(rod((ex * k_, (ey - 0.02) * k_, 0), (sx * 0.098 * k_, 0.2 * k_, 0), 0.004 * k_), rail)
        cm = hm((sx * 0.118, 0.135, 0), (0, 0, sx * PI / 2))  # oval cup: shell + grille outside, thick pad toward the head
        for sh, mt in ((lathe(soft([(0.001, 0), (0.036, 0), (0.042, 0.003), (0.047, 0.012), (0.048, 0.024), (0.046, 0.03), (0.001, 0.03)]), 30), cup_mat),
                       (lathe([(0.037, -0.001), (0.04, 0.001), (0.037, 0.003)], 30), rail),
                       (lathe(soft([(0.022, 0.03), (0.046, 0.03), (0.05, 0.036), (0.05, 0.046), (0.045, 0.053), (0.034, 0.055), (0.024, 0.05), (0.022, 0.042)]), 30), leather_pad)):
            hp.add(bd.scale(sh, by=(1.22, 1, 1)), mt, cm)
        hp.add(bd.scale(cyl(0.035, 0.035, 0.0005, 30), by=(1.22, 1, 1)), grille, cm @ mat4((0, -0.0005, 0)))
    put(hp, (0.975, Y2, 2.96), 0.3)
    cab = Batch("headphone-cable")  # runs off the left cup to a gold 1/4" plug on the shelf front (photo 17)
    cab.add(tube([(0.87, Y2 + 0.08, 2.99), (0.86, Y2 + 0.02, 2.95), (0.88, Y2 + 0.006, 2.86), (0.92, Y2 + 0.006, 2.8), (0.95, Y2 + 0.008, 2.77)], 0.0025, 6), K.cable)
    cab.add(cyl(0.0045, 0.0045, 0.035, 12), K.brass, M((0.965 - 0.0175, Y2 + 0.008, 2.77), (0, 0, -PI / 2)))
    ctx.attach_to_wall(2, cab.done())

    # CANADA $1000 (1954) in a brushed aluminium frame under glass, leaning back
    cf = Prop("canada-1000-frame")
    FW, FH = 0.6, 0.275
    cf.add(box(FW - 0.02, FH - 0.02, 0.006), phys("frameBack", color="#3a3530", roughness=0.9), M((0, 0.01, 0.004)))
    for x, y, bw, bh in ((0, 0, FW, 0.012), (0, FH - 0.012, FW, 0.012), (-FW / 2 + 0.006, 0, 0.012, FH), (FW / 2 - 0.006, 0, 0.012, FH)):
        cf.add(rbox(bw, bh, 0.018, 0.002), K.brushed_alu, M((x, y, 0)))
    cf.add(face(FW - 0.024, FH - 0.024), canada, M((0, 0.012, -0.0005)))
    cf.add(face(FW - 0.024, FH - 0.024), K.glass, M((0, 0.012, -0.006)))
    put(cf, (0.625, Y2 + 0.003, 2.9), 0, (-0.1, 0, 0))

    def clock_draw(c, w, h):
        c.fill_style = "#f2f2f0"
        c.begin_path()
        c.arc(64, 64, 62, 0, 7)
        c.fill()
        c.fill_style = "#222"
        c.font = "bold 15px Arial"
        c.text_align = "center"
        c.text_baseline = "middle"
        for k in range(1, 13):
            c.fill_text(str(k), 64 + math.sin(k * PI / 6) * 47, 64 - math.cos(k * PI / 6) * 47)
        c.stroke_style = "#111"
        c.line_width = 4
        c.begin_path()
        c.move_to(64, 64)
        c.line_to(88, 44)
        c.move_to(64, 64)
        c.line_to(58, 26)
        c.stroke()
    clk = Prop("silver-clock")  # silver alarm clock in front of the bill + the rainbow CD case
    clk.add(cyl(0.05, 0.05, 0.028, 36), K.chrome, M((0, 0.055, 0), (PI / 2, 0, 0)))
    clk.add(disc(0.044), phys("clockDial", map=canvas_tex(128, 128, clock_draw), roughness=0.4, fit=True), M((0, 0.055, -0.0145)))
    clk.add(dome(0.045, 1, 1, 1, 28.65), K.glass, M((0, 0.055, -0.052)))
    clk.add(box(0.05, 0.006, 0.02), K.chrome, M((0, 0, 0.004)))
    put(clk, (0.81, Y2, 2.8), 0.15)
    c = Prop("rainbow-cd")
    c.add(box(0.125, 0.142, 0.01), K.glass)
    c.add(face(0.12, 0.138), cd, M((0, 0.002, -0.0045)))
    put(c, (0.37, Y2, 2.78), 0, (-0.2, 0.25, 0))

    # ============================================================== lower centre bay
    # rack gear (dbx 31-band EQ + dbx unit, 1046 over a 286s): 3U stack at the shelf front; the face is a
    # rectified crop merged from photos 62 + 63 so neither one's lens flare survives
    rk = Prop("rack-gear")
    rk.add(box(0.44, 0.133, 0.24), phys("rackSteel", color="#1c1c1e", metalness=0.7, roughness=0.45))
    rk.add(box(0.455, 0.135, 0.004), phys("rackPanel", color="#2a2a2c", metalness=0.6, roughness=0.4), M((0, 0, -0.121)))
    rk.add(face(0.453, 0.135), rack, M((0, 0, -0.1235)))
    put(rk, (1.2715, 0.79, 2.562 + 0.12), 0.03)

    xc = Prop("xmas-card")  # christmas card leaning on the rack's side
    Batch.add(xc, box(0.1, 0.13, 0.003), phys("cardFace", color="#f4f0e8", roughness=0.8))  # upstream's UVs in metres reach only a plain corner of the picture
    put(xc, (0.875, 0.79, 2.72), 0, (-0.3, -0.1, 0))

    weave = np.array(tex("wicker.jpg").image().convert("RGB"))

    def wicker(name, w, h, v0=0):  # the part of the weave a wall of w x h shows: metres from the middle, the same way round on both sides
        rows, cols = weave.shape[:2]
        n, m = round(h / 0.15 * rows), round(w / 0.34 * cols)
        u, v = ((np.arange(m) + 0.5) / m - 0.5) * w / 0.34, (v0 + (1 - (np.arange(n) + 0.5) / n) * h) / 0.15
        part = weave[((1 - v % 1) * rows).astype(int) % rows][:, (u % 1 * cols).astype(int) % cols]
        return phys(f"wicker-{name}", map=image_tex(Image.fromarray(part), jpeg=True), roughness=0.9, fit=True)
    bk = Prop("wicker-basket")  # woven seagrass basket (y 0.50)
    front, side = wicker("front", 0.34, 0.19), wicker("side", 0.3, 0.19)
    for s in (-1, 1):
        bk.add(planar(rbox(0.34, 0.19, 0.012, 0.004), lambda p: np.c_[p[:, 0] / 0.34 + 0.5, p[:, 1] / 0.19]), front, M((0, 0, s * 0.145)))
        bk.add(planar(rbox(0.012, 0.19, 0.3, 0.004), lambda p: np.c_[p[:, 2] / 0.3 + 0.5, p[:, 1] / 0.19]), side, M((s * 0.164, 0, 0)))
    bk.add(planar(box(0.33, 0.01, 0.29), lambda p: np.c_[p[:, 0] / 0.33 + 0.5, p[:, 2] / 0.29 + 0.5]), wicker("floor", 0.33, 0.29, -0.145))
    rim = CatmullRom([(-0.17, 0.19, -0.15), (0.17, 0.19, -0.15), (0.17, 0.19, 0.15), (-0.17, 0.19, 0.15)], closed=True)
    rp, rt, a = rim.point_at(np.linspace(0, 1, 41)), rim.tangent_at(np.linspace(0, 1, 41)), np.linspace(0, 2 * PI, 9)[:, None, None]
    rt[-1], rp[-1] = rt[0], rp[0]
    rim = rp + 0.009 * (np.cos(a) * np.cross(rt, (0, 1, 0)) + np.sin(a) * np.array([0, 1.0, 0]))
    rim[-1] = rim[0]
    # the picture runs once along and once around, times the repeat: long fibres
    bk.add(grid_from_points(40, 8, rim.reshape(-1, 3), flip=False), phys("wicker-rim", map=tex("wicker.jpg", repeat=(1 / 0.34, 1 / 0.15)), roughness=0.9, fit=True))
    put(bk, (1.36, 0.5, 2.86))
    b1 = Prop("black-box-a")
    b1.add(rbox(0.17, 0.1, 0.26, 0.003), K.black_matte)
    put(b1, (1.075, 0.5, 2.86))
    b2 = Prop("black-box-b")
    b2.add(rbox(0.15, 0.075, 0.24, 0.003), phys("blackBox2", color="#222226", roughness=0.5))
    put(b2, (1.07, 0.6, 2.87), 0.05)

    def perf2_draw(g, w, h):
        g.fill_style = "#f3f3f0"
        g.fill_rect(0, 0, w, h)
        g.fill_style = "#9c9c9a"
        for y in range(4, h, 6):
            for x in range(3, w, 6):
                g.fill_rect(x, y, 2.4, 2.4)
    ap = Prop("air-purifier")  # Levoit-style air purifier on the base: white, perforated lower two thirds
    ap.add(cyl(0.108, 0.108, 0.25, 40), phys("purifierPerf", map=canvas_tex(256, 128, perf2_draw, (3, 2)), roughness=0.55, fit=True))
    ap.add(cyl(0.108, 0.108, 0.12, 40), K.white_gloss, M((0, 0.25, 0)))
    ap.add(cyl(0.09, 0.09, 0.004, 40), phys("purifierGrille", color="#d8d8d6", roughness=0.5), M((0, 0.37, 0)))
    ap.add(cyl(0.106, 0.106, 0.004, 40), K.white_matte)
    put(ap, (1.43, 0.08, 2.83))

    cr = Prop("wood-drawer-crate")  # old wooden crate with three drawers (left column, y 0.79), white tissue on top
    cr.add(box(0.48, 0.13, 0.26), crate_wood)
    for x, color in ((-0.155, "#9a6848"), (0, "#8e5a3c"), (0.155, "#9a6848")):
        cr.add(rbox(0.145, 0.105, 0.012, 0.002), tint(K.oldwood, color), M((x, 0.012, -0.132)))
        cr.add(cyl(0.008, 0.008, 0.012, 12), K.old_brass, M((x, 0.065, -0.142), (PI / 2, 0, 0)))
    put(cr, (0.64, 0.79, 2.92))
    ti = Prop("tissue")
    puff = sphere(0.035, (0, 0, 0), None, (1.4, 0.6, 1))
    for k in range(5):
        x, z = rand(-0.06, 0.06), rand(-0.04, 0.04)
        ti.add(puff, K.white_matte, M((x, 0.02, z), (rand(0, 3), rand(0, 3), 0)))
    put(ti, (0.55, 0.92, 2.9))

    # chrome wire basket with papers (left column, y 0.56): one rod of each direction placed as copies
    wb = Prop("wire-basket")
    BW, BH, BD = 0.36, 0.15, 0.3
    rv, rz = cyl(0.0015, 0.0015, BH, 4), cyl(0.0015, 0.0015, BD, 4)
    for k in range(13):
        x = -BW / 2 + k * BW / 12
        wb.add(rv, K.chrome, M((x, 0, -BD / 2)))
        wb.add(rv, K.chrome, M((x, 0, BD / 2)))
        wb.add(rz, K.chrome, M((x, 0, -BD / 2), (PI / 2, 0, 0)))
    for k in range(10):
        z = -BD / 2 + k * BD / 9
        wb.add(rv, K.chrome, M((-BW / 2, 0, z)))
        wb.add(rv, K.chrome, M((BW / 2, 0, z)))
    for y in (0.05, 0.1, BH):
        wb.add(tube([(-BW / 2, y, -BD / 2), (BW / 2, y, -BD / 2), (BW / 2, y, BD / 2), (-BW / 2, y, BD / 2)], 0.003 if y == BH else 0.0015, 4, 32, True), K.chrome)
    for k in range(4):
        wb.add(box(0.28, 0.003, 0.215), K.white_matte, M((rand(-0.02, 0.02), 0.01 + k * 0.012 + (0.05 if k > 1 else 0), rand(-0.02, 0.02)), (-0.9 if k > 1 else 0, rand(-0.1, 0.1), 0)))
    put(wb, (0.6, 0.56, 2.88))
    w2 = Prop("white-box")
    w2.add(box(0.16, 0.1, 0.24), K.white_matte)
    put(w2, (0.8, 0.565, 2.95))

    # clear lidded bins in the low cubbies, with cables / white gear inside
    def bin_(name, w, h, d, x, y, z, fill, seed):
        b = Prop(name)
        t_ = 0.003
        b.add(box(w, t_, d), K.clear_bin)
        for cx, cz, bw, bd_ in ((0, -d / 2, w, t_), (0, d / 2, w, t_), (-w / 2, 0, t_, d), (w / 2, 0, t_, d)):
            b.add(box(bw, h, bd_), K.clear_bin, M((cx, 0, cz)))
        b.add(rbox(w + 0.012, 0.014, d + 0.012, 0.004), K.clear_lid, M((0, h, 0)))
        b.add(box(w + 0.01, 0.01, d + 0.01), K.clear_lid, M((0, h * 0.82, 0)))  # stacking rim
        r2 = mulberry32(seed)
        if fill == "cable":
            b.add(tangle(r2, 0, 0.005, 0, w * 0.8, h * 0.7, d * 0.8, 7, 0.004), K.cable)
        else:
            b.add(rbox(w * 0.5, h * 0.55, d * 0.4, 0.01), K.white_gloss, M((-w * 0.15, 0.004, -d * 0.12)))
            b.add(rbox(w * 0.3, h * 0.4, d * 0.35, 0.008), K.white_matte, M((w * 0.25, 0.004, d * 0.15)))
            b.add(tangle(r2, w * 0.1, 0.005, 0, w * 0.5, h * 0.5, d * 0.5, 3, 0.003), K.white_cable)
        put(b, (x, y, z))
    bin_("bin-mid-left-a", 0.3, 0.16, 0.36, 0.43, 0.34, 2.9, "white", 1)
    bin_("bin-mid-left-b", 0.3, 0.16, 0.36, 0.77, 0.34, 2.88, "cable", 2)
    bin_("bin-low-left-a", 0.3, 0.17, 0.36, 0.43, 0.08, 2.88, "cable", 3)
    bin_("bin-low-left-b", 0.3, 0.17, 0.36, 0.77, 0.08, 2.9, "white", 4)
    bin_("bin-low-right", 0.26, 0.16, 0.36, 1.13, 0.08, 2.9, "cable", 5)

    # lanyards draped over the cubby-floor edge (GitHub Universe + JS conf badges): two-sided ribbons
    lan = Batch("lanyards")

    def strap(x, col, ln, sway):
        c_ = CatmullRom([(x, 0.99, 2.66), (x, 0.995, 2.585), (x + sway * 0.3, 0.9, 2.575), (x + sway, 0.99 - ln, 2.585)])
        ts = np.linspace(0, 1, 31)
        P, T = c_.point_at(ts), c_.tangent_at(ts)
        nrm = np.cross((1, 0, 0), T)
        side = np.cross(T, nrm / np.linalg.norm(nrm, axis=1)[:, None]) * 0.0075
        def draw(c, w, h):
            c.fill_style = col
            c.fill_rect(0, 0, w, h)
            c.fill_style = "#2a5fd0" if col == "#f0f0ee" else "#1a1a1a"
            c.font = "bold 10px Arial"
            c.fill_text("GitHub", 1, 40)
        # upstream repeats the print every third step of the curve parameter, not of its length
        tile, s = np.asarray(canvas_tex(32, 64, draw).image().convert("RGB")), (np.arange(1280) + 0.5) / 1280
        v = np.interp(s * c_.length, c_.s, np.linspace(0, 10, len(c_.s)))
        mat = phys(f"lanyard-{col}", map=image_tex(Image.fromarray(tile[((1 - v % 1) * 63.99).astype(int)[::-1]])), roughness=0.75, fit=True, side=2)
        lan.add(grid_from_points(1, 30, np.stack([P - side, P + side], 1).reshape(-1, 3)), mat)
        return P[-1]
    e1 = strap(0.515, "#f2c61c", 0.34, 0.01)
    strap(0.54, "#2f6fd0", 0.36, 0.005)
    e3 = strap(0.575, "#f0f0ee", 0.31, -0.01)
    strap(0.6, "#f2c61c", 0.3, -0.015)

    def badge(at, label, bg, fg):
        def draw(c, w, h):
            c.fill_style = bg
            c.fill_rect(0, 0, w, h)
            c.fill_style = fg
            c.font = "bold 40px Arial"
            c.fill_text(label, 14, 72)
            c.font = "12px Arial"
            c.fill_text("UNIVERSE", 14, 110)
        bm = phys("badge", map=canvas_tex(96, 128, draw), roughness=0.3, clearcoat=1, fit=True)
        lan.add(box(0.07, 0.095, 0.003), bm, M((at[0], at[1] - 0.045 - 0.0475, at[2] - 0.004 - (label == "GH") * 0.0003), (0, PI, 0)))
    badge(e1, "JS", "#f2c61c", "#222")
    badge(e3, "GH", "#f4f4f2", "#2a2a2a")
    ctx.attach_to_wall(2, lan.done())
    hang = Batch("hanging-cable")  # long black cable from the top shelf down past the cubby to the floor
    hang.add(tube([(0.93, 1.61, 2.62), (0.93, 1.6, 2.575), (0.935, 1.2, 2.57), (0.94, 0.8, 2.56), (0.93, 0.35, 2.55), (0.9, 0.02, 2.5), (0.86, 0.005, 2.42)], 0.0035, 6), K.cable)
    ctx.attach_to_wall(2, hang.done())

    # ============================================================== WEST unit
    # top shelf (1.79), east -> west: tissue box, PlanetScale cup, Syntax bottle, red/yellow carry canister with THE BOSS plate in front
    Yt = 1.79

    def cup_draw(c, w, h):
        c.fill_style = "#f6f5f2"
        c.fill_rect(0, 0, w, h)
        c.stroke_style = "#333"
        c.line_width = 2
        c.begin_path()
        c.arc(128, 52, 26, 0, 7)
        c.stroke()
        for k in range(3):
            c.begin_path()
            c.ellipse(128, 52, 18, 7, k * PI / 3, 0, 7)
            c.stroke()
        c.fill_style = "#222"
        c.font = "bold 16px Arial"
        c.text_align = "center"
        c.fill_text("PlanetScale", 128, 106)
    cup_p = Prop("planetscale-cup")
    # the wall shows the middle third of the picture: upstream's v counts the points of the profile
    wall = Image.fromarray(np.asarray(canvas_tex(256, 128, cup_draw).image().convert("RGB"))).crop((0, 43, 256, 85))
    a = np.linspace(0, 2 * PI, 33)
    cup_p.add(grid_from_points(32, 1, [(r * math.cos(q), y, -r * math.sin(q)) for r, y in ((0.036, 0), (0.047, 0.145)) for q in a]),
              phys("cupPaper", map=image_tex(wall), roughness=0.6, fit=True))
    cup_p.add(cyl(0.036, 0.036, 0.0005, 32), phys("cupBase", color="#f6f5f2", roughness=0.6))
    cup_p.add(lathe([(0.001, 0.145), (0.042, 0.145), (0.0475, 0.1465), (0.05, 0.151), (0.05, 0.156), (0.0483, 0.1615), (0.044, 0.1665), (0.037, 0.1705), (0.028, 0.172), (0.001, 0.172)], 32), phys("cupLid", color="#5b3fa8", roughness=0.35, clearcoat=0.5))
    put(cup_p, (-0.005, Yt, 2.66))
    bt = Prop("syntax-bottle")  # black wide-mouth bottle: body wrap = unrolled crop of photo 55, powder-coat shoulder, grey threaded lid + carry loop
    powder = phys("bottlePowder", color="#1e1f24", roughness=0.62, metalness=0.2, clearcoat=0.25, clearcoat_roughness=0.5)
    bt.add(cyl(0.046, 0.046, 0.165, 48), phys("bottleWrap", map=tex("syntax-bottle.jpg"), roughness=0.6, metalness=0.2, clearcoat=0.25, clearcoat_roughness=0.5, fit=True), M((0, 0.006, 0)))
    bt.add(lathe([(0.001, 0), (0.042, 0), (0.046, 0.003), (0.046, 0.0065)], 48), powder)
    bt.add(lathe([(0.046, 0.171), (0.045, 0.179), (0.039, 0.188), (0.031, 0.194), (0.029, 0.197)], 48), powder)
    lid = phys("bottleLid", color="#3a3b40", roughness=0.45, clearcoat=0.3)
    thread = [(0.0275 + 0.0008 * math.cos(k * PI / 4), 0.197 + k * 0.0045 / 4) for k in range(33)]
    bt.add(lathe([(0.001, 0.197)] + thread + [(0.028, 0.236), (0.024, 0.242), (0.001, 0.243)], 40), lid)
    loop = [(0.012, -0.008), (0.02, -0.008), (0.022, -0.006), (0.022, 0.006), (0.02, 0.008), (0.012, 0.008), (0.01, 0.006), (0.01, -0.006), (0.012, -0.008)]
    bt.add(lathe(loop, 28, PI / 2, PI), lid, M((0, 0.24, 0), (PI / 2, 0, 0)))
    put(bt, (-0.105, Yt, 2.69), -0.5)
    can = Prop("carry-canister")
    can.add(cyl(0.04, 0.04, 0.03, 24), phys("canRed", color="#c7322a", roughness=0.4))
    can.add(cyl(0.038, 0.038, 0.09, 24), phys("canYellow", color="#f2c030", roughness=0.5), M((0, 0.03, 0)))
    can_band = phys("canRedBand", color="#c7322a", roughness=0.4)
    for k in range(3):
        can.add(cyl(0.039, 0.039, 0.008, 24), can_band, M((0, 0.045 + k * 0.025, 0)))
    can.add(cyl(0.041, 0.041, 0.025, 24), phys("canRed2", color="#c7322a", roughness=0.4), M((0, 0.12, 0)))
    can.add(tube([(-0.035, 0.14, 0), (-0.02, 0.2, 0), (0.03, 0.22, 0), (0.05, 0.16, 0), (0.042, 0.06, 0)], 0.004, 6), K.white_gloss)
    put(can, (-0.215, Yt, 2.69), 0.3)
    bs = Prop("the-boss-plate")
    bs.add(planar_xy(extruded(rrect(0.13, 0.065, 0.007), 0.003, 0.0012), 0.13, 0.065, flip_u=True),
           phys("bossPlate", map=tex("boss.jpg"), roughness=0.3, metalness=0.35, clearcoat=0.6, clearcoat_roughness=0.15, fit=True), M((0, 0.0325, -0.0015)))
    put(bs, (-0.2, Yt, 2.625), 0, (-0.35, -0.5, 0))

    kl = Prop("tissue-box")
    Batch.add(kl, box(0.085, 0.2, 0.1), phys("tissueBox", color="#e9e4f0", roughness=0.6))  # upstream's UVs in metres reach only a plain corner of the picture
    put(kl, (0.03, Yt, 2.8))

    # middle shelf (1.51): aluminium laptop stand (scaled 1.12), bucket hat, novelty teeth, small black boxes
    Ym = 1.51
    k_ = 1.12
    ls = Prop("laptop-stand")
    ls.add(rbox(0.25, 0.006, 0.12, 0.012), K.brushed_alu, M((0, 0, -0.03 * k_), (0, 0, 0), k_))
    ls.add(rbox(0.12, 0.006, 0.2, 0.01), K.brushed_alu, M((0, 0.06 * k_, 0.02 * k_), (-0.6, 0, 0), k_))
    ls.add(rbox(0.26, 0.006, 0.24, 0.02), K.brushed_alu, M((0, 0.12 * k_, 0), (0.3, 0, 0), k_))
    for s in (-1, 1):
        ls.add(rbox(0.03, 0.006, 0.03, 0.01), phys("standPad", color="#d8c8b0", roughness=0.8), M((s * 0.11 * k_, 0.13 * k_, -0.1 * k_), (0.3, 0, 0), k_))
    put(ls, (-0.2, Ym, 2.80))
    hat = Prop("bucket-hat")
    felt = phys("hatFabric", color="#384866", roughness=0.95, sheen=0.6, sheen_color="#8090b0", sheen_roughness=1)
    hat.add(lathe(soft([(0.001, 0.075), (0.06, 0.07), (0.075, 0.03), (0.1, 0.004), (0.12, 0.0), (0.118, 0.008), (0.098, 0.012), (0.07, 0.04), (0.058, 0.074), (0.001, 0.08)], 0.2), 28), felt)
    put(hat, (-0.02, Ym, 2.70), 0, (0.25, 0, 0.25))
    te = Prop("novelty-teeth")
    for rr, tr, dy, nm, col, rg in ((0.03, 0.012, 0, "gums", "#d86a6a", 0.4), (0.03, 0.009, 0.008, "teeth", "#f4efe0", 0.3)):
        ring = bd.Solid.make_torus(1000 * rr, 1000 * tr)  # full ring, cut to a half-ring below
        half = ring & bd.Pos(-500, 0, -500) * bd.Solid.make_box(1000, 1000, 1000)
        te.add(bd.scale(half, by=(1.2, 1, 0.6 if nm == "gums" else 0.7)), phys(nm, color=col, roughness=rg), M((0, dy, 0)))
    put(te, (-0.08, Ym + 0.01, 2.67), -0.4)
    sbx = Prop("small-black-box")
    sbx.add(rbox(0.07, 0.04, 0.05, 0.004), K.black_matte)
    put(sbx, (-0.11, Ym, 2.66), -0.1)

    # lower shelf (1.13): leather horse figurine, jar of blue pellets, acrylic box
    horse_mat = textured("#7e3c1c", "leather", 6, roughness=0.42, clearcoat=0.7, clearcoat_roughness=0.3, name="horseLeather")
    # photos 54/57/60: a ~0.3 m tall stitched-leather horse standing square, head held high facing the room
    # (turned toward +x), black saddle + girth. Local +x = forward, built from elliptical lofts.
    hs = Prop("leather-horse")
    dark = phys("horseDark", color="#2a1a12", roughness=0.6, clearcoat=0.3)
    saddle = phys("saddle", color="#141110", roughness=0.45, clearcoat=0.6, clearcoat_roughness=0.3)
    # barrel: rump -> chest, with the back dipping behind the withers
    hs.add(loft([(-0.132, 0.178, 0), (-0.118, 0.18, 0), (-0.088, 0.178, 0), (-0.04, 0.17, 0), (0.01, 0.169, 0), (0.055, 0.174, 0), (0.09, 0.172, 0), (0.114, 0.16, 0), (0.124, 0.148, 0)],
                [0.004, 0.042, 0.053, 0.053, 0.051, 0.05, 0.048, 0.034, 0.004], [0.004, 0.05, 0.064, 0.062, 0.061, 0.063, 0.06, 0.045, 0.004], 16, 28), horse_mat)
    # neck rising steeply from the chest to the poll, crest on top
    hs.add(loft([(0.07, 0.19, 0), (0.09, 0.23, 0), (0.108, 0.268, 0), (0.12, 0.292, 0)], [0.037, 0.031, 0.026, 0.022], [0.052, 0.042, 0.032, 0.026], 14, 12), horse_mat)
    hs.add(loft([(0.05, 0.22, 0), (0.074, 0.258, 0), (0.096, 0.29, 0), (0.11, 0.307, 0)], [0.004, 0.009, 0.008, 0.003], [0.004, 0.012, 0.01, 0.003], 8, 10), dark)  # mane
    # head: poll -> muzzle, angled down-forward
    hs.add(loft([(0.108, 0.304, 0), (0.128, 0.302, 0), (0.155, 0.283, 0), (0.178, 0.26, 0), (0.19, 0.248, 0), (0.194, 0.243, 0)],
                [0.023, 0.027, 0.022, 0.019, 0.018, 0.009], [0.028, 0.03, 0.025, 0.022, 0.02, 0.01], 14, 16), horse_mat)
    ear = bd.Solid.make_cone(7.5, 0, 30)
    for zs in (-1, 1):
        hs.add(ear, horse_mat, M((0.114, 0.325, zs * 0.013), (zs * 0.25, 0, -0.2)))  # ears, eyes, nostrils
        hs.add(sphere(0.006, (0, 0, 0), None), dark, M((0.142, 0.297, zs * 0.0245)))
        hs.add(sphere(0.0035, (0, 0, 0), None, (1, 0.6, 0.8)), dark, M((0.197, 0.244, zs * 0.009)))

    def leg(x, z, hind):  # shoulder/hip -> knee/hock -> fetlock -> hoof (hocks bend back, knees straight)
        if hind:
            pts = [(x + 0.012, 0.145, z), (x - 0.004, 0.108, z), (x - 0.02, 0.078, z), (x - 0.012, 0.042, z), (x - 0.006, 0.013, z), (x - 0.002, 0.0, z)]
            rr = [0.026, 0.02, 0.0135, 0.0098, 0.0108, 0.0112]
        else:
            pts = [(x, 0.142, z), (x + 0.003, 0.105, z), (x + 0.004, 0.075, z), (x + 0.003, 0.038, z), (x + 0.005, 0.013, z), (x + 0.008, 0.0, z)]
            rr = [0.022, 0.016, 0.0125, 0.0098, 0.0105, 0.0112]
        hs.add(loft(pts, rr, [v * (1.25 if i < 2 else 1) for i, v in enumerate(rr)], 10, 14, (1, 0, 0)), horse_mat)
        hs.add(cyl(0.0108, 0.0115, 0.013, 12), dark, M((pts[5][0], 0, z)))
    for zs in (-1, 1):
        leg(0.085, zs * 0.022, False)
        leg(-0.09, zs * 0.024, True)
    hs.add(loft([(-0.132, 0.19, 0), (-0.147, 0.165, 0), (-0.152, 0.12, 0), (-0.148, 0.08, 0)], [0.008, 0.01, 0.012, 0.004], [0.006, 0.008, 0.01, 0.003], 8, 10, (1, 0, 0)), dark)  # tail tassel
    # saddle: a black leather shell hugging the back (loft slightly proud of the barrel, top half only) + girth
    sad = []
    for q in loft_rings([(-0.035, 0.172, 0), (-0.01, 0.17, 0), (0.02, 0.17, 0), (0.045, 0.174, 0)], [0.055, 0.056, 0.055, 0.053], [0.066, 0.065, 0.065, 0.066], 64, 10):
        q = np.roll(q[:-1], 16, 0)  # upstream flattens the part under the belly line; it is inside the barrel
        y, k = q[:, 1], int(np.argmax(q[:, 1]))
        ends = [np.array([np.interp(0.164, y[o], q[o, j]) for j in range(3)]) for o in (np.arange(0, k + 1), np.arange(len(q) - 1, k - 1, -1))]
        q = np.vstack([ends[0], q[y > 0.1645], ends[1]])
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        sad.append(np.array([np.interp(np.linspace(0, s[-1], 17), s, q[:, k]) for k in range(3)]).T)
    hs.add(skin(sad), saddle)
    gi = bd.scale(bd.Rot(Y=90) * bd.Solid.make_torus(1000 * 0.058, 1000 * 0.004), by=(1, 0.92, 1.1))
    hs.add(gi, saddle, M((0.005, 0.17, 0)))
    hs.add(sphere(0.011, (0, 0, 0), None, (1.4, 0.8, 1)), saddle, M((0.05, 0.237, 0)))  # pommel
    put(hs, (-0.2, 1.13, 2.66), 0.3)

    jar = Prop("jar-blue-pellets")
    jar.add(cyl(0.045, 0.045, 0.13, 28, True), K.glass)
    jar.add(cyl(0.047, 0.047, 0.035, 28), K.brushed_alu, M((0, 0.13, 0)))
    pel = bd.Solid.make_box(10, 10, 10, bd.Plane((-5, -5, -5)))
    pel_m = phys("pellets", color="#9cc4e4", roughness=0.6)
    for k in range(90):
        rot = (rand(0, 3), rand(0, 3), 0)
        jar.add(pel, pel_m, M((rand(-0.035, 0.035), 0.006 + (k // 11) * 0.011, rand(-0.035, 0.035)), rot))
    put(jar, (-0.43, 1.13, 2.75))
    ac = Prop("acrylic-box")
    ac.add(box(0.1, 0.16, 0.1), K.glass)
    ac.add(box(0.08, 0.08, 0.08), phys("acrylicFill", color="#4a6aa8", roughness=0.5), M((0, 0.004, 0)))
    put(ac, (0.035, 1.13, 2.78))

    # counter (0.85): small keyboard, grey gadget, black cube, dev board with a cable
    Yc = 0.85
    kb = Prop("mini-keyboard")
    kb.add(rbox(0.28, 0.02, 0.1, 0.005), K.black_matte)
    keycap = phys("keycap", color="#2a2a2e", roughness=0.5)
    kc = extruded(rrect(0.018, 0.018, 0.002), 0.008)  # rounded as upstream, but for the rim that stands on the board
    kc = kc.fillet(2, [e for e in kc.edges() if abs(e.center().Y + 8) < 1e-3])
    for r in range(4):
        for q in range(12):
            kb.add(kc, keycap, M((-0.12 + q * 0.022, 0.02, -0.034 + r * 0.022), (-PI / 2, 0, 0)))
    put(kb, (-0.2, Yc, 2.76))
    gg = Prop("grey-gadget")
    gg.add(rbox(0.1, 0.03, 0.08, 0.006), phys("greyGadget", color="#9aa0aa", roughness=0.4, metalness=0.3))
    put(gg, (-0.06, Yc, 2.60), 0.2)
    cu = Prop("black-cube")
    cu.add(rbox(0.06, 0.05, 0.06, 0.005), K.black_matte)
    put(cu, (0.0, Yc, 2.85))
    dv = Prop("dev-board")
    dv.add(box(0.085, 0.004, 0.055), phys("pcb", color="#1d6a3a", roughness=0.5))
    for k in range(6):
        dv.add(box(0.01, 0.006, 0.01), K.black_matte, M((-0.03 + k * 0.012, 0.004, 0.015)))
    dv.add(box(0.02, 0.008, 0.012), K.steel, M((0.035, 0.004, -0.02)))
    put(dv, (-0.35, Yc, 2.62), 0.3)

    return None
