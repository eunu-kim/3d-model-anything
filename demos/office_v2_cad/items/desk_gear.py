"""
Everything loose on the walnut desk (except monitors / keyboard / mouse / mic arm):
Focusrite Scarlett 2i2, Nalgene, DeWalt drill (Poly Haven Drill_01, retinted), black laptop on its dock,
stickered MacBook (lid texture rectified from photos 87 + 12), Sony FX3 on a travel tripod, LaCie Rugged,
trimmer, Waveshare box, headphones, HDMI switch, T7 SSD, walnut stand, and at the west end the Syntax
tumbler, water bottle, cup, spray can, Elgato case, HydroFlask, vitamins, AirPods, scissors, papers and caps.
Desk top is y = 0.825 (slab from parts/desk); back edge z = -0.92, live front edge z = 0.13..0.19.
"""
import math

import build123d as bd
import numpy as np
from PIL import Image

from packages.room_runtime_cad.materials import basic, canvas_tex, image_tex

from ._hd_gear_util import Batch, M, box_uv, cyl, extruded, gear_materials, item, lathe, physical, planar, rbox, rod, rrect, standard, tex, tube
from ._lounge_geo import _outward
from .desk import disc, dome, plane, torus

Y = 0.826  # resting height on the slab
UP = math.pi / 2  # about x: a shape's +y becomes +z; -UP lays a picture flat, face up


# ------------------------------------------------------------------------------------------ textures
def text_tex(w, h, draw):
    return canvas_tex(w, h, lambda c, _w, _h: draw(c))


def speckle(c, w, h, n, size, colors, seed):
    r = np.random.default_rng(seed)
    for k, x, y in zip(r.random(n) < 0.5, r.random(n) * w, r.random(n) * h):
        c.fill_style = colors[0 if k else 1]
        c.fill_rect(x, y, size, size)


def focusrite_top():
    def draw(c):
        c.fill_style, c.font, c.text_align = "#1a0a0a", "600 58px Georgia, serif", "center"
        c.fill_text("Focusrite", 350, 215)
    return text_tex(700, 400, draw)


def focusrite_front():
    """front legends (white), 1 px = 0.25 mm; 700 x 176 covers 0.175 x 0.044"""
    def draw(c):
        c.fill_style, c.font, c.text_align = "rgba(255,255,255,0.92)", "bold 13px Helvetica, Arial", "center"
        for text, x, y in (("1", 86, 30), ("2", 206, 30), ("GAIN", 326, 30), ("INST", 413, 150), ("AIR", 413, 102), ("48V", 413, 58), ("MONITOR", 555, 30), ("PHONES", 648, 30)):
            c.fill_text(text, x, y)
        c.font, c.text_align = "bold 15px Helvetica, Arial", "left"
        c.fill_text("Scarlett 2i2", 16, 166)
        c.stroke_style, c.line_width = "rgba(255,255,255,0.7)", 2
        for x in (300, 350):
            c.begin_path()
            c.arc(x, 90, 34, math.pi * 0.72, math.pi * 2.28)
            c.stroke()
    return text_tex(700, 176, draw)


def nalgene_tex():
    def draw(c, w, h):
        c.fill_style = "#ffffff"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#ffd9c8"  # graduations (embossed, slightly lighter)
        for i in range(16):
            c.fill_rect(w * 0.7, h * 0.12 + i * (h * 0.72) / 16, 30 if i % 4 == 0 else 16, 2.5)
        c.font = "bold 12px Arial"
        for i in range(4):
            c.fill_text(f"{32 - i * 8}", w * 0.7 + 34, h * 0.13 + i * (h * 0.72) / 4)
        # cartoon logo decal (black outline + orange/yellow fill), photo 89
        c.save()
        c.translate(w * 0.28, h * 0.58)
        c.rotate(-0.25)
        c.scale(0.6, 0.6)
        for color, rx, ry in (("#1b1210", 44, 58), ("#f5a623", 38, 52)):
            c.fill_style = color
            c.begin_path()
            c.ellipse(0, 0, rx, ry, 0, 0, math.pi * 2)
            c.fill()
        c.fill_style, c.font, c.text_align = "#1b1210", "italic bold 30px Arial Black, Arial", "center"
        c.fill_text("CCS", 0, 12)
        c.fill_style = "#fff7e0"
        c.fill_rect(-26, -30, 52, 8)
        c.restore()
        # white NALGENE tag
        c.fill_style = "#f7f1ee"
        c.fill_rect(w * 0.5, h * 0.82, 60, 14)
        c.fill_style, c.font = "#c0392b", "bold 11px Arial"
        c.fill_text("nalgene", w * 0.5 + 6, h * 0.82 + 11)
    return canvas_tex(512, 256, draw)


def waveshare_tex():
    def draw(c, w, h):
        c.fill_style = "#c9cac7"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#2f64b4"
        c.fill_rect(0, h * 0.78, w, h * 0.05)
        c.font, c.text_align = "italic 900 64px Arial Black, Arial", "center"
        c.fill_text("WAVESHARE", w / 2, h * 0.62)
        c.font, c.fill_style = "bold 14px Arial", "#6b86b5"
        c.fill_text("www.waveshare.com", w / 2, h * 0.74)
    return canvas_tex(620, 150, draw)


def tumbler_tex():
    def draw(c, w, h):
        c.fill_style = "#e9b53a"
        c.fill_rect(0, 0, w, h)
        speckle(c, w, h, 3000, 1.5, ("rgba(255,240,200,0.12)", "rgba(120,80,10,0.10)"), 1)  # powder coat
        c.fill_style, c.font, c.text_align = "#2d4aa6", "900 64px Arial Black, Arial", "left"
        c.fill_text("Syn", w * 0.38, h * 0.45)
        c.fill_text("tax.", w * 0.38, h * 0.72)
        c.fill_style = "#22325f"
        c.fill_rect(w * 0.43, h * 0.8, 60, 22)
    return canvas_tex(512, 256, draw)


def spray_tex():
    def draw(c, w, h):
        c.fill_style = "#1b2a57"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#f2a51b"
        c.fill_rect(0, h * 0.18, w, h * 0.1)
        c.fill_style, c.font, c.text_align = "#ffd23f", "900 44px Arial Black, Arial", "center"
        for x in (w * 0.25, w * 0.75):
            c.fill_text("GREAT", x, h * 0.5)
            c.fill_text("STUFF", x, h * 0.68)
        c.fill_style = "#ffffff"
        c.fill_rect(0, h * 0.82, w, h * 0.04)
    return canvas_tex(512, 256, draw)


def cap_front_tex(bg, text, fg, font="900 120px Arial Black, Arial"):
    """the whole way round the crown; the front panel (0.3 of it, 512 px) is in the middle"""
    def draw(c, w, h):
        c.fill_style = bg
        c.fill_rect(0, 0, w, h)
        speckle(c, w, h, 8300, 2, ("rgba(255,255,255,0.05)", "rgba(0,0,0,0.07)"), 2)
        c.fill_style, c.font, c.text_align, c.text_baseline = fg, font, "center", "middle"
        c.fill_text(text, w * 0.5, h * 0.58)
    return canvas_tex(1707, 256, draw)


def lacie_top():
    def draw(c, w, h):
        g = c.create_linear_gradient(0, 0, w, h)
        g.add_color_stop(0, "#d9dbde")
        g.add_color_stop(1, "#b9bcc0")
        c.fill_style = g
        c.fill_rect(0, 0, w, h)
        c.stroke_style, c.line_width = "#8c8f94", 3
        c.begin_path()
        c.arc(w / 2, h / 2, 22, 0, math.pi * 2)
        c.stroke()
        c.fill_style, c.font, c.text_align = "#6d7075", "bold 16px Arial", "center"
        c.fill_text("LaCie", w / 2, h * 0.82)
    return canvas_tex(256, 256, draw)


def turned(file, gain=(1, 1, 1)):
    """a picture that starts a quarter turn further round the bottle; `gain` tints it above white"""
    im = np.asarray(tex(file).image().convert("RGB"), float)
    return image_tex(np.clip(np.roll(im, -im.shape[1] // 4, 1) * np.array(gain) ** (1 / 2.2), 0, 255))


# ------------------------------------------------------------------------------------------ geometry
def around(shape, h, y0=0.0):
    """a picture once round the +y axis from +z over +x, its height from y0 to y0 + h"""
    def uv(p):
        a = np.arctan2(p[:, 0], p[:, 2]) / (2 * math.pi)
        if len(a) > 4:  # a curved face comes as rows round the axis
            a = np.unwrap(a.reshape(9, 33), axis=1, period=1).ravel()
            a -= math.floor(a.mean())
        return np.c_[a, (p[:, 1] - y0) / h]
    return planar(shape, uv)


def skin(pts):
    """lathe profile with two points more on each side, so that the smoothed surface keeps to the straight sides"""
    p = np.array(pts, float)
    return lathe([*np.concatenate([p[:-1] + (p[1:] - p[:-1]) * t for t in (0, 1 / 3, 2 / 3)], axis=1).reshape(-1, 2), p[-1]], 48)


def ribbed(r, h, n, k, bore=0.0):
    """cylinder about +y whose radius steps between r and r * k at n points; `bore` is the radius of a hole"""
    a = np.arange(n) / n * 2 * math.pi
    R = np.where(np.arange(n) % 2, 1.0, k) * r * 1000
    star = bd.make_face(bd.Polyline(*zip(R * np.sin(a), -R * np.cos(a)), close=True))
    if bore:
        star -= bd.Circle(bore * 1000)
    return _outward(bd.Solid.extrude(star.face(), bd.Vector(0, 0, h * 1000))).moved(bd.Location((0, 0, -h * 500)))


def slab(w, d, t, r, bevel=0.002):
    """rounded slab lying flat, y from 0 to t; every face shows a picture once"""
    return extruded(rrect(w, d, r), t, bevel).moved(bd.Rot(X=-90))


def ball(r):
    return bd.Solid.make_sphere(r * 1000)


def flat(m):
    """a picture lying at placement m, face up"""
    return m @ M(rx=-UP)


# ------------------------------------------------------------------------------------------ objects

def focusrite(G):
    L, D, H = 0.175, 0.099, 0.0436
    b = Batch("focusrite")
    red = physical("scarlettRed", color="#c3161c", metalness=0.55, roughness=0.36, clearcoat=0.35, clearcoat_roughness=0.35,
                   normal_map=tex("desk-gear-brushed_nor.jpg", repeat=3), normal_scale=0.08)
    # extruded aluminium sleeve: rounded-rect cross-section (depth x height) along x, the bevel outside the outline
    b.add(box_uv(extruded(rrect(D + 0.003, H + 0.003, 0.0105), L, 0.0015)), red, M(-L / 2, H / 2, 0, UP))
    fz = D / 2 + 0.0015  # front panel parts (+z)
    for x in (-0.066, -0.036):  # jacks
        b.add(cyl(0.0118, 0.0118, 0.004, 28), G.black_plastic, M(x, 0.022, fz - 0.001, 0, UP))
        b.add(cyl(0.0085, 0.0085, 0.004, 24), G.black_matte, M(x, 0.022, fz + 0.0005, 0, UP))
        b.add(cyl(0.0034, 0.0034, 0.004, 12), G.chrome, M(x, 0.022, fz + 0.0012, 0, UP))
        for dx, dy in ((-0.0048, 0.004), (0.0048, 0.004), (0, -0.0055)):
            b.add(cyl(0.0011, 0.0011, 0.004, 6), G.chrome, M(x + dx, 0.022 + dy, fz + 0.0012, 0, UP))
    halo = standard("halo", color="#20c060", emissive="#18d060", emissive_intensity=1.2, roughness=0.4)

    def knob(x, y, r, h, ring=False):
        b.add(lathe([(0, 0), (r, 0), (r, h * 0.8), (r * 0.9, h), (0, h)], 28), G.black_plastic, M(x, y, fz, 0, UP))
        b.add(cyl(r * 0.55, r * 0.55, 0.0006, 20), G.alu_dark, M(x, y, fz + h + 0.0002, 0, UP))
        if ring:
            b.add(disc(r * 1.45, r * 1.15), halo, M(x, y, fz + 0.0002))

    knob(-0.012, 0.022, 0.0068, 0.012, True)
    knob(0.008, 0.022, 0.0068, 0.012, True)
    for y in (0.011, 0.022, 0.033):
        b.add(rbox(0.006, 0.005, 0.004, 0.0015), G.black_plastic, M(0.0245, y, fz))
    knob(0.052, 0.022, 0.0125, 0.013)
    knob(0.077, 0.03, 0.005, 0.008)
    b.add(cyl(0.0048, 0.0048, 0.004, 16), G.black_plastic, M(0.077, 0.013, fz, 0, UP))
    b.add(cyl(0.0032, 0.0032, 0.005, 12), G.black_matte, M(0.077, 0.013, fz + 0.001, 0, UP))
    b.add(plane(L, H), standard("scarlettLegend", map=focusrite_front(), opacity=0.999, roughness=0.5), M(0, H / 2, fz + 0.0003))
    # top logo (raised black print)
    b.add(plane(0.1, 0.057), standard("scarlettLogo", map=focusrite_top(), opacity=0.999, roughness=0.4), flat(M(0.01, H + 0.0004, 0)))
    # back: USB-C, line outs, rubber feet
    for x in (-0.05, -0.02):
        b.add(cyl(0.005, 0.005, 0.004, 16), G.black_plastic, M(x, 0.022, -D / 2 - 0.001, 0, UP))
    b.add(rbox(0.009, 0.0035, 0.003, 0.0012), G.black_matte, M(0.03, 0.022, -D / 2 - 0.001))
    for x, z in ((-0.075, -0.04), (0.075, -0.04), (-0.075, 0.04), (0.075, 0.04)):
        b.add(cyl(0.006, 0.006, 0.0015, 12), G.rubber, M(x, -0.0007, z))
    return item("focusrite-2i2", 1.72, Y + 0.0015, 0.11, -0.9, b.build().children)


def nalgene(G):
    b = Batch("nalgene")
    bottle = physical("nalgene", color="#ff5a2a", map=nalgene_tex(), roughness=0.25, opacity=0.78, clearcoat=0.4, clearcoat_roughness=0.2)
    body = skin([(0, 0.003), (0.036, 0.0), (0.0435, 0.004), (0.0448, 0.014), (0.0448, 0.165), (0.043, 0.176), (0.0385, 0.185), (0.0355, 0.19), (0.0355, 0.2)])  # open, as upstream: the viewer paints a blended lid over the cap
    b.add(around(body, 0.2), bottle)
    # yellow cap with fine ribs + tether loop
    cap_y = physical("nalgeneCap", color="#f7c21a", roughness=0.45, clearcoat=0.25)
    b.add(ribbed(0.0385, 0.03, 96, 0.975), cap_y, M(0, 0.214, 0))
    b.add(cyl(0.036, 0.0385, 0.004, 48), cap_y, M(0, 0.2305, 0))
    b.add(cyl(0.019, 0.019, 0.004, 32), cap_y, M(0, 0.233, 0))
    b.add(torus(0.02, 0.0035), cap_y, M(0.03, 0.238, 0, 0, 0, 0.35))
    b.add(rbox(0.012, 0.005, 0.02, 0.002), cap_y, M(0.012, 0.232, 0))
    return item("nalgene", 1.96, Y, 0.085, 2.6, b.build().children)


def trimmer(G):
    b = Batch("trimmer")
    white = physical("trimmerWhite", color="#c6c4ca", roughness=0.4, clearcoat=0.4, clearcoat_roughness=0.3)
    lilac = physical("trimmerGrip", color="#8b8fc4", roughness=0.5, clearcoat=0.2)
    # lying along local x; lathe (axis y) rotated flat
    prof = [(0, 0), (0.012, 0.002), (0.017, 0.02), (0.019, 0.06), (0.018, 0.1), (0.014, 0.125), (0.009, 0.14), (0.006, 0.148), (0, 0.15)]
    b.add(lathe(prof, 28), white, M(-0.075, 0.018, 0, 0, 0, -math.pi / 2, (1, 1, 0.85)))
    b.add(rbox(0.06, 0.006, 0.02, 0.003), lilac, M(-0.01, 0.034, 0))
    b.add(cyl(0.0055, 0.0055, 0.004, 14), G.alu_dark, M(-0.01, 0.036, 0))
    b.add(rbox(0.012, 0.012, 0.022, 0.003), G.steel, M(0.078, 0.018, 0))
    return item("trimmer", 1.87, Y, -0.01, 0.5, b.build().children)


def lacie(G):
    b = Batch("lacie")
    orange = physical("lacieOrange", color="#e8540c", roughness=0.66, normal_map=tex("desk-gear-rubber_nor.jpg"), normal_scale=0.25)
    w, d, h = 0.088, 0.132, 0.021
    b.add(slab(w, d, h, 0.012, 0.005), orange)
    b.add(slab(0.066, 0.108, 0.0025, 0.006, 0.0008), physical("lacieSide", color="#c9cbce", metalness=0.8, roughness=0.32), M(0, h - 0.0012, 0),
          paint={"top": physical("lacieTop", map=lacie_top(), metalness=0.8, roughness=0.32)})
    b.add(rbox(0.012, 0.006, 0.006, 0.002), G.black_plastic, M(0, 0.01, -d / 2 - 0.001))  # USB-C plug
    return item("lacie-rugged", 1.816, Y, -0.43, -0.4, b.build().children)


def black_laptop(G):
    dock = Batch("dock")
    dock.add(slab(0.44, 0.31, 0.046, 0.022, 0.004), physical("dockBlack", color="#111114", roughness=0.6, clearcoat=0.1))
    dock.add(rbox(0.012, 0.006, 0.005, 0.002), G.black_matte, M(0.215, 0.022, 0.08))  # port
    lap = Batch("laptopBlack")
    lap.add(slab(0.335, 0.232, 0.0165, 0.01, 0.002), physical("laptopBlack", color="#1d1e22", roughness=0.42, metalness=0.3, clearcoat=0.3, clearcoat_roughness=0.5))
    lap.add(plane(0.33, 0.002), G.black_matte, M(0, 0.0085, -0.1165))  # lid seam
    lap.add(rbox(0.012, 0.0006, 0.012, 0.0002), physical("laptopLogo", color="#6a6c72", metalness=1, roughness=0.25), M(0.13, 0.0167, 0.05, 0.785))
    return [item("laptop-dock", 1.81, Y, -0.15, 0.17, dock.build().children), item("laptop-black", 1.82, Y + 0.046, -0.17, 0.19, lap.build().children)]


def sticker_laptop(G):
    b = Batch("stickerLaptop")
    W, D, H = 0.312, 0.221, 0.0155
    b.add(slab(W, D, H - 0.001, 0.012, 0.003), G.alu)
    lid = dict(color="#bdbdbd", roughness=0.5, metalness=0.05, clearcoat=0.2, clearcoat_roughness=0.4)
    b.add(slab(W - 0.004, D - 0.004, 0.001, 0.011, 0.0003), physical("stickerLidSide", **lid), M(0, H - 0.0012, 0),
          paint={"top": physical("stickerLid", map=tex("desk-gear-lid.jpg"), **lid)})
    b.add(plane(W - 0.03, 0.0018), G.black_matte, M(0, 0.006, D / 2 + 0.0002))  # seam front
    for x in (-0.1, 0.1):
        b.add(rbox(0.03, 0.002, 0.012, 0.001), G.rubber, M(x, 0.0005, 0))
    return item("laptop-stickers", 1.67, Y, -0.77, 0.09, b.build().children)


def walnut_stand(ctx):
    b = Batch("walnutStand")
    wood = ctx.office.walnut
    b.add(box_uv(rbox(0.15, 0.014, 0.095, 0.003), 2), wood, M(0, 0.007, 0))
    for x in (-0.03, 0.02):
        b.add(box_uv(rbox(0.012, 0.09, 0.085, 0.002), 2), wood, M(x, 0.014 + 0.045, 0))
    return item("walnut-stand", 1.3, Y, -0.71, 0.4, b.build().children)


def camera_tripod(G):
    tri = Batch("tripod")
    carbon = physical("carbon", color="#1b1c1f", roughness=0.35, metalness=0.3, clearcoat=0.6, clearcoat_roughness=0.25)
    red_al = physical("redAnod", color="#c8141c", metalness=0.7, roughness=0.3)
    # local coords: origin under the column; world (1.70, Y, -0.51)
    apex_y = 0.26
    tri.add(cyl(0.024, 0.026, 0.03, 24), carbon, M(0, apex_y, 0))  # spider
    tri.add(cyl(0.0265, 0.0265, 0.008, 24), red_al, M(0, apex_y - 0.018, 0))
    for fx, fz in ((-0.11, -0.05), (0.15, 0.11), (0.03, -0.17)):
        a, f = np.array([fx * 0.12, apex_y - 0.01, fz * 0.12]), np.array([fx, 0.012, fz])
        for t0, t1, r, mat in ((0, 0.42, 0.0105, carbon), (0.42, 0.72, 0.0088, carbon), (0.72, 0.97, 0.0072, carbon),
                               (0.38, 0.44, 0.0135, G.rubber), (0.68, 0.74, 0.0115, G.rubber), (0.08, 0.12, 0.0125, red_al)):  # legs, twist locks, ring
            tri.add(rod(a + (f - a) * t0, a + (f - a) * t1, r), mat)
        tri.add(ball(0.011), G.rubber, M(fx, 0.009, fz))
    # centre column, ball head, clamp, knob
    tri.add(cyl(0.011, 0.011, 0.1, 16), carbon, M(0, apex_y + 0.03, 0))
    tri.add(cyl(0.022, 0.018, 0.028, 24), G.alu_dark, M(0, apex_y + 0.085, 0))
    tri.add(ball(0.02), G.chrome, M(0, apex_y + 0.108, 0))
    tri.add(cyl(0.014, 0.014, 0.012, 20), G.alu_dark, M(0, apex_y + 0.126, 0))
    tri.add(cyl(0.008, 0.008, 0.02, 16), red_al, M(0.028, apex_y + 0.09, 0, 0, 0, math.pi / 2))
    tri.add(rbox(0.05, 0.01, 0.04, 0.002), G.alu_dark, M(0, apex_y + 0.137, 0))
    out = [item("travel-tripod", 1.70, Y, -0.51, 0.2, tri.build().children)]

    # Sony FX3-style body + zoom lens, lens pointing south-west toward the chair
    cam = Batch("camera")
    body = physical("camBody", color="#18191c", roughness=0.55, metalness=0.15, clearcoat=0.2, normal_map=tex("desk-gear-rubber_nor.jpg", repeat=3), normal_scale=0.3)
    cam.add(rbox(0.13, 0.078, 0.06, 0.008), body, M(0, 0.039, -0.01))
    cam.add(rbox(0.036, 0.074, 0.034, 0.01), body, M(-0.05, 0.039, 0.022))  # grip
    for i in range(4):
        cam.add(rbox(0.07, 0.003, 0.05, 0.001), G.black_matte, M(0.01, 0.0795 + i * 0.0001, -0.012 + (i - 1.5) * 0.004))  # top vents
    for x in (-0.035, 0.035):
        cam.add(cyl(0.004, 0.004, 0.006, 10), G.alu_dark, M(x, 0.08, -0.015))  # 1/4" handle holes
    cam.add(rbox(0.075, 0.052, 0.004, 0.003), G.glass_dark, M(0.012, 0.042, -0.041))  # rear LCD

    def draw(c, w, h):
        c.fill_style = "#f4f1ea"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#c21d1d"
        c.fill_rect(0, 0, w, 18)
        c.fill_style, c.font = "#111", "bold 20px Arial"
        c.fill_text("Wes Bos", 12, 48)
    cam.add(plane(0.03, 0.015), standard("wesBosLabel", map=canvas_tex(128, 64, draw), roughness=0.6), M(0.0652, 0.045, -0.01, math.pi / 2))
    # mount + lens (along +z)
    lens = lambda z, *scale: M(0.012, 0.041, z, 0, UP, 0, scale or 1)
    cam.add(cyl(0.031, 0.031, 0.008, 36), G.chrome, lens(0.024))
    prof = [(0.029, 0), (0.031, 0.004), (0.032, 0.02), (0.034, 0.024), (0.034, 0.06), (0.036, 0.065), (0.036, 0.1), (0.038, 0.104), (0.038, 0.112), (0.033, 0.114)]
    bore = [(0.0325, 0.114), (0.0285, 0), (0.029, 0)]  # upstream's lens is a skin that one looks into
    cam.add(lathe(prof + bore, 40), physical("lensBody", color="#141416", roughness=0.45, clearcoat=0.3), lens(0.028))
    ribs = ribbed(0.0355, 0.032, 72, 0.972, 0.0331)
    cam.add(ribs, G.rubber, lens(0.028 + 0.078))  # zoom ring
    cam.add(ribs, G.rubber, lens(0.028 + 0.045, 0.97, 0.6, 0.97))  # focus ring
    cam.add(torus(0.0322, 0.0012), red_al, M(0.012, 0.041, 0.028 + 0.006))  # thin red index ring
    glass = physical("lensGlass", color="#10141c", roughness=0.02, metalness=0.1, clearcoat=1)
    cam.add(bd.Solid.make_sphere(34, angle1=90 - math.degrees(0.5), angle2=90), glass, lens(0.028 + 0.1, 1, 0.35, 1))
    # lens toward the chair (west-south-west), photos 13, 25, 88; moved so that the lens mount is above the plate
    top = np.array([1.70 - 0.012 * math.cos(-1.25), Y + apex_y + 0.142, -0.51])
    out.append(item("sony-fx3", *top, -1.25, cam.build().children))
    # two cables rising from the top plate and arcing back down behind (photos 13, 25)
    c1 = Batch("camera-cables")
    x, y, z = top + (0, 0.082, 0)
    cp1 = [(x, y, z), (x + 0.01, y + 0.08, z - 0.01), (x + 0.03, y + 0.13, z - 0.05), (x + 0.06, y + 0.09, z - 0.12), (x + 0.08, Y + 0.25, z - 0.2), (x + 0.1, Y + 0.004, -0.8)]
    c1.add(tube(cp1, 0.0028, step=4), G.cable)
    c1.add(tube([(x + 0.008, y + (0.01 if 0 < i < 4 else 0), z + 0.004) for i, (x, y, z) in enumerate(cp1)], 0.0028, step=4), G.cable)
    return [*out, c1.build()]


def waveshare_box(G):
    b = Batch("waveshare")
    W, H, D = 0.31, 0.075, 0.13
    card = physical("wsCard", color="#c8c9c6", roughness=0.75)
    b.add(rbox(W, H, D, 0.002), card, M(0, H / 2, 0))
    b.add(plane(W - 0.004, H - 0.006), standard("wsFront", map=waveshare_tex(), roughness=0.65), M(0, H / 2, D / 2 + 0.0006))
    # open flap tilted up at the back + white e-paper unit resting on top
    b.add(rbox(W * 0.5, 0.002, D, 0.001), card, M(W * 0.24, H + 0.02, -0.01, 0, 0.35))
    b.add(rbox(0.12, 0.018, 0.08, 0.004), G.white_plastic, M(0.16, H + 0.012, 0.0, 0.25, 0.3))
    return item("waveshare-box", 1.17, Y, -0.3, 0.05, b.build().children)


def headphones(G):
    b = Batch("headphones")
    leather = physical("hpPad", color="#121214", roughness=0.5, clearcoat=0.4, clearcoat_roughness=0.5)
    shell = physical("hpShell", color="#1c1c1f", roughness=0.3, metalness=0.2, clearcoat=0.6)
    b.add(tube([(math.cos(a) * 0.085, 0.012, -math.sin(a) * 0.075) for a in np.linspace(0, math.pi, 13)], 0.011), leather)
    for s in (-1, 1):
        b.add(cyl(0.046, 0.046, 0.026, 32), shell, M(s * 0.085, 0.018, 0.03))
        b.add(torus(0.036, 0.012), leather, M(s * 0.085, 0.006, 0.03, 0, UP))
        b.add(cyl(0.026, 0.026, 0.002, 24), G.alu_dark, M(s * 0.085, 0.0315, 0.03))
        b.add(rod((s * 0.085, 0.02, 0), (s * 0.085, 0.018, 0.012), 0.004), G.steel)
    return item("headphones", 0.93, Y, -0.3, 0.3, b.build().children)


def small_gear(G):
    b = Batch("hdmiSwitch")
    b.add(slab(0.1, 0.07, 0.027, 0.004, 0.0015), G.alu_dark)
    for x in (-0.03, -0.005, 0.02):
        b.add(rbox(0.014, 0.006, 0.003, 0.001), G.black_matte, M(x, 0.014, 0.035))
    b.add(cyl(0.0035, 0.0035, 0.003, 12), G.black_plastic, M(0.04, 0.014, 0.035, 0, UP))
    b.add(disc(0.0012), basic("hdmiLed", "#4dd2ff"), M(0.04, 0.02, 0.0352))
    s = Batch("ssd")
    s.add(slab(0.085, 0.057, 0.008, 0.006, 0.002), physical("t7Blue", color="#2656a8", metalness=0.8, roughness=0.3))
    s.add(plane(0.03, 0.006), standard("t7Logo", color="#dfe6f3", roughness=0.4), flat(M(0, 0.0082, 0)))
    return [item("hdmi-switch", 1.44, Y, -0.46, 0.2, b.build().children), item("samsung-t7", 1.34, Y, -0.47, 0.4, s.build().children)]


# ------------------------------------------------------------------------------------ west end
def west_end(ctx, G):
    out = []

    def put(b, name, x, z, ry=0):
        out.append(item(name, x, Y, z, ry, b.build().children))

    # Syntax tumbler with clear slider lid
    b = Batch("tumbler")
    coat = physical("tumblerCoat", map=tumbler_tex(), roughness=0.55, metalness=0.2, clearcoat=0.3, clearcoat_roughness=0.5)
    b.add(around(lathe([(0, 0), (0.036, 0), (0.038, 0.004), (0.0455, 0.186), (0.0455, 0.19), (0, 0.19)], 40), 0.19), coat)
    b.add(cyl(0.047, 0.047, 0.006, 40), G.steel, M(0, 0.192, 0))
    b.add(cyl(0.046, 0.047, 0.014, 40), physical("tumblerLid", color="#c9d0d4", roughness=0.2, opacity=0.6), M(0, 0.2, 0))
    b.add(rbox(0.03, 0.004, 0.018, 0.002), G.black_plastic, M(0, 0.208, 0.02))
    put(b, "syntax-tumbler", 0.46, 0.0, 1.2)

    # clear water bottle (PET) with white cap
    b = Batch("waterBottle")
    pet = physical("pet", color="#eef5f8", roughness=0.06, opacity=0.25, clearcoat=1)
    b.add(lathe([(0, 0.002), (0.028, 0), (0.032, 0.008), (0.032, 0.05), (0.029, 0.058), (0.032, 0.066), (0.032, 0.15), (0.026, 0.185), (0.016, 0.205), (0.014, 0.215), (0, 0.215)], 36), pet)
    b.add(cyl(0.0155, 0.0155, 0.02, 24), G.white_plastic, M(0, 0.225, 0))
    b.add(cyl(0.0322, 0.0322, 0.06, 36, True), standard("petLabel", color="#d5dfe8", roughness=0.5, opacity=0.55), M(0, 0.11, 0))
    put(b, "water-bottle", 0.47, 0.11)

    # small white ceramic cup
    b = Batch("cup")
    ceramic = physical("ceramic", color="#f6f4ef", roughness=0.18, clearcoat=0.8, clearcoat_roughness=0.1)
    b.add(lathe([(0, 0.004), (0.024, 0.0), (0.028, 0.004), (0.04, 0.02), (0.046, 0.05), (0.047, 0.056), (0.043, 0.056), (0.041, 0.05), (0.036, 0.022), (0.0, 0.012)], 40), ceramic)
    put(b, "white-cup", 0.66, 0.04)

    # spray can
    b = Batch("spray")
    b.add(around(cyl(0.033, 0.033, 0.16, 36), 0.16, -0.08), physical("sprayLabel", map=spray_tex(), metalness=0.4, roughness=0.35, clearcoat=0.5), M(0, 0.084, 0))
    b.add(lathe([(0, 0), (0.031, 0), (0.033, 0.004), (0, 0.004)], 36), G.steel)
    b.add(skin([(0, 0), (0.033, 0), (0.031, 0.012), (0.02, 0.022), (0.012, 0.026), (0, 0.026)]), G.steel, M(0, 0.164, 0))
    b.add(cyl(0.008, 0.009, 0.014, 16), G.black_plastic, M(0, 0.195, 0))
    b.add(rod((0, 0.198, 0), (0, 0.198, 0.02), 0.0018), G.black_plastic)
    put(b, "spray-can", 0.35, -0.34, 0.8)

    # black Elgato zip case
    b = Batch("elgatoCase")
    b.add(rbox(0.3, 0.058, 0.15, 0.024), standard("eva", color="#18191c", roughness=0.85, normal_map=tex("desk-gear-nylon_nor.jpg", repeat=3), normal_scale=0.5), M(0, 0.029, 0))
    b.add(rbox(0.302, 0.006, 0.152, 0.024), G.black_matte, M(0, 0.03, 0))  # zipper band
    b.add(rbox(0.012, 0.004, 0.02, 0.002), G.chrome, M(0.14, 0.03, 0.078))

    def draw(c, w, h):
        c.stroke_style, c.line_width = "#e8e8e8", 7
        c.begin_path()
        c.arc(64, 64, 34, 0.3, math.pi * 1.9)
        c.stroke()
        c.fill_style, c.font = "#e8e8e8", "bold 38px Arial"
        c.fill_text("elgato", 110, 78)
    b.add(plane(0.1, 0.05), standard("elgatoLogo", map=canvas_tex(256, 128, draw), opacity=0.999), flat(M(0, 0.0585, 0)))
    put(b, "elgato-case", 0.38, -0.13, 0.12)

    # HydroFlask 32 oz with flex cap
    b = Batch("hydroflask")
    coat = physical("hydroflask", map=turned("desk-gear-hydroflask.jpg", (1.08, 1.06, 1.0)), roughness=0.6, metalness=0.05, clearcoat=0.2)
    b.add(around(skin([(0, 0), (0.04, 0), (0.0445, 0.006), (0.0445, 0.215), (0.041, 0.232), (0.034, 0.244), (0.034, 0.25), (0, 0.25)]), 0.25), coat)
    b.add(cyl(0.037, 0.037, 0.026, 40), G.white_plastic, M(0, 0.262, 0))
    b.add(tube([(math.cos(a) * 0.026, math.sin(a) * 0.026, 0) for a in np.linspace(0, math.pi, 13)], 0.006), G.white_plastic, M(0, 0.275, 0))
    put(b, "hydroflask", 0.67, -0.47, -2.4)

    # vitamins bottle
    b = Batch("vitamins")
    label = physical("vitLabel", map=turned("desk-gear-vitamins.jpg"), roughness=0.35, clearcoat=0.6)
    b.add(around(skin([(0, 0), (0.03, 0), (0.032, 0.005), (0.032, 0.085), (0.027, 0.097), (0.022, 0.1), (0, 0.1)]), 0.1), label)
    b.add(ribbed(0.029, 0.026, 64, 0.97), physical("vitCap", color="#1f6a3c", roughness=0.45, clearcoat=0.3), M(0, 0.112, 0))
    put(b, "vitamins", 0.77, -0.55, -2.2)

    # AirPods case
    b = Batch("airpods")
    b.add(rbox(0.054, 0.021, 0.045, 0.01), G.white_plastic, M(0, 0.0105, 0))
    b.add(plane(0.054, 0.0006), G.cable, M(0, 0.0105, 0.0226))
    put(b, "airpods", 0.82, -0.47, 0.3)

    # clear plastic case
    b = Batch("clearCase")
    b.add(rbox(0.14, 0.012, 0.06, 0.004), physical("clearCase", color="#dfe6ea", roughness=0.12, opacity=0.35, clearcoat=0.6), M(0, 0.006, 0))
    b.add(rbox(0.1, 0.003, 0.04, 0.001), standard("cardInside", color="#d9d4c6", roughness=0.8), M(0, 0.004, 0))
    put(b, "clear-case", 0.74, -0.42, 0.4)

    # scissors (black handles, steel blades), lying flat
    b = Batch("scissors")
    handle = physical("scissorHandle", color="#141416", roughness=0.4, clearcoat=0.3)
    blade = (bd.Plane.XZ * bd.make_face(bd.Polyline((0, -4), (100, -1), (100, 1), (0, 6), close=True))).face()
    for s in (-1, 1):
        b.add(torus(0.018, 0.005), handle, M(-0.05, 0.005, s * 0.018, 0, UP, 0, (1.3, 1, 1)))
        b.add(extruded(blade, 0.0015), G.steel, flat(M(-0.025, 0.004 + (0.0016 if s > 0 else 0), 0, s * 0.06)))
    b.add(cyl(0.0035, 0.0035, 0.006, 10), G.chrome, M(-0.022, 0.005, 0))
    put(b, "scissors", 0.74, -0.63, 2.6)

    # papers, a blue sheet, FedEx envelope
    b = Batch("papers")
    paper = physical("paper", color="#c6c5be", roughness=0.92, side=2)

    def draw(c, w, h):
        r = np.random.default_rng(3)
        c.fill_style = "#c9c7c0"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#6d6f76"
        for y in range(30, h - 20, 9):
            c.fill_rect(22, y, 60 + r.random() * 150, 3)
        c.fill_style = "#4b2a8a"
        c.fill_rect(22, 12, 70, 10)
    printed = standard("printed", map=canvas_tex(256, 330, draw), roughness=0.9)
    b.add(rbox(0.216, 0.001, 0.28, 0.0004), paper, M(0.36, 0.0006, -0.76, 0.35))
    b.add(plane(0.21, 0.275), printed, flat(M(0.36, 0.0013, -0.76, 0.35)))
    b.add(rbox(0.22, 0.001, 0.28, 0.0004), paper, M(0.43, 0.0025, -0.73, -0.2))
    b.add(plane(0.215, 0.275), printed, flat(M(0.43, 0.0032, -0.73, -0.2)))
    b.add(rbox(0.23, 0.0012, 0.28, 0.0004), standard("blueSheet", color="#2b63c9", roughness=0.85), M(0.6, 0.001, -0.62, 0.5))
    put(b, "desk-papers", 0, 0)

    # baseball caps (photos 98, 99): white/red trucker and charcoal Syntax cap
    nylon = np.asarray(tex("desk-gear-nylon_nor.jpg").image().convert("RGB").resize((157, 157), Image.LANCZOS))
    out.append(cap("cap-trucker", 0.56, -0.7, 1.9, 0.12, physical("capWhite", map=cap_front_tex("#bdb9b2", "NET", "#c9282d"), roughness=0.9),
                   physical("capRed", color="#b8262e", roughness=0.85)))
    out.append(cap("cap-syntax", 0.46, -0.74, 2.5, 0.22, physical("capGrey", map=cap_front_tex("#3e4046", "tax.", "#f2c230"), roughness=0.95,
                                                                  normal_map=image_tex(np.tile(nylon, (4, 13, 1))), normal_scale=0.5),
                   physical("capGreyBrim", color="#36383d", roughness=0.95)))
    return out


def cap(name, x, z, ry, tilt, crown, brim):
    """six-panel cap: crown = scaled hemisphere with seams + button, curved brim"""
    b = Batch(name)
    seam_behind = bd.Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(0, 0, 1))
    half = bd.scale(bd.Solid.make_sphere(90, seam_behind, angle1=0, angle2=90), by=(1, 1.12, 0.78))

    def uv(p):  # front (+z) in the middle of the picture
        a = np.arctan2(p[:, 0], p[:, 2] / 1.12) / (2 * math.pi)
        if len(a) > 4:
            a = np.unwrap(a.reshape(9, 33), axis=1, period=1).ravel()
            a[::33], a[32::33] = 2 * a[1::33] - a[2::33], 2 * a[31::33] - a[30::33]  # no angle at the pole, two at the seam
            a = np.where(np.ptp(a.reshape(9, 33), axis=1).repeat(33) < 0.9, np.tile(a.reshape(9, 33)[4], 9), a) + 0.5
            a -= math.floor(a.mean())
        theta = np.arccos(np.clip(p[:, 1] / 0.0702, -1, 1))
        return np.c_[a, (1 - theta / (math.pi / 2)) * 1.1 - 0.1]
    b.add(planar(half, uv), crown, M(0, 0.004, 0))
    seam = standard("capSeam", color="#2b2b2e", roughness=0.9)
    for a in np.arange(6) / 6 * math.pi * 2:
        b.add(tube([(math.sin(a) * math.cos(t) * 0.0905, 0.004 + math.sin(t) * 0.0705, math.cos(a) * math.cos(t) * 0.1013) for t in np.linspace(0, math.pi / 2, 9)], 0.0009), seam)
    b.add(dome(0.008), crown, M(0, 0.074, 0, 0, 0, 0, (1, 0.5, 1)))
    # brim: a half disc, curved down to both sides
    xs = np.linspace(-100, 100, 21)
    sag = lambda y0: bd.Edge.make_spline([bd.Vector(x, 0, y0 - 0.35e-3 * x * x) for x in xs])
    lo, hi = sag(-5.5), sag(1.5)
    band = bd.Face(bd.Wire([hi, lo, bd.Edge.make_line(hi @ 0, lo @ 0), bd.Edge.make_line(hi @ 1, lo @ 1)]))
    sheet = bd.Solid.extrude(band, bd.Vector(0, 100, 0)).moved(bd.Location((0, -1.5, 0)))
    outline = bd.Solid.extrude(bd.Face(bd.Wire([bd.Edge.make_ellipse(89.5, 76.5)])), bd.Vector(0, 0, 40)).moved(bd.Location((0, 0, -30)))
    b.add((sheet & outline).solids()[0], brim, M(0, 0.012, 0.095, 0, -0.12))
    b.add(torus(0.086, 0.004), brim, M(0, 0.006, 0, 0, UP, 0, (1, 1.12, 1)))  # sweatband edge
    whole = bd.Compound(label=name, children=b.build().children)
    return whole.moved(bd.Location((1000 * x, -1000 * z, 1000 * Y)) * bd.Rot(X=math.degrees(tilt)) * bd.Rot(Z=math.degrees(ry)))


# ------------------------------------------------------------------------------------ cables
def desk_cables(G):
    b = Batch("desk-cables")
    B = -0.865  # back edge (items/desk.py SLAB)
    add = lambda pts, r, mat: b.add(tube(pts, r, step=5), mat)

    def drape(top, xd, floor, mat, r=0.0032):
        add([*top, (xd, Y + 0.004, B + 0.03), (xd, Y - 0.01, B - 0.012), (xd, 0.5, B - 0.02), (xd, 0.12, B - 0.008), (xd + (floor[0][0] - xd) * 0.3, 0.02, B + 0.08),
             *((x, 0.012, z) for x, z in floor)], r, mat)

    # Focusrite blue USB over the front edge to the rug (photo 25)
    add([(1.745, Y + 0.022, 0.06), (1.72, Y + 0.004, 0.0), (1.62, Y + 0.004, 0.05), (1.575, Y + 0.004, 0.16), (1.57, Y - 0.02, 0.2), (1.55, 0.45, 0.22), (1.48, 0.1, 0.3),
         (1.4, 0.012, 0.42), (1.3, 0.012, 0.5)], 0.0032, G.blue_cable)
    # black loops lying on the black laptop (photos 25, 87)
    loop = []
    for t in np.arange(29) / 28:
        a = t * math.pi * 3.2
        loop.append((1.76 + math.cos(a) * 0.05 + t * 0.12, Y + 0.066 + 0.004 * math.sin(a * 2), -0.2 + math.sin(a) * 0.045 + t * 0.03))
    add([*loop, (1.93, Y + 0.05, -0.14), (2.0, Y + 0.004, -0.12), (2.08, Y + 0.004, -0.02)], 0.0026, G.cable)
    # orange cable on the desk by the drill (photo 87)
    add([(x, Y + 0.003, z) for x, z in ((1.86, -0.46), (1.93, -0.38), (2.0, -0.4), (2.03, -0.5), (1.98, -0.6), (1.9, -0.62), (1.85, -0.7), (1.9, -0.8))], 0.0025, G.orange_cable)
    # spaghetti from the dock / switch to the back edge and down
    drape([(1.6, Y + 0.02, -0.2), (1.5, Y + 0.004, -0.32), (1.38, Y + 0.004, -0.44), (1.15, Y + 0.004, -0.52), (0.95, Y + 0.004, -0.72)], 0.9, [(0.95, -0.7), (1.05, -0.5)], G.cable)
    drape([(1.44, Y + 0.02, -0.46), (1.55, Y + 0.004, -0.6), (1.75, Y + 0.004, -0.62), (1.95, Y + 0.004, -0.8)], 2.02, [(1.98, -0.7), (1.9, -0.4)], G.cable)
    drape([(1.3, Y + 0.08, -0.3), (1.28, Y + 0.004, -0.2), (1.1, Y + 0.004, -0.22), (0.98, Y + 0.004, -0.4), (1.02, Y + 0.004, -0.6), (1.12, Y + 0.004, -0.8)], 1.16,
          [(1.0, -0.72), (0.85, -0.55)], G.white_cable, 0.0028)
    # white charger coil in front of the Waveshare box (photo 25)
    add([(1.3 + math.cos(i / 24 * math.pi * 4) * 0.04 + i * 0.002, Y + 0.004, -0.2 + math.sin(i / 24 * math.pi * 4) * 0.03) for i in range(25)], 0.0022, G.white_cable)
    # tangles on the rug under the desk (photos 13, 25, 26, 76)
    s = 21

    def rnd():
        nonlocal s
        s = s * 16807 % 2147483647
        return s / 2147483647
    for _ in range(2):
        x, z_edge = 0.5 + rnd() * 1.4, B - 0.005
        fx, fz = x + (rnd() - 0.5) * 0.5, -0.9 + rnd() * 0.9
        add([(x, Y + 0.003, z_edge + 0.08), (x, Y - 0.004, z_edge - 0.008), (x + (rnd() - 0.5) * 0.04, 0.6, z_edge - 0.012), (x + (rnd() - 0.5) * 0.06, 0.25, z_edge + 0.02),
             ((x + fx) / 2, 0.03, z_edge + 0.12), (fx, 0.012, fz), (fx + (rnd() - 0.5) * 0.4, 0.012, fz + (rnd() - 0.5) * 0.3)], 0.0028, G.cable)
    for i in range(5):
        cx, cz = 1.0 + rnd() * 0.8, -0.2 + rnd() * 0.45
        add([(cx + math.cos(k * 1.3) * (0.08 + rnd() * 0.12), 0.012, cz + math.sin(k * 1.3) * (0.06 + rnd() * 0.1)) for k in range(9)], 0.0028, G.white_cable if i % 2 else G.blue_cable)
    return b.build()


# ------------------------------------------------------------------------------------------ build
def build(ctx):
    G = gear_materials()
    ctx.add_model({"url": "/models/office-v2/desk-gear/drill.glb", "name": "dewalt-drill", "position": [1.955, Y, -0.54], "rotY": -math.pi / 2, "scale": 1.42})
    return bd.Compound(label="desk-gear", children=[
        focusrite(G), nalgene(G), trimmer(G), lacie(G), *black_laptop(G), sticker_laptop(G), walnut_stand(ctx), *camera_tripod(G), waveshare_box(G), headphones(G),
        *small_gear(G), *west_end(ctx, G), desk_cables(G),
    ])
