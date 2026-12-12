"""Floor around the desk's east end and the walking pad under the desk's north side: walking pad, LEGO car, North Face
backpack, TRMNL box, Dell laptop box, clear bin with the Elgato prompter under its black hood, Surface Laptop,
open MacBook Pro, white Magic Keyboard, Skylight Calendar box, clear parts bags, blue cables.
"""
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad.materials import basic, image_tex

from ._hd_gear_util import M, gear_materials, physical, slab, standard, tex
from ._lounge_geo import Batch, CatmullRom, box_uv, cyl, grid_geo, mat4, rbox, rod
from ._wingfloor_lib import canvas_tex


def v3(*a):
    return np.array(a, float)


def plane_face(w, h):
    """PlaneGeometry: facing room +z, u along +x, v along +y."""
    return bd.Face.make_rect(w * 1000, h * 1000, bd.Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)))


def decal(b, mat, w, h, m):
    """Flat picture plane placed like three's PlaneGeometry under the matrix m."""
    b.add(plane_face(w, h), mat, m)


def soft_tube(b, mat, pts, r):
    """Tube along a path; a path that bends tighter than the radius is built as short rods with round joints."""
    try:
        return b.tube(mat, pts, r)
    except ValueError:
        curve = CatmullRom(pts)
        q = [curve.point_at(i / 16) for i in range(17)]
        for p0, p1 in zip(q, q[1:]):
            b.add(rod(p0, p1, r, r), mat)
        for p in q:
            b.add(bd.Sphere(r * 1000), mat, mat4(tuple(p)))

def small_tex(name, px, repeat):
    """A texture of the web assets cut down to px: the GLB holds each repeat as a tiled picture, so a smaller source keeps the file small."""
    return image_tex(tex(name).image().resize((px, px))).repeated(repeat)


def alpha_map(name, texture, **p):
    """A cut-out picture: alpha_test reaches the GLB as MASK; upstream is transparent too, so it also blends."""
    return standard(name, map=texture, opacity=0.999, alpha_test=0.3, **p)


# ------------------------------------------------------------------------------------------ pictures
def mac_keyboard_tex(space, key, rows=6):
    def draw(c, w, h):
        c.fill_style = space
        c.fill_rect(0, 0, w, h)
        kx0, kw, kh = 40, (w - 80) / 14.6, h * 0.62 / rows
        c.fill_style = key
        for r in range(rows):
            y = 30 + r * kh
            hh = kh * 0.55 if r == 0 else kh * 0.86
            x = kx0
            for k in range(14):
                ww = kw * 0.9
                if r == 5 and k == 5:
                    ww = kw * 4.8
                if r == 5 and 5 < k < 10:
                    continue
                c.begin_path()
                c.round_rect(x, y, ww, hh, 5)
                c.fill()
                x += ww + kw * 0.1
                if x > w - 60:
                    break
        c.fill_style = "rgba(255,255,255,0.06)"
        c.begin_path()
        c.round_rect(w * 0.3, h * 0.7, w * 0.4, h * 0.27, 12)
        c.fill()
        c.stroke_style = "rgba(0,0,0,0.25)"
        c.stroke()
    return canvas_tex(1024, 640, draw)


def js_sticker():
    def draw(c, w, h):
        c.fill_style = "#1a1a1a"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#e02b2b"
        c.fill_rect(8, 8, w - 16, h - 16)
        c.fill_style = "#ffffff"
        c.font = "900 58px Arial Black, Arial"
        c.text_align = "center"
        c.fill_text("JS", w / 2 + 4, h * 0.72)
    return canvas_tex(128, 128, draw)


def surface_lid_tex():
    def draw(c, w, h):
        c.fill_style = "#d4d6d8"
        c.fill_rect(0, 0, w, h)
        g = c.create_linear_gradient(0, 0, w, h)
        g.add_color_stop(0, "rgba(255,255,255,0.12)")
        g.add_color_stop(1, "rgba(0,0,0,0.08)")
        c.fill_style = g
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#7d8086"
        s = 20
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            c.fill_rect(w / 2 - s - 1 + dx * (s + 2), h / 2 - s - 1 + dy * (s + 2), s, s)
        c.save()
        c.translate(w * 0.13, h * 0.14)
        c.rotate(-0.05)
        c.fill_style = "#f4d116"
        c.fill_rect(-28, -28, 56, 56)
        c.fill_style = "#222"
        c.font = "900 28px Arial Black, Arial"
        c.text_align = "center"
        c.fill_text("JS", 4, 18)
        c.restore()
    return canvas_tex(512, 380, draw)


def dell_tex():
    def draw(c, w, h):
        c.clear_rect(0, 0, w, h)
        c.stroke_style = c.fill_style = "#2a2622"
        c.line_width = 5
        c.font = "700 44px Helvetica, Arial"
        c.text_align = "center"
        c.save()
        c.translate(w / 2, h * 0.75)
        c.fill_text("D", -54, 0)
        c.save()
        c.translate(-18, -16)
        c.rotate(-0.45)
        c.fill_text("E", 0, 16)
        c.restore()
        c.fill_text("L", 22, 0)
        c.fill_text("L", 50, 0)
        c.restore()
    return canvas_tex(512, 64, draw)


def trmnl_tex():
    def draw(c, w, h):
        c.fill_style = "#131315"
        c.fill_rect(0, 0, w, h)
        c.stroke_style = "rgba(255,255,255,0.14)"
        c.line_width = 2
        c.stroke_rect(w * 0.08, h * 0.12, w * 0.84, h * 0.76)
        c.fill_style = "#e9e9e9"
        c.font = "800 44px Helvetica, Arial"
        c.text_align = "center"
        c.save()
        c.translate(w * 0.72, h * 0.72)
        c.rotate(-0.55)
        c.fill_text("TRMNL", 0, 0)
        c.restore()
    return canvas_tex(512, 340, draw)


def north_face_logo():
    def draw(c, w, h):
        c.clear_rect(0, 0, w, h)
        c.fill_style = c.stroke_style = "#f2f2f2"
        c.line_width = 5
        for k in range(3):
            c.begin_path()
            c.arc(40, 90, 18 + k * 14, -math.pi / 2, 0)
            c.stroke()
        c.font = "bold 26px Helvetica, Arial"
        c.fill_text("THE", 100, 44)
        c.fill_text("NORTH", 100, 72)
        c.fill_text("FACE", 100, 100)
    return canvas_tex(256, 128, draw)


# ------------------------------------------------------------------------------------------ walking pad
def walking_pad(G):
    b = Batch("walking-pad")
    L, W, H = 1.25, 0.58, 0.052
    shell = physical("padShell", color="#141313", roughness=0.62, clearcoat=0.1, clearcoat_roughness=0.6)
    belt = standard("padBelt", color="#3a312d", roughness=0.82, normal_map=small_tex("desk-gear-rubber_nor.jpg", 64, (20, 9)), normal_scale=0.5)
    b.add(slab(L, W, H, 0.05, 0.012), shell)
    b.add(slab(L - 0.2, W - 0.12, 0.004, 0.012, 0.001), belt, M(0.01, H - 0.0015, 0))  # recessed belt with a raised rim
    b.add(slab(0.12, W - 0.03, 0.01, 0.02, 0.004), shell, M(L / 2 - 0.075, H - 0.004, 0))  # motor cover
    decal(b, basic("padLed", "#c8f0ff"), 0.03, 0.008, M(L / 2 - 0.07, H + 0.0065, 0, 0, -math.pi / 2))
    for s in (-1, 1):
        b.add(rbox(0.05, 0.02, 0.03, 0.006), G.rubber, M(-L / 2 + 0.08, 0.008, s * (W / 2 - 0.06)))
    pad = b.done((1.245, 0.009, -1.215))
    # white LEGO brick on the belt + the loose power lead
    br = Batch("lego-brick")
    br.add(rbox(0.024, 0.014, 0.016, 0.0015), physical("brickWhite", color="#cfceca", roughness=0.35, clearcoat=0.4), M(0, 0.007, 0))
    stud = physical("studWhite", color="#cfceca", roughness=0.35, clearcoat=0.4)
    for x in (-0.006, 0.006):
        br.add(cyl(0.0024, 0.0024, 0.0018, 12), stud, M(x, 0.0149, 0))
    brick = br.done((1.18, 0.066, -1.25), 0.3)
    lead = Batch("padLead")
    lead.tube(G.cable, [v3(1.62, 0.064, -1.29), v3(1.66, 0.064, -1.25), v3(1.72, 0.064, -1.28), v3(1.74, 0.064, -1.33), v3(1.7, 0.064, -1.37)], 0.0028)
    lead.add(rbox(0.012, 0.008, 0.02, 0.002), G.chrome, M(1.7, 0.066, -1.375))
    return [pad, brick, lead.done()]


def lego_car():
    b = Batch("lego-car")
    blue = physical("legoBlue", color="#1f56b8", roughness=0.3, clearcoat=0.7, clearcoat_roughness=0.15)
    orange = physical("legoOrange", color="#f06f16", roughness=0.35, clearcoat=0.6)
    grey = physical("legoGrey", color="#8b8f94", roughness=0.4, clearcoat=0.4)
    tyre = standard("legoTyre", color="#141414", roughness=0.85)
    b.add(rbox(0.1, 0.028, 0.05, 0.002), blue, M(0, 0.03, 0))
    b.add(rbox(0.045, 0.03, 0.046, 0.002), blue, M(0.012, 0.058, 0))
    b.add(rbox(0.02, 0.022, 0.042, 0.002), physical("legoGlass", color="#1a1d22", roughness=0.1, clearcoat=1), M(0.04, 0.054, 0, 0, 0, 0.4))
    for z in (-0.012, 0.012):
        for i in range(4):
            b.add(cyl(0.0045, 0.0045, 0.003, 12), blue, M(-0.035 + i * 0.016, 0.0455, z))
    for x, z in ((-0.03, -0.032), (0.03, -0.032), (-0.03, 0.032), (0.03, 0.032)):
        b.add(cyl(0.016, 0.016, 0.014, 20), tyre, M(x, 0.016, z, 0, math.pi / 2))
        b.add(cyl(0.009, 0.009, 0.0145, 16), orange, M(x, 0.016, z, 0, math.pi / 2))
    b.add(rbox(0.012, 0.012, 0.07, 0.002), grey, M(-0.048, 0.03, 0))
    return b.done((1.63, 0.009, -0.56), 0.6)


# ------------------------------------------------------------------------------------------ backpack
def blob(a, e=0.45, bulge=0.0, taper=0.0, n_az=48, n_lat=27):
    """Superellipsoid of half extents a (metres, room axes) as a solid: lofted sections, bulged toward +z, tapered toward +y."""
    f = lambda v: math.copysign(abs(v) ** e, v)
    wires = []
    for phi in np.linspace(-math.radians(82), math.radians(82), n_lat):
        pts = []
        for th in np.linspace(0, 2 * math.pi, n_az, endpoint=False):
            xu, yu, zu = math.cos(phi) * math.cos(th), math.sin(phi), math.cos(phi) * math.sin(th)
            X, Y, Z = f(xu) * a[0], f(yu) * a[1], f(zu) * a[2]
            if bulge:
                Z += bulge * a[2] * (1 - yu * yu) * (1 - xu * xu) * (1 if zu > 0 else 0.3)
            if taper:
                X *= 1 - taper * max(0.0, Y / a[1])
            pts.append((1000 * X, -1000 * Z, 1000 * Y))
        wires.append(bd.Wire([bd.Edge.make_spline(pts + [pts[0]])]))
    s = bd.Solid.make_loft(wires)
    return s if s.volume > 0 else bd.Solid(bd.Shell([-f_ for f_ in s.faces()]))


def backpack(G):
    b = Batch("backpack")
    logo = alpha_map("tnfLogo", north_face_logo(), roughness=0.6)
    b.push(mat4((0, 0, 0), (-1.0, 0.1, 0), order="XYZ"))  # three's Euler order: the lean comes after the yaw
    # main compartment (front toward local +z), slightly tapered at the top, and the front organiser pocket
    b.add(box_uv(blob((0.155, 0.23, 0.09), 0.42, 0.12, 0.12), 3), G.nylon, M(0, 0.23, 0))
    b.add(box_uv(blob((0.12, 0.13, 0.04), 0.4, 0.3), 3), G.nylon, M(0, 0.15, 0.085))
    zip_ = standard("zipper", color="#08080a", roughness=0.6)

    def arc_pts(rx, ry, cy, z, n=14):
        return [v3(math.cos(math.pi * i / n) * rx, cy + math.sin(math.pi * i / n) * ry, z) for i in range(n + 1)]

    b.tube(zip_, arc_pts(0.14, 0.2, 0.2, 0.1), 0.004)
    b.tube(zip_, arc_pts(0.105, 0.11, 0.13, 0.13), 0.0035)
    b.add(rbox(0.012, 0.03, 0.004, 0.002), G.blackPlastic, M(0.1, 0.34, 0.1, 0, 0, 0.5))  # pullers
    b.add(rbox(0.012, 0.03, 0.004, 0.002), G.blackPlastic, M(-0.07, 0.24, 0.135, 0, 0, -0.3))
    decal(b, logo, 0.075, 0.037, M(0.02, 0.3, 0.112, -0.25))
    b.tube(G.nylon, [v3(-0.035, 0.44, -0.02), v3(-0.02, 0.475, -0.02), v3(0.02, 0.475, -0.02), v3(0.035, 0.44, -0.02)], 0.007)  # grab handle
    for s in (-1, 1):  # straps: upstream squashes them to 0.55 in z
        pts = [(s * 0.06, 0.42, -0.08), (s * 0.1, 0.36, -0.125), (s * 0.11, 0.2, -0.13), (s * 0.1, 0.07, -0.1), (s * 0.12, 0.03, -0.06)]
        b.tube(G.nylon, [v3(x, y, z * 0.55) for x, y, z in pts], 0.016)
    b.pop()
    return b.done((2.17, 0.02, 0.03))  # slumped far back, lying on its straps


# ------------------------------------------------------------------------------------------ boxes + bin
def boxes(G):
    out = []
    card = physical("cardboard", color="#a88763", normal_map=tex("desk-gear-cardboard_nor.jpg", repeat=2), normal_scale=0.3, roughness=0.92, sheen=0.3)
    # Dell laptop box
    b = Batch("dell-box")
    L, H, D = 0.46, 0.075, 0.33
    b.add(box_uv(rbox(L, H, D, 0.004), 1.6), card, M(0, H / 2, 0))
    decal(b, alpha_map("dellLogo", dell_tex(), roughness=0.8), 0.16, 0.02, M(-0.08, H + 0.0008, 0.07, math.pi / 2, -math.pi / 2))
    decal(b, standard("tapeLine", color="#c8a57a", roughness=0.4, opacity=0.6), L - 0.02, 0.018, M(0, H + 0.0006, 0, 0, -math.pi / 2))
    out.append(b.done((1.94, 0.009, 0.4), 0.55))
    # TRMNL box
    b = Batch("trmnl-box")
    L, H, D = 0.3, 0.05, 0.2
    b.add(rbox(L, H, D, 0.003), physical("trmnlBox", color="#141416", roughness=0.6, sheen=0.2), M(0, H / 2, 0))
    decal(b, standard("trmnlLid", map=trmnl_tex(), roughness=0.55), L - 0.006, D - 0.006, M(0, H + 0.0006, 0, 0, -math.pi / 2))
    out.append(b.done((2.2, 0.009, 0.11), 0.35))
    # Skylight Calendar box
    b = Batch("calendar-box")
    L, H, D = 0.43, 0.03, 0.38
    b.add(rbox(L, H, D, 0.003), physical("calendarBox", color="#9ee0c4", roughness=0.55, clearcoat=0.3), M(0, H / 2, 0))
    cover = physical("calendarCover", map=tex("desk-gear-calendar.jpg"), color="#a0a0a0", roughness=0.55, clearcoat=0.2, clearcoat_roughness=0.4)
    decal(b, cover, L - 0.004, D - 0.004, M(0, H + 0.0006, 0, 0, -math.pi / 2))
    out.append(b.done((1.62, 0.009, 0.65), -0.15 + math.pi / 2))
    # clear parts bags
    bag = physical("bag", color="#e4e9ec", roughness=0.3, opacity=0.35, side=2)
    bits = standard("bagBits", color="#c9ad6a", roughness=0.5, metalness=0.4)
    for name, x, z, ry, w, d in (("parts-bag-1", 1.82, 1.0, 0.5, 0.22, 0.25), ("parts-bag-2", 1.72, 1.18, -0.3, 0.18, 0.2)):
        b = Batch(name)

        def sheet(u, v, w=w, d=d):
            px, py = (u - 0.5) * w, (v - 0.5) * d
            uu, vv = px / w, py / d
            return v3(px, 0.012 * (1 - 4 * uu * uu) * (1 - 4 * vv * vv) + 0.002 * math.sin(uu * 17 + vv * 11), -py)

        b.add(grid_geo(10, 10, sheet), bag, M(0, 0.004, 0))
        for k in range(6):
            b.box(bits, [0.03, 0.006, 0.012], [(k % 3 - 1) * w * 0.25, 0.006, (k // 3 - 0.5) * d * 0.3], k)
        out.append(b.done((x, 0.009, z), ry))
    # clear bin with the Elgato Prompter under its black hood
    b = Batch("prompter-bin")
    L, H, D, t = 0.42, 0.15, 0.3, 0.003
    clear = physical("binClear", color="#dfe5e8", roughness=0.15, opacity=0.28, clearcoat=0.5)
    b.add(rbox(L, t, D, 0.001), clear, M(0, t / 2, 0))
    for s in (-1, 1):
        b.add(rbox(L, H, t, 0.001), clear, M(0, H / 2, s * (D / 2 - t / 2)))
        b.add(rbox(t, H, D, 0.001), clear, M(s * (L / 2 - t / 2), H / 2, 0))
    b.add(rbox(L + 0.012, 0.008, D + 0.012, 0.003), clear, M(0, H - 0.004, 0))  # rim lip
    body = physical("prompter", color="#18181b", roughness=0.5, clearcoat=0.2)
    b.add(rbox(0.23, 0.05, 0.22, 0.006), body, M(-0.02, 0.028, 0))
    b.add(rbox(0.23, 0.012, 0.23, 0.004), body, M(-0.02, 0.2, 0.0, 0, -0.35))
    b.add(rbox(0.01, 0.18, 0.2, 0.003), body, M(-0.135, 0.13, 0))
    b.add(rbox(0.01, 0.18, 0.2, 0.003), body, M(0.095, 0.13, 0))
    # hood: a cloth sheet draped over a 0.24 x 0.22 frame (top at 0.25), falling in soft folds to ~0.07
    hx, hz, top = 0.118, 0.09, 0.25

    def hood_f(u, v):
        x, z = (u - 0.5) * 0.5, (v - 0.5) * 0.48
        ox, oz = max(0.0, abs(x) - hx), max(0.0, abs(z) - hz)
        dd = math.hypot(ox, oz)
        fold = 0.006 * math.sin(x * 70 + z * 20) + 0.004 * math.sin(z * 55 - x * 13)
        y = top - 0.02 * (x / hx) * 0.5 + (-dd * 2.4 if dd > 0 else 0) + fold * min(1, dd * 12 + 0.2)
        k = 0.07 - y if y < 0.07 else 0
        y = max(0.07, y)
        pull = (dd * 0.25 + k * 0.3) / dd if dd > 0 else 0
        return v3(x - np.sign(x) * ox * (1 - pull) + fold * 2, y, z - np.sign(z) * oz * (1 - pull))

    hood = physical("hood", color="#111114", roughness=0.95, sheen=1, sheen_color="#444450", sheen_roughness=0.55, side=2)
    b.add(grid_geo(40, 38, hood_f), hood, M(-0.02, 0, 0))
    b.add(rbox(0.05, 0.03, 0.002, 0.001), standard("warnLabel", color="#f3d31a", roughness=0.5), M(0.03, 0.05, 0.112))
    for k in range(5):
        soft_tube(b, G.cable, [v3(0.1, 0.02 + k * 0.01, -0.12 + k * 0.05), v3(0.16, 0.05, -0.08 + k * 0.03), v3(0.13, 0.1, 0.02 * k), v3(0.18, 0.03 + k * 0.012, 0.1 - k * 0.02)], 0.004)
    out.append(b.done((2.3, 0.009, 0.46), 0.3))
    return out


# ------------------------------------------------------------------------------------------ laptops + keyboard
def laptops(G):
    out = []
    # Surface Laptop: hinge on the room side, lid leaning over the base toward the wall
    b = Batch("surface-laptop")
    W, D, T = 0.308, 0.223, 0.0145
    silver = physical("surfaceAlu", color="#cdd0d3", metalness=0.9, roughness=0.36, anisotropy=0.3)
    alcantara = standard("alcantara", color="#8e9094", roughness=0.95, normal_map=small_tex("desk-gear-nylon_nor.jpg", 128, 8), normal_scale=0.4)
    b.add(slab(W, D, T * 0.55, 0.008, 0.002), silver, M(0, 0, -D / 2))
    b.add(slab(W - 0.004, D - 0.004, T * 0.4, 0.007, 0.0015), alcantara, M(0, T * 0.5, -D / 2))
    decal(b, standard("surfaceKeys", map=mac_keyboard_tex("#8e9094", "#9ea0a5"), roughness=0.9), W - 0.03, 0.12, M(0, T * 0.91, -D / 2 - 0.035, math.pi, -math.pi / 2))
    b.push(M(0, T * 0.5, 0, 0, 1.22))  # lid 70 degrees up from the base
    b.add(slab(W, D, 0.007, 0.008, 0.0015), silver, M(0, 0, -D / 2))
    decal(b, physical("surfaceLid", map=surface_lid_tex(), metalness=0.6, roughness=0.38), W - 0.004, D - 0.004, M(0, 0.0074, -D / 2, 0, -math.pi / 2))
    decal(b, G.glassDark, W - 0.02, D - 0.02, M(0, -0.0004, -D / 2, 0, math.pi / 2))
    b.pop()
    out.append(b.done((2.63, 0.0, 0.32), -math.pi / 2))
    # MacBook Pro 16", open, screen toward the wall
    b = Batch("macbook-pro")
    W, D, T = 0.357, 0.246, 0.0168
    grey = physical("spaceGrey", color="#6c6e72", metalness=0.9, roughness=0.38, anisotropy=0.3)
    b.add(slab(W, D, T * 0.55, 0.01, 0.002), grey)
    decal(b, standard("mbpDeck", map=mac_keyboard_tex("#686a6e", "#141416"), roughness=0.55, metalness=0.5), W - 0.01, D - 0.01, M(0, T * 0.55 + 0.0002, 0, 0, -math.pi / 2))
    decal(b, standard("jsRed", map=js_sticker(), roughness=0.5), 0.03, 0.03, M(0.13, T * 0.55 + 0.0004, 0.09, 0, -math.pi / 2))
    b.push(M(0, T * 0.5, -D / 2, 0, -(math.pi / 2 - 0.22)))
    b.add(slab(W, D, 0.006, 0.01, 0.0015), grey, M(0, 0, D / 2))
    decal(b, physical("mbpScreen", color="#050608", roughness=0.05, clearcoat=1, clearcoat_roughness=0.03), W - 0.01, D - 0.012, M(0, 0.0063, D / 2, 0, -math.pi / 2))
    b.pop()
    out.append(b.done((2.64, 0.0, 0.72), -math.pi / 2 + 0.1))
    # white Magic Keyboard on the pile
    b = Batch("magic-keyboard")
    alu = physical("alu", color="#c9ccd1", roughness=0.34, metalness=1, clearcoat=0.2, clearcoat_roughness=0.4, normal_scale=0.15,
                   roughness_map=small_tex("desk-gear-brushed_rough.jpg", 256, 4), normal_map=small_tex("desk-gear-brushed_nor.jpg", 256, 4))
    b.add(slab(0.279, 0.115, 0.007, 0.006, 0.002), alu)
    decal(b, standard("magicKeys", map=mac_keyboard_tex("#d8dadc", "#fbfbfa"), roughness=0.45), 0.27, 0.105, M(0, 0.0072, 0, 0, -math.pi / 2))
    out.append(b.done((2.54, 0.07, 0.12), rot=(0, 1.4, 0.08)))
    return out


def floor_cables(G):
    b = Batch("floor-cables")
    for pts in (
        [(2.875, 0.33, 0.56), (2.8, 0.2, 0.5), (2.6, 0.03, 0.35), (2.5, 0.012, 0.25), (2.3, 0.012, 0.2), (2.1, 0.012, 0.1), (1.95, 0.012, -0.1)],
        [(2.875, 0.34, 0.6), (2.83, 0.25, 0.62), (2.75, 0.04, 0.55), (2.6, 0.012, 0.5), (2.4, 0.012, 0.35), (2.2, 0.012, 0.25), (2.05, 0.012, 0.2)],
        [(1.9, 0.012, 0.3), (1.75, 0.012, 0.6), (1.5, 0.012, 0.75), (1.35, 0.012, 0.55)],
        [(1.7, 0.012, 0.05), (1.8, 0.03, 0.2), (1.9, 0.09, 0.3), (2.0, 0.09, 0.36)],  # USB hub lead
    ):
        b.tube(G.blueCable, [v3(*p) for p in pts], 0.003 if pts[0][0] == 1.7 else 0.004)
    b.add(rbox(0.09, 0.014, 0.025, 0.004), G.aluDark, M(2.03, 0.092, 0.37, 0.55))
    return b.done()


def build(ctx):
    G = gear_materials()
    parts = [*walking_pad(G), lego_car(), backpack(G), *boxes(G), *laptops(G), floor_cables(G)]
    return bd.Compound(label="floor-pile", children=parts)
