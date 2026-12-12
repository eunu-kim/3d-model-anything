"""Wing floor clutter: stainless step-can with a black lid, white lidded bin, the three drink flats
(Dr Pepper Zero + Pepsi Zero 32-packs with torn shrink wrap, Kirkland water 40-pack), DeWalt TSTAK
organizer, navy nylon bag, open parts box, yellow extension cord lying in a figure-eight, the black +
lime cable coils, tape, charger, rags. Packaging + organizer lid are rectified crops of photos 1 and 103;
the cord path is traced from photo 104 and projected onto the floor with that photo's camera.
"""
import functools
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad.materials import image_tex, mulberry32, pbr as make_pbr, tex as rm_tex

from ._lounge_geo import Batch, cyl, lathe, extruded, grid_geo, lathe, mat4, rbox, rod, thick_surface, tube
from ._wingfloor_lib import canvas_tex, pbr, tex

T = "/textures/office-v2/"


@functools.cache
def _std(color, roughness, metalness, extra):
    extra = dict(extra)
    return make_pbr(f"{color}-{roughness}-{metalness}-" + "-".join(f"{k}{v}" for k, v in sorted(extra.items())), color=color, roughness=roughness,
                    metalness=metalness, fit=True, **extra)


def std(color, roughness=0.6, metalness=0, **extra):
    """One material object per finish."""
    return _std(color, roughness, metalness, tuple(sorted(extra.items())))


def v3(*a):
    return np.array(a, float)


def unit(v):
    return v / np.linalg.norm(v)


def at(*p):
    return mat4(p)


def plane_face(w, h):
    """PlaneGeometry: facing room +z, u along +x, v along +y."""
    return bd.Face.make_rect(w * 1000, h * 1000, bd.Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))


def profile_face(pts, arcs=()):
    """Face of the room x/y plane through points (metres); arcs = {index: mid point} turns the edge from that point into an arc."""
    P = lambda p: (1000 * p[0], 0, 1000 * p[1])
    edges = []
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        edges.append(bd.Edge.make_three_point_arc(P(a), P(arcs[i]), P(b)) if i in arcs else bd.Edge.make_line(P(a), P(b)))
    return bd.Face(bd.Wire(edges))


def thin(profile, t, seg=64):
    """Thin lathe wall of thickness t (metres) inside an open (radius, y) profile: upstream's open surface, with a real wall."""
    P = np.array(profile, float)
    d = np.gradient(P, axis=0)
    n = np.c_[d[:, 1], -d[:, 0]] / np.hypot(*d.T)[:, None]
    ring = [(max(r, 0.0015), y) for r, y in list(map(tuple, P)) + list(map(tuple, (P - n * t)[::-1]))]
    return lathe(ring + [ring[0]], seg)


def rumple(x, z, amp, seed, freq=18):
    """Height of the rumple of cloth and bags on the floor at (x, z)."""
    r = mulberry32(seed)
    ph = [r() * 6, r() * 6, r() * 6, r() * 6]
    n = (np.sin(x * freq + ph[0]) * np.cos(z * freq * 0.8 + ph[1]) + 0.5 * np.sin(x * freq * 2.3 - z * freq * 1.7 + ph[2])
         + 0.3 * np.sin(z * freq * 3.1 + ph[3]))
    return amp * n


def torn_flap(w, h, seed, curl):
    """A jagged torn flap of shrink wrap: a thin curled sheet."""
    r = mulberry32(seed)
    n = 7
    top = [h * (0.55 + 0.45 * r()) for _ in range(n + 1)][::-1]  # drawn from x = w down to 0
    R = h / max(curl, 0.01)

    def f(u, v):
        x = u * w
        y = v * np.interp(x, np.arange(n + 1) / n * w, top)
        a = y / h * curl
        return v3(x, math.sin(a) * R, (1 - math.cos(a)) * R)

    return grid_geo(14, 4, f)


@functools.cache
def _cardboard():
    card = pbr("wingfloor-cardboard", (2, 2))
    return make_pbr("cardboard", color="#d8b98f", **card, roughness=0.9)


def build(ctx):
    parts = []
    black = std("#0d0e10", 0.35, 0, clearcoat=0.4)
    white = std("#f3f2ee", 0.45, 0, clearcoat=0.2)
    cardboard = _cardboard()
    nylon_tex = tex(T + "wingfloor-nylon_diff.jpg", repeat=3 / 0.38)
    nylon_nor = tex(T + "wingfloor-nylon_nor.jpg", repeat=3 / 0.38)
    pepsi_top, pepsi_side, dp_top, dp_side, kirk_side, dewalt_lid = (tex(f"{T}wingfloor-{n}.jpg") for n in
                                                                    ("pepsi-top", "pepsi-side", "drpepper-top", "drpepper-side", "kirkland-side", "dewalt-lid"))

    # ===================================================================================== trash can
    b = Batch("trash-can")
    H, R = 0.6, 0.152
    steel = make_pbr("steel-can", color="#cfd3d7", metalness=0.65, roughness=0.36, normal_scale=0.45,
                     map=rm_tex(T + "wingfloor-steel_diff.jpg", (5, 1.05), 90), normal_map=rm_tex(T + "wingfloor-steel_nor.jpg", (5, 1.05), 90),
                     roughness_map=rm_tex(T + "wingfloor-steel_rough.jpg", (5, 1.05), 90))
    b.add(thin([(0.0, 0.012), (R - 0.006, 0.012), (R - 0.001, 0.02), (R, 0.05), (R, H - 0.01), (R - 0.003, H)], 0.0015), steel)
    # black plastic base ring
    b.add(lathe([(R - 0.01, 0), (R + 0.004, 0.002), (R + 0.005, 0.02), (R - 0.002, 0.026), (R - 0.012, 0.026), (R - 0.01, 0)], 64), black)
    # lid: collar + slightly domed top + front tab that hangs down over the steel
    lid = std("#141517", 0.42, 0, clearcoat=0.35, clearcoat_roughness=0.4)
    cap = [(R - 0.004, H - 0.012), (R + 0.006, H - 0.008), (R + 0.008, H + 0.03), (R + 0.004, H + 0.045), (R - 0.01, H + 0.058), (0.09, H + 0.066)]
    ring = cap[:6] + [(0.09, H - 0.012)]
    b.add(lathe(ring + [ring[0]], 64), lid)
    b.add(cyl(0.09, 0.09, 0.078, 48), lid, at(0, H + 0.027, 0))  # flat top: a profile ending on the axis would dome and catch a highlight
    # front tab (local +z = front)
    tab = profile_face([(-0.065, 0), (0.065, 0), (0.052, -0.085), (-0.052, -0.085)], arcs={2: (0, -0.0925)})
    b.add(soft_extrude(tab, 0.012, 0.0025), lid, at(0, H + 0.03, R - 0.002))
    b.add(rbox(0.035, 0.016, 0.006, 0.002), std("#26282b", 0.3), at(0, H + 0.035, R + 0.018))
    # red plastic bag caught under the lid at the back-right
    b.add(bd.Sphere(50), std("#d81e1e", 0.25, 0, clearcoat=0.8, opacity=0.92), mat4((0.1, H - 0.02, -0.12), scale=(1.0, 1.3, 0.6)))
    parts.append(b.done((-0.86, 0, -0.565), 2.36))  # tab (local +z) faces the room, north-east

    # ===================================================================================== white lidded bin
    b = Batch("white-bin")
    bin_white = std("#efeee9", 0.5, 0, clearcoat=0.15)
    w0, w1 = 0.262, 0.36
    ring = lambda k, z: (bd.Plane((0, 0, z)) * bd.RectangleRounded(w0 * 1000 * k, w1 * 1000 * k, 18 * k)).wire()
    body = bd.Solid.make_loft([ring(0.94, 0), ring(1.0, 500)], ruled=True)  # tapers toward the floor
    body = body.fillet(16, [e for e in body.edges() if e.geom_type != bd.GeomType.LINE or abs(e.center().Z - 250) > 249])
    b.add(body, bin_white)
    b.rounded(bin_white, [0.292, 0.03, 0.392], 0.01, [0, 0.515, 0])
    b.rounded(bin_white, [0.24, 0.012, 0.3], 0.008, [0, 0.532, 0.01])  # raised panel
    b.box(std("#d9d9d4", 0.6), [0.2, 0.004, 0.018], [0, 0.528, -0.17])  # hinge line

    def label_draw(c, w, h):
        c.fill_style = "#f6f6f3"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#e8492f"
        c.fill_rect(14, 14, 80, 36)
        c.fill_style = "#fff"
        c.font = "bold 26px Arial"
        c.fill_text("tuya", 22, 42)
        c.fill_style = "#9a9a9a"
        for k in range(5):
            c.fill_rect(16, 80 + k * 20, 120 + (k % 2) * 60, 5)

    b.add(plane_face(0.1, 0.078), make_pbr("bin-label", map=canvas_tex(256, 200, label_draw), roughness=0.6, fit=True),
          mat4((0.04, 0.5385, 0.07), (0, math.pi, 0)) @ mat4(rot=(-math.pi / 2, 0, 0)))
    parts.append(b.done((-1.33, 0, -0.95), -0.6))

    # ===================================================================================== drink flats
    def wrap_mat(map_, color="#ffffff", **extra):
        return make_pbr(f"wrap-{color}-{id(map_)}", color=color, map=map_, roughness=0.18, clearcoat=1, clearcoat_roughness=0.08, fit=True, **extra)

    def flat(name, top, side, plain, can_body, pos, rot_y, seed):
        """32 cans lying in 2 layers (8 across x 2 deep); shrink-wrapped block with can bumps, torn open at +x"""
        b = Batch(name)
        L, Hh, D, cr = 0.53, 0.132, 0.245, 0.033
        torn = 0.13  # last ~2 can columns exposed
        Lw = L - torn
        # shrink-wrapped block: its top dips between the cans
        # upstream pulls the outer 12 mm shell of the box into ~1 mm: the wrap reads as a sharp-edged block about 11 mm smaller all round
        s = 0.011
        xs = np.linspace(s, Lw - s, 37)
        dip = 0.006 * (1 - np.sin(np.pi * (xs % (2 * cr)) / (2 * cr)))
        top_z = [1000 * (Hh - 2 * s - d) for d in dip]
        spline = bd.Edge.make_spline([(1000 * (x - s), 0, z) for x, z in zip(xs, top_z)])
        wire = bd.Wire([spline, bd.Edge.make_line((1000 * (Lw - 2 * s), 0, top_z[-1]), (1000 * (Lw - 2 * s), 0, 0)),
                        bd.Edge.make_line((1000 * (Lw - 2 * s), 0, 0), (0, 0, 0)), bd.Edge.make_line((0, 0, 0), (0, 0, top_z[0]))])
        block = bd.Solid.extrude(bd.Face(wire), bd.Vector(0, -(D - 2 * s) * 1000, 0))
        block = block if block.volume > 0 else bd.Solid(bd.Shell([-f for f in block.faces()]))
        plain_mat = make_pbr(f"wrap-plain-{plain}", color=plain, roughness=0.18, clearcoat=1, clearcoat_roughness=0.08, fit=True)
        b.add(block, plain_mat, at(-L / 2 + s, s, -D / 2 + s), paint={"top": wrap_mat(top), "front": wrap_mat(side), "back": wrap_mat(side)}, name="block")
        # cardboard tray under the whole flat (shows at the torn end)
        for lo, hi in (([-L / 2, 0, -D / 2 - 0.002], [L / 2, 0.004, D / 2 + 0.002]), ([L / 2 - 0.003, 0, -D / 2], [L / 2, 0.045, D / 2]),
                       ([Lw / 2 - torn / 2, 0, D / 2 - 0.003], [L / 2, 0.04, D / 2 + 0.001])):
            b.span(cardboard, lo, hi)

        # exposed cans at the torn end (photo 103): only the outer column shows through the tear, printed
        # metallic bodies (not solid black) sitting just inside the wrap line, silver lids facing +-z
        def can_draw(c, w, h):
            c.fill_style = can_body
            c.fill_rect(0, 0, w, h)
            c.fill_style = "rgba(235,238,242,0.85)"
            c.fill_rect(0, h * 0.12, w, h * 0.07)
            c.fill_rect(0, h * 0.81, w, h * 0.07)
            c.fill_style = "rgba(200,205,212,0.55)"
            for k in range(5):
                c.fill_rect(k * 27 + 4, h * 0.34, 14, h * 0.3)

        can_mat = std("#ffffff", 0.32, 0.55, map=canvas_tex(128, 64, can_draw), clearcoat=0.5, clearcoat_roughness=0.2)
        alu = std("#d4d8dd", 0.28, 1)
        for i in range(2):
            for layer in range(2):
                cx, zc, cy = L / 2 - cr - 0.006, (-D / 4 if i == 0 else D / 4), cr + layer * 2 * cr + 0.004
                rr = mulberry32(seed + i * 7 + layer)
                if layer == 1 and (i == 0 or rr() < 0.7):  # the top layer is mostly gone at the tear
                    continue
                b.cyl(can_mat, cr - 0.0015, 0.112, [cx, cy, zc], "z", 20)
                b.cyl(alu, cr - 0.005, 0.003, [cx, cy, zc + 0.0575], "z", 20)
                b.cyl(alu, cr - 0.005, 0.003, [cx, cy, zc - 0.0575], "z", 20)
        # ragged flaps of wrap peeled back from the tear
        img = side.image()  # three maps its shape by metres: a flap shows the picture's lower-left corner
        flap_mat = wrap_mat(image_tex(img.crop((0, round(img.height * 0.88), round(img.width * 0.14), img.height))), side=2)
        r = mulberry32(seed)
        for k in range(3):
            w_, h_, curl = 0.08 + r() * 0.06, 0.07 + r() * 0.05, 1.2 + r()
            ang, ty = math.pi / 2 + (r() - 0.5) * 0.5, 0.02 + r() * 0.08
            b.add(torn_flap(w_, h_, seed + k, curl), flap_mat, mat4((Lw / 2 - torn / 2 + 0.005, ty, -D / 2 + 0.03 + k * 0.08), (0, ang, 0)), name="flaps")
        return b.done(pos, rot_y)

    # textures: top crop reads with the tear at +u; rotate the Pepsi one (upside-down text in the photo)
    parts.append(flat("pepsi-flat", pepsi_top, pepsi_side, "#0b0c10", "#3a4150", (-1.5, 0, -1.72), 2.09, 11))
    parts.append(flat("drpepper-flat", dp_top, dp_side, "#6d0f1b", "#5a1c26", (-1.86, 0, -1.46), 1.26, 23))

    # Kirkland water: 5 x 8 bottles in shrink wrap on a card tray
    b = Batch("kirkland-water")
    L, D, bh = 0.53, 0.335, 0.205
    bottle = lathe([(0.026, 0.002), (0.031, 0.012), (0.032, 0.04), (0.03, 0.05), (0.032, 0.06), (0.032, 0.12), (0.03, 0.13), (0.032, 0.14), (0.03, 0.16),
                    (0.018, 0.185), (0.013, 0.192), (0.013, 0.2)], 12)
    water = std("#9aa9b3", 0.12, 0, opacity=0.38, clearcoat=1)
    cap_mat, label_mat = std("#b9bec4", 0.55), std("#c9d2dc", 0.45)  # Kirkland caps are a soft off-white; under the crinkled wrap they read grey
    cap, band_ring = cyl(0.0138, 0.0138, 0.012, 10), cyl(0.0325, 0.0325, 0.045, 12, True)
    jr = mulberry32(41)
    for i in range(8):
        for j in range(5):
            # bottles settle unevenly in the wrap: small jitter + tilt so the caps don't read as a grid
            x, z = (i - 3.5) * 0.065 + (jr() - 0.5) * 0.006, (j - 2) * 0.066 + (jr() - 0.5) * 0.006
            tx, tz = (jr() - 0.5) * 0.08, (jr() - 0.5) * 0.08
            b.add(bottle, water, mat4((x, 0.004, z), (tx, 0, tz), order="ZXY"))
            b.add(cap, cap_mat, mat4((x - tz * 0.2, bh + 0.002 - jr() * 0.004, z + tx * 0.2), (tx, 0, tz), order="ZXY"))
            b.add(band_ring, label_mat, at(x, 0.095, z))
    # what the top view sees between the bottle shoulders: the dim interior of the pack
    b.box(std("#39414a", 0.8), [L - 0.01, 0.001, D - 0.01], [0, 0.1275, 0])
    b.span(cardboard, [-(L + 0.01) / 2, 0, -(D + 0.01) / 2], [(L + 0.01) / 2, 0.03, (D + 0.01) / 2])
    # shrink wrap: printed panels on the long sides (the photo crop), clear elsewhere
    clear_wrap = std("#c9d1d8", 0.15, 0, opacity=0.3, clearcoat=1, side=2)

    def crinkle_draw(c, w, h):
        c.fill_style = "rgb(128,128,255)"
        c.fill_rect(0, 0, w, h)
        r = mulberry32(77)
        for k in range(90):
            x, y, ln, a = r() * w, r() * h, 20 + r() * 70, r() * math.pi
            nx, ny = math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
            c.stroke_style = f"rgba({128 + nx * 90},{128 + ny * 90},230,0.6)"
            c.line_width = 1 + r() * 2.5
            c.begin_path()
            c.move_to(x, y)
            c.line_to(x + math.cos(a) * ln, y + math.sin(a) * ln)
            c.stroke()

    crinkle = canvas_tex(256, 256, crinkle_draw).repeated((2 / 0.55, 1.3 / 0.35))
    printed = std("#ffffff", 0.2, 0, map=kirk_side, clearcoat=1, opacity=0.93)
    b.add(rbox(L + 0.012, bh + 0.02, D + 0.012, 0.012), clear_wrap, at(0, (bh + 0.02) / 2, 0), paint={"front": printed, "back": printed})
    # the film over the top (photo 103): a soft sheet draped over the 40 caps (domes at each bottle,
    # sagging between), mostly printed film at low contrast so it reads grey-white and lumpy, not a cap grid

    def film(u, v):
        x, z = (u - 0.5) * (L + 0.01), (v - 0.5) * (D + 0.01)
        gx, gz = (x / 0.065 + 3.5) - round(x / 0.065 + 3.5), (z / 0.066 + 2) - round(z / 0.066 + 2)
        dome = max(0.0, 1 - math.hypot(gx * 0.065, gz * 0.066) / 0.03)
        edge = min(1, (L / 2 + 0.005 - abs(x)) / 0.03, (D / 2 + 0.005 - abs(z)) / 0.03)
        return v3(x, bh + 0.016 + (0.009 * dome * dome + 0.004 * math.sin(x * 60 + z * 23) * math.sin(z * 47)) * max(0, edge) - 0.012 * (1 - max(0, edge)), z)

    film_mat = make_pbr("film", color="#a4aab0", map=kirk_side.repeated((1.6, 1.4)), roughness=0.25, clearcoat=1, clearcoat_roughness=0.12, opacity=0.72,
                        normal_map=crinkle, normal_scale=0.7, fit=True, side=2)
    b.add(grid_geo(48, 30, film), film_mat, name="film")
    # the printed film wraps ~3 cm over the top along both long edges (photo 103)
    img = kirk_side.image()
    crop = image_tex(img.crop((0, round(img.height * 0.02), img.width, round(img.height * 0.1))))
    band = make_pbr("film-band", color="#dcdcd8", map=crop, roughness=0.25, clearcoat=1, opacity=0.9, fit=True, side=2)
    for sz in (-1, 1):
        b.add(plane_face(L - 0.004, 0.03), band, mat4((0, bh + 0.0205, sz * (D / 2 - 0.013)), (-math.pi / 2, 0, 0)), name="band")
    parts.append(b.done((-2.4, 0, -1.22), 1.88))

    # ===================================================================================== DeWalt TSTAK organizer
    b = Batch("dewalt-organizer")
    W, D = 0.44, 0.33
    yellow = std("#f5b914", 0.4, 0, clearcoat=0.3)
    b.rounded(black, [W, 0.075, D], 0.012, [0, 0.0375, 0])
    b.rounded(yellow, [W + 0.006, 0.022, D + 0.006], 0.006, [0, 0.055, 0])
    # yellow latch at the front + black handle
    b.rounded(std("#f5b914", 0.4), [0.07, 0.05, 0.02], 0.006, [0, 0.085, D / 2 + 0.008])
    b.rounded(black, [0.16, 0.022, 0.03], 0.008, [0, 0.13, -D / 2 + 0.03])
    lid_top = make_pbr("dewalt-lid", map=dewalt_lid, roughness=0.15, clearcoat=1, clearcoat_roughness=0.05, fit=True)
    lid_side = std("#c9cdd0", 0.15, 0, opacity=0.45, clearcoat=1)
    b.rounded(lid_side, [W, 0.045, D], 0.01, [0, 0.095, 0], paint={"top": lid_top})
    parts.append(b.done((-0.5, 0, -2.8), 0.03))  # lid corners projected from photo 1

    # ===================================================================================== navy nylon bag, slumped
    b = Batch("navy-bag")
    r = mulberry32(9)
    ph = [r() * 6, r() * 6, r() * 6]

    def bag(u, v):
        a, d = 2 * math.pi * u, 0.06 + 0.94 * v  # polar grid, centre hole capped below: the square-to-disk grid of upstream pinches its corners and a surface fit overshoots there
        rim = 1 + 0.12 * math.sin(a * 3 + ph[0]) + 0.07 * math.sin(a * 5 + ph[1])
        x, z = math.cos(a) * d * 0.19 * rim, math.sin(a) * d * 0.16 * rim
        hump = (max(0.0, 1 - d * d) + 4e-3) ** 0.55 - 4e-3 ** 0.55  # soft foot: a hard edge makes the surface fit overshoot
        crease = 0.012 * math.sin(x * 38 + z * 21 + ph[2]) + 0.008 * math.sin(z * 60 - x * 17) + 0.006 * math.sqrt(math.sin(x * 70 + 2) ** 2 + 0.05)
        return v3(x, 0.008 + hump * (0.085 + 0.02 * math.sin(a * 2 + 1)) + crease * hump, z)

    bag_mat = make_pbr("navy-nylon", color="#18224a", map=rm_tex(T + "wingfloor-nylon_diff.jpg", (3, 3)), normal_map=rm_tex(T + "wingfloor-nylon_nor.jpg", (3, 3)), fit=True, side=2, normal_scale=0.6, roughness=0.55, sheen=0.5, sheen_color="#5f74b8",
                       clearcoat=0.25, clearcoat_roughness=0.5)
    b.add(grid_geo(48, 20, bag), bag_mat)
    b.add(bd.Sphere(12), std("#1b254d", 0.55), mat4((0, bag(0, 0)[1] - 0.004, 0), scale=(1, 0.45, 1)))  # caps the 1 cm hole of the polar grid
    b.tube(std("#141824", 0.7), [v3(-0.12, 0.05, 0.05), v3(0.0, 0.07, 0.12), v3(0.14, 0.03, 0.18), v3(0.22, 0.006, 0.12)], 0.008)  # strap
    parts.append(b.done((-0.35, 0, -2.69), 0.3))

    # ===================================================================================== open parts box
    bx = Batch("parts-box")
    cw, ch, cd = 0.36, 0.22, 0.26
    t = 0.005
    bx.span(cardboard, [-cw / 2, 0, -cd / 2], [cw / 2, t, cd / 2])
    bx.span(cardboard, [-cw / 2, 0, -cd / 2], [cw / 2, ch, -cd / 2 + t])
    bx.span(cardboard, [-cw / 2, 0, cd / 2 - t], [cw / 2, ch, cd / 2])
    bx.span(cardboard, [-cw / 2, 0, -cd / 2], [-cw / 2 + t, ch, cd / 2])
    bx.span(cardboard, [cw / 2 - t, 0, -cd / 2], [cw / 2, ch, cd / 2])
    # open flaps
    bx.box(cardboard, [cw, t, 0.13], [0, ch + 0.045, cd / 2 + 0.05], 0, -1.0)
    bx.box(cardboard, [cw, t, 0.12], [0, ch + 0.05, -cd / 2 - 0.045], 0, 1.05)
    bx.box(cardboard, [0.12, t, cd], [cw / 2 + 0.05, ch + 0.03, 0], 0, 0, 1.25)
    # white 3D-printed tray leaning out, orange part, zip bags
    bx.rounded(white, [0.24, 0.02, 0.2], 0.006, [0.02, ch + 0.02, 0.01], 0, 0.35, 0.1)
    bx.rounded(white, [0.24, 0.07, 0.012], 0.004, [0.02, ch + 0.05, -0.085], 0, 0.35, 0.1)
    bx.box(std("#f06a1c", 0.4), [0.12, 0.08, 0.006], [0.14, ch - 0.02, cd / 2 + 0.01], 0, 0.3)
    zip_mat = std("#f1f4f6", 0.1, 0, opacity=0.45, clearcoat=1, side=2)
    bx.add(grid_geo(6, 6, lambda u, v: v3((u - 0.5) * 0.16, rumple((u - 0.5) * 0.16, (v - 0.5) * 0.2, 0.01, 4, 30), (v - 0.5) * 0.2)), zip_mat,
           mat4((-0.1, ch + 0.06, 0.02), (1.1, 0, 0)))
    parts.append(bx.done((-0.14, 0, -3.02), -0.2))

    # ===================================================================================== cords (traced from photo 104)
    cords = Batch("wing-cords")
    yellow_cord = std("#f3cf12", 0.35, 0, clearcoat=0.5)
    brass = std("#caa24a", 0.3, 1)
    pts = [(-0.41, -1.791), (-0.513, -1.938), (-0.597, -2.035), (-0.701, -2.147), (-0.784, -2.229), (-0.853, -2.308), (-0.892, -2.384), (-0.889, -2.444),
           (-0.848, -2.488), (-0.796, -2.484), (-0.766, -2.401), (-0.742, -2.271), (-0.722, -2.161), (-0.644, -2.196), (-0.572, -2.227), (-0.508, -2.205),
           (-0.484, -2.137), (-0.506, -2.064), (-0.566, -2.031), (-0.617, -2.044), (-0.663, -2.081), (-0.7, -2.106), (-0.726, -2.078), (-0.734, -2.056)]
    Rc = 0.0055
    P = [v3(x, Rc + (0.009 if i in (3, 12, 19) else 0), z) for i, (x, z) in enumerate(pts)]  # lift where the cord crosses itself
    cords.tube(yellow_cord, P, Rc)
    # molded plug ends
    for e, d, male in ((P[0], unit(P[0] - P[1]), True), (P[-1], unit(P[-1] - P[-2]), False)):
        cords.add(rod(v3(e[0] + d[0] * -0.005, 0.011, e[2] + d[2] * -0.005), v3(e[0] + d[0] * 0.045, 0.011, e[2] + d[2] * 0.045), 0.008, 0.011), yellow_cord)
        if male:
            frame = np.eye(4)
            frame[:3, 0], frame[:3, 1], frame[:3, 2] = unit(np.cross((0, 1, 0), d)), np.cross(d, unit(np.cross((0, 1, 0), d))), d
            for s in (-1, 1):
                side = v3(-d[2], 0, d[0]) * s * 0.004
                m = frame.copy()
                m[:3, 3] = (e[0] + d[0] * 0.053 + side[0], 0.011, e[2] + d[2] * 0.053 + side[2])
                cords.add(rbox(0.002, 0.006, 0.018, 0.0007), brass, m)
        else:
            cords.add(rod(v3(e[0] + d[0] * 0.043, 0.011, e[2] + d[2] * 0.043), v3(e[0] + d[0] * 0.053, 0.011, e[2] + d[2] * 0.053), 0.009), brass)

    # black cable coil (loose, slightly oval) with the lime-green coil lying on it
    def coil(m, cx, cz, rx, rz, turns, r, seed, y0):
        rr = mulberry32(seed)
        N = turns * 24
        pp = []
        for i in range(N + 1):
            a = i / 24 * math.pi * 2
            k = 1 + 0.06 * math.sin(a * 0.5 + rr()) + i / N * 0.3
            pp.append(v3(cx + math.cos(a) * rx * k, y0 + r + ((i * 7) % 3) * r * 0.8, cz + math.sin(a) * rz * k))
        # the turns lie on each other (the spacing is under a cable width): one tube per turn, as a single tube would cross itself
        for t in range(turns):
            seg = pp[t * 24:t * 24 + 26]
            try:
                cords.add(tube(seg, r, step=10), m)
            except ValueError:  # the zigzag in height bends tighter than the cable
                cords.add(tube([v3(p[0], y0 + 1.8 * r, p[2]) for p in seg], r, step=10), m)

    coil(std("#1b1c1e", 0.45), -0.44, -1.945, 0.11, 0.125, 3, 0.0038, 5, 0)
    coil(std("#b9f02c", 0.4, 0, clearcoat=0.3), -0.425, -1.935, 0.048, 0.062, 9, 0.0045, 6, 0.004)
    # XLR ends of the black cable
    cords.cyl(std("#2a2b2e", 0.35), 0.01, 0.06, [-0.345, 0.01, -1.86], "x", 12)
    cords.cyl(std("#c8ccd0", 0.3, 1), 0.009, 0.012, [-0.31, 0.01, -1.86], "x", 12)
    cords.tube(std("#f28a1e", 0.5), [v3(-0.588, 0.002, -2.314), v3(-0.53, 0.002, -2.23), v3(-0.466, 0.002, -2.142)], 0.0018)  # orange zip tie
    # gaffer tape roll
    tb = Batch("tape-roll")
    roll = bd.Solid.make_cylinder(30, 22, bd.Plane((0, 0, 0))) - bd.Solid.make_cylinder(20, 22, bd.Plane((0, 0, 0)))
    tb.add(roll, std("#1c1c1e", 0.8), paint={"top": std("#2a2a2c", 0.9)})
    tb.add(cyl(0.02, 0.02, 0.022, 20, True), cardboard, at(0, 0.011, 0))
    tape = tb.done((-0.288, 0, -1.801))
    parts.append(cords.done())
    parts.append(tape)
    # USB charger brick
    cb = Batch("charger")
    cb.rounded(std("#141416", 0.35), [0.04, 0.03, 0.04], 0.006, [0, 0.015, 0])
    for s in (-1, 1):
        cb.box(std("#bfc3c7", 0.3, 1), [0.003, 0.002, 0.018], [s * 0.007, 0.031, 0])
    parts.append(cb.done((-0.649, 0, -2.573), 0.5))

    # ===================================================================================== rags + bits
    rags = Batch("rags")

    def rag(m, x, z, sx, sz, rot, seed, amp=0.012):
        def f(u, v):
            px, pz = (u - 0.5) * sx, (v - 0.5) * sz
            return v3(px, max(0.003, rumple(px, pz, amp, seed, 28) + amp * 1.1), pz)
        rags.add(grid_geo(18, 14, f, uv="metric"), m, mat4((x, 0, z), (0, rot, 0)))

    micro = make_pbr("micro", color="#e3d62e", map=nylon_tex, roughness=0.95, sheen=1, sheen_color="#fff38a", sheen_roughness=0.8, side=2)
    towel = make_pbr("towel", color="#ebe6da", map=nylon_tex, roughness=0.98, sheen=1, sheen_color="#ffffff", sheen_roughness=0.9, side=2)
    rag(micro, -2.62, -0.86, 0.32, 0.22, 0.4, 1, 0.014)
    rag(towel, -1.52, -1.1, 0.2, 0.15, -0.3, 2, 0.026)
    rags.box(std("#2f6fd6", 0.55), [0.1, 0.003, 0.05], [-1.13, 0.0015, -1.1], 0.9)
    # white plastic bag behind the trash can
    bagb = bd.Sphere(70) & bd.Pos(0, 0, 0) * bd.Box(400, 400, 400, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    rags.add(bagb, std("#f2f2f0", 0.3, 0, opacity=0.9), mat4((-1.08, 0.05, -0.42), scale=(1.15, 0.8, 1.15)))
    parts.append(rags.done())

    return bd.Compound(label="wing-floor", children=parts)


def soft_extrude(face, depth, bevel):
    """extruded() with the rims rounded as far as the outline allows."""
    for k in (1, 0.5, 0.25, 0):
        try:
            return extruded(face, depth, bevel * k)
        except ValueError:
            pass
