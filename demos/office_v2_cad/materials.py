"""CAD counterpart of office-v2/materials.ts."""
import functools
import math

import numpy as np

from packages.room_runtime_cad.materials import DOUBLE, LazyPalette, basic, canvas_tex, image_tex, materials, mulberry32, pbr, tex, textured

TAU = math.pi * 2


def rug_texture():
    """
    Navy Persian-style rug: a dense field of tiny muted florals and vines (reads as
    texture from standing height), a soft medallion, and layered borders.
    """
    def draw(c, s, _):
        rand = mulberry32(9)
        navy = "#1b2440"
        c.fill_style = navy
        c.fill_rect(0, 0, s, s)
        motif = ["#7c3b35", "#b9ab8c", "#4f6788", "#8c6a42", "#2c3a5e", "#2c3a5e", "#5d2f33"]

        def flower(x, y, r, color):
            c.fill_style = color
            for k in range(5):
                a = k / 5 * TAU
                c.begin_path()
                c.ellipse(x + math.cos(a) * r, y + math.sin(a) * r, r * 0.55, r * 0.3, a)
                c.fill()

        # vines
        c.line_width = 3
        for _i in range(260):
            c.stroke_style = motif[int(rand() * 3) + 2]
            c.global_alpha = 0.6
            x, y = rand() * s, rand() * s
            c.begin_path()
            c.move_to(x, y)
            for _k in range(4):
                nx, ny = x + (rand() - 0.5) * 120, y + (rand() - 0.5) * 120
                c.quadratic_curve_to((x + nx) / 2 + (rand() - 0.5) * 60, (y + ny) / 2 + (rand() - 0.5) * 60, nx, ny)
                x, y = nx, ny
            c.stroke()
        # dense small florals
        for _i in range(9000):
            c.global_alpha = 0.55 + rand() * 0.45
            flower(rand() * s, rand() * s, 2 + rand() * 6, motif[int(rand() * len(motif))])
        c.global_alpha = 0.85
        # soft central medallion
        for r, color in ((380, "#26335a"), (330, "#6b3533"), (290, navy), (200, "#7d5f3c"), (120, "#6b3533"), (60, "#b9ab8c")):
            c.fill_style = color
            c.begin_path()
            c.ellipse(s / 2, s / 2, r * 0.75, r * 1.15)
            c.fill()
        for _i in range(700):
            a, rr = rand() * TAU, rand() * 330
            flower(s / 2 + math.cos(a) * rr * 0.75, s / 2 + math.sin(a) * rr * 1.15, 2 + rand() * 5, motif[int(rand() * len(motif))])
        c.global_alpha = 1

        # borders: outer navy, wide rust band with florals, cream guard stripes
        def band(inset, width, color):
            c.stroke_style = color
            c.line_width = width
            c.stroke_rect(inset + width / 2, inset + width / 2, s - inset * 2 - width, s - inset * 2 - width)
        band(0, 40, "#222a44")
        band(40, 8, "#b9ab8c")
        band(48, 110, "#5a2a2d")
        band(158, 8, "#b9ab8c")
        for _i in range(900):
            t, side, d = rand(), int(rand() * 4), 60 + rand() * 90
            pos = t * s
            x, y = ((pos, d), (s - d, pos), (pos, s - d), (d, pos))[side]
            flower(x, y, 3 + rand() * 6, motif[int(rand() * len(motif))])
    return canvas_tex(2048, 2048, draw)


def outside_texture():
    """Basement window view: sky over a strip of lawn, shrubs and a fence"""
    def draw(c, s, _):
        rand = mulberry32(2)
        sky = c.create_linear_gradient(0, 0, 0, s * 0.55)
        sky.add_color_stop(0, "#dfeaf5")
        sky.add_color_stop(1, "#f4f6f2")
        c.fill_style = sky
        c.fill_rect(0, 0, s, s)
        for _i in range(120):
            c.fill_style = ["#6f9c55", "#86b067", "#4f7d3c", "#a9c78a"][int(rand() * 4)]
            c.begin_path()
            c.arc(rand() * s, s * 0.25 + rand() * s * 0.35, 8 + rand() * 22)
            c.fill()
        c.fill_style = "#9c8f7c"
        c.fill_rect(0, s * 0.62, s, s * 0.08)
        c.fill_style = "#7da35f"
        c.fill_rect(0, s * 0.7, s, s * 0.3)
    return canvas_tex(256, 256, draw)


def neon_texture(text, color):
    """Neon "HOT TIPS" sign as an emissive texture"""
    def draw(c, _w, _h):
        c.fill_style = "#000"
        c.fill_rect(0, 0, 512, 128)
        c.font = "bold 92px system-ui, sans-serif"
        c.text_align = "center"
        c.text_baseline = "middle"
        c.shadow_color = color
        c.shadow_blur = 24
        c.fill_style = color
        c.fill_text(text, 256, 68)
        c.shadow_blur = 0
        c.fill_style = "#fffbe0"
        c.fill_text(text, 256, 68)
    return canvas_tex(512, 128, draw)


def neon(text, color):
    return basic("neon", map=neon_texture(text, color), additive=True, fit=True)


def grid_texture():
    """Softbox diffuser seen through a black fabric honeycomb grid"""
    def draw(c, s, _):
        c.fill_style = "#fffaf0"
        c.fill_rect(0, 0, s, s)
        c.stroke_style = "#1a1a1a"
        c.line_width = 1.5
        for i in range(0, s + 1, 9):
            for a, b in (((i, 0), (i, s)), ((0, i), (s, i))):
                c.begin_path()
                c.move_to(*a)
                c.line_to(*b)
                c.stroke()
    return canvas_tex(256, 256, draw)


def screen_texture(kind):
    """kind: 'wallpaper' or 'code'"""
    def draw(c, s, _):
        if kind == "wallpaper":
            g = c.create_linear_gradient(0, 0, 0, s)
            g.add_color_stop(0, "#f1b6c8")
            g.add_color_stop(0.45, "#9ec5ef")
            g.add_color_stop(1, "#2f6cc2")
            c.fill_style = g
            c.fill_rect(0, 0, s, s)
            c.fill_style = "rgba(255,255,255,0.5)"
            for i in range(6):
                c.fill_rect(60 + i * 24, s - 16, 18, 10)
            return
        c.fill_style = "#16181f"
        c.fill_rect(0, 0, s, s)
        rand = mulberry32(5)
        colors = ["#c3c8d4", "#7fd1b9", "#e6c07b", "#61afef", "#c678dd"]
        for y in range(8, s, 6):
            x = 10 + int(rand() * 4) * 8
            while x < s - 20 and rand() > 0.15:
                w = 6 + rand() * 30
                c.fill_style = colors[int(rand() * len(colors))]
                c.fill_rect(x, y, w, 3)
                x += w + 4
    return canvas_tex(256, 256, draw)


def stex(f, rx=1, ry=None):
    """Shell texture. Generated offline: floor = Poly Haven oak_veneer_05 (CC0) laid as 1.22 x 0.19 m planks with
    per-plank crops/tint and V-groove bevels; paint = tileable orange-peel noise; view = photo 69 rectified"""
    return tex(f"office-v2/{f}", (rx, rx if ry is None else ry))


def paint(color, roughness=0.85, normal=0.16, name="paint"):
    """eggshell latex, roller-applied: fine orange peel in the normal map (tile 0.6 m)"""
    return pbr(name, color=color, roughness=roughness, roughness_map=stex("shell-paint_rough.jpg", 1 / 0.6), normal_map=stex("shell-paint_nor.jpg", 1 / 0.6),
               normal_scale=normal)


@functools.cache
def office_materials():
    base = materials()
    plain = lambda color, roughness=1.0, metalness=0.0, **kw: lambda: pbr("plain", color=color, roughness=roughness, metalness=metalness, **kw)
    screen = lambda kind: lambda: pbr(kind, color="#000000", emissive="#ffffff", emissive_intensity=0.9, emissive_map=screen_texture(kind), roughness=0.15, fit=True)

    def softbox_grid():
        t = grid_texture()
        return pbr("grid", map=t, emissive_map=t, emissive="#fff4e6", emissive_intensity=1.2, side=DOUBLE, fit=True)

    return LazyPalette({
        "wall": lambda: paint("#3d4045"),  # charcoal (sampled against photos 0, 6, 34, 91 under the new lighting)
        "ceiling": lambda: paint("#f2f1ee", 1, 0.1),  # flat ceiling white
        # semi-gloss trim paint: a faint brush/roller texture keeps highlights from looking like plastic
        "trim": lambda: pbr("trim", color="#f1f2f0", roughness=0.38, side=DOUBLE, normal_map=stex("shell-paint_nor.jpg", 2.5), normal_scale=0.12),
        "door": lambda: pbr("door", color="#f2f3f3", roughness=0.34, normal_map=stex("shell-paint_nor.jpg", 2.5), normal_scale=0.15),
        # laminate planks (tile 2.44 x 2.28 m, planks along x), satin wear layer
        "floor": lambda: pbr("floor", color="#908f8c", map=stex("shell-floor_diff.jpg", 1 / 2.44, 1 / 2.28), normal_map=stex("shell-floor_nor.jpg", 1 / 2.44, 1 / 2.28),
                             normal_scale=(0.9, -0.9), roughness_map=stex("shell-floor_rough.jpg", 1 / 2.44, 1 / 2.28), roughness=1),
        # window jamb extensions: unfinished light pine plywood (photos 21, 69, 81)
        "jamb_pine": lambda: textured("#ead6b4", "oak", 1.6, diffuse=False, normal_scale=0.35, roughness=0.7),
        "vinyl": plain("#f3f3f0", 0.3),
        "pot_lens": lambda: basic("lens", "#fff3df", 9),
        "pot_lens_off": plain("#e9e1d4", 0.35),
        "pot_baffle": plain("#f6f5f2", 0.55, side=DOUBLE),
        "hinge_brass": plain("#c8a15a", 0.28, 1),
        "hinge_black": plain("#141414", 0.45, 0.5),
        "rug": lambda: pbr("rug", map=rug_texture(), roughness=1, normal_map=tex("carpet_nor.jpg", 1.2), normal_scale=0.6, fit=True),
        "acoustic": lambda: textured("#3d3f44", "wool", 3, normal_scale=1.2),
        "cabinet": lambda: paint("#2b3240", 0.55),  # dark navy built-ins
        "walnut": lambda: textured("#7a4a2c", "oak", 1.2, roughness=0.45),
        "butcher_block": lambda: textured("#e9c48f", "oak", 2.5, roughness=0.6),
        "black_metal": plain("#1a1a1c", 0.45, 0.6),
        "black_plastic": plain("#141416", 0.5),
        "leather": lambda: textured("#111113", "leather", 2, roughness=0.55),
        "green_screen": lambda: textured("#138a2e", "linen", 3, roughness=1, side=DOUBLE),
        "wire": plain("#e9e9e9", 0.35, 0.7),
        "clear_bin": plain("#dfe8ee", 0.15, opacity=0.45),
        "cd": plain("#c9ccd2", 0.25, 0.9),
        "screen": plain("#0d1522", 0.1, emissive="#6f9fd8", emissive_intensity=0.35),
        "screen_wallpaper": screen("wallpaper"),
        "screen_code": screen("code"),
        "softbox_white": plain("#ffffff", emissive="#fff6e8", emissive_intensity=1.4, side=DOUBLE),
        "softbox_black": plain("#111111", 0.7, side=DOUBLE),
        "softbox_grid": softbox_grid,
        "pot_white": plain("#f2f2f0", 0.3),
        "leaf": plain("#23461f", 0.5, side=DOUBLE),
        "neon": lambda: neon("HOT TIPS", "#ffe23a"),
        "led_blue": lambda: basic("led", "#4d63ff"),
        # daylight view through the basement windows (photo 69: garden over a corrugated window well), HDR-bright
        "outside": lambda: basic("outside", "#ffffff", 1.25, map=stex("shell-window-view.jpg")),
        "outside_fallback": lambda: basic("outside", map=outside_texture()),
        "glass": plain("#dfe8ee", 0.03, opacity=0.06),
        "steel": plain("#b9bcc0", 0.3, 1),
        "cardboard": plain("#b98d5c", 0.95),
        "red": plain("#c8211f", 0.4),
        "orange": plain("#e8601c", 0.35),
        "yellow": plain("#f4c21a", 0.4),
        "silver": lambda: base.silver,
        "printer_grey": plain("#4a4c50", 0.5),
        "poster_paper": plain("#efe6cf", 0.9),
    })
