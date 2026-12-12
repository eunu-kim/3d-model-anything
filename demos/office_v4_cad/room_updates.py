import math
from unittest import mock

import build123d as bd
import numpy as np

from demos.office_latest_cad.bench_updates import FLAT, Props, std, wrap
from demos.office_latest_cad.changes import sheen
from demos.office_v2_cad.items import lounge as chairs
from demos.office_v2_cad.items._lounge_geo import CatmullRom, cyl, extruded, grid_geo, mat4, rod, rrect
from demos.office_v2_cad.items.desk import disc, plane, torus
from demos.office_v2_cad.items.desk import extrude as profile
from demos.office_v2_cad.items.printer_bench import PRINTER_AT
from demos.office_v4_cad.desk_updates import across, ball
from packages.room_runtime_cad.helpers import cad_pt, group, location
from packages.room_runtime_cad.materials import DOUBLE, pbr, tex
from packages.room_runtime_cad.tree import add, base_name, changed, edit_pieces, find, leaves, pose, remove, restyle, scale, set_position, shift, twin

LAID = (math.pi / 2, 0, 0)  # a ring lies down
CHAIR = ((2.36, 0, -2.36), (0, -.882, 0))


def picture(name, repeat=1):
    return tex(f"/office-v4/room/{name}", repeat)


def has_color(material, *colors):
    return any(np.allclose(material.pbr.values.color, [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)], atol=.003) for c in colors)


def update_room(room, settings):
    """The October 9 office is tidied, with the vintage Mac moved onto the printer bench.
    References: new registered photos 56, 76, 82-86, 98-108, 155 and 157-164."""
    remove(room, "green-screen", "floor-pile", "oct7-open-carton-on-lounge", "motorcycle-helmet", "github-varsity-jacket", "oct7-illuminated-cord-reel", "massage-gun")
    settings["models"] = [m for m in settings["models"] if not m["name"].startswith("green-screen")]
    wing = find(room, "wing-floor")
    if wing is not None:
        for node in list(wing.children):
            if node.label not in ("trash-can", "white-bin"):
                node.parent = None
        trash_can(find(wing, "trash-can"))
    update_lounge(room)
    update_mac(room)
    update_bench(room)
    update_shelves(room)
    update_filament_rack(room)


def trash_can(can):
    """Photo100: foot-pedal can stands by the left bench leg, below the brass-knob door."""
    if can is None:
        return
    pose(can, (-2.59, 0, -1.31), (0, math.pi / 2, 0))
    # The current can has a flat lid and a floor pedal, not the old automatic sensor hood.
    for part in list(can.children)[2:]:
        part.parent = None
    restyle(can.children[0], lambda _, old: changed(old, color="#e7e9e6", metalness=.9, roughness=.29, normal_scale=(.055, .055)))
    dark = std("#222425", .65)
    k = Props("oct9-can-pedal")
    k.c(.159, .031, dark, 0, .612, 0)
    k.b(.100, .032, .027, dark, 0, .587, -.146, .007)
    k.b(.105, .023, .063, dark, 0, .025, .158, .007)
    k.b(.073, .008, .033, std("#939b9a", .42, .5), 0, .039, .175, .004)
    add(can, k.build())


# ---------------------------------------------------------------------------------------------
# lounge


def spread_tufts(x, at, edge):
    """Monotone cubic keeps cushion edges smooth while widening its center tuft spacing."""
    a = abs(x)
    first = a <= .1
    h = .1 if first else edge - .1
    t = min(1, a / .1 if first else (a - .1) / h)
    v0, v1 = (0, at) if first else (at, edge)
    m0, m1 = (at / .1, .85) if first else (.85, (edge - at) / (edge - .1))
    return math.copysign((2 * t ** 3 - 3 * t * t + 1) * v0 + (t ** 3 - 2 * t * t + t) * h * m0 + (3 * t * t - 2 * t ** 3) * v1 + (t ** 3 - t * t) * h * m1, x)


def wide_tufts(build, count, at, edge, names=None):
    """Upholstery with the tufts of its cushion number `count` further apart. Upstream moves the vertices; here the cushion is built so."""
    m, calls, original = chairs.lounge_materials(), [0], chairs.add_cushion

    def add_cushion(b, m, frame, /, **o):
        calls[0] += 1
        if calls[0] == count:
            wide = lambda p: (spread_tufts(p[0], at, edge), p[1])
            o["buttons"] = [wide(p) for p in o["buttons"]]
            o["creases"] = [(wide(p), wide(q), *rest) for p, q, *rest in o["creases"]]
        original(b, m, frame, **o)

    with mock.patch.object(chairs, "add_cushion", add_cushion):
        return [p for p in leaves(build(m)) if base_name(p.material) in (names or LEATHER)]


LEATHER = ("leather", "leather_piping", "leather-piping")
PANEL = (*LEATHER, "walnut_veneer", "walnut-veneer", "ply_edge", "ply-edge")


def new_leather(node, parts, names=LEATHER):
    for part in [p for p in leaves(node) if base_name(p.material) in names]:
        part.parent = None
    for part in parts:
        part.parent = None
    add(node, *parts)


def current_chair(chair):
    """The original cushion construction is retained, but the photographed chair is 86 cm tall and has broad, turned-down arm pads.
    Its previous head was 92 cm."""
    # the side walls of the seat end 55 mm lower, under the lower arm pads
    new_leather(chair, wide_tufts(lambda m: chairs.build_chair(m, .442), 3, .158 * .9, .31, PANEL), PANEL)
    chair.location = bd.Location()

    def about(x, y, z, sx, sy, sz, dy=0.0):
        """Scale about a point, then raise; every piece is 4.5 % wider."""
        return mat4(scale=(1.045, 1, 1)) @ mat4((x, y + dy, z)) @ mat4(scale=(sx, sy, sz)) @ mat4((-x, -y, -z))

    head, back = mat4((0, .66 - .78 * 1.18, 0), scale=(1.045, 1.18, 1)), about(0, .28, 0, 1, .6, 1)

    def change(lo, hi, part, piece):
        name, c = base_name(part.material), (lo + hi) / 2
        if name in PANEL:
            if lo[1] > .60 and hi[1] > .67:
                return head
            if lo[1] > .43 and abs(c[0]) > .29 and hi[0] - lo[0] < .20 and hi[2] > 0:
                if name in LEATHER:
                    s = math.copysign(1, c[0])
                    return mat4(scale=(1.045, 1, 1)) @ mat4((s * .324, -.050, .035)) @ mat4(scale=(1.65, 1, .72)) @ mat4((-s * .366, 0, -.035))
            elif lo[1] > .22 and hi[1] > .4 and hi[2] < -.065:
                return back
        elif c[1] > .645:
            return head
        elif c[1] > .27 and c[2] < -.12 and abs(c[0]) < .34:
            return back
        return about(0, 0, 0, 1, 1, 1, -.055 if abs(c[0]) > .30 and c[1] > .40 else 0)

    edit_pieces(chair, change)


def update_lounge(room):
    lounge = find(room, "lounge")
    if lounge is None:
        return
    remove(lounge, "parts-box")
    chair, ottoman = find(lounge, "eames-lounge-chair"), find(lounge, "eames-ottoman-with-jacket")
    current_chair(chair)
    pose(chair, *CHAIR)
    new_leather(find(ottoman, "eames-ottoman"), wide_tufts(chairs.build_ottoman, 1, .143, .325))
    pose(ottoman, (1.776, 0, -2.098), (0, -.94, 0))

    def leather(name, old):
        if name in LEATHER:
            return changed(old, color="#2c3236", normal_scale=(.035, .035), roughness=1.0, specular_intensity=.95, clearcoat=.18, clearcoat_roughness=.45)

    button = std("#606765", .36, .08, clearcoat=.3)
    for node, y, z, size, turn in ((chair, .684, -.390, (.008, .008, .00384), -.24), (ottoman, .408, 0, (.008, .00384, .008), 0)):
        restyle(node, leather)
        k = Props("oct9-buttons")
        for x in (-.142, .142):
            ball(k, button, (x, y, z), size, (turn, 0, 0))
        add(node, k.build())
    corner = find(room, "door-corner")
    if corner is not None:
        remove(corner, "backpack-cords")
        pack = find(corner, "backpack")
        pose(pack, (1.91, 0, -2.72), (.09, math.pi - .7, -.16))
        detail_backpack(pack)

    # Reuse the established seamed pillow and panelled cap construction.
    m = chairs.lounge_materials()
    pillow = chairs.build_pillow(m)
    hat = chairs.build_cap(m, m.cap_black, "black-cap", 5)
    green = chairs.build_cap(m, m.cap_green, "green-cap", 3, crumple=2, brim=.05, brim_drop=.045)
    robot = chairs.build_roomba(m, "roomba-1")
    # Seat references 85/86: white pillow at sitter's left, gray Syntax cap over the green/red cap.
    for node, at, turn in ((pillow, (.145, .46, -.095), (-.15, -.08, -.70)), (hat, (-.105, .43, .01), (-.25, .38, -.08)), (green, (-.115, .401, .015), (-.2, -.15, -.15))):
        node.location = location(*CHAIR) * location(at, turn, "YXZ")
    restyle(pillow, lambda name, old: changed(old, dict(color=picture("chrome-pillow.jpg")), color="#ffffff") if name in ("chrome_pillow", "chrome-pillow") else None)
    paint = {side: changed(m.cap_green, color=color, normal_scale=(.08, .08)) for side, color in (("rim", "#d32d3c"), ("crown", "#1b9b55"))}
    for part in leaves(green):  # red visor on a green crown
        part.__dict__.pop("xbf_face_materials", None)
        faces = {}
        for i, f in enumerate(part.faces(), 1):
            c = f.center()
            faces[i] = paint["rim" if -c.Y > 63 and c.Z < 30 else "crown"]
        part.material = paint["crown"]
        part.__dict__["xbf_face_materials"] = faces
    heather = pbr("oct9-cap-heather", color="#b3b3b3", map=picture("cap-heather.jpg", (100, 280)), roughness=.95)
    restyle(hat, lambda name, old: heather)
    cap_print(hat)
    pose(robot, (2.70, 0, -1.855))
    # Removable gray top ring, with its center and the curved hand slot actually open.
    slot = bd.SlotArc(bd.CenterArc((0, 0), 122, -math.degrees(.97), 2 * math.degrees(.97)), 18)
    k = Props("oct9-robot-cover")
    k.add(extruded((bd.Plane.XZ * (bd.Circle(159) - bd.Circle(80) - slot)).face(), .007, .0015), std("#757a7b", .58), mat4((0, .09, 0), FLAT))
    add(robot, k.build())
    for node in (pillow, hat, green, robot):
        remove(lounge, node.label) if any(c.label == node.label for c in lounge.children) else None
    add(lounge, pillow, hat, green, robot)
    set_position(find(lounge, "roomba-2"), 2.71, 0, -1.48)


def cap_print(hat):
    """The Syntax print on the crown and the plain patch on its side, over the same six-panel surface."""
    def crown(a, el, k=1.012):
        front = max(0, math.cos(a)) ** 2
        r = (1 - .012 * math.cos(a * 3) ** 40 * math.sin(el * 2)) * k
        return (math.sin(a) * math.cos(el) * .094 * r, math.sin(el) ** (.85 - .15 * front) * .112 * r, math.cos(a) * math.cos(el) * .104 * r * (1 - .1 * front * math.sin(el)))

    k = Props("oct9-cap-print")
    k.add(grid_geo(14, 10, lambda u, v: crown((u - .5) * 1.7, .18 + v * .70)), pbr("oct9-syntax-logo", map=picture("syntax-cap-logo.png"), alpha_test=.5, roughness=.9, fit=True))
    k.add(grid_geo(6, 6, lambda u, v: crown(math.pi / 2 + (u - .5) * .45, .2 + v * .42)), std("#53545a", .9))
    add(hat, k.build())


def detail_backpack(pack):
    grey = pbr("oct9-pack-cloth", color="#bcbcbc", map=picture("backpack-heather.jpg", (8, 12)), roughness=.92, sheen=.25, sheen_roughness=.8, side=DOUBLE, fit=True)
    heather = picture("backpack-heather.jpg")
    restyle(pack, lambda name, old: changed(old, dict(color=heather), color="#bcbcbc", normal_scale=(.14, .14)) if has_color(old, "#15171c", "#8a8f97") else None)
    edge, metal = std("#252627", .82), std("#a6aca9", .43, .65)
    k = Props("oct9-backpack-front")

    # Exterior face is opposite the inherited padded shoulder straps. Its upper flap,
    # metal clasp, inset pocket and zipper are visible in photos85/86.
    def face(w, h, y, z, flap=False):
        def f(u, v):
            x, wave = (u - .5) * w, math.sin(v * math.pi)
            taper = 1 - (.10 if flap else .15) * abs(v * 2 - 1) ** 10
            bulge = .024 * max(0, wave) ** .65 * max(0, math.cos(x / w * math.pi)) ** .5
            pinch = -.007 * math.exp(-((abs(x) - w * .31) / .022) ** 2) * wave
            fold = .003 * math.sin(v * 27 + x * 45) * wave + .002 * math.sin(v * 43 - x * 29)
            drop = -.017 * (1 - v) ** 3 * math.cos(x / w * math.pi) if flap else 0
            return (x * taper + .003 * wave, (v - .5) * h + drop, .003 + bulge + pinch + fold)

        k.add(grid_geo(20, 24, f), grey, mat4((0, y, z), (0, math.pi, 0)))

    face(.265, .36, .205, -.110)
    face(.265, .176, .440, -.119, True)
    for s in (-1, 1):
        k.t([(s * .134, .055, -.099), (s * .139, .19, -.114), (s * .13, .35, -.121), (s * .125, .472, -.10)], .003, edge)
        k.b(.010, .035, .003, edge, s * .135, .225, -.124, .002, (0, 0, s * .18))
    k.t([(-.127, .359, -.128), (-.068, .347, -.133), (0, .341, -.134), (.068, .347, -.133), (.127, .359, -.128)], .0024, edge)
    k.b(.022, .052, .004, std("#575b5b", .88), 0, .365, -.138, .001)
    buckle = profile([(-.016, -.007), (.016, -.007), (.018, .011), (-.018, .011)], .005, .001) - bd.Pos(0, 0, 2) * bd.Box(18, 20, 6)
    k.add(buckle.solids()[0], metal, mat4((0, .345, -.1395)))
    k.add(plane(.017, .024), pbr("oct9-pack-brand", map=picture("backpack-brand.jpg"), roughness=.9, fit=True), mat4((0, .437, -.135), (0, math.pi, 0)))
    k.t([(-.037, .506, -.082), (-.033, .537, -.065), (.025, .537, -.062), (.038, .504, -.08)], .005, edge)
    add(pack, k.build())


def update_mac(room):
    mac = find(room, "mac-pro")
    if mac is None:
        return
    remove(mac, "cable-basket", "mac-pro-cables", "mac-pro-side-panel")
    # V4 photos 100/104/105: tower front faces into the room, between fridge and drum.
    pose(find(mac, "mac-pro-tower"), (-2.27, .005, -2.405), (0, math.pi / 2, 0))
    pose(find(mac, "cinema-display"), (-2.67, 1.262, -2.083), (0, math.pi / 2, 0))


# ---------------------------------------------------------------------------------------------
# printer bench


def update_bench(room):
    bench = find(room, "printer-bench")
    if bench is None:
        return
    remove(bench, "october-printer-bench-props", "amber-bottle", "ipa-bottle", "butane-torch", "black-bottle", "clear-round-box", "white-triangle", "orange-marker",
           "blue-pliers", "snap-knife", "screwdriver", "scraper", "kapton-roll", "teal-cup", "six-pack")
    mat, tablet = find(bench, "cutting-mat"), find(bench, "tablet-stand")
    scale(mat, 1.28 / 1.57, 1, 1.47 / 1.55)  # the October 7 scale is in the shape
    pose(mat, (-2.38, .9815, -2.02))
    # Small display remains to the left of the Mac monitor, rather than in the middle of the mat.
    scale(tablet, .62 / .82)
    set_position(tablet, -2.72, 1.06, -1.645)
    screens = {"pbench-tabletscreen": ("mini-screen.jpg", .16), "pbench-fridgeinside": ("fridge-interior.jpg", .25)}
    for node in (tablet, find(bench, "fridge-body")):
        restyle(node, lambda name, old: changed(old, {s: picture(screens[name][0]) for s in ("color", "emissive")}, emissive_intensity=screens[name][1]) if name in screens else None)
    drum = find(bench, "bentwood-drum")
    if drum is not None:
        set_position(drum, -2.405, 0, -2.795)
        wood = picture("bentwood-drum.jpg")
        restyle(drum, lambda name, old: changed(old, dict(color=wood), color="#e1c5a5", roughness=.76, **({"clearcoat": .10} if old.pbr.values.clearcoat else {})))
        k = Props("oct9-drum-bands")
        for y in (.012, .045, .301):
            k.add(torus(.186, .0025), std("#775438", .75), mat4((0, y, 0), LAID))
        add(drum, k.build())
    printer = find(bench, "printer-body")
    if printer is not None:
        name_plate = pbr("oct9-x1-label", map=picture("x1-carbon-label.jpg"), roughness=.65, fit=True)
        restyle(printer, lambda name, old: name_plate if name.startswith("pbench-label") else None)
        turquoise = std("#25bdc6", .37)
        k = Props("oct9-printer-clip")
        k.push(mat4(*PRINTER_AT, order="YXZ"))
        across(k, .011, .085, turquoise, -.239, .296, .126, "x")
        k.c(.009, .062, turquoise, -.263, .267, .127, (0, 0, -.27))
        across(k, .016, .008, turquoise, -.283, .296, .126, "x")
        k.pop()
        add(printer, k.build())
    bench_props(bench)
    # The old model combined its vague rear box into the bench frame: only that box goes, the tray, apron and steel legs stay.
    lo_, hi_ = np.array([-2.86, .58, -3.075]), np.array([-2.485, .921, -2.785])
    edit_pieces(find(bench, "bench-frame"), lambda lo, hi, part, piece: not (((lo + hi) / 2 > lo_).all() and ((lo + hi) / 2 < hi_).all()))
    add(bench, flashforge().done((-2.405, .335, -2.795), math.pi / 2))


def bench_props(bench):
    out = []
    white, black, steel, cream = std("#e8e6dc", .64), std("#15181b", .6), std("#a6abad", .42, .6), std("#eee6ba", .9)

    def prop(name, x, z, y=.984, yaw=math.pi / 2):
        k = Props(name)
        out.append((k, (x, y, z), yaw))
        return k

    # Small white two-slot accessory drawer at the left end of the bench.
    k = prop("oct9-mini-drawer", -2.72, -1.66)
    k.b(.25, .086, .15, white, 0, .043, 0, .005)
    k.b(.232, .002, .145, black, 0, .087, 0)
    k.b(.226, .002, .004, std("#adafa9"), 0, .044, .077, .0005)
    for y in (.026, .067):
        k.b(.17, .004, .004, black, 0, y, .079)
        k.b(.164, .002, .003, white, 0, y - .003, .079)
    # Compact mechanical keyboard: silver extrusion, white alphas, gray modifiers and pink space.
    k = prop("oct9-workbench-keyboard", -2.60, -2.025)
    k.b(.337, .017, .132, steel, 0, .010, 0, .005)
    k.b(.327, .008, .122, black, 0, .022, 0, .003)
    gray, pink, mark = std("#62646f", .65), std("#df748c", .6), std("#54565b", .9)
    for row in range(5):
        for col in range(16):
            if row == 4 and 3 < col < 10:
                continue
            space = row == 4 and col == 3
            x, z = -.024 if space else -.15 + col * .0199, (row - 2) * .023
            k.b(.134 if space else .0172, .009, .018, pink if space else gray if col < 2 or col > 13 or row == 0 else white, x, .031, z, rot=(-.05, 0, 0))
            if not space:
                k.b(.0035, .0004, .0014, mark, x - .003, .0358, z - .004, .0001)
    k = prop("oct9-display-lead", 0, 0, 0, 0)
    k.t([(-2.69, 1.225, -1.82), (-2.75, 1.50, -1.815), (-2.81, 1.50, -1.90), (-2.83, 1.05, -2.20), (-2.85, .05, -2.32)], .003, std("#dedfd6", .78))
    # Two cream masking-tape rolls and black electrical tape; all are open rings.
    for name, x, z, r, h, m in (("masking-tape-front", -2.19, -2.105, .069, .014, cream), ("masking-tape-back", -2.51, -1.61, .056, .012, cream),
                                ("electrical-tape", -2.19, -1.75, .028, .018, black)):
        k = prop(f"oct9-{name}", x, z)
        k.l([(r * .72, 0), (r, 0), (r, h), (r * .72, h), (r * .72, 0)], m)
        k.l([(r * .68, 0), (r * .72, 0), (r * .72, h * .95), (r * .68, h * .95), (r * .68, 0)], std("#af9b63", .95))
    # Tool bit holder opens like a clamshell; individual metal bits have yellow collars.
    k = prop("oct9-driver-bits", -2.20, -1.665, yaw=.80)
    k.b(.081, .014, .053, black, 0, .008, 0, .007)
    k.b(.081, .048, .007, black, 0, .035, -.024, .006, (-.55, 0, 0))
    for i in range(8):
        k.c(.0023, .025, steel, (i - 3.5) * .009, .027)
        k.c(.003, .013, std("#cfad32"), (i - 3.5) * .009, .015)
    # Small claw hammer, caliper, fasteners and zip bag, from the close overhead photo108.
    k = prop("oct9-claw-hammer", -2.32, -1.935, yaw=.55)
    k.b(.029, .031, .115, black, 0, .022, .025, .009, (0, -.10, 0))
    k.b(.017, .012, .041, std("#3d999a"), 0, .039, .038, .007)
    k.b(.018, .018, .059, steel, 0, .024, -.059, .004)
    across(k, .018, .062, steel, 0, .026, -.098, "x")
    for s in (-1, 1):
        k.t([(.01, .034, -.099), (.026, .029, -.110), (.046, .011, -.123 + s * .006)], .005, steel)
    k = prop("oct9-digital-caliper", -2.34, -2.115, yaw=2.5)
    k.b(.018, .005, .235, steel, 0, .007, 0, .001)
    k.b(.038, .012, .038, black, 0, .016, -.065)
    k.b(.023, .001, .013, std("#777e6c"), 0, .0225, -.065)
    for z in (-.099, -.055):
        k.b(.070, .006, .011, steel, .019, .011, z, .001)
        k.b(.006, .007, .040, steel, .051, .011, z + .016, .001)
    for i in range(22):
        k.b(.006, .0006, .0007, black, -.004, .010, -.10 + i * .01, .0002)
    k = prop("oct9-fasteners", -2.34, -1.74, .985, 0)
    for i in range(9):
        k.at(((i % 3 - .8) * .028, 0, (i // 3 - 1) * .037), (0, i * 1.8, 0))
        across(k, .0025, .038, steel, 0, .003, 0)
        across(k, .0055, .004, steel, 0, .006, .019)
        for j in range(7):
            across(k, .003, .0007, steel, 0, .003, -.016 + j * .004)
        k.pop()
    k = prop("oct9-small-parts-bag", -2.16, -1.81, yaw=-.1)
    k.b(.073, .004, .066, std("#d8e1dc", .24, opacity=.30), 0, .004, 0, .001)
    k.b(.068, .002, .002, white, 0, .008, -.027, .0004)
    k.b(.037, .001, .034, white, 0, .007, 0, .0003)
    # Open pale cardboard carton beside the keyboard, with creased flaps and black cable inside.
    k = prop("oct9-open-parts-carton", -2.46, -2.30, yaw=math.pi / 2 + .08)
    card = std("#e0e2d7", .97)
    k.b(.225, .003, .145, card, 0, .002, 0, .0005)
    for s in (-1, 1):
        k.b(.003, .076, .145, card, s * .112, .040, 0, .0005)
        k.b(.225, .076, .003, card, 0, .040, s * .071, .0005)
        k.b(.063, .002, .143, card, s * .141, .089, 0, .0004, (0, 0, s * .33))
    k.at((0, .078, -.072), (-.28, 0, 0))
    k.b(.224, .002, .142, card, 0, .002, -.070, .0004)
    k.pop()
    for i in range(5):
        k.t([(-.065, .016 + i * .006, 0), (-.063, .023 + i * .006, -.044), (.066, .030 + i * .006, -.035), (.074, .017 + i * .006, .042), (-.065, .016 + i * .006, 0)], .0027, black)
    # Round vacuum battery, little braided cable and black BYRO spray bottle.
    k = prop("oct9-vacuum-battery", -2.225, -2.34)
    k.c(.051, .041, black, 0, .022)
    k.c(.047, .009, std("#35383a"), 0, .047)
    k.b(.024, .055, .030, std("#44464a"), 0, .075, 0, .003)
    k = prop("oct9-red-white-braid", -2.20, -2.265)
    for i in range(5):
        loop = [(math.cos(a) * (.009 + i * .0006), .005 + i * .004 + math.sin(a * 3) * .002, math.sin(a) * .010) for a in np.arange(32) / 32 * math.tau]
        k.tube(white, loop, .002, closed=True)
        k.tube(std("#b4233b"), [(x + .0006 + .0006 * math.sin((j + .5) * math.pi / 2), y + .0014, z) for j, (x, y, z) in enumerate(loop)], .0007, closed=True)
    k = prop("oct9-byro-spray", -2.235, -2.418)
    k.l([(0, 0), (.020, 0), (.024, .004), (.024, .105), (.016, .119), (.010, .124), (.010, .147), (0, .147)], black)
    k.c(.010, .027, std("#aab1ad", .28), 0, .15)
    k.add(wrap(.0243, .085, -.8, 1.6), pbr("oct9-byro-label", map=picture("byro-label.jpg"), roughness=.6, fit=True), mat4((0, .056, 0)))
    # Milwaukee red tape and the smaller yellow/black measure immediately alongside.
    for name, x, z, w, h, m in (("red", -2.24, -2.625, .079, .077, std("#c92731", .5)), ("yellow", -2.25, -2.715, .062, .073, std("#edc625", .48))):
        k = prop(f"oct9-{name}-tape-measure", x, z)
        k.b(w, h, .039, black, 0, h / 2, 0, .018)
        k.b(w * .9, h * .91, .042, m, 0, h * .52, 0, .017)
        k.b(w * .93, .017, .046, black, 0, .009, 0, .004)
        k.b(.022, .016, .044, black, 0, h - .008, 0, .005)
        k.b(.031, .005, .012, steel, 0, .004, .029, .001)
        if name == "red":
            k.add(plane(.043, .042), pbr("oct9-milwaukee", map=picture("milwaukee-tape.jpg"), roughness=.6, fit=True), mat4((0, .043, .0221)))
    k = prop("oct9-blue-black-screwdriver", -2.20, -2.885, yaw=1.27)
    across(k, .015, .092, black, 0, .017, 0)
    across(k, .009, .030, std("#2c699c"), 0, .017, .038)
    for s in (-1, 1):
        k.b(.006, .015, .066, std("#315e83"), s * .012, .017)
    across(k, .003, .060, steel, 0, .017, -.068)
    k = prop("oct9-clear-screwdriver", -2.16, -2.50, yaw=-.45)
    across(k, .010, .063, std("#969c87", .3), 0, .011, 0)
    across(k, .0025, .052, steel, 0, .011, -.053)
    # Translucent silver short filament sample at the monitor's left edge, and amber box behind it.
    k = prop("oct9-silver-sample", -2.69, -1.82)
    k.c(.027, .078, std("#adc4bd", .4, .45), 0, .039)
    for j in range(32):
        a = j / 32 * math.tau
        k.add(cyl(.0005, .0005, .078, 8), white, mat4((math.cos(a) * .027, .039, math.sin(a) * .027)))
    k = prop("oct9-amber-parts-container", -2.79, -1.82)
    k.b(.066, .133, .059, std("#dc9e15", .55), 0, .066, 0, .006)
    k.b(.071, .027, .063, std("#cdd0c9", .35), 0, .142, 0, .004)
    add(bench, group("oct9-printer-bench-props", [k.done(at, yaw) for k, at, yaw in out]))


def flashforge():
    """The printer under the bench, on the original bentwood drum."""
    k = Props("oct9-flashforge-adventurer-5m")
    W, D, H = .377, .390, .485
    black, dark, olive, metal = std("#272929", .63), std("#151717", .72), std("#505d50", .82), std("#878e8a", .45, .5)
    glass = std("#87918c", .24, opacity=.08, clearcoat=.15, clearcoat_roughness=.4)
    # The enclosure is open inside: thin side glazing, extrusion uprights and a shallow top.
    k.b(W, .056, D, black, 0, .028, 0, .009)
    k.b(W, .075, D, black, 0, H - .0375, 0, .016)
    k.b(W - .035, .005, D - .035, dark, 0, H + .001, 0, .004)
    for x in (-1, 1):
        for z in (-1, 1):
            k.b(.028, H - .092, .028, olive, x * (W / 2 - .014), H / 2, z * (D / 2 - .014), .005)
            for i in range(5):
                across(k, .0027, .0015, dark, x * (W / 2 - .013), .086 + i * .064, z * (D / 2 + .0008))
        k.b(.002, H - .129, D - .043, glass, x * (W / 2 - .001), H / 2 - .007, 0, .0006)
        k.b(.014, .018, D - .035, metal, x * .132, .328)
        k.c(.004, H - .12, metal, x * .145, H / 2, -.133)
        k.b(.008, .009, D - .072, dark, x * .148, .401, 0, .001)
        k.b(.010, .356, .009, black, x * (W / 2 - .026), .23, D / 2 + .006)
    k.b(W - .042, H - .13, .003, glass, 0, H / 2 - .007, -D / 2 + .002, .0005)
    k.b(.275, .012, .290, black, 0, .175, 0, .004)
    k.b(.246, .004, .249, std("#726e60", .8), 0, .184, .005, .001)
    k.b(.270, .007, .025, metal, 0, .325, .021, .001)
    k.b(.055, .047, .047, black, 0, .298, .023, .006)
    k.b(.032, .023, .010, std("#626763"), 0, .285, .050)
    k.add(disc(.012), dark, mat4((0, .307, .051)))
    # Transparent front door with two hinges, knurled latch and visible front frame.
    k.b(W - .049, H - .133, .003, glass, 0, .227, D / 2 + .004, .001)
    k.b(W - .040, .029, .009, black, 0, .063, D / 2 + .005)
    k.b(W - .040, .014, .009, black, 0, .405, D / 2 + .005)
    for y in (.099, .357):
        k.b(.026, .031, .017, black, -W / 2 + .026, y, D / 2 + .015, .004)
        k.c(.004, .035, black, -W / 2 + .033, y, D / 2 + .025)
        for dy in (-.008, .008):
            across(k, .0025, .002, metal, -W / 2 + .020, y + dy, D / 2 + .025)
    k.b(.012, .088, .028, black, W / 2 - .026, .22, D / 2 + .022, .004)
    # Top-right hinged screen is off, with a broad gray inactive LCD.
    k.at((.110, .437, D / 2 + .007), (-.03, 0, 0))
    k.b(.103, .069, .024, black, r=.006)
    k.b(.086, .050, .0015, std("#313b3d", .35), 0, 0, .013, .0005)
    k.pop()
    # Printed machine lettering is sampled from the new reference, not invented type.
    k.add(plane(.170, .021), pbr("oct9-flashforge-wordmark", map=picture("flashforge-wordmark.jpg"), roughness=.65, fit=True), mat4((0, .063, D / 2 + .010)))
    k.add(plane(.081, .014), pbr("oct9-adventurer-label", map=picture("adventurer-label.jpg"), roughness=.72, fit=True), mat4((-.055, .398, D / 2 + .011)))
    # Ribbon cable descends alongside the hinge; individual colored conductors visible in photo105.
    for i, color in enumerate(("#e6ddd0", "#c2a538", "#bd4b4b", "#79a781")):
        k.t([(W / 2 - .010 + i * .003, .429, .199), (W / 2 + .004 + i * .003, .407, .203), (W / 2 + .005 + i * .002, .35, .211), (W / 2 + .002 + i * .002, .296, .205)], .001, std(color, .7))
    return k


# ---------------------------------------------------------------------------------------------
# shelves


def update_shelves(room):
    shelves = find(room, "east-shelf-props")
    if shelves is None:
        return
    # Current photos18/131: the ball is nested in the stag bowl, and the headset
    # sits on the counter underneath. Both retain the same wall cutaway parent.
    remove(shelves, "brass-urn", "quest-headset", "dangling-usb-cable")
    k = Props("oct9-shelf-lead")
    k.t([(1.79, 1.503, 2.965), (1.82, 1.514, 2.96), (1.86, 1.518, 2.98), (1.91, 1.509, 2.97), (1.95, 1.505, 2.98)], .0023, std("#deded7", .7))
    deck = picture("syntax-deck.jpg")
    restyle(room, lambda name, old: changed(old, dict(color=deck)) if name == "deck-graphic" else None)
    ball_, goblet = find(shelves, "syntax-basketball"), find(shelves, "pewter-goblet")
    pose(ball_, (2.03, 1.18, 2.96))
    cover = picture("syntax-ball.jpg")
    restyle(ball_, lambda name, old: changed(old, dict(color=cover), color="#c1c1bd"))
    scale(goblet, 1.05, .84, 1.05)
    pose(goblet, (1.89, .855, 2.85), (0, -.8, 0))
    restyle(goblet, lambda name, old: changed(old, color="#666b6a", roughness=.52, metalness=.8))
    add(shelves, k.build(), stag_bowl().done((2.03, 1.13, 2.96), 0), headset().done((2.11, .862, 2.90), .10))


def stag_bowl():
    bronze = pbr("oct9-bronze", color="#95816a", map=picture("bronze-patina.jpg", (2, 4)), metalness=.75, roughness=.54, clearcoat=.1)
    muzzle, eye = std("#4d4335", .5, .65), std("#282620", .34, .5)
    k = Props("oct9-stag-bowl")
    sy = .94
    k.l([(r, y * sy) for r, y in ((0, 0), (.050, 0), (.058, .005), (.056, .012), (.044, .019), (.028, .025), (.028, .041), (.048, .053), (.074, .074), (.101, .100), (.122, .134),
         (.131, .165), (.134, .173), (.133, .180), (.130, .181), (.125, .173), (.118, .138), (.097, .104), (.070, .080), (.040, .060), (0, .059))], bronze)
    for y in (.012, .172, .178):
        k.add(torus(.056 if y < .02 else .132, .0017), bronze, mat4((0, y * sy, 0), LAID))

    def horn(points, r):
        path = CatmullRom([(x, .08 + (y - .08) * .53, z) for x, y, z in points])
        ts = np.linspace(0, 1, 9)
        p, width = path.point_at(ts).tolist(), r * (.10 + .90 * (1 - ts) ** .68)
        for i in range(8):  # the tines turn sharper than one loft can follow: cones with a ball at every joint
            k.add(rod(p[i], p[i + 1], width[i], width[i + 1]), bronze)
            k.add(bd.Solid.make_sphere(width[i] * 1000), bronze, mat4(p[i]))

    for side in (-1, 1):
        k.at((side * .12, .124 * sy, -.035), (0, -side * .95, 0))
        ball(k, bronze, (0, .018, 0), (.021, .039, .026), (-.20, 0, 0))
        ball(k, bronze, (0, .058, -.011), (.018, .027, .022), (-.28, 0, 0))
        ball(k, bronze, (0, .051, -.033), (.012, .013, .025), (.10, 0, 0))
        ball(k, muzzle, (0, .052, -.055), (.011, .008, .007))
        for s in (-1, 1):
            ball(k, bronze, (s * .025, .076, .002), (.010, .022, .004), (0, 0, -s * .7))
            ball(k, eye, (s * .014, .066, -.025), (.0024, .0024, .0018))
            horn([(s * .009, .078, .004), (s * .025, .110, .015), (s * .045, .133, .028), (s * .078, .145, .041), (s * .112, .160, .064)], .0055)
            horn([(s * .022, .106, .014), (s * .010, .135, -.003), (s * .004, .159, -.011)], .0036)
            horn([(s * .042, .129, .028), (s * .043, .155, .015), (s * .053, .179, .011)], .0038)
            horn([(s * .073, .143, .040), (s * .084, .169, .033), (s * .103, .184, .041)], .0032)
            horn([(s * .095, .151, .052), (s * .116, .153, .034), (s * .132, .170, .036)], .0028)
        k.pop()
    return k


def headset():
    k = Props("oct9-quest-headset")
    white, foam, lens, dot = std("#e5e5df", .43, clearcoat=.2), std("#303234", .93), std("#141b20", .20), std("#263940", .16, .25)
    k.b(.184, .093, .065, white, 0, .052, -.011, .0215)
    k.b(.173, .079, .033, foam, 0, .052, .027, .011)
    k.b(.15, .067, .024, std("#121719", .9), 0, .053, .046, .008)
    for s in (-1, 1):
        for x, y in ((.041, .034), (.056, .048), (.059, .022)):
            across(k, .0065, .003, lens, x * s, y, -.045)
            k.add(disc(.003), dot, mat4((x * s, y, -.0467), (0, math.pi, 0)))
        k.b(.014, .020, .112, white, s * .093, .065, .068, .0045)
    # Broad fabric straps: sections follow the arch without replacing it with a wire loop.
    strap = std("#b8b9b5", .9)

    def band(points, w):
        for a, b in zip(points, points[1:]):
            a, b = np.array(a, float), np.array(b, float)
            d = (b - a) / np.linalg.norm(b - a)
            # setFromUnitVectors(+z, d): the shortest turn
            axis = np.array([-d[1], d[0], 0])
            K = np.array([[0, 0, axis[1]], [0, 0, -axis[0]], [-axis[1], axis[0], 0]])
            m = mat4((a + b) / 2)
            m[:3, :3] = np.eye(3) + K + K @ K / (1 + d[2])
            k.add(extruded(rrect(w, .004, .0013), np.linalg.norm(b - a) + .006).moved(bd.Location((0, (np.linalg.norm(b - a) + .006) * 500, 0))), strap, m)

    band([(0, .093, .018), (0, .143, .05), (0, .163, .101), (0, .140, .15), (0, .08, .167)], .027)
    for s in (-1, 1):
        band([(s * .094, .065, .078), (s * .086, .068, .141), (s * .056, .073, .177), (0, .078, .180)], .024)
    k.b(.031, .027, .004, white, 0, .128, .161)
    return k


# ---------------------------------------------------------------------------------------------
# filament rack


def update_filament_rack(room):
    rack = find(room, "filament-rack")
    if rack is None:
        return
    for part in [p for p in leaves(rack) if base_name(p.material) == "filament-gasket"]:
        part.parent = None

    def clear(name, old):
        opacity = old.pbr.values.opacity
        if opacity is not None and opacity < 1:
            return changed(old, color="#68787f" if opacity < .3 else "#b4bfc3", opacity=.12 if opacity < .3 else .26 if opacity < .56 else .32, clearcoat=.35, clearcoat_roughness=.3)

    restyle(rack, clear)
    bins = [(n, n.bounding_box()) for n in rack.children if n.label.startswith("filament-bin-")]

    # Six additional full bins are present in the new photograph: the same lid, latches, rim, spool and winding as a donor.
    def copy_bin(name, cx, top, dx, dy, dark=False):
        donor = next((n for n, b in bins if abs(b.center().X / 1000 - cx) < .03 and abs(b.max.Z / 1000 - top) < .03), None)
        if donor is None:
            print(f"filament-rack: no bin at x {cx}, top {top}")
            return
        new = twin(donor, name)
        shift(new, dx, dy)
        if dark:
            restyle(new, lambda n, old: changed(old, color="#28343d") if has_color(old, "#8f9398", "#a9acb0") else None)
        add(rack, new)

    copy_bin("oct9-top-front-bin", -2.385, .255, 0, 1.82, True)
    copy_bin("oct9-top-back-bin", -2.599, 2.075, -.107, 0)
    copy_bin("oct9-second-row-bin-4", -2.599, 1.815, -.107, 0)
    copy_bin("oct9-second-row-bin-5", -2.599, 1.815, -.214, 0)
    copy_bin("oct9-seventh-row-bin-5", -2.706, .515, -.107, 0)
    copy_bin("oct9-bottom-row-bin-5", -2.706, .255, -.107, 0)
    # A thin perimeter seal leaves the transparent lid's center open, as seen in the current close-up photograph56.
    seal = std("#b3c0c5", .32, opacity=.5, clearcoat=.3)
    ring = extruded((rrect(.106, .214, .008) - rrect(.100, .208, .007)).faces()[0], .002)
    k = Props("oct9-seals")
    for row in range(8):
        for slot in range(5 if row else 4):
            k.add(ring, seal, mat4((-2.385 - slot * .107, 2.075 - row * .260 - .018, -.452), FLAT))
    for y in (2.075, 1.815):
        k.b(.51, .018, .05, std("#dddeda", .6), -2.62, y + .010, -.452)
    add(rack, k.build())
