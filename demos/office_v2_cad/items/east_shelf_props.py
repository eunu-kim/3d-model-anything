import math

import build123d as bd
import numpy as np
from PIL import Image

from demos.office_v2_cad.items._shelf_kit import (M, Prop, box, canvas_tex, cyl, extruded, face, kit_materials, label_mat, lathe, planar_xz, rbox, rrect,
                                                  tangle, tex, tint, tube)
from demos.office_v2_cad.items._lounge_geo import Batch, mat4
from demos.office_v2_cad.parts.types import PartContext
from packages.room_runtime_cad.helpers import sphere
from packages.room_runtime_cad.materials import WEB_ASSETS, height_tex, image_tex, mulberry32, pbr

# Props in the south built-ins' EAST unit (x 1.72...2.88, photos 18, 65-68, 84-86).
# Two columns of shelves set back to z 2.82: east column x 2.305...2.84, west column x 1.72...2.255,
# shelves 1.13 / 1.50 / 1.83 and the counter at 0.855 (items/builtins-cabinetry.ts); the base
# cabinet below has both doors open (bins inside). The decks leaning here are skateboards.py.

EC = 2.5725  # east column centre
WC = 1.9875  # west column centre


def phys(name, **p):
    return pbr(name, **p)


def room_polygon(pts):
    """flat face in the room's x/y plane, for extruded()"""
    return bd.Face(bd.Wire.make_polygon([(1000 * x, 0, 1000 * y) for x, y in pts], close=True))


def build(ctx: PartContext):
    K = kit_materials()
    r0 = mulberry32(31)
    rand = lambda a=0, b=1: a + r0() * (b - a)
    items = []
    add = items.append

    youtube = label_mat("youtube.jpg", roughness=0.25, metalness=0.6)
    mcmaster = label_mat("mcmaster.jpg", roughness=0.6)
    book_a = label_mat("book-webapps.jpg", roughness=0.6)
    book_b = label_mat("book-success.jpg", roughness=0.5, clearcoat=0.3)
    morton = label_mat("morton.jpg", roughness=0.6)
    pabst = label_mat("pabst.jpg", roughness=0.3, metalness=0.35, clearcoat=0.8)
    labelmaker = label_mat("labelmaker.jpg", roughness=0.4, clearcoat=0.4)

    # ============================================================== top row (1.83)
    Y = 1.83
    # Pabst Blue Ribbon serving tray leaning on the back panel, half hidden by the print
    tr = Prop("pabst-tray")
    tr.add(lathe([(0.001, 0), (0.12, 0), (0.128, 0.012), (0.132, 0.014), (0.128, 0.016), (0.118, 0.004), (0.001, 0.004)], 48),
           phys("trayRim", color="#9e2420", metalness=0.6, roughness=0.35, clearcoat=0.6))
    tr.add(planar_xz(cyl(0.119, 0.119, 0.0004, 48), 0.238, 0.238), pabst, M((0, 0.0041, 0)))
    add(tr.done((2.715, Y + 0.13, 3.13), 0, (math.pi / 2 - 0.18, math.pi, 0)))
    # Morton Salt girl print behind glass in a thin silver frame
    mp = Prop("morton-print")
    FW, FH = 0.165, 0.255
    for x, y, w, h in ((0, 0, FW, 0.01), (0, FH - 0.01, FW, 0.01), (-FW / 2 + 0.005, 0, 0.01, FH), (FW / 2 - 0.005, 0, 0.01, FH)):
        mp.add(rbox(w, h, 0.016, 0.002), K.chrome, M((x, y, 0)))
    mp.add(box(FW - 0.01, FH - 0.01, 0.004), phys("printBack", color="#40362c", roughness=0.9), M((0, 0.005, 0.005)))
    mp.add(face(FW - 0.018, FH - 0.018), morton, M((0, 0.009, 0.002)))
    mp.add(face(FW - 0.018, FH - 0.018), K.glass, M((0, 0.009, -0.005)))
    add(mp.done((2.49, Y + 0.004, 3.08), 0, (-0.12, -0.08, 0)))
    # the Syntax boxes: two rows of cream display boxes, black header card with the logo.
    # Upstream samples plain patches of the label for the other faces of each box: cream body at the label's edge, black header on top.
    BW, BH, BD = 0.061, 0.105, 0.062
    label = Image.open(WEB_ASSETS / "textures/office-v2/shelf-props-syntax-box.jpg").convert("RGB")

    def patch(u, v):
        px = label.getpixel((int(u * (label.width - 1)), int((1 - v) * (label.height - 1))))
        return "#%02x%02x%02x" % px
    look = dict(roughness=0.35, clearcoat=0.6, clearcoat_roughness=0.2)
    box_mat = phys("syntaxBox", map=tex("syntax-box.jpg"), fit=True, **look)
    cream, black, under = (phys(f"syntaxBox-{n}", color=patch(u, v), **look) for n, u, v in (("side", 0.04, 0.5), ("top", 0.5, 0.97), ("bottom", 0.04, 0.02)))
    box_geo = box(BW, BH, BD)
    rows = [  # [count, x0, y, z]
        (8, 1.745, Y, 2.9),
        (8, 1.748, Y + BH + 0.002, 2.92),
    ]
    for ri, (n, x0, y, z) in enumerate(rows):
        for i in range(n):
            b = Batch(f"syntax-box-{ri}-{i}")  # a texture-sampled finish upstream: not drawn darker
            b.add(box_geo, box_mat, paint={"top": black, "bottom": under, "left": cream, "right": cream, "front": cream})  # the -z face keeps the picture
            add(b.done((x0 + BW / 2 + i * (BW + 0.002) + rand(-0.002, 0.002), y, z + rand(-0.006, 0.006)), rand(-0.04, 0.04)))

    # ============================================================== middle row (1.50)
    Y = 1.5
    # YouTube Silver Creator Award: brushed frame, photo face, raised mirror play button
    yt = Prop("youtube-silver-plaque")
    W, H = 0.205, 0.27
    yt.add(rbox(W, H, 0.022, 0.004), K.brushed_alu)
    yt.add(face(W - 0.012, H - 0.012), youtube, M((0, 0.006, -0.0112)))
    yt.add(extruded(rrect(0.094 + 0.004, 0.066 + 0.004, 0.016 + 0.002), 0.006 + 0.004, 0.002), K.chrome, M((0.003, H * 0.645, -0.0115 + 0.002), (0, math.pi, 0)))
    tri = room_polygon([(-0.012, -0.016), (0.02, 0), (-0.012, 0.016)])
    yt.add(extruded(tri, 0.003), phys("ytTriangle", color="#b8bcc2", metalness=1, roughness=0.2), M((0.003, H * 0.645, -0.02), (0, math.pi, 0)))
    add(yt.done((EC - 0.03, Y + 0.002, 3.06), 0, (-0.1, 0.05, 0)))

    # books + the McMaster-Carr catalog (#130), spines to the room
    def book(name, w, h, d, y, z, spine, cover, rot=0):
        b = Prop(name)
        b.add(rbox(w, h, d, 0.002), cover)
        b.add(box(w - 0.01, h - 0.004, 0.004), K.white_matte, M((0.004, 0.002, d / 2 - 0.003)))
        b.add(face(w, h), spine, M((0, 0, -d / 2 - 0.0006)))
        add(b.done((WC + 0.0, y, z), rot))
    pages = phys("pages", color="#ece8dc", roughness=0.9)
    book("book-success-at-scale", 0.3, 0.028, 0.2, Y, 2.96, book_b, phys("coverDark", color="#26282e", roughness=0.5), 0.01)
    book("book-large-scale-web-apps", 0.29, 0.022, 0.19, Y + 0.028, 2.965, book_a, phys("coverSlate", color="#3a3e48", roughness=0.5), -0.02)
    # the catalog: yellow spine, white page block showing on the right end
    mc = Prop("mcmaster-catalog")
    mc.add(rbox(0.265, 0.1, 0.2, 0.004), phys("mcYellow", color="#e8bc2c", roughness=0.55), M((0.02, 0, 0)))
    mc.add(box(0.05, 0.094, 0.194), pages, M((-0.13, 0.003, 0.0)))  # page block on the west end (photo 65)
    mc.add(face(0.265, 0.1), mcmaster, M((0.02, 0, -0.1006)))
    add(mc.done((WC + 0.01, Y + 0.05, 2.97), -0.02))

    # Meta Quest 3 on top: rounded white visor, camera pods, grey strap looping back
    q = Prop("quest-headset")
    qw = phys("questWhite", color="#eeeef0", roughness=0.35, clearcoat=0.6, clearcoat_roughness=0.2)
    q.add(rbox(0.185, 0.1, 0.075, 0.034, 5), qw, M((0, 0.008, -0.005)))
    dome = bd.scale(bd.Rot(X=-90) * bd.Solid.make_sphere(60, angle1=0, angle2=90, angle3=360), by=(1.45, 0.75, 0.35))  # pole toward the room (-z)
    q.add(dome, qw, M((0, 0.058, -0.04)))
    q.add(box(0.17, 0.02, 0.06), qw, M((0, 0.018, 0.04)))
    qcam = phys("questCam", color="#0c0c0e", roughness=0.1, clearcoat=1)
    for s in (-1, 1):
        for dx, dy in ((0.03, 0.014), (0.052, 0.002), (0.032, -0.014)):
            q.add(cyl(0.009, 0.009, 0.004, 16), qcam, M((s * dx, 0.058 + dy, -0.061 + abs(dx) * 0.12), (-math.pi / 2, 0, 0)))
    strap = [(0.085 * math.cos(a), 0, 0.085 * 1.35 * math.sin(a)) for a in np.linspace(0, math.pi, 13)]
    q.add(tube([(x, 0.06, 0.03 + z) for x, _, z in strap], 0.012, 8), phys("questStrap", color="#b9bbc0", roughness=0.7, sheen=0.4))
    q.add(box(0.13, 0.03, 0.03), phys("facePad", color="#2a2a2c", roughness=0.8), M((0, 0.045, 0.045)))
    add(q.done((WC - 0.015, Y + 0.15, 2.96), 0.08))
    # white USB-C cable dangling off the shelf front
    cable = Batch("dangling-usb-cable")
    cable.add(tube([(2.2, Y + 0.05, 2.95), (2.22, Y + 0.02, 2.84), (2.225, Y - 0.05, 2.815), (2.215, Y - 0.14, 2.81), (2.2, Y - 0.16, 2.82)], 0.0025, 6), K.white_cable)
    add(cable.done())

    # ============================================================== lower row (1.13)
    Y = 1.13
    # Syntax basketball: charcoal composite covered in grey signatures + the orange Syn/tax. logo. The map is
    # photo 65 back-projected onto the sphere (logo side faces that camera; the rest filled from rotated
    # copies of the visible hemisphere). Sits against the column's west side panel, near the front.
    ball = Prop("syntax-basketball")
    noise = np.array([[128 + (r0() - 0.5) * 90 for _ in range(256)] for _ in range(128)])
    pebble = height_tex(np.tile(noise / 255, (5, 10)), 1.0, repeat=1)  # upstream's bump map, tiled 10 x 5 into the normal map
    ball_mat = phys("basketball", map=tex("basketball.jpg"), normal_map=pebble, roughness=0.62, sheen=0.25, sheen_color="#555555", fit=True)
    ball.add(sphere(0.119, (0, 0.119, 0), None), ball_mat)
    add(ball.done((2.45, Y, 2.87), 0.8))
    # white Oculus dock / camera box + white cable coil + orange hot-glue gun + power strip
    dock = Prop("white-dock")
    dock.add(rbox(0.11, 0.09, 0.08, 0.015), K.white_gloss)
    dock.add(rbox(0.05, 0.03, 0.03, 0.01), K.white_gloss, M((0.02, 0.09, 0.0)))
    add(dock.done((2.76, Y, 2.95), 0.2))
    coil = Prop("white-cable-coil")
    coil.add(tangle(r0, 0, 0, 0, 0.1, 0.05, 0.08, 5, 0.003), K.white_cable)
    add(coil.done((2.66, Y, 2.94)))
    glue = Prop("orange-glue-gun")
    org = phys("orange", color="#e0501c", roughness=0.4, clearcoat=0.4)
    glue.add(rbox(0.12, 0.03, 0.03, 0.01), org)
    glue.add(rbox(0.03, 0.06, 0.028, 0.01), org, mat4((0, 0, 0), (0, 0, 0.3), order="YXZ") @ M((-0.04, 0, 0)))
    add(glue.done((2.62, Y, 2.87), 0.4, (math.pi / 2 - 0.05, 0.4, 0)))
    strip = Prop("power-strip")
    strip.add(rbox(0.2, 0.03, 0.045, 0.006), K.white_matte)
    for k in range(4):
        strip.add(box(0.02, 0.003, 0.012), K.black_matte, M((-0.06 + k * 0.04, 0.03, 0)))
    add(strip.done((2.67, Y, 2.93), -0.3))
    cords = Batch("shelf-cords")
    cords.add(tangle(r0, 2.62, Y, 2.9, 0.2, 0.02, 0.1, 4, 0.003), K.cable)
    add(cords.done())
    # tarnished brass urn on a pedestal foot with a grey cable and a dried twig in it
    urn = Prop("brass-urn")
    urn.add(lathe([(0.001, 0), (0.05, 0), (0.053, 0.006), (0.048, 0.014), (0.028, 0.024), (0.024, 0.036), (0.032, 0.046), (0.07, 0.07), (0.105, 0.105), (0.122, 0.14),
                   (0.127, 0.162), (0.131, 0.166), (0.129, 0.172), (0.12, 0.17), (0.116, 0.15), (0.1, 0.115), (0.065, 0.082), (0.001, 0.06)], 48), K.old_brass)
    urn.add(tube([(-0.06, 0.12, 0), (-0.04, 0.2, -0.02), (0.03, 0.22, -0.03), (0.07, 0.18, 0.0), (0.05, 0.12, 0.02)], 0.004, 6), phys("greyCable", color="#8c8e92", roughness=0.5))
    twig = phys("twig", color="#5a4630", roughness=0.9)
    urn.add(tube([(0.02, 0.1, 0.02), (-0.02, 0.22, 0.03), (-0.07, 0.28, 0.02), (-0.1, 0.3, 0.0)], 0.003, 5), twig)
    urn.add(tube([(-0.04, 0.24, 0.03), (0.0, 0.29, 0.02), (0.04, 0.31, 0.0)], 0.002, 5), twig)
    add(urn.done((2.1, Y, 2.98)))

    # ============================================================== counter (0.855)
    Y = 0.855
    # clear bin with the blue Dash robot + blocks
    bin_ = Prop("dash-bin")
    w, h, d = 0.27, 0.1, 0.2
    bin_.add(box(w, 0.003, d), K.clear_bin)
    for cx, cz, bw, bd_ in ((0, -d / 2, w, 0.003), (0, d / 2, w, 0.003), (-w / 2, 0, 0.003, d), (w / 2, 0, 0.003, d)):
        bin_.add(box(bw, h, bd_), K.clear_bin, M((cx, 0, cz)))
    bin_.add(box(w + 0.006, 0.006, d + 0.006), K.clear_lid, M((0, h, 0)))
    blue = phys("dashBlue", color="#2b92da", roughness=0.35, clearcoat=0.5)
    teal = phys("blockTeal", color="#3aa0a8", roughness=0.4)
    for k in range(7):
        bin_.add(rbox(0.035, 0.035, 0.035, 0.008), blue if k % 2 else teal, M((rand(-0.1, 0.1), 0.004, rand(-0.07, 0.07)), (0, rand(0, 3), 0)))
    add(bin_.done((2.56, Y, 3.0)))
    dash = Prop("dash-robot")
    dash.add(sphere(0.05, (0, 0.06, 0), None, (1, 0.95, 1)), blue)
    dash.add(sphere(0.04, (0, 0.14, 0), None), blue)
    dash.cyl(phys("dashEye", color="#ffffff", roughness=0.2), 0.02, 0.0003, (0, 0.142, -0.0405), axis="z", seg=20)
    dash.cyl(phys("dashIris", color="#e8601c", emissive="#e8601c", emissive_intensity=0.3), 0.012, 0.0003, (0, 0.142, -0.041), axis="z", seg=20)
    for s in (-1, 1):
        dash.add(cyl(0.028, 0.028, 0.012, 20), K.rubber, M((s * 0.05, 0.028, 0), (0, 0, math.pi / 2)))
    add(dash.done((2.54, Y + 0.006, 3.0), -0.3))
    # Brother P-touch label maker (photo top face)
    lm = Prop("label-maker")
    body = phys("ptouch", color="#e8e2d2", roughness=0.4, clearcoat=0.3)
    lm.add(extruded(rrect(0.2 + 0.012, 0.13 + 0.012, 0.04 + 0.006), 0.035 + 0.012, 0.006), body, M((0, 0, 0), (-math.pi / 2, 0, 0)))
    lm.add(planar_xz(box(0.2, 0.0004, 0.13), 0.2, 0.13), labelmaker, M((0, 0.0468, 0)))
    lm.add(rbox(0.21, 0.02, 0.14, 0.02), K.black_matte)
    add(lm.done((2.57, Y, 2.66), 0.15, (0.06, 0.15, 0)))
    # pewter goblet (stemmed cup with a handle), aged
    gob = Prop("pewter-goblet")
    gob.add(lathe([(0.001, 0), (0.045, 0), (0.047, 0.004), (0.04, 0.012), (0.02, 0.022), (0.012, 0.035), (0.011, 0.085), (0.016, 0.095), (0.022, 0.1), (0.036, 0.118),
                   (0.044, 0.15), (0.047, 0.19), (0.049, 0.2), (0.045, 0.2), (0.042, 0.16), (0.034, 0.125), (0.001, 0.108)], 40), K.pewter)
    gob.add(tube([(0.043, 0.185, 0), (0.068, 0.18, 0), (0.07, 0.14, 0), (0.042, 0.125, 0)], 0.005, 6), K.pewter)
    add(gob.done((2.155, Y, 2.72), 0.8))
    # phone lying face down beside it
    ph = Prop("phone")
    ph.add(rbox(0.075, 0.008, 0.155, 0.008), phys("phoneBack", color="#1a1a1c", roughness=0.2, clearcoat=1, metalness=0.3))
    add(ph.done((2.165, Y, 2.615), 0.45))
    # small parts box behind (clear lid, electronics)
    pb = Prop("parts-box")
    pb.add(box(0.12, 0.04, 0.08), K.clear_bin)
    pb.add(rbox(0.1, 0.02, 0.06, 0.003), phys("pcbBlue", color="#2a4aa0", roughness=0.5))
    add(pb.done((2.24, Y, 2.88), 0.3))

    # ============================================================== inside the open base cabinet
    # west half: four stacked bins with blue labels (photos 84-86)
    def draw(c, w, h):
        c.fill_style = "#2f63c9"
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#fff"
        c.font = "bold 18px Arial"
        c.fill_text("HDMI", 34, 31)
    lbl = phys("binLabel", map=canvas_tex(128, 48, draw), roughness=0.5, fit=True)
    for k in range(4):
        b = Prop(f"cabinet-bin-{k}")
        w, h, d = 0.3, 0.115, 0.34
        b.add(box(w, 0.003, d), K.clear_bin)
        for cx, cz, bw, bd_ in ((0, -d / 2, w, 0.003), (0, d / 2, w, 0.003), (-w / 2, 0, 0.003, d), (w / 2, 0, 0.003, d)):
            b.add(box(bw, h, bd_), K.clear_bin, M((cx, 0, cz)))
        b.add(rbox(w + 0.01, 0.01, d + 0.01, 0.003), K.clear_lid, M((0, h, 0)))
        b.add(face(0.1, 0.035), lbl, M((0, 0.045, -d / 2 - 0.002)))
        rr = mulberry32(10 + k)
        b.add(tangle(rr, 0, 0.004, 0, w * 0.8, h * 0.7, d * 0.8, 6, 0.0035), K.cable)
        add(b.done((1.995, 0.1 + k * 0.126, 2.92), rand(-0.03, 0.03)))
    # east half: cables in a box, a small cardboard box, a bin
    cb = Prop("cabinet-cardboard-box")
    cb.add(box(0.24, 0.1, 0.2), tint(K.cardboard, "#c89a64"))
    add(cb.done((2.55, 0.1, 2.8), 0.1))
    cbin = Prop("cabinet-cable-bin")
    cbin.add(box(0.3, 0.003, 0.3), K.clear_bin)
    for cx, cz, bw, bd_ in ((0, -0.15, 0.3, 0.003), (0, 0.15, 0.3, 0.003), (-0.15, 0, 0.003, 0.3), (0.15, 0, 0.003, 0.3)):
        cbin.add(box(bw, 0.16, bd_), K.clear_bin, M((cx, 0, cz)))
    cbin.add(tangle(r0, 0, 0.004, 0, 0.26, 0.16, 0.26, 9, 0.004), K.cable)
    add(cbin.done((2.58, 0.1, 3.0), -0.05))
    # silver rack-ish gadget + tablet on the cabinet floor (photo 65 bottom)
    tab = Prop("tablet")
    tab.add(rbox(0.25, 0.008, 0.18, 0.01), phys("tabletGlass", color="#111114", roughness=0.08, clearcoat=1))
    add(tab.done((2.2, 0.1, 2.75), 0.3, (0.5, 0.3, 0)))

    ctx.attach_to_wall(2, bd.Compound(label="east-shelf-props", children=items))
    return None
