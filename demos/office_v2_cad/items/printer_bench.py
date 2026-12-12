"""North-west wing printer bench: butcher-block workbench on a steel frame, Bambu P2S with riser and AMS 2 Pro,
bench clutter (each piece a part of its own), Bud Light fridge, drum, wire tray with chip bag, six-pack,
a Decora switch on the north wall and an outlet on the west wall."""
import functools
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad.helpers import group
from packages.room_runtime_cad.materials import DOUBLE, canvas_tex, height_tex, mulberry32, pbr, tex, textured

from ._lounge_geo import Batch, _box, apply, cyl, extruded, grid_geo, lathe, mat4, planar, rbox, rrect, tube

BX0, BX1, BZ0, BZ1, TOP = -2.875, -2.1, -3.16, -1.55, 0.98  # bench top: x, z extents and surface height
THK = 0.038
W, D, H = 0.415, 0.41, 0.478  # printer
PRINTER_AT = ((-2.652, TOP, -2.762), (0, math.pi / 2, 0))
CLEAR = ("pbench-glass", "pbench-ptfe", "pbench-lid", "pbench-flange", "pbench-clear", "pbench-clearlid", "pbench-amber", "pbench-greenglass",
         "pbench-fridgeglass", "pbench-#d9892a")


# ---- materials ---------------------------------------------------------------------------------

@functools.cache
def S(color, rough=0.5, metal=0.0, **v):
    """One material object per finish."""
    key = "-".join(str(x) for x in (color, rough, metal, *sorted(v.items())))
    return pbr(f"pbench-{key}", color=color, roughness=rough, metalness=metal, **v)


@functools.cache
def FIL(color, rough=0.4):
    return pbr(f"pbench-fil-{color}-{rough}", color=color, roughness=rough, clearcoat=0.35, clearcoat_roughness=0.3,
               normal_map=winding_normal(), fit=True)


def winding_normal():
    """16 grooves of wound filament along the spool axis."""
    row = 150 + 90 * np.sin(np.arange(128) / 128 * 2 * math.pi * 16)
    return height_tex(np.tile((row / 255)[:, None], (1, 8)), strength=0.6 * 3, repeat=(1, 2))


def label_pair(text, color):
    def draw(fg):
        def f(c, w, h):
            if fg:
                c.fill_style = "#000"
                c.fill_rect(0, 0, w, h)
            c.fill_style = "#fff" if fg else color
            c.font = '600 34px "Helvetica Neue", Arial, sans-serif'
            c.text_baseline = "middle"
            c.fill_text(text, 8, h / 2 + 2)
        return f
    return canvas_tex(512, 64, draw(False)), canvas_tex(512, 64, draw(True))


@functools.cache
def label_mat(text, color="#55595e"):
    m, a = label_pair(text, color)
    return pbr(f"pbench-label-{text}", map=m, alpha_map=a, opacity=0.999, roughness=0.4, fit=True)


def mat_texture():
    def draw(c, w, h):
        ppm = w / 0.62
        c.fill_style = "#1d5a43"
        c.fill_rect(0, 0, w, h)
        rand = mulberry32(5)
        for _ in range(1800):
            c.fill_style = f"rgba({'255,255,255' if rand() > 0.5 else '0,0,0'},{0.03 + rand() * 0.04})"
            c.fill_rect(rand() * w, rand() * h, 1 + rand() * 3, 1 + rand() * 3)
        c.stroke_style = "rgba(160,210,190,0.18)"
        c.line_width = 1
        for _ in range(60):
            x, y, a, ln = rand() * w, rand() * h, rand() * math.pi, 20 + rand() * 140
            c.begin_path()
            c.move_to(x, y)
            c.line_to(x + math.cos(a) * ln, y + math.sin(a) * ln)
            c.stroke()
        m0 = 0.02 * ppm
        for vertical, count, hi in ((True, 580, h - m0), (False, 380, w - m0)):
            for mm in range(0, count + 1, 10):
                p = m0 + mm / 1000 * ppm
                c.stroke_style = "rgba(214,236,206,0.75)" if mm % 50 == 0 else "rgba(200,228,200,0.35)"
                c.line_width = 1.6 if mm % 50 == 0 else 0.9
                c.begin_path()
                c.move_to(*((p, m0) if vertical else (m0, p)))
                c.line_to(*((p, hi) if vertical else (hi, p)))
                c.stroke()
        c.stroke_style = "rgba(230,220,120,0.4)"
        c.line_width = 1.2
        c.begin_path()
        c.move_to(m0, h - m0)
        c.line_to(m0 + (h - 2 * m0), m0)
        c.stroke()
        c.fill_style = "rgba(225,240,220,0.85)"
        c.font = "11px Arial, sans-serif"
        for cm in range(59):
            c.fill_text(str(cm), m0 + cm / 100 * ppm - 4, m0 - 3)
        c.font = "bold 18px Arial, sans-serif"
        c.fill_text("A2  CUTTING MAT", w - 210, h - 6)
    return canvas_tex(1024, 694, draw)


def screen_texture():
    def draw(c, w, h):
        c.fill_style = "#101214"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#1b1f22"
        c.fill_rect(0, 0, w, 36)
        c.fill_style = "#7fbf7a"
        c.font = "18px Arial"
        c.fill_text("P2S", 12, 24)
        c.fill_style = "#9aa0a6"
        c.fill_text("Idle", w - 60, 24)
        c.fill_style = "#23282c"
        c.fill_rect(20, 60, 150, 150)
        c.fill_style = "#e7792b"
        c.begin_path()
        c.move_to(60, 180)
        c.line_to(95, 90)
        c.line_to(130, 180)
        c.fill()
        c.stroke_style = "#00ae42"
        c.line_width = 10
        c.begin_path()
        c.arc(330, 135, 60, -math.pi / 2, math.pi * 1.1)
        c.stroke()
        c.fill_style = "#e8eaec"
        c.font = "bold 30px Arial"
        c.fill_text("100%", 295, 146)
        c.fill_style = "#2a2f33"
        for i in range(4):
            c.fill_rect(20 + i * 124, 240, 108, 44)
        c.fill_style = "#00ae42"
        c.fill_rect(20, 240, 108, 44)
    return canvas_tex(512, 300, draw)


def tablet_texture():
    def draw(c, w, h):
        g = c.create_linear_gradient(0, 0, w, h)
        g.add_color_stop(0, "#9fc6ee")
        g.add_color_stop(1, "#3d6fb4")
        c.fill_style = g
        c.fill_rect(0, 0, w, h)
        c.fill_style = "rgba(255,255,255,0.92)"
        c.fill_rect(24, 30, w - 48, 150)
        c.fill_style = "#2d3a4a"
        for i in range(6):
            c.fill_rect(40, 48 + i * 20, 120 + (i * 53) % 160, 8)
        rand = mulberry32(3)
        for i in range(12):
            c.fill_style = ["#f25f4c", "#ffd24c", "#6fd08c", "#ffffff", "#8a7cf0"][i % 5]
            c.begin_path()
            c.round_rect(28 + (i % 6) * 56, 200 + i // 6 * 42, 34 + rand() * 4, 30, 8)
            c.fill()
    return canvas_tex(384, 288, draw)


def six_pack_texture():
    def draw(c, w, h):
        c.fill_style = "#f1efe8"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#1f5a3a"
        c.fill_rect(0, h - 58, w, 58)
        c.fill_style = "#c8a24a"
        c.fill_rect(0, h - 62, w, 4)
        c.fill_style = "#1f3d6b"
        c.font = "bold 44px Georgia, serif"
        c.fill_text("Pilsner", 150, 120)
        c.font = "20px Arial"
        c.fill_text("6 x 341 mL", 190, 160)
        c.fill_style = "#ffffff"
        c.font = "bold 22px Arial"
        c.fill_text("CRAFT LAGER", 170, h - 22)
    return canvas_tex(512, 256, draw)


def chip_texture():
    def draw(c, w, h):
        g = c.create_linear_gradient(0, 0, 0, h)
        g.add_color_stop(0, "#dfe9f3")
        g.add_color_stop(1, "#8fb1d6")
        c.fill_style = g
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#e5c14a"
        c.begin_path()
        c.ellipse(w * 0.5, h * 0.6, 70, 48, 0.2, 0, math.pi * 2)
        c.fill()
        c.fill_style = "#1d3f7a"
        c.font = "bold 40px Arial"
        c.fill_text("KETTLE", 50, 70)
        c.fill_style = "#c0392b"
        c.fill_rect(0, h - 26, w, 10)
    return canvas_tex(256, 256, draw)


@functools.cache
def materials():
    T = "office-v2/printer-bench-butcher"
    names = (("map", "diff"), ("normal_map", "nor"), ("roughness_map", "rough"))
    base = dict(normal_scale=0.5, color="#fbf3e6", roughness=1, clearcoat=0.25, clearcoat_roughness=0.5)
    block = {**base, **{k: tex(f"{T}_{s}.jpg", 2) for k, s in names}}
    edge = {**base, **{k: tex(f"{T}_{s}.jpg", 2, 90) for k, s in names}}
    screen = screen_texture()
    bud = tex("office-v2/printer-bench-budlight.jpg")
    P = lambda name, color, rough=0.5, metal=0.0, **v: pbr(f"pbench-{name}", color=color, roughness=rough, metalness=metal, **v)
    return dict(
        block=pbr("pbench-block", **block), blockEdge=pbr("pbench-blockedge", **edge),
        steel=P("steel", "#151618", 0.48, 0.55, clearcoat=0.35, clearcoat_roughness=0.5), rubber=P("rubber", "#0c0c0d", 0.85),
        silver=P("silver", "#d0d3d6", 0.4, 0.35, clearcoat=0.25, clearcoat_roughness=0.4),
        silverLight=P("silverlight", "#dfe2e5", 0.3, 0.4, clearcoat=0.4, clearcoat_roughness=0.25),
        bezel=P("bezel", "#dcdee0", 0.35, 0.3, clearcoat=0.3), darkTrim=P("darktrim", "#1c1e21", 0.45, 0.2),
        interior=P("interior", "#474c52", 0.7, 0.2, side=DOUBLE), interiorFloor=P("interiorfloor", "#34373b", 0.7, 0.2),
        plate=P("plate", "#8d8677", 0.55, 0.45, clearcoat=0.2), rod=P("rod", "#c9ccd0", 0.25, 1.0),
        carbon=P("carbon", "#141517", 0.35, 0.2, clearcoat=0.6), toolhead=P("toolhead", "#2c2f33", 0.45, 0.1),
        toolheadFace=P("toolheadface", "#9ea3a9", 0.35, 0.4, clearcoat=0.4),
        led=P("led", "#ffffff", 0.5, emissive="#fff4e2", emissive_intensity=2.2),
        glass=P("glass", "#56646c", 0.04, opacity=0.3, side=DOUBLE, clearcoat=1, clearcoat_roughness=0.03),
        doorFrame=P("doorframe", "#0f1012", 0.4, 0.2),
        screen=pbr("pbench-screen", map=screen, emissive_map=screen, emissive_intensity=0.3, roughness=0.08, clearcoat=1, color="#3b3f44", fit=True),
        ptfe=P("ptfe", "#f4f6f8", 0.25, opacity=0.75), riser=P("riser", "#65768b", 0.45, 0.15, clearcoat=0.3),
        yellow=P("yellow", "#f5d21c", 0.38, clearcoat=0.5, clearcoat_roughness=0.3), black=P("black", "#0d0e10", 0.55),
        amsBody=P("amsbody", "#3b3e43", 0.45, 0.1, clearcoat=0.3), amsGrey=P("amsgrey", "#b9bdc2", 0.38, 0.25, clearcoat=0.3),
        amsEnd=P("amsend", "#9da2a8", 0.3, 0.55, clearcoat=0.3),
        lid=P("lid", "#3a2a20", 0.12, opacity=0.45, side=DOUBLE, clearcoat=1, clearcoat_roughness=0.05),
        flange=P("flange", "#1c1d20", 0.25, opacity=0.85, clearcoat=0.8), cardboard=P("cardboard", "#c7a476", 0.9),
        teal=P("teal", "#39c4cf", 0.35, clearcoat=0.4), tealFil=FIL("#2fb5c9", 0.35),
        whitePrint=P("whiteprint", "#eeede8", 0.55), orangePrint=P("orangeprint", "#f06a1f", 0.5), redPrint=P("redprint", "#c8232a", 0.45),
        clear=P("clear", "#e8eff3", 0.22, opacity=0.28, side=DOUBLE, clearcoat=0.6),
        clearLid=P("clearlid", "#eef3f6", 0.3, opacity=0.5, clearcoat=0.6), label=P("labelpaper", "#f4f2ea", 0.8),
        mat=pbr("pbench-cuttingmat", map=mat_texture(), roughness=0.85, fit=True),
        amber=P("amber", "#5a2e0e", 0.05, opacity=0.88, clearcoat=1), greenGlass=P("greenglass", "#1f4a24", 0.05, opacity=0.9, clearcoat=1),
        cap=P("cap", "#1a1a1a", 0.4, 0.4), goldCap=P("goldcap", "#c9a24a", 0.3, 0.9),
        mug=P("mug", "#141415", 0.3, clearcoat=0.8, clearcoat_roughness=0.2), aluminium=P("aluminium", "#b9bcc0", 0.38, 0.85),
        tabletScreen=pbr("pbench-tabletscreen", map=tablet_texture(), emissive="#ffffff", emissive_intensity=0.55, roughness=0.1, fit=True),
        cork=P("cork", "#b48a5c", 0.85), red=P("red", "#c01f26", 0.3, 0.2, clearcoat=0.8), blue=P("blue", "#2a4fc0", 0.4),
        tapeYellow=P("tapeyellow", "#f2c318", 0.4, clearcoat=0.3), orange=P("orange", "#ee6a1f", 0.45), pink=P("pink", "#ff5fa8", 0.4),
        fridgeBody=P("fridgebody", "#101113", 0.6, 0.3), fridgeFrame=P("fridgeframe", "#c5c8cc", 0.32, 0.85),
        fridgeInside=pbr("pbench-fridgeinside", map=bud, emissive_map=bud, emissive_intensity=0.5, roughness=0.6, fit=True),
        fridgeGlass=P("fridgeglass", "#ffffff", 0.03, opacity=0.05, clearcoat=1),
        drum=textured("#b86f3b", "oak", 1.5, roughness=0.42, clearcoat=0.5, clearcoat_roughness=0.35),
        drumBand=P("drumband", "#7a4424", 0.4, clearcoat=0.4),
        sixPack=pbr("pbench-sixpack", map=six_pack_texture(), roughness=0.8, fit=True),
        chips=pbr("pbench-chips", map=chip_texture(), roughness=0.25, metalness=0.35, clearcoat=0.6, fit=True),
        plasticWhite=P("plasticwhite", "#f3f3f0", 0.35, clearcoat=0.3), cord=P("cord", "#f2f2ee", 0.5),
        screenDark=P("screendark", "#0a0c0f", 0.05, clearcoat=1, emissive="#3c5872", emissive_intensity=0.25),
    )


# ---- geometry ----------------------------------------------------------------------------------

class Kit(Batch):
    """Batch with the upstream kit's call forms: (material, ..., centre, rot) with rot = (x, y, z) in YXZ order."""

    def box(self, m, size, c, rot=(0, 0, 0)):
        return self.add(_box(*size), m, mat4(c, rot, order="YXZ"))

    def rbox(self, m, size, r, c, rot=(0, 0, 0), seg=2):
        return self.add(rbox(*size, min(r, min(size) / 2 - 1e-4)), m, mat4(c, rot, order="YXZ"))

    def cyl(self, m, r, h, c, rot=(0, 0, 0), seg=24, rb=None, open=False):
        return self.add(cyl(r, r if rb is None else rb, h, seg, open), m, mat4(c, rot, order="YXZ"))

    def lathe(self, m, pts, c, seg=32, rot=(0, 0, 0)):
        return self.add(lathe(pts, seg), m, mat4(c, rot, order="YXZ"))

    def tube(self, m, pts, r, closed=False):
        return self.add(tube(pts, r, closed=closed), m)

    def extrude(self, m, face, depth, c, rot=(0, 0, 0), bevel=0.0):
        return self.add(extruded(face, depth, bevel), m, mat4(c, rot, order="YXZ"))

    def frame(self, pos, rot, fn):
        self.push(mat4(pos, rot, order="YXZ"))
        fn()
        self.pop()


def at(face, x, y):
    return face.moved(bd.Location((x * 1000, 0, y * 1000)))


def panel(x, y, w, h, r, holes):
    """Rounded rectangle with rounded holes [x, y, w, h, r], a face in the room's x/y plane."""
    f = at(rrect(w, h, r), x + w / 2, y + h / 2)
    if holes:
        f = (f - bd.Compound([at(rrect(hw, hh, min(hr, hw / 2, hh / 2)), hx + hw / 2, hy + hh / 2) for hx, hy, hw, hh, hr in holes])).faces()[0]
    return f


def cad(x, y, z):
    return bd.Vector(1000 * x, -1000 * z, 1000 * y)


def arch(a, rl, n=24):
    """Half ellipse over the x axis: depth half-extent a, height rl; points in the plane x = 0 (CAD frame)."""
    return [cad(0, rl * math.sin(s), a * math.cos(s)) for s in np.linspace(0, math.pi, n + 1)]


def spool(k, fil, fl, cx, cy, cz, r=0.1, w=0.066, fill=0.085):
    rot = (0, 0, math.pi / 2)
    k.cyl(fil, fill, w - 0.008, (cx, cy, cz), rot, 40)
    for s in (-1, 1):
        k.cyl(fl, r, 0.003, (cx + s * (w / 2 - 0.0015), cy, cz), rot, 40)
    k.cyl(fl, 0.028, w, (cx, cy, cz), rot, 20, 0.028, True)


def bottle(k, glass, capm, r, h, neck=0.3):
    b = h * (1 - neck)
    k.lathe(glass, [[0, 0], [r * 0.92, 0], [r, 0.006], [r, b * 0.92], [r * 0.9, b], [r * 0.42, b + h * neck * 0.55], [r * 0.36, h - 0.012],
                    [r * 0.4, h - 0.006], [0, h - 0.006]], (0, 0, 0), 24)
    k.cyl(capm, r * 0.42, 0.014, (0, h - 0.004, 0), (0, 0, 0), 16)


def build(ctx):
    M = materials()
    mat = type("Mat", (), M)  # attribute access as upstream
    rand = mulberry32(4242)
    parts = []

    def add(g):
        parts.append(g)
        for c in g.children:
            if any(c.label.split(":", 1)[-1].startswith(t) for t in CLEAR):
                ctx.shadows[c.label] = [False, True]
        return g

    # 1. workbench
    k = Kit("workbench")
    k.add(_box(BX1 - BX0, THK, BZ1 - BZ0), mat.block, mat4(((BX0 + BX1) / 2, TOP - THK / 2, (BZ0 + BZ1) / 2)),
          paint={"left": mat.blockEdge, "right": mat.blockEdge})
    leg_h = TOP - THK - 0.012
    for x, z in ((BX1 - 0.045, BZ1 - 0.04), (BX1 - 0.045, BZ0 + 0.04), (BX0 + 0.04, BZ1 - 0.04), (BX0 + 0.04, BZ0 + 0.04)):
        k.rbox(mat.steel, (0.05, leg_h, 0.05), 0.004, (x, 0.012 + leg_h / 2, z))
        k.cyl(mat.rubber, 0.02, 0.012, (x, 0.006, z), seg=16)
        k.box(mat.steel, (0.07, 0.004, 0.07), (x, TOP - THK - 0.002, z))
    ay, zc = TOP - THK - 0.03, (BZ0 + BZ1) / 2
    k.box(mat.steel, (0.004, 0.06, BZ1 - BZ0 - 0.07), (BX1 - 0.04, ay, zc))
    k.box(mat.steel, (0.035, 0.004, BZ1 - BZ0 - 0.07), (BX1 - 0.057, TOP - THK - 0.002, zc))
    k.box(mat.steel, (0.004, 0.06, BZ1 - BZ0 - 0.07), (BX0 + 0.04, ay, zc))
    for z in (BZ0 + 0.04, BZ1 - 0.04):
        k.box(mat.steel, (BX1 - BX0 - 0.1, 0.06, 0.004), ((BX0 + BX1) / 2, ay, z))
    for z in np.arange(BZ0 + 0.2, BZ1 - 0.1, 0.15):
        k.box(mat.black, (0.001, 0.008, 0.03), (BX1 - 0.0375, ay, z))
    k.box(mat.steel, (BX1 - BX0 - 0.1, 0.04, 0.004), ((BX0 + BX1) / 2, TOP - THK - 0.02, -2.55))
    tx0, tx1, tz0, tz1, ty = BX0 + 0.02, BX0 + 0.22, -2.28, -1.8, 0.83
    for x in np.arange(tx0, tx1 + 1e-3, 0.04):
        k.cyl(mat.steel, 0.0025, tz1 - tz0, (x, ty, (tz0 + tz1) / 2), (math.pi / 2, 0, 0), 6)
    for z in np.arange(tz0, tz1 + 1e-3, 0.08):
        k.cyl(mat.steel, 0.0025, tx1 - tx0, ((tx0 + tx1) / 2, ty - 0.004, z), (0, 0, math.pi / 2), 6)
    for z in (tz0, tz1):
        k.cyl(mat.steel, 0.003, tx1 - tx0, ((tx0 + tx1) / 2, ty + 0.05, z), (0, 0, math.pi / 2), 6)
        k.cyl(mat.steel, 0.003, TOP - THK - ty, (tx0 + 0.01, (TOP - THK + ty) / 2, z), seg=6)
        k.cyl(mat.steel, 0.003, 0.05, (tx1, ty + 0.025, z), seg=6)
    k.cyl(mat.steel, 0.003, tz1 - tz0, (tx1, ty + 0.05, (tz0 + tz1) / 2), (math.pi / 2, 0, 0), 6)
    ux0, ux1, uz0, uz1, uy0, uy1 = -2.84, -2.5, -3.06, -2.8, 0.6, 0.915
    k.rbox(mat.black, (ux1 - ux0, uy1 - uy0, uz1 - uz0), 0.008, ((ux0 + ux1) / 2, (uy0 + uy1) / 2, (uz0 + uz1) / 2))
    for z in (uz0 - 0.004, uz1 + 0.004):
        k.box(mat.steel, (0.3, 0.02, 0.004), ((ux0 + ux1) / 2, uy1 + 0.012, z))
    k.rbox(mat.plasticWhite, (0.004, 0.07, 0.1), 0.002, (ux1 + 0.002, 0.83, -2.93))
    k.box(mat.screenDark, (0.002, 0.055, 0.085), (ux1 + 0.0045, 0.83, -2.93))
    for i in range(4):
        k.box(mat.darkTrim, (0.002, 0.004, 0.2), (ux1 + 0.001, 0.66 + i * 0.02, -2.93))
    add(k.build("bench-frame"))

    # 2. Bambu P2S, riser and AMS 2 Pro
    k = Kit("bambu-p2s")
    k.push(mat4(*PRINTER_AT, order="YXZ"))
    y0 = 0.012
    hb = H - y0
    for sx in (-1, 1):
        for sz in (-1, 1):
            k.cyl(mat.rubber, 0.016, y0, (sx * (W / 2 - 0.045), y0 / 2, sz * (D / 2 - 0.045)), seg=16)
    sh = hb - 0.016
    for s in (-1, 1):
        k.rbox(mat.silver, (0.014, sh, D), 0.005, (s * (W / 2 - 0.007), y0 + sh / 2, 0))
    k.box(mat.silver, (W - 0.028, sh, 0.01), (0, y0 + sh / 2, -D / 2 + 0.005))
    k.rbox(mat.silver, (W, 0.016, D), 0.006, (0, H - 0.008, 0))
    k.box(mat.darkTrim, (W - 0.028, 0.02, D - 0.03), (0, y0 + 0.01, 0))
    ox0, ox1, oy0, oy1 = -W / 2 + 0.058, W / 2 - 0.024, 0.05, H - 0.08
    k.extrude(mat.bezel, panel(-W / 2, y0, W, hb, 0.01, [(ox0, oy0, ox1 - ox0, oy1 - oy0, 0.006)]), 0.018, (0, 0, D / 2 - 0.02), bevel=0.002)
    k.rbox(mat.silverLight, (0.052, hb - 0.004, 0.034), 0.013, (-W / 2 + 0.028, y0 + hb / 2, D / 2 - 0.014))
    k.rbox(mat.silverLight, (0.024, hb - 0.004, 0.03), 0.008, (W / 2 - 0.013, y0 + hb / 2, D / 2 - 0.013))
    # chamber liner: open at the front so the door opening shows the inside
    liner = _box(W - 0.03, oy1 - oy0 + 0.01, D - 0.032)
    k.add(bd.Shell([f for f in liner.faces() if f.normal_at().Y > -0.99]), mat.interior, mat4((0, (oy0 + oy1) / 2, -0.004)))
    k.box(mat.interiorFloor, (W - 0.03, 0.004, D - 0.04), (0, oy0 + 0.002, -0.005))
    bed = 0.2
    k.rbox(mat.darkTrim, (0.275, 0.014, 0.275), 0.004, (0, bed, -0.02))
    k.box(mat.plate, (0.258, 0.002, 0.258), (0, bed + 0.008, -0.02))
    k.box(mat.darkTrim, (0.02, 0.004, 0.012), (0, bed + 0.009, 0.115))
    for x, z in ((-0.17, -0.17), (0.17, -0.17), (-0.17, 0.12), (0.17, 0.12)):
        k.cyl(mat.rod, 0.005, oy1 - oy0, (x, (oy0 + oy1) / 2, z), seg=10)
    k.box(mat.darkTrim, (0.36, 0.012, 0.03), (0, bed - 0.012, -0.17))
    gy = oy1 - 0.045
    for s in (-1, 1):
        k.box(mat.darkTrim, (0.016, 0.02, D - 0.06), (s * (W / 2 - 0.035), gy, -0.01))
    k.box(mat.carbon, (W - 0.07, 0.016, 0.014), (0, gy, 0.02))
    thx = 0.05
    k.rbox(mat.toolhead, (0.062, 0.08, 0.058), 0.008, (thx, gy - 0.018, 0.045))
    k.rbox(mat.toolheadFace, (0.054, 0.054, 0.006), 0.006, (thx, gy - 0.02, 0.075))
    k.cyl(mat.darkTrim, 0.013, 0.004, (thx, gy - 0.02, 0.079), (math.pi / 2, 0, 0), 20)
    k.box(mat.led, (0.012, 0.003, 0.002), (thx, gy + 0.012, 0.079))
    k.cyl(mat.rod, 0.0035, 0.014, (thx, gy - 0.065, 0.045), (0, 0, 0), 8, 0.0015)
    k.tube(mat.ptfe, [(thx, gy + 0.02, 0.04), (thx - 0.01, gy + 0.05, 0.0), (-0.05, gy + 0.06, -0.12), (-0.13, gy + 0.05, -0.18)], 0.003)
    k.box(mat.led, (ox1 - ox0 - 0.03, 0.005, 0.008), ((ox0 + ox1) / 2, oy1 - 0.006, D / 2 - 0.04))
    k.box(mat.darkTrim, (0.05, 0.04, 0.03), (-W / 2 + 0.05, oy0 + 0.02, -D / 2 + 0.04))
    dw, dh = ox1 - ox0 + 0.012, oy1 - oy0 + 0.012

    def door():
        ring = panel(0, oy0 - 0.006, dw, dh, 0.005, [(0.008, oy0 + 0.002, dw - 0.016, dh - 0.016, 0.003)])
        k.extrude(mat.doorFrame, ring, 0.005, (0, 0, -0.0025))
        k.box(mat.glass, (dw - 0.012, dh - 0.012, 0.004), (dw / 2, oy0 - 0.006 + dh / 2, 0))
        k.box(mat.doorFrame, (0.006, 0.08, 0.012), (dw - 0.01, (oy0 + oy1) / 2, 0.008))
    k.frame((ox0 - 0.004, 0, D / 2 + 0.004), (0, -0.36, 0), door)

    def touch():
        k.rbox(mat.bezel, (0.13, 0.08, 0.014), 0.006, (0, 0, 0))
        k.box(mat.darkTrim, (0.112, 0.064, 0.002), (0, 0.002, 0.0072))
        k.add(_box(0.112, 0.064, 0.0004), mat.screen, mat4((0, 0.002, 0.0082)))
    k.frame((-0.045, H - 0.03, D / 2 + 0.014), (-0.3, 0, 0), touch)
    k.box(mat.darkTrim, (0.05, 0.02, 0.012), (-0.045, H - 0.07, D / 2 + 0.004))
    k.cyl(mat.darkTrim, 0.009, 0.014, (-W / 2 - 0.006, 0.335, D / 2 - 0.075), (0, 0, math.pi / 2), 16)
    k.cyl(mat.rod, 0.011, 0.016, (-W / 2 - 0.008, 0.28, D / 2 - 0.075), (0, 0, math.pi / 2), 16)
    k.rbox(mat.darkTrim, (0.003, 0.085, 0.034), 0.004, (-W / 2 - 0.0005, 0.19, D / 2 - 0.06))
    k.box(mat.bezel, (0.001, 0.026, 0.012), (-W / 2 - 0.002, 0.205, D / 2 - 0.06))
    k.tube(mat.cord, [(-W / 2 + 0.02, 0.44, -D / 2 - 0.005), (-W / 2 - 0.03, 0.4, -D / 2 + 0.02), (-W / 2 - 0.02, 0.3, -D / 2 + 0.1),
                      (-W / 2 + 0.01, 0.27, -D / 2 - 0.01)], 0.0035)
    k.tube(mat.ptfe, [(-0.1, H - 0.01, -D / 2 + 0.03), (-0.12, H + 0.06, -D / 2 - 0.02), (-0.05, H + 0.15, -D / 2 - 0.01)], 0.003)

    # riser
    rz, rd, rw, ry, rh = -0.02, D - 0.05, W - 0.006, H, 0.068
    rf = rz + rd / 2
    py, ph = ry + 0.008, rh - 0.018
    k.box(mat.riser, (rw, 0.008, rd), (0, ry + 0.004, rz))
    win_y, win_h = ry + 0.013, 0.04
    nf, ww = 5, 0.058
    gap = (rw - 0.03 - nf * ww) / (nf - 1)
    front_holes = [(-rw / 2 + 0.015 + i * (ww + gap), win_y, ww, win_h, 0.009) for i in range(nf)]
    k.extrude(mat.riser, panel(-rw / 2 + 0.008, py, rw - 0.016, ph, 0.003, front_holes), 0.008, (0, 0, rf - 0.008))
    k.extrude(mat.riser, panel(-rw / 2 + 0.008, py, rw - 0.016, ph, 0.003, []), 0.008, (0, 0, rz - rd / 2))
    for s in (-1, 1):
        side_holes = [(-rd / 2 + 0.02, win_y, 0.15, win_h, 0.01), (0.02, win_y, 0.15, win_h, 0.01)]
        k.extrude(mat.riser, panel(-rd / 2, py, rd, ph, 0.003, side_holes), 0.008, (s * (rw / 2 - 0.004) - 0.004, 0, rz), (0, math.pi / 2, 0))
        for hx, hy, hw, hh, _ in side_holes:
            k.extrude(mat.yellow, panel(hx - 0.004, hy - 0.004, hw + 0.008, hh + 0.008, 0.012, [(hx, hy, hw, hh, 0.01)]), 0.003,
                      (s * (rw / 2 + 0.001) - 0.0015, 0, rz), (0, math.pi / 2, 0))
    for hx, hy, hw, hh, _ in front_holes:
        k.extrude(mat.yellow, panel(hx - 0.004, hy - 0.004, hw + 0.008, hh + 0.008, 0.012, [(hx, hy, hw, hh, 0.009)]), 0.003, (0, 0, rf))
    k.box(mat.black, (rw - 0.03, rh - 0.01, rd - 0.03), (0, ry + rh / 2, rz))
    k.box(mat.riser, (rw, 0.01, rd), (0, ry + rh - 0.005, rz))
    lid_y = ry + rh + 0.017
    for s in (-1, 1):
        k.rbox(mat.yellow, (rw / 2 - 0.012, 0.034, rd - 0.01), 0.008, (s * (rw / 4 + 0.001), lid_y, rz + 0.008))
        k.box(mat.black, (0.05, 0.008, 0.014), (s * (rw / 4 + 0.001) - 0.03, lid_y + 0.014, rf + 0.004))

    # AMS 2 Pro
    a0, aw, ad, az = lid_y + 0.017, 0.395, 0.29, -0.02
    af = az + ad / 2
    k.rbox(mat.amsBody, (aw - 2 * 0.032, 0.088, ad), 0.012, (0, a0 + 0.044, az))
    for s in (-1, 1):
        k.rbox(mat.amsEnd, (0.032, 0.115, ad + 0.004), 0.01, (s * (aw / 2 - 0.016), a0 + 0.0575, az))
    slot_x = lambda i: (i - 1.5) * 0.083 + 0.006
    for i in range(4):
        x = slot_x(i)
        k.rbox(mat.amsGrey, (0.052, 0.062, 0.03), 0.008, (x + 0.012, a0 + 0.038, af + 0.004))
        if i == 1:
            k.cyl(mat.black, 0.011, 0.004, (x + 0.012, a0 + 0.036, af + 0.02), (math.pi / 2, 0, 0), 20)
        else:
            for r in range(7):
                k.box(mat.amsGrey, (0.003, 0.05, 0.004), (x + 0.012 - 0.018 + r * 0.006, a0 + 0.04, af + 0.02))
        k.rbox(mat.amsEnd, (0.022, 0.05, 0.03), 0.006, (x - 0.03, a0 + 0.03, af + 0.002))
        k.cyl(mat.black, 0.009, 0.022, (x - 0.03, a0 + 0.07, af - 0.004), (0.5, 0, 0), 14)
    cols = [FIL("#2a2522", 0.45), FIL("#f08a1e"), FIL("#f2a2c4", 0.35), FIL("#f3f1ec")]
    for i in range(4):
        spool(k, cols[i], mat.flange, slot_x(i), a0 + 0.098, az - 0.005, 0.099, 0.068, 0.088)
    pts = arch(ad / 2, 0.118)
    side = bd.Face.extrude(bd.Edge.make_spline(pts), bd.Vector(1000 * (aw - 0.06), 0, 0))
    k.add(side, mat.lid, mat4((-(aw - 0.06) / 2, a0 + 0.088, az)))
    for s in (-1, 1):
        cap = bd.Face(bd.Wire([bd.Edge.make_spline(pts), bd.Edge.make_line(pts[-1], pts[0])]))
        k.add(cap, mat.lid, mat4((s * (aw / 2 - 0.03), a0 + 0.088, az)))
    k.box(mat.amsEnd, (aw - 0.06, 0.008, 0.012), (0, a0 + 0.09, af - 0.004))
    k.add(_box(0.12, 0.015, 0.0006), label_mat("Bambu Lab  P2S Combo"), mat4((0.095, H - 0.03, D / 2 + 0.0006)))
    k.add(_box(0.1, 0.0125, 0.0006), label_mat("Bambu Lab", "#6c7075"), mat4((-W / 2 - 0.0026, 0.135, D / 2 - 0.1), (0, -math.pi / 2, 0)))
    k.pop()
    add(k.build("printer-body"))

    def pw(x, y, z):
        return tuple(apply(mat4(*PRINTER_AT, order="YXZ"), (x, y, z)))

    # 3. clutter
    def prop(name, fn, pos, rot_y):
        b = Kit(name)
        fn(b)
        add(b.done(pos, rot_y))
    t0 = TOP + 0.0035

    def cutting_mat(b):
        b.add(planar(_box(0.42, 0.003, 0.62), lambda P: np.c_[0.5 + P[:, 2] / 0.62, 0.5 + P[:, 0] / 0.42]), mat.mat)
    prop("cutting-mat", cutting_mat, (-2.37, TOP + 0.0015, -2.2), 0.02)

    def clear_bin(b, w, h, d, content):
        t = 0.002
        b.rbox(mat.clear, (w, t, d), 0.001, (0, t / 2, 0))
        for s in (-1, 1):
            b.box(mat.clear, (t, h, d), (s * (w / 2 - t / 2), h / 2, 0))
            b.box(mat.clear, (w, h, t), (0, h / 2, s * (d / 2 - t / 2)))
        b.rbox(mat.clearLid, (w + 0.008, 0.012, d + 0.008), 0.004, (0, h + 0.004, 0))
        b.box(mat.label, (0.002, 0.03, 0.06), (w / 2 + 0.001, h - 0.035, 0.03))
        content(b)
    for i in range(2):
        def content(b, i=i):
            r = 0.075
            cm = mat.cardboard if i else mat.flange
            b.cyl(cm, r, 0.004, (-0.03, r + 0.004, 0.0), (math.pi / 2, 0, 0), 32)
            b.cyl(cm, r, 0.004, (-0.03, r + 0.004, -0.06), (math.pi / 2, 0, 0), 32)
            b.cyl(S("#c7c3b8", 0.5) if i else S("#d7a86e", 0.5), r * 0.8, 0.056, (-0.03, r + 0.004, -0.03), (math.pi / 2, 0, 0), 32)
            b.rbox(mat.whitePrint, (0.05, 0.03, 0.06), 0.004, (0.05, 0.02, 0.05))
        prop(f"clear-bin-{i}", lambda b, c=content: clear_bin(b, 0.19, 0.172, 0.2, c), (-2.765, TOP + i * 0.184, -1.86), 0.03 * (-1 if i else 1))
    prop("cream-tub", lambda b: b.lathe(S("#ece3cf", 0.55), [[0, 0], [0.043, 0], [0.045, 0.004], [0.045, 0.118], [0.038, 0.126], [0, 0.128]], (0, 0, 0), 32),
         (-2.8, TOP, -1.99), 0)

    def tall(b):
        def inner(b):
            b.cyl(S("#f07b2a", 0.5), 0.02, 0.1, (0.01, 0.05, 0.02), seg=14)
            b.box(mat.whitePrint, (0.06, 0.04, 0.05), (-0.02, 0.02, -0.02))
        clear_bin(b, 0.12, 0.2, 0.12, inner)
    prop("tall-clear-box", tall, (-2.76, TOP, -2.14), 0.1)

    def tablet(b):
        b.box(mat.aluminium, (0.1, 0.006, 0.12), (0, 0.003, 0))
        b.box(mat.aluminium, (0.012, 0.11, 0.1), (-0.02, 0.06, 0), (0, 0, 0.35))
        b.box(mat.aluminium, (0.02, 0.008, 0.1), (0.018, 0.012, 0))

        def tab():
            b.rbox(S("#d9dcdf", 0.3, 0.7), (0.007, 0.178, 0.25), 0.005, (-0.004, 0.089, 0))
            b.rbox(mat.black, (0.001, 0.172, 0.244), 0.004, (0, 0.089, 0))
            b.add(_box(0.0004, 0.163, 0.235), mat.tabletScreen, mat4((0.0008, 0.089, 0)))
        b.frame((0.02, 0.012, 0), (0, 0, 0.33), tab)
    prop("tablet-stand", tablet, (-2.62, TOP, -1.64), 0)

    def mug(b):
        b.lathe(mat.mug, [[0, 0.002], [0.036, 0], [0.041, 0.006], [0.043, 0.095], [0.039, 0.096], [0.037, 0.02], [0, 0.018]], (0, 0, 0), 32)
        b.tube(mat.mug, [(0.043 + 0.026 * math.cos(a), 0.05 + 0.026 * math.sin(a), 0) for a in np.linspace(-0.55 * math.pi, 0.55 * math.pi, 12)], 0.006)
    prop("black-mug", mug, (-2.5, TOP, -1.72), 0.6)
    prop("amber-bottle", lambda b: bottle(b, mat.amber, mat.cap, 0.029, 0.23, 0.33), (-2.8, TOP, -1.61), 0)

    def pen_cup(b):
        b.rbox(mat.black, (0.07, 0.09, 0.07), 0.004, (0, 0.045, 0))
        for i, c in enumerate(["#e33", "#f5f5f5", "#36c", "#222", "#fc3", "#2a2"]):
            a = i / 6 * math.pi * 2
            b.cyl(S(c, 0.4), 0.0045, 0.15, (math.cos(a) * 0.017, 0.08, math.sin(a) * 0.017), (math.sin(a) * 0.12, 0, math.cos(a) * 0.12), 8)
    prop("pen-cup-black", pen_cup, (-2.3, TOP, -1.62), 0.2)
    prop("white-box", lambda b: b.rbox(mat.whitePrint, (0.075, 0.066, 0.09), 0.005, (0, 0.033, 0)), (-2.27, TOP, -1.73), 0.15)
    prop("parts-plate", lambda b: b.rbox(mat.plate, (0.2, 0.004, 0.26), 0.003, (0, 0.002, 0)), (-2.42, t0, -1.96), 0.05)

    def chassis(b):
        b.rbox(mat.whitePrint, (0.08, 0.03, 0.14), 0.006, (0, 0.019, 0))
        b.rbox(mat.whitePrint, (0.05, 0.04, 0.05), 0.006, (-0.01, 0.054, -0.03))
        b.rbox(mat.orangePrint, (0.06, 0.02, 0.06), 0.004, (0, 0.044, 0.04))
        for s in (-1, 1):
            for z in (-0.05, 0.05):
                b.cyl(mat.redPrint, 0.017, 0.012, (s * 0.047, 0.017, z), (0, 0, math.pi / 2), 18)
    prop("printed-chassis", chassis, (-2.4, t0 + 0.004, -1.98), 0.15)
    for i in range(6):
        m = [mat.orangePrint, mat.whitePrint, mat.orangePrint, mat.whitePrint, mat.whitePrint, mat.orangePrint][i]
        w, h, d = 0.025 + rand() * 0.035, 0.012 + rand() * 0.02, 0.03 + rand() * 0.035
        px, pz, ry_ = -2.5 + (i % 3) * 0.055 + rand() * 0.02, -1.86 - (i // 3) * 0.2 - rand() * 0.04, rand() * 3

        def part(b, m=m, w=w, h=h, d=d, i=i):
            b.rbox(m, (w, h, d), 0.003, (0, h / 2, 0))
            if i % 2:
                b.cyl(m, 0.006, h * 1.6, (0, h * 0.8, 0), seg=10)
        prop(f"printed-part-{i}", part, (px, t0 + 0.004, pz), ry_)

    def coil(b):
        b.lathe(mat.orange, [[0.028, 0], [0.046, 0], [0.047, 0.026], [0.028, 0.026], [0.028, 0]], (0, 0, 0), 32)
        b.cyl(mat.black, 0.05, 0.004, (0, 0.002, 0), seg=32)
    prop("orange-coil", coil, (-2.42, t0, -2.2), 0)

    def tape(b):
        b.rbox(mat.tapeYellow, (0.036, 0.07, 0.07), 0.014, (0, 0.035, 0))
        b.rbox(mat.black, (0.04, 0.05, 0.05), 0.01, (0, 0.035, 0))
        b.box(mat.aluminium, (0.004, 0.035, 0.018), (-0.021, 0.04, 0))
        b.box(mat.tapeYellow, (0.014, 0.004, 0.022), (0.012, 0.004, 0.036))
        b.box(mat.aluminium, (0.016, 0.006, 0.006), (0.012, 0.004, 0.047))
    prop("tape-measure", tape, (-2.24, t0, -2.2), 0.25)

    def battery(b):
        b.rbox(S("#2b2d30", 0.6), (0.08, 0.05, 0.11), 0.006, (0, 0.025, 0))
        b.rbox(S("#3a3d41", 0.55), (0.05, 0.035, 0.07), 0.006, (0, 0.067, -0.01))
        b.box(S("#8b9197", 0.4, 0.3), (0.07, 0.002, 0.04), (0, 0.051, 0.03))
        for i in range(6):
            b.box(mat.black, (0.082, 0.004, 0.004), (0, 0.01 + i * 0.006, 0.056))
    prop("drill-battery", battery, (-2.26, t0, -2.37), -0.3)

    def wood_cup(b):
        b.lathe(mat.cork, [[0, 0.003], [0.038, 0], [0.04, 0.004], [0.04, 0.085], [0.036, 0.086], [0.035, 0.01], [0, 0.009]], (0, 0, 0), 28)
        b.cyl(mat.red, 0.012, 0.11, (0.008, 0.12, 0.006), (0.1, 0, 0.12), 12)
        b.cyl(mat.rod, 0.003, 0.08, (0.006, 0.06, 0.005), (0.1, 0, 0.12), 8)
        b.cyl(S("#8a2a2a", 0.35), 0.009, 0.12, (-0.012, 0.13, -0.004), (-0.15, 0, -0.1), 12)
        for s in (-1, 1):
            b.cyl(mat.black, 0.004, 0.1, (0.004 * s, 0.1, -0.015), (0.2, 0, s * 0.18), 8)
        b.tube(mat.black, [(0.012 + 0.014 * math.cos(a), 0.16 + 0.014 * math.sin(a), -0.028) for a in np.linspace(0, 2 * math.pi, 13)[:-1]], 0.003, closed=True)
        b.cyl(S("#3f7a3a", 0.6), 0.004, 0.1, (-0.015, 0.1, 0.015), (0.05, 0, -0.2), 8)
    prop("pen-cup-wood", wood_cup, (-2.58, TOP, -3.11), 0.3)

    def tub(b):
        outer = cyl(0.05, 0.047, 0.07, 4)
        inner = cyl(0.047, 0.044, 0.07, 4).moved(bd.Location((0, 0, 4)))
        b.add(outer - inner, mat.plasticWhite, mat4((0, 0.035, 0), (0, math.pi / 4, 0), order="YXZ"))
        for s in (-1, 1):
            b.cyl(mat.black, 0.006, 0.08, (s * 0.008, 0.08, 0.01), (0, 0, s * 0.25), 8)
        b.box(mat.aluminium, (0.012, 0.02, 0.006), (0, 0.125, 0.01))
    prop("cutter-tub", tub, (-2.44, TOP, -3.085), 0.2)

    def ipa(b):
        b.lathe(mat.plasticWhite, [[0, 0], [0.024, 0], [0.025, 0.07], [0.012, 0.08], [0, 0.08]], (0, 0, 0), 20)
        b.lathe(mat.pink, [[0, 0.078], [0.013, 0.078], [0.012, 0.09], [0.004, 0.11], [0, 0.112]], (0, 0, 0), 16)
    prop("ipa-bottle", ipa, (-2.36, TOP, -3.04), 0)

    def torch(b):
        b.cyl(mat.red, 0.022, 0.13, (0, 0.065, 0), seg=20)
        b.cyl(mat.black, 0.022, 0.012, (0, 0.006, 0), seg=20)
        b.rbox(mat.aluminium, (0.03, 0.035, 0.028), 0.006, (0, 0.148, 0))
        b.cyl(mat.aluminium, 0.006, 0.05, (0.02, 0.17, 0), (0, 0, -1.1), 12)
        b.box(mat.black, (0.012, 0.02, 0.018), (-0.02, 0.15, 0))
    prop("butane-torch", torch, (-2.24, TOP, -3.09), 0.4)

    def black_bottle(b):
        b.lathe(S("#141416", 0.3, 0.4, clearcoat=0.6), [[0, 0], [0.021, 0], [0.022, 0.12], [0.017, 0.135], [0, 0.136]], (0, 0, 0), 20)
        b.cyl(mat.aluminium, 0.016, 0.02, (0, 0.14, 0), seg=16)
    prop("black-bottle", black_bottle, (-2.18, TOP, -3.12), 0)

    def round_box(b):
        b.cyl(mat.clear, 0.04, 0.022, (0, 0.011, 0), seg=28)
        b.cyl(mat.clearLid, 0.041, 0.004, (0, 0.023, 0), seg=28)
        b.cyl(mat.aluminium, 0.03, 0.006, (0, 0.004, 0), seg=20)
    prop("clear-round-box", round_box, (-2.26, TOP, -2.78), 0)
    tri = (bd.Plane.XZ * bd.Polygon((-22, 0), (22, 0), (0, 40), align=None)).face()
    prop("white-triangle", lambda b: b.add(extruded(tri, 0.02, 0.002), mat.whitePrint, mat4((0, 0, -0.01))), (-2.22, TOP + 0.002, -2.91), 0.4)

    def marker(b):
        b.cyl(mat.orange, 0.007, 0.07, (0, 0.007, 0), (math.pi / 2, 0, 0), 12)
        b.cyl(mat.plasticWhite, 0.0075, 0.03, (0, 0.007, 0.05), (math.pi / 2, 0, 0), 12)
    prop("orange-marker", marker, (-2.2, TOP, -2.97), 0.9)

    def pliers(b):
        for s in (-1, 1):
            b.tube(mat.blue, [(0, 0.006, 0), (s * 0.012, 0.006, -0.05), (s * 0.018, 0.006, -0.1)], 0.0055)
        b.box(mat.rod, (0.01, 0.006, 0.05), (0, 0.006, 0.03))
    prop("blue-pliers", pliers, (-2.3, TOP, -2.66), 0.9)

    def knife(b):
        b.rbox(mat.tapeYellow, (0.018, 0.012, 0.15), 0.004, (0, 0.006, 0))
        b.box(mat.black, (0.012, 0.004, 0.1), (0, 0.013, 0))
        b.box(mat.aluminium, (0.012, 0.001, 0.03), (0, 0.006, 0.09))
    prop("snap-knife", knife, (-2.22, TOP, -2.73), 1.2)

    def driver(b):
        b.cyl(mat.blue, 0.011, 0.09, (0, 0.011, 0), (math.pi / 2, 0, 0), 12)
        b.cyl(mat.tapeYellow, 0.0115, 0.02, (0, 0.011, 0.035), (math.pi / 2, 0, 0), 12)
        b.cyl(mat.rod, 0.003, 0.09, (0, 0.011, -0.09), (math.pi / 2, 0, 0), 8)
    prop("screwdriver", driver, (-2.33, TOP, -2.75), 1.0)

    def scraper(b):
        b.box(mat.aluminium, (0.05, 0.002, 0.08), (0, 0.001, 0))
        b.rbox(mat.black, (0.03, 0.014, 0.08), 0.005, (0, 0.007, 0.075))
    prop("scraper", scraper, (-2.34, TOP, -2.85), -0.5)
    prop("kapton-roll", lambda b: b.lathe(S("#d9892a", 0.35, opacity=0.9), [[0.019, 0], [0.028, 0], [0.028, 0.012], [0.019, 0.012], [0.019, 0]], (0, 0, 0), 24),
         (-2.2, TOP, -2.63), 0)

    def teal_cup(b):
        a = np.linspace(0, 2 * math.pi, 73)[:-1]
        r = 18 * (1 + 0.06 * np.cos(a * 12))
        wire = bd.Wire([bd.Edge.make_spline([bd.Vector(x, y, 0) for x, y in zip(r * np.cos(a), r * np.sin(a))], periodic=True)])
        b.add(bd.Solid.extrude(bd.Face(wire), bd.Vector(0, 0, 55)).moved(bd.Location((0, 0, -27.5))), mat.teal, mat4((0, 0.0275, 0)))
    prop("teal-cup", teal_cup, pw(-W / 2 + 0.07, H, D / 2 - 0.022), 0)
    prop("teal-spool", lambda b: spool(b, mat.tealFil, mat.cardboard, 0, 0.1, 0), (-2.4, t0, -2.44), 0.15)

    # 4. under the bench
    fw, fh, fd = 0.515, 0.78, 0.42
    b = Kit("bud-light-fridge")
    b.push(mat4((-2.19, 0, -2.043), (0, math.pi / 2, 0), order="YXZ"))
    b.rbox(mat.fridgeBody, (fw - 0.004, fh - 0.02, fd - 0.04), 0.01, (0, 0.01 + (fh - 0.02) / 2, -fd / 2 - 0.02))
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.cyl(mat.rubber, 0.012, 0.012, (sx * (fw / 2 - 0.04), 0.006, sz * 0.15 - 0.2), seg=12)
    sl, sr, st, sb = 0.037, 0.037, 0.043, 0.05
    b.extrude(mat.fridgeFrame, panel(-fw / 2, 0.005, fw, fh - 0.005, 0.008, [(-fw / 2 + sl, 0.005 + sb, fw - sl - sr, fh - 0.005 - sb - st, 0.004)]),
              0.026, (0, 0, -0.026), bevel=0.003)
    b.box(mat.fridgeBody, (0.3, 0.012, 0.01), (0.05, 0.02, 0.004))
    iw, ih = fw - sl - sr, fh - 0.005 - sb - st
    b.add(_box(iw + 0.008, ih + 0.008, 0.0004), mat.fridgeInside, mat4(((sl - sr) / 2, 0.005 + sb + ih / 2, -0.03)))
    b.add(_box(iw + 0.004, ih + 0.004, 0.0004), mat.fridgeGlass, mat4(((sl - sr) / 2, 0.005 + sb + ih / 2, -0.008)))
    b.pop()
    add(b.build("fridge-body"))

    def drum(b):
        b.lathe(mat.drum, [[0, 0.004], [0.176, 0], [0.184, 0.008], [0.186, 0.3], [0.18, 0.302], [0.176, 0.02], [0, 0.02]], (0, 0, 0), 48)
        b.lathe(mat.drumBand, [[0.188, 0.28], [0.192, 0.284], [0.193, 0.335], [0.188, 0.34], [0, 0.342]], (0, 0, 0), 48)
        b.box(mat.drumBand, (0.004, 0.3, 0.03), (0.186, 0.15, 0))
    prop("bentwood-drum", drum, (-2.365, 0, -2.66), 0.5)

    def chip_bag(b):
        def f(u, v):
            a, th = 2 * math.pi * u, math.pi * v  # a sphere with its poles on the z axis, rings of constant z
            x, y, z = 0.5 * math.sin(th) * math.cos(a), 0.5 * math.sin(th) * math.sin(a), 0.5 * math.cos(th)
            pinch = 1 - (abs(z) * 2) ** 4 * 0.8
            return (x * 0.16 * (1 + 0.06 * math.sin(z * 30)), max(-0.012, y * 0.07 * pinch) + 0.02, z * 0.3)
        b.add(planar(grid_geo(24, 12, f), lambda P: np.c_[P[:, 0] / 0.16 + 0.5, P[:, 2] / 0.3 + 0.5]), mat.chips)
    prop("chip-bag", chip_bag, (-2.76, 0.838, -2.03), 0.05)

    def six_pack(b):
        cw, cd, ch = 0.18, 0.12, 0.2
        for i in range(6):
            b.frame(((i % 3 - 1) * 0.058, 0, (i // 3 - 0.5) * 0.06), (0, 0, 0), lambda: bottle(b, mat.greenGlass, mat.goldCap, 0.028, 0.235, 0.36))
        b.add(_box(cw, ch * 0.62, cd), mat.sixPack, mat4((0, ch * 0.31, 0)))
        b.box(mat.cardboard, (0.004, 0.08, cd), (0, ch * 0.62 + 0.04, 0))
    prop("six-pack", six_pack, (-2.71, 0, -1.67), 0.1)

    ox, oy, oz = -2.868, 0.36, -1.66
    k = Kit("bench-cords")
    k.tube(mat.cord, [(ox + 0.03, oy + 0.015, oz + 0.012), (ox + 0.05, oy - 0.05, oz + 0.02), (ox + 0.03, 0.2, oz - 0.04), (ox + 0.02, 0.6, oz - 0.2),
                      (ox + 0.02, 0.9, oz - 0.6), (ox + 0.03, TOP - THK - 0.01, -2.6)], 0.0035)
    k.tube(mat.cord, [(ox + 0.03, oy - 0.015, oz - 0.012), (ox + 0.06, oy - 0.08, oz - 0.02), (ox + 0.04, 0.012, oz - 0.1), (ox + 0.2, 0.004, oz - 0.2),
                      (ox + 0.35, 0.004, oz - 0.14)], 0.0035)
    k.tube(mat.black, [(-2.84, 0.82, -2.95), (-2.86, 0.7, -2.7), (-2.86, 0.5, -2.2), (-2.85, 0.4, -1.7)], 0.004)
    add(k.build())

    # 5. wall devices
    sw = Kit("light-switch")
    sw.rbox(mat.plasticWhite, (0.07, 0.115, 0.006), 0.002, (0, 0, 0.003))
    sw.rbox(mat.plasticWhite, (0.034, 0.067, 0.006), 0.002, (0, 0, 0.008), (0.06, 0, 0))
    sw.box(S("#d9d9d4", 0.6), (0.035, 0.001, 0.005), (0, 0.034, 0.009))
    ctx.on_wall(1, sw.build(), 1.02, 1.31, 0.056)
    ol = Kit("outlet")
    ol.rbox(mat.plasticWhite, (0.07, 0.115, 0.006), 0.002, (0, 0, 0.003))
    for y in (-0.021, 0.021):
        ol.rbox(mat.plasticWhite, (0.035, 0.03, 0.004), 0.003, (0, y, 0.007))
        for x in (-0.006, 0.006):
            ol.box(mat.black, (0.002, 0.008, 0.001), (x, y + 0.004, 0.0095))
        ol.rbox(mat.plasticWhite, (0.03, 0.025, 0.022), 0.004, (0, y, 0.02))
    ctx.on_wall(3, ol.build(), 1.34, 0.36, 0)
    return group("printer-bench", parts)
