"""
The floor clutter in front of the south built-ins (photos 17-19, 83-86): stacks of clear lidded
storage bins full of cables, the yellow extension cord bin, the router on its little box, a loose
lid, the mint Skylight "Calendar" box with its end flap open, a bin of silver foil bags and the
cardboard shipping box by the plant. All loose, all dynamic.
"""
import math

import build123d as bd

from packages.room_runtime_cad import materials as rm
from packages.room_runtime_cad.helpers import cad_dir, cad_pt, group
from packages.room_runtime_cad.materials import canvas_tex, mulberry32

from ._lounge_geo import Batch
from ._shelf_kit import M, Prop, box, face, kit_materials, rbox, tangle, tint, tube


def phys(name, **p):
    return rm.pbr(name, **p)


def _wall(w0, w1, h, sx, sz, along_x, t):
    """Tapered bin wall of thickness t, as a quad pushed toward the bin's middle. w0 at the bottom, w1 at the top."""
    a, c = w0 / 2, w1 / 2
    p = [(-a, 0, sz * 0.97), (a, 0, sz * 0.97), (c, h, sz), (-c, h, sz)] if along_x else [(sx * 0.97, 0, -a), (sx * 0.97, 0, a), (sx, h, c), (sx, h, -c)]
    quad = bd.Face(bd.Wire.make_polygon([cad_pt(q) for q in p], close=True))
    inward = cad_dir(0, 0, -math.copysign(1, sz)) if along_x else cad_dir(-math.copysign(1, sx), 0, 0)
    return bd.Solid.extrude(quad, inward * t * 1000)


def build(_ctx):
    K = kit_materials()
    r0 = mulberry32(55)
    rand = lambda a=0.0, b=1.0: a + r0() * (b - a)  # noqa: E731
    root = []
    yellow = phys("yellowCord", color="#f0c418", roughness=0.45, clearcoat=0.3)
    orange = phys("orangeCord", color="#e8601c", roughness=0.45)
    navy = phys("navyPouch", color="#26325e", roughness=0.9, sheen=0.5)
    foil = phys("foil", color="#eceef2", metalness=0.75, roughness=0.32, side=rm.DOUBLE)  # upstream flat-shades the blobs

    def bin_(name, w, h, d, pos, rot, fill, lid=True, seed=1):
        """16 L clear bin (thin walls, flared lip, stacking lid)"""
        b = Prop(name)
        t = 0.0025
        b.add(box(w * 0.94, t, d * 0.94), K.clearBin)
        # tapered walls: bottom 94 %, top 100 %
        for args in ((w * 0.94, w, 0, -d / 2, True), (w * 0.94, w, 0, d / 2, True), (d * 0.94, d, -w / 2, 0, False), (d * 0.94, d, w / 2, 0, False)):
            b.add(_wall(args[0], args[1], h, args[2], args[3], args[4], t), K.clearBin)
        # flared lip: four rounded rails around the rim
        b.add(box(w + 0.012, 0.008, 0.012), K.clearBin, M((0, h - 0.008, -d / 2)))
        b.add(box(w + 0.012, 0.008, 0.012), K.clearBin, M((0, h - 0.008, d / 2)))
        b.add(box(0.012, 0.008, d), K.clearBin, M((-w / 2, h - 0.008, 0)))
        b.add(box(0.012, 0.008, d), K.clearBin, M((w / 2, h - 0.008, 0)))
        if lid:
            b.add(box(w + 0.014, 0.012, d + 0.014), K.clearLid, M((0, h, 0)))
            b.add(box(w * 0.7, 0.006, d * 0.6), K.clearLid, M((0, h + 0.012, 0)))
        rr = mulberry32(seed)
        if fill == "cable":
            b.add(tangle(rr, 0, 0.004, 0, w * 0.85, h * (0.75 if lid else 1.05), d * 0.85, 7, 0.0045), K.cable)
        if fill == "white":
            b.add(tangle(rr, 0, 0.004, 0, w * 0.8, h * 0.6, d * 0.8, 5, 0.0035), K.whiteCable)
            b.add(rbox(w * 0.3, h * 0.5, d * 0.3, 0.01), K.whiteGloss, M((w * 0.2, 0.004, 0)))
            b.add(tangle(rr, -w * 0.1, 0.004, 0, w * 0.5, h * 0.5, d * 0.6, 3, 0.004), K.cable)
        if fill == "yellow":
            b.add(tangle(rr, 0, 0.01, 0, w * 0.8, h * 0.9, d * 0.8, 6, 0.005), yellow)
            b.add(rbox(0.12, 0.07, 0.1, 0.02), navy, M((-0.03, 0.01, 0.02)))
        if fill == "foil":
            for k in range(7):
                b.add(_shard_blob(rr), foil, M(((rr() - 0.5) * w * 0.6, 0.03 + k * 0.022, (rr() - 0.5) * d * 0.6), (rr() * 3, rr() * 3, rr())))
        root.append(b.done(pos, rot))

    # two bins of black cables against the east wall end (the top one overflowing, no lids)
    bin_("floor-bin-east-a", 0.4, 0.15, 0.3, (2.6, 0, 2.28), 0.1, "cable", False, 1)
    bin_("floor-bin-east-b", 0.4, 0.15, 0.3, (2.61, 0.15, 2.27), 0.12, "cable", False, 2)
    # three stacked lidded bins in front of the east cabinet (orange tool in the middle one)
    for k in range(3):
        bin_(f"floor-stack-a-{k}", 0.34, 0.1, 0.24, (2.12, k * 0.114, 1.84), 0.35 + rand(-0.03, 0.03), "white" if k == 1 else "cable", True, 10 + k)
    tool = Prop("orange-tool")
    tool.add(rbox(0.12, 0.025, 0.04, 0.01), orange)
    root.append(tool.done((2.12, 0.125, 1.84), 0.2))
    # the yellow extension cord bin (open)
    bin_("floor-bin-yellow", 0.34, 0.13, 0.25, (1.96, 0, 2.12), -0.25, "yellow", False, 20)
    # three bins stacked in front of the west cabinet opening
    for k in range(3):
        bin_(f"floor-stack-b-{k}", 0.3, 0.1, 0.34, (1.93, k * 0.114, 2.4), 0.05 + rand(-0.03, 0.03), "cable", k < 2, 30 + k)
    # low open bin of cables by the pilaster
    bin_("floor-bin-pilaster", 0.3, 0.1, 0.26, (1.6, 0, 2.3), 0.4, "cable", False, 40)
    # bin of silver foil bags in front of the calendar box
    bin_("floor-bin-foil", 0.3, 0.12, 0.22, (1.52, 0, 1.78), 0.2, "foil", False, 50)

    # white router (face up) on a small black box with a logo
    sb = Prop("small-black-box")
    sb.add(box(0.16, 0.1, 0.12), tint(K.cardboard, "#2a2622"))

    def logo_draw(c, w, h):
        c.fill_style = "#2a2622"
        c.fill_rect(0, 0, 64, 64)
        c.stroke_style = "#e8e4da"
        c.line_width = 4
        c.begin_path()
        c.arc(32, 32, 16, 0, 7)
        c.stroke()

    sb.add(face(0.05, 0.05), phys("boxLogo", map=canvas_tex(64, 64, logo_draw), roughness=0.8, fit=True), M((0, 0.025, -0.0605)))
    root.append(sb.done((1.5, 0, 2.1), 0.3))
    rt = Prop("white-router")
    rt.add(rbox(0.15, 0.035, 0.16, 0.012), K.whiteGloss)
    rt.add(rbox(0.13, 0.004, 0.14, 0.01), K.whiteMatte, M((0, 0.035, 0)))
    root.append(rt.done((1.5, 0.1, 2.1), 0.35))
    # loose bin lid on the floor
    lid = Prop("loose-lid")
    lid.add(rbox(0.38, 0.012, 0.27, 0.006), K.clearLid)
    lid.add(rbox(0.3, 0.006, 0.2, 0.004), K.clearLid, M((0, 0.012, 0)))
    root.append(lid.done((1.3, 0, 2.3), 0.6))

    # the mint Skylight "Calendar" box on its side, end flap open
    mint = phys("calendarMint", color="#a6e3c2", roughness=0.55)

    def side_draw(c, w, h):
        g = c.create_linear_gradient(0, 0, 0, h)
        g.add_color_stop(0, "#9fdcbc")
        g.add_color_stop(1, "#6cc59a")
        c.fill_style = g
        c.fill_rect(0, 0, w, h)
        c.fill_style = "#2f8a60"
        c.fill_rect(0, h * 0.78, w, h * 0.22)
        c.fill_style = "#ffffff"
        c.font = "bold 120px Arial"
        c.fill_text("Calendar", 200, 160)
        c.font = "bold 40px Arial"
        c.fill_style = "#e8fff4"
        c.fill_text("skylight", 210, 62)

    side_mat = phys("calendarSide", map=canvas_tex(1024, 256, side_draw), roughness=0.5, fit=True)
    cb = Prop("calendar-box")
    # lying flat, long axis local x; the printed long side faces -z; lid hinged on the back edge, open
    L, H, D, t = 0.5, 0.12, 0.3, 0.004
    cb.add(box(L, t, D), mint)
    cb.add(box(L, H, t), mint, M((0, 0, D / 2 - t / 2)))
    cb.add(box(t, H, D), mint, M((-L / 2 + t / 2, 0, 0)))
    cb.add(box(t, H, D), mint, M((L / 2 - t / 2, 0, 0)))
    cb.add(box(L, H, t), mint, M((0, 0, -D / 2 + t / 2)))
    cb.add(face(L, H), side_mat, M((0, 0, -D / 2 - 0.0005)))
    cb.add(box(L - 0.01, 0.002, D - 0.01), phys("calendarInside", color="#eef0ea", roughness=0.8), M((0, t, 0)))
    # lid: a shallow tray hinged at the back top edge, swung open ~115 deg
    cb.push(M((0, H, D / 2), (0.45, 0, 0)))  # lid ajar
    cb.add(box(L + 0.006, t, D + 0.006), mint, M((0, 0, -(D + 0.006) / 2)))
    cb.add(box(L + 0.006, 0.03, t), mint, M((0, -0.03, -D - 0.006)))
    cb.add(face(L, 0.03), side_mat, M((0, -0.03, -D - 0.009)))
    cb.pop()
    root.append(cb.done((1.79, 0, 1.5), 0.12 + math.pi / 2))

    # cardboard shipping box with open flaps by the plant, in front of wall 4
    card = K.cardboard
    sp = Prop("shipping-box")
    W, H, D, t = 0.55, 0.26, 0.34, 0.004
    sp.add(box(W, t, D), card)
    for x, z, w, d in ((0, -D / 2, W, t), (0, D / 2, W, t), (-W / 2, 0, t, D), (W / 2, 0, t, D)):
        sp.add(box(w, H, d), card, M((x, 0, z)))
    for s in (-1, 1):
        sp.add(box(W, t, D / 2), card, M((0, H, s * D / 2), (s * 1.9, 0, 0)) @ M((0, 0, s * D / 4)))
    for s in (-1, 1):
        sp.add(box(t, D, W * 0.3), card, M((s * W / 2, H, 0), (0, 0, -s * 1.2 + s * math.pi / 2)) @ M((0, D / 2, 0)))
    paper = phys("shippingLabel", color="#f4f2ea", roughness=0.7)
    sp.add(face(0.14, 0.09), paper, M((0.1, 0.12, -D / 2 - 0.003)))
    sp.add(face(0.1, 0.07), paper, M((-0.12, 0.1, -D / 2 - 0.003)))
    sp.add(box(W + 0.002, 0.05, 0.002), phys("tape", color="#c8a878", roughness=0.3, clearcoat=1), M((0, H - 0.05, -D / 2 - 0.002)))
    root.append(sp.done((-0.18, 0, 1.08), 0.1))

    # loose cables on the floor between the bins
    loose = Batch("loose-cables")
    loose.add(tube([(1.65, 0.004, 2.18), (1.72, 0.004, 2.05), (1.62, 0.004, 1.95), (1.7, 0.004, 1.85)], 0.003), K.cable)
    loose.add(tube([(1.25, 0.004, 2.55), (1.32, 0.004, 2.45), (1.4, 0.004, 2.5), (1.38, 0.004, 2.38)], 0.0028), orange)
    root.append(loose.done())
    return group("builtins-floor-clutter", root)


def _scale(s):
    from ._lounge_geo import mat4
    return mat4((0, 0, 0), (0, 0, 0), s)


def _icosphere(r):
    """Icosahedron with each face split in four (80 triangles) on a sphere of radius r, as vertex triples."""
    g = (1 + 5 ** 0.5) / 2
    v = [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6),
         (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    norm = lambda p: tuple(r * c / math.sqrt(sum(x * x for x in p)) for c in p)  # noqa: E731
    mid = lambda a, b: tuple((x + y) / 2 for x, y in zip(a, b))  # noqa: E731
    out = []
    for i, j, k in f:
        a, b, c = v[i], v[j], v[k]
        ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
        out += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
    return [tuple(norm(p) for p in t) for t in out]


def _shard_blob(rr):
    """Crumpled foil: every corner of every triangle moves on its own, so the pieces break apart like torn foil."""
    faces = []
    for tri in _icosphere(0.06):
        pts = [cad_pt(x * (1 + rr() * 0.4), y * (0.35 + rr() * 0.3), z * (1 + rr() * 0.3)) for x, y, z in tri]
        try:
            faces.append(bd.Face(bd.Wire.make_polygon(pts, close=True)))
        except Exception:  # a flattened triangle has no face
            continue
    return bd.Compound(faces)
