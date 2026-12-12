import math

import build123d as bd
import numpy as np

from demos.office_latest_cad.bench_updates import Props, std
from demos.office_v2_cad.items._lounge_geo import _cad_matrix, _location, apply, cyl, extruded, mat4, planar, rrect
from demos.office_v2_cad.items.desk import PLAN, CatmullRom, beam, disc, extrude, mouse_top, plane, torus
from packages.room_runtime_cad.helpers import cad_pt, group
from packages.room_runtime_cad.materials import basic, pbr, tex
from packages.room_runtime_cad.tree import add, base_name, changed, edit_pieces, find, leaves, pose, remove, restyle, shift

Y = 0.826
DESK = "/office-v4/desk/"
NYLON = "/textures/office-v2/desk-gear-nylon_nor.jpg"
V = lambda *p: np.array(p, float)


def move(dx, dy, dz):
    """Location of a shift in room metres."""
    return bd.Location(cad_pt(dx, dy, dz))


def rigid(m):
    """Location of a room matrix without scale."""
    return _location(_cad_matrix(m))


def ball(k, m, pos, radii, rot=(0, 0, 0)):
    """Ellipsoid, as a scaled SphereGeometry."""
    return k.add(bd.Solid.make_sphere(1000, angle1=-90, angle2=90), m, mat4(pos, rot, radii))


def across(k, r, h, m, x, y, z, axis="z"):
    """Cylinder along z or x."""
    return k.c(r, h, m, x, y, z, (math.pi / 2, 0, 0) if axis == "z" else (0, 0, math.pi / 2))


def position(root, name, p, rot=(0, 0, 0)):
    node = find(root, name)
    if node is not None:
        # Items of the desk have a shifted parent; their local positions compensate that shift.
        dx = 0.07 if node.parent.label in ("desk-hd", "desk-extras") else 0
        pose(node, (p[0] - dx, p[1], p[2]), rot)
    return node


def update_desk(room, settings):
    """October 9 photo audit: 22-30, 37-39, 67-81 and 119-121.
    Photo rays are intersected with the measured .826m desktop in the registered v2 frame.
    All retained parts keep their original detail."""
    gear = find(room, "desk-gear")
    remove(room, "october-desk-props")
    remove(gear, "spray-can", "headphones", "hdmi-switch", "samsung-t7", "clear-case", "scissors", "cap-trucker", "cap-syntax", "camera-cables")
    extras = find(room, "desk-extras")
    # The loose NEEWER rod and cube no longer lie along the back edge in 67-71.
    edit_pieces(extras, lambda lo, hi, part, piece: not (lo[1] > 0.8 and hi[1] < 0.88 and lo[0] > 0.61 and hi[0] < 1.21 and lo[2] > -0.79 and hi[2] < -0.6))
    for part in leaves(extras):
        if base_name(part.material) in ("plasticBlack", "mat"):
            part.parent = None
    keyboard = position(room, "desk-keyboard", (1.225, Y + 0.003, -0.064), (0, 0.012, 0))
    mouse = position(room, "desk-mouse", (1.515, Y + 0.002, -0.105), (0, math.pi + 0.40, 0))
    position(gear, "lacie-rugged", (1.885, Y, -0.641), (0, -0.20, 0))
    position(gear, "travel-tripod", (1.679, Y, -0.365), (0, 0.2, 0))
    position(gear, "airpods", (0.88, Y, -0.43), (0, 0.15, 0))
    chair = position(room, "aeron-chair", (1.231, 0, 0.891), (0, 1.485, 0))

    def chair_material(name, old):
        if name == "polishedAlu":
            return changed(old, roughness=0.15)
        if name in ("pellicleBack", "pellicleSeat"):
            return changed(old, repeat=(1.3, 1), normal_scale=tuple(0.64 * s for s in old.pbr.values.normal_scale or (1, 1)), specular_intensity=0.5)

    restyle(chair, chair_material)
    # upstream tints the picture of the keys; here their sides have a plain colour: the same dark gray times the same tint
    keys = {"kbKeys": dict(color="#0c0c0d", roughness=0.84), "kbLegends": dict(color="#9da09d", roughness=0.84), "kbAlu": dict(color="#969b9d")}
    restyle(keyboard, lambda name, old: changed(old, **keys[name]) if name in keys else None)
    mic_boom(find(room, "desk-mic-boom"))
    slab(room)
    monitors(find(room, "desk-monitors"))

    out = []

    def item(name, x=0.0, z=0.0, y=Y, yaw=0.0):
        k = Props(name)
        out.append((k, (x, y, z), yaw))
        return k

    black = std("#15171a", 0.48, clearcoat=0.14, clearcoat_roughness=0.25)
    rubber, cable, gray_cord = std("#0c0d0f", 0.86), std("#141518", 0.56), std("#575a5d", 0.52)
    white, aluminum = std("#e3e3d9", 0.52), std("#b6b8b4", 0.32, 0.8)
    fabric = pbr("v4-desk-nylon", color="#222427", roughness=0.89, normal_map=tex(NYLON, 18), normal_scale=0.3)
    yellow, orange = std("#f3c617", 0.58), std("#ee682f", 0.63)
    camera(position(gear, "sony-fx3", (1.675, Y + 0.402, -0.365), (0, -0.25, 0)), black, rubber)
    mouse_detail(mouse, rubber, aluminum)

    k = item("v4-desk-cords", y=0)
    k.t([(.43, .735, .275), (.447, .842, .286), (.47, .948, .22), (.44, 1.16, .05), (.415, 1.40, -.185), (.40, 1.16, -.03), (.38, .91, .09), (.34, .82, .13),
         (.34, .36, .19), (.38, .014, .12)], 0.0032, std("#ab1524", 0.6))
    k.t([(.47, .935, .22), (.46, .912, .24), (.446, .899, .257)], 0.005, black)
    # Current cables, traced as distinct plug-to-device runs from the exposed tabletop.
    k.t([(1.66, Y + .11, -.68), (1.7, Y + .045, -.59), (1.8, Y + .014, -.46), (1.79, Y + .006, -.29), (1.63, Y + .005, -.23), (1.4, Y + .009, -.245), (1.27, Y + .009, -.28),
         (1.31, Y + .01, -.39), (1.43, Y + .01, -.39), (1.46, Y + .008, -.33), (1.34, Y + .008, -.30), (1.29, Y + .009, -.35), (1.37, Y + .01, -.395), (1.45, Y + .012, -.36)],
        0.0032, yellow)
    for dx in (0, 0.007):
        k.t([(1.72 + dx, 1.295, -.402), (1.75 + dx, 1.29, -.43), (1.8 + dx, 1.16, -.43), (1.78 + dx, .99, -.36), (1.7 + dx, Y + .03, -.25), (1.56 + dx, Y + .009, -.26),
             (1.42 + dx, Y + .011, -.31), (1.38 + dx, Y + .04, -.48)], 0.0028, gray_cord)
    k.t([(1.51, Y + .01, -.14), (1.50, Y + .01, -.26), (1.42, Y + .009, -.33), (1.25, Y + .008, -.35), (1.05, Y + .005, -.29), (.94, Y + .006, -.24), (.96, Y + .006, -.18),
         (1.11, Y + .006, -.18), (1.14, Y + .006, -.29), (1.06, Y + .006, -.35), (.98, Y + .006, -.29), (1.14, Y + .004, -.31), (1.27, Y + .012, -.48)], 0.0021, cable)
    k.t([(.88, Y + .009, -.43), (.92, Y + .006, -.40), (1.06, Y + .006, -.41), (1.21, Y + .006, -.38), (1.29, Y + .012, -.46)], 0.0016, white)
    k.t([(1.32, Y + .018, -.28), (1.31, Y + .007, -.32), (1.16, Y + .005, -.36), (1.10, Y + .005, -.31), (1.19, Y + .005, -.29), (1.27, Y + .005, -.37)], 0.0018, cable)
    k.t([(1.90, Y + .009, -.705), (2.03, Y + .004, -.58), (2.04, Y + .004, -.44), (1.91, Y + .004, -.46), (1.9, Y + .004, -.52), (2.005, Y + .004, -.54), (2.055, Y + .005, -.50)],
        0.0027, orange)
    # Rear draped bundles reach the floor behind the frame, matching the cleared floor in 69/71.
    for i in range(4):
        k.t([(1.3 + i * .038, Y + .009, -.57), (1.45 + i * .04, Y + .007, -.73), (1.5 + i * .04, Y - .012, -.887), (1.52 + i * .04, .54, -.90), (1.49 + i * .06, .22, -.87),
             (1.55 + i * .07, .017, -.64), (1.67 + i * .045, .015, -.47)], 0.0025, cable)
    # Braided sleeving runs around the east leg, with a black/white patterned headset hanging below.
    k.t([(2.075, .66, -.72), (2.10, .50, -.66), (2.10, .48, -.3), (2.1, .53, .08)], 0.012,
        pbr("v4-desk-sleeve", color="#aaaeb3", map=tex(DESK + "braided-sleeve.jpg", (8, 13)), roughness=0.85))
    k.t([(2.12, .51, .07), (2.1, .33, .13), (2.09, .018, .17), (1.99, .012, .36), (1.86, .012, .49)], 0.002, cable)
    k = item("v4-orange-usb-end", 2.055, -0.50, Y, -0.6)
    k.b(.012, .007, .025, orange, 0, .005, 0)
    k.b(.008, .003, .007, aluminum, 0, .005, .016, .001)

    rack(item("v4-underdesk-power-rack", 1.83, 0.025, 0.705), black, aluminum)
    powder = find(find(room, "desk-slab-frame"), "desk-slab-frame:powder")
    frame(room, item("v4-four-column-frame", y=0), powder.material if powder is not None else black, black, rubber)
    portrait_arm(item("v4-portrait-gas-spring-arm", y=0), black, rubber, gray_cord, aluminum)

    # The formerly flat stickered MacBook is upright in a two-cheek walnut cradle.
    position(gear, "laptop-stickers", (1.555, Y + 0.123, -0.680), (math.pi / 2, 0, 0.04))
    walnut = pbr("v4-desk-walnut", color="#958376", map=tex(DESK + "desk-top-v4.jpg", (0.6, 1)), roughness=0.62)
    k = item("v4-laptop-walnut-cradle", 1.555, -0.680, Y, 0.04)
    k.b(.17, .016, .09, walnut, 0, .008, 0, .004)
    for z in (-.022, .022):
        k.b(.158, .066, .022, walnut, 0, .043, z, .004)
        k.b(.145, .054, .002, rubber, 0, .045, z + (.012 if z < 0 else -.012), .0005)
    # Closed silver device lying behind the keyboard: rounded alloy rim, inset face, USB edge.
    k = item("v4-silver-desktop-device", 1.32, -0.247, Y, -0.02)
    k.b(.113, .017, .073, aluminum, 0, .0085, 0, .008)
    k.b(.097, .0014, .057, std("#777e78", 0.64), 0, .0175, 0, .004)
    k.b(.093, .0008, .045, white, 0, .0184, -.002)
    k.b(.012, .004, .002, black, .034, .009, .037, .001)
    k.b(.008, .003, .001, aluminum, .034, .009, .038, .0007)
    # Small observed olive printed part: broad circular foot and tapering square, open throat.
    olive = std("#424c31", 0.88)
    k = item("v4-olive-printed-part", 1.625, 0.083)
    k.l([(0, .001), (.051, .001), (.054, .004), (.05, .007), (0, .007)], olive)
    foot, top = (bd.Plane((0, 0, z)) * s for z, s in ((7, bd.Circle(50)), (28, bd.Rectangle(46, 46))))
    k.add((bd.loft([foot.face(), top.face()]) - bd.Pos(0, 0, 18) * bd.Box(38, 38, 24)).solids()[0], olive)
    stream_deck(item("v4-stream-deck", 1.155, -0.451, Y, 0.05), white, black)

    # Narrow black zip pouch and the separate folded phone/camera clamp beside it (22/120).
    k = item("v4-small-zip-pouch", 0.72, -0.015, Y, -0.10)
    k.b(.17, .068, .094, fabric, 0, .034, 0, .018)
    k.b(.171, .003, .095, rubber, 0, .03, 0, .014)
    k.b(.006, .002, .019, aluminum, .078, .03, .046, .002, (0, .25, 0))
    k.b(.019, .005, .0004, white, .055, .051, .0457, .0001)
    k = item("v4-folded-clamp", 0.833, -0.063, Y, 0.14)
    k.b(.036, .010, .10, black, 0, .005, 0, .004)
    k.b(.023, .007, .054, rubber, 0, .013, .010, .003)
    across(k, .016, .03, black, 0, .024, -.03, "x")
    for x in (-.021, .021):
        k.b(.007, .026, .021, black, x, .026, -.015)
    # Open Elgato clamshell case: preserve a genuinely empty lid with visible zipper and cable bay.
    remove(gear, "elgato-case")
    k = item("v4-open-elgato-case", 0.492, -0.096, Y, 0.10)
    k.b(.239, .039, .169, fabric, 0, .0195, 0, .019)
    k.b(.222, .003, .151, rubber, 0, .04, 0, .019)
    k.at((0, .041, -.073), (-.25, 0, 0))
    k.b(.238, .018, .165, fabric, 0, .014, .073, .015)
    k.add(plane(.178, .139), pbr("v4-elgato-lid", map=tex(DESK + "elgato-lid.jpg"), roughness=0.92, fit=True), mat4((0, .0245, .073), (-math.pi / 2, 0, 0)))
    k.pop()
    for i in range(2):
        loop = [(math.cos(a) * .06 + i * .012, .046, math.sin(a) * .043) for a in np.arange(24) / 24 * 2 * math.pi]
        k.tube(white if i else cable, loop, .0018, closed=True)
    k.b(.01, .003, .016, aluminum, .113, .038, .057)

    k = item("v4-hanging-headphones", 2.117, 0.064, 0.555, math.pi / 2)
    k.push(mat4(scale=0.82))
    k.t([(math.cos(a) * .075, math.sin(a) * .085, 0) for a in np.linspace(0, math.pi, 17)], .009, fabric)
    pad = pbr("v4-headphone-pad", map=tex(DESK + "headphone-pattern.jpg", (4, 1)), roughness=0.87, fit=True)
    for s in (-1, 1):
        ball(k, black, (s * .071, -.025, 0), (.025, .059, .044))
        k.add(torus(.035, .012), pad, mat4((s * .05, -.025, 0), (0, math.pi / 2, 0), (1, 1.35, 1)))
        k.b(.008, .028, .012, aluminum, s * .076, .035, 0)
    k.pop()
    # Adhesive three-slot cord keeper on the exposed east end grain (80), including parked USB plug.
    k = item("v4-desk-edge-cord-keeper", 2.141, 0.054, 0.801, math.pi / 2)
    k.b(.064, .018, .007, rubber, r=.003)
    for x in (-.02, 0, .02):
        k.add(disc(.004), black, mat4((x, 0, .004)))
    k.b(.012, .009, .008, yellow, .007, .006, .005, .003)
    k.b(.009, .027, .006, aluminum, .007, .024, .004, .002, (0, 0, -.18))

    add(room, group("office-v4-desk-props", [k.done(at, yaw) for k, at, yaw in out]))
    # The October 9 scan puts the ends of the same slab 7 cm east of the historical frame. The two roots are siblings: the first is
    # under-table equipment, the other the furniture. They move last: the edits above read the positions of the historical frame.
    shift(extras, 0.07)
    shift(find(room, "desk-hd"), 0.07)


def mic_boom(boom):
    """The arm takes another pose: every piece follows the segment that it belongs to."""
    if boom is None:
        return
    A, B, C = V(.31, .91, .09), V(.4, 1.38, .17), V(.58, .935, .25)
    b, c = V(.345, 1.38, -.185), V(.40, .935, .22)

    def segment(p, q, P, Q):
        """The matrix that lays p-q on P-Q, with the stretch along it."""
        d, D, length = unit(q - p), unit(Q - P), np.linalg.norm(q - p)
        v, cos = np.cross(d, D), d @ D
        K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        turn = np.eye(3) + K + K @ K / (1 + cos)
        m = np.eye(4)
        m[:3, :3] = turn @ (np.eye(3) - np.outer(d, d)) + np.outer(Q - P, d) / length
        m[:3, 3] = P - m[:3, :3] @ p
        return p, d, length, m

    segments = [segment(A, B, A, b), segment(B, C, b, c)]

    def far(centre, s):
        p, d, length, _ = s
        return np.linalg.norm(centre - p - d * np.clip((centre - p) @ d / length, 0, 1) * length)

    def change(lo, hi, part, piece):
        centre, name = (lo + hi) / 2, base_name(part.material)
        # The historical bent connector used the old end pose; a short round connector replaces it.
        if name == "redCable" or name == "steel" and centre[0] > .5 and centre[1] < 1.04:
            return False
        if name.startswith("mic") or centre[0] > .58 and centre[1] < 1.0:
            return move(-.289, 0, -.031)
        if centre[1] < .91 and centre[0] < .45:
            return True
        return min(segments, key=lambda s: far(centre, s))[3]

    edit_pieces(boom, change)


def unit(v):
    return v / np.linalg.norm(v)


def slab(room):
    top = find(room, "desk-slab-frame:desk-slab")
    if top is None:
        return
    looks = {"walnutTop": (dict(color=tex(DESK + "desk-top-v4.jpg"), roughness=None), dict(color="#c6beb4", normal_scale=(.10, .10), roughness=.56)),
             "walnutLive": (dict(color=tex(DESK + "desk-live-edge-v4.jpg")), dict(color="#c4b8a8", normal_scale=(.13, .13), roughness=.64)),
             "walnutEnd": ({}, dict(color="#d9c7b6", normal_scale=(.085, .085), roughness=.64))}
    restyle(top, lambda name, old: changed(old, looks[name][0], **looks[name][1]) if name in looks else None)
    # The exposed east end shows real end grain: a cut-off picture on a skin over that face.
    box = top.bounding_box()
    x, z0, z1 = box.max.X / 1000, -box.max.Y / 1000, -box.min.Y / 1000
    ends = [f for f in top.faces() if abs(f.normal_at().X) > .9 and f.center().X > 1900]
    if ends:
        skin = bd.Solid.extrude(max(ends, key=lambda f: f.area), bd.Vector(.4, 0, 0))
        k = Props("v4-walnut-east-end")
        k.add(planar(skin, lambda p: np.c_[np.clip((.17 - p[:, 2]) / 1.035, 0, 1), np.clip((p[:, 1] - .773) / .052, 0, 1)]),
              pbr("v4-walnut-east-end", map=tex(DESK + "end-grain-v4.jpg"), roughness=.65, clearcoat=.18, fit=True))
        add(top.parent, k.build())
    else:
        print(f"desk-slab: no end face at x {x:.2f}, z {z0:.2f} to {z1:.2f}")


def monitors(node):
    if node is None:
        return
    screens = {"screenWide": "monitor-wide.jpg", "screenTall": "monitor-tall.jpg"}

    def look(name, old):
        if name in ("monShell", "monShellStickers"):
            stickers = name == "monShellStickers"
            return changed(old, dict(color=tex(DESK + "monitor-rear-stickers.jpg")) if stickers else {}, color="#b5b8b8" if stickers else "#787c7f", roughness=.65,
                           normal_scale=(.085, .085), clearcoat=.08, metalness=.15)
        if name in screens:
            return changed(old, dict(emissive=tex(DESK + screens[name])), emissive_intensity=.9)

    restyle(node, look)

    def change(lo, hi, part, piece):
        name = base_name(part.material)
        if name == "moonHalo":  # 6 mm out
            c, s = (lo + hi) / 2, 1 + .012 / np.maximum(hi - lo, .02)
            return mat4(c) @ mat4(scale=s) @ mat4(-c)
        if name not in ("armBlack", "plasticBlack", "steel", "rubber"):
            return True
        if lo[0] > .5 and hi[0] < 1.315 and lo[2] > -.75 and hi[2] < -.2 and lo[1] > .9:
            if hi[1] < 1.105 or hi[0] < .83 and lo[2] > -.43 and lo[1] < 1.01 and hi[1] < 1.24:
                return False
        # The free vertical post is visibly lower/narrower in photo28, with its original slim cap.
        if lo[0] > 1.395 and hi[0] < 1.505 and lo[2] > -.58 and hi[2] < -.46 and lo[1] > .8:
            r = .52 if name == "rubber" and lo[1] > 1.6 else 1
            return mat4((1.335, Y, -.54)) @ mat4(scale=(r, .9, r)) @ mat4((-1.45, -Y, .52))
        return True

    edit_pieces(node, change)


def camera(node, black, rubber):
    if node is None:
        return
    restyle(node, lambda name, old: changed(old, color="#222526", roughness=.63, normal_scale=(.55, .55)) if name == "camBody" else None)
    place, node.location = node.location, bd.Location()
    shorter = mat4((0, 0, .028)) @ mat4(scale=(1, 1, .61)) @ mat4((0, 0, -.028))
    edit_pieces(node, lambda lo, hi, part, piece: shorter if base_name(part.material) in ("lensBody", "lensGlass", "rubber", "redAnod") and (lo + hi)[2] > .056 else True)
    node.location = place
    # Fill the optical stack across the full lens opening.
    k = Props("v4-camera")
    for r, r_in, z, m in ((.032, 0, .0982, std("#10141f", .055, .25, clearcoat=1)), (.032, .021, .0985, rubber), (.0245, .0238, .0987, std("#343c41", .29, .55)),
                          (.009, 0, .0988, std("#030406", .16))):
        k.add(disc(r, r_in, .0001), m, mat4((.012, .041, z)))
    k.b(.026, .005, .018, black, 0, .0805, -.012, .001)
    for x in (-.038, .037):
        k.c(.006, .004, black, x, .082, -.012)
    k.b(.03, .061, .024, pbr("v4-camera-grip", color="#0d1012", roughness=.84, normal_map=tex(NYLON, 60), normal_scale=.5), -.052, .039, .030, .006)
    for y in (.029, .039, .049):
        k.b(.006, .005, .002, black, .051, y, .020, .001)
    add(node, k.build())


def mouse_detail(mouse, rubber, aluminum):
    if mouse is None:
        return
    ring = CatmullRom([(x / 1000, 0, z / 1000) for x, z in PLAN], True).point_at(np.arange(96) / 96)
    angles = np.unwrap(np.arctan2(ring[:, 2], ring[:, 0]))

    def surface(x, z):
        """Height of the shell."""
        turn = np.angle(np.exp(1j * (angles - math.atan2(z, x))))
        rho = math.hypot(x, z) / np.linalg.norm(ring[np.argmin(abs(turn))])
        return float(mouse_top(x, z)) * max(0, 1 - rho ** 5) ** .42

    k = Props("v4-mouse")
    detail = lambda pts: k.t([(x, surface(x, z) + .0005, z) for x, z in pts], .00065, rubber)
    for s in (-1, 1):
        detail([(s * .003, .013), (s * .011, .016), (s * .020, .024), (s * .022, .040), (s * .014, .052)])
    detail([(0, .048), (0, .051), (0, .054)])
    remove(mouse, "desk-mouse:steel")
    y = surface(0, .034) - .0055
    across(k, .009, .0078, aluminum, 0, y, .034, "x")
    for i in range(24):
        a = i / 24 * math.pi * 2
        k.b(.0081, .0003, .0005, rubber, 0, y + math.cos(a) * .0091, .034 + math.sin(a) * .0091, .0001, (a, 0, 0))
    # The pronounced low thumb rest is a separate moulding below the curved click shell.
    ball(k, rubber, (.032, .006, -.009), (.019, .005, .036))
    add(mouse, k.build())


def rack(k, black, aluminum):
    sx = .9
    k.b(.466 * sx, .045, .19, black, 0, .011, 0)
    k.b(.226 * sx, .035, .175, black, .112 * sx, -.034, .001)
    for x in (-.24, .24):
        k.b(.014 * sx, .111, .203, black, x * sx, -.012, -.005, .001)
    for y in (.044, -.064):
        k.b(.49 * sx, .009, .195, black, 0, y, -.01, .001)
    k.add(plane(.448 * sx, .035), pbr("v4-rack-upper", map=tex(DESK + "rack-upper-face.jpg"), roughness=.68, fit=True), mat4((0, .011, .0953)))
    k.add(plane(.212 * sx, .027), pbr("v4-rack-lower", map=tex(DESK + "rack-lower-face.jpg"), roughness=.7, fit=True), mat4((.112 * sx, -.034, .089)))
    for x in (-.235, .235):
        for y in (.024, -.035):
            across(k, .0032, .002, aluminum, x * sx, y, .099)
    for x, y, c in ((-.14, .012, "#82b431"), (.159, .012, "#d65157"), (.178, -.034, "#38a0ce")):
        k.add(disc(.0024), basic(f"v4-rack-led-{c[1:]}", c), mat4((x * sx, y, .1005)))


def frame(room, k, powder, black, rubber):
    """Photos80-81 resolve a four-column lifting frame, with a pair of columns at either end.
    The previous two-column frame cannot match the exposed side view."""
    old = find(room, "desk-slab-frame")
    for part in leaves(old):
        if base_name(part.material) not in ("cable", "deskDisplay") and not part.label.startswith(("desk-slab-frame:desk-slab", "v4-walnut-east-end")):
            part.parent = None
    foot = extrude([(-.401, 0), (.401, 0), (.413, .008), (.407, .02), (.305, .034), (-.305, .034), (-.407, .02), (-.413, .008)], .077, .002)
    for x in (.42, 2.05):
        k.add(foot, powder, mat4((x, .014, -.35), (0, math.pi / 2, 0)))
        for z in (-.69, -.01):
            k.add(cyl(.021, .022, .011, 24), rubber, mat4((x, .008, z)))
        for z in (-.59, -.115):
            for w, d, y0, y1 in ((.074, .104, .045, .392), (.068, .096, .382, .587), (.061, .087, .577, .74)):
                k.b(w, y1 - y0, d, powder, x, (y1 + y0) / 2, z, .0025)
                k.b(w + .0025, .008, d + .0025, rubber, x, y1 - .002, z, .0018)
            k.b(.081, .009, .118, powder, x, .047, z)
            k.b(.078, .033, .119, black, x, .744, z, .005)
        # Mid-height side brace, upper C-channel and countersunk bolts on the outer web.
        k.b(.066, .086, .478, powder, x, .387, -.352)
        k.b(.094, .045, .901, powder, x, .746, -.345, .003)
        k.b(.10, .004, .905, powder, x, .771, -.345, .001)
        for z in (-.635, -.563, -.16, -.088):
            ball(k, black, (x + (.049 if x > 1 else -.049), .749, z), (.0015, .005, .005))
    for z in (-.59, -.115):
        k.b(1.56, .043, .065, powder, 1.235, .72, z, .003)
    k.b(.19, .036, .085, black, 1.37, .676, -.35, .006)
    # Preserve the original luminous numeric display and restore its keyed handset housing.
    k.b(.13, .022, .055, black, 1.97, .761, .121, .007)
    for i in range(4):
        across(k, .005, .003, rubber, 1.975 + i * .014, .761, .149)


def portrait_arm(k, black, rubber, gray_cord, aluminum):
    """Photo67: the portrait gas-spring arm routes behind the landscape panel. The old forward elbow crossed its front face.
    The old VESA plate and the upper monitor arm stay."""
    def link(a, b, w, h, m=black):
        shape, at = beam(a, b, w, h, min(.008, h / 3))
        k.add(shape, m, at)

    ex, ey, ez = 1.078, 1.03, -.774
    head = (.751, 1.194, -.355)
    link((1.34, .975, -.58), (ex, .975, ez), .058, .038)
    link((1.34, .995, -.58), (ex, .995, ez), .052, .007, gray_cord)
    k.c(.037, .116, black, ex, ey, ez)
    k.c(.023, .008, rubber, ex, 1.092, ez)
    link((ex, 1.064, ez), head, .054, .076)
    link((ex, 1.1, ez), (head[0], head[1] + .036, head[2]), .047, .005, gray_cord)
    k.c(.023, .079, black, *head)
    link(head, (.716, 1.202, -.320), .037, .042)
    # Black side plates and silver pivot screws, matched to the visible machined construction.
    for x, y, z in ((1.07, 1.065, -.763), (.78, 1.183, -.391)):
        for dx in (-.028, .028):
            across(k, .004, .003, aluminum, x + dx, y, z, "x")


def stream_deck(k, white, black):
    """White wedge-supported Stream Deck with the photographed artwork on fifteen raised keys."""
    k.at((0, .044, .006), (-.7, 0, 0))
    k.b(.121, .084, .016, white, 0, 0, 0, .005)
    k.b(.112, .075, .003, black, 0, 0, .009, .001)
    art = tex(DESK + "stream-deck.jpg")
    lit = pbr("v4-stream-keys", map=art, emissive="#ffffff", emissive_map=art, emissive_intensity=.3, roughness=.43, fit=True)
    for row in range(3):
        for col in range(5):
            x, y = (col - 2) * .021, (1 - row) * .023
            k.b(.019, .020, .004, black, x, y, .013, .0013)
            k.add(planar(plane(.016, .017), lambda p, row=row, col=col: np.c_[(p[:, 0] / .016 + .5 + col) / 5, (p[:, 1] / .017 + .5 + 2 - row) / 3]), lit, mat4((x, y, .0151)))
    k.pop()
    k.add(extrude([(.04, 0), (-.03, 0), (.04, .062)], .106, .002), white, mat4(rot=(0, math.pi / 2, 0)))
