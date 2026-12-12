import math

import build123d as bd
import numpy as np

from demos.office_latest_cad.bench_updates import Props, std
from demos.office_latest_cad.changes import sheen, wall_group
from demos.office_latest_cad.softbox_grid import Z0, lattice
from demos.office_v2_cad.items._lounge_geo import Batch, apply, grid_geo, mat4, rbox, rod
from demos.office_v2_cad.items.softboxes import frame_at, ngon_solid, unit, v3
from demos.office_v4_cad.desk_updates import move, rigid
from packages.room_runtime_cad.helpers import box_span, cad_pt, group, mesh, sweep
from packages.room_runtime_cad.materials import DOUBLE, pbr, tex
from packages.room_runtime_cad.tree import add, attach, base_name, changed, edit_pieces, find, leaves, remove, scale, set_position, shift

TEX = "/office-v4/textures/"
BASEBOARD = [(0, 0), (.013, 0), (.013, .088), (.0127, .094), (.0118, .099), (.0102, .1035), (.0082, .1075), (.006, .1105), (.0036, .1128), (.0015, .1142), (0, .1148)]
SOFT = ("softbox-fabric", "softbox-silver", "softbox-piping", "rubber")  # what narrows with the rim


def alcove(room):
    """V4 photos84-89: the detected north-wall "window" is an acoustic panel.
    The jog is real. Mesh/photo89 painted wall samples put its back at z=-3.00;
    RoomPlan's -3.06 plane lies ~6 cm behind that measured surface. Keep it solid."""
    wall, east = wall_group(room, 5), wall_group(room, 0)
    slab, skirt = find(wall, "slab"), find(wall, "trim")
    if slab is None or skirt is None:
        return
    paint, trim = slab.material, skirt.material
    slab.parent = skirt.parent = None
    x0, jog, x1, front, back = .8284, 1.557, 2.8773, -2.90, -3.005
    panel = find(wall, "acoustic-panel-5-1.23")
    if panel is not None:
        at = panel.location.position
        scale(panel, 1, 1.274 / 1.24, 1)
        set_position(panel, 2.25, 1.1425, -at.Y / 1000 + back + 2.9184)
    # The print and coat remain on the front pier; move that existing detailed work by 18 mm.
    for child in wall.children:
        if child.label != "acoustic-panel-5-1.23":
            shift(child, 0, 0, front + 2.9184)
    add(wall, group("oct9-solid-acoustic-alcove", [
        box_span([x0, 0, front - .15], [jog, 2.2, front], paint, "pier"),
        box_span([jog, 0, back - .15], [x1 + .15, 2.2, back], paint, "back"),
        box_span([jog - .015, 0, back], [jog, 2.2, front], paint, "return"),
        mesh(sweep(BASEBOARD, [(x1, 0, back), (jog, 0, back), (jog, 0, front), (x0, 0, front)], (0, 1, 0)), trim, "oct9-alcove-colonial-baseboard")]))
    add(east, box_span([x1, 0, back - .01], [x1 + .15, 2.2, -2.9184], paint, "oct9-alcove-east-return"),
        mesh(sweep(BASEBOARD, [(x1, 0, back), (x1, 0, -2.9184)], (0, 1, 0)), trim, "oct9-alcove-east-baseboard"))
    floor, ceiling = find(room, "floor"), find(room, "ceiling")
    if floor is not None:
        add(room, box_span([jog, -.018, back], [x1, 0, -2.9184], leaves(floor)[0].material, "oct9-alcove-floor-extension"))
    add(ceiling, box_span([jog, 1.97, back], [x1, 2.21, -2.9184], leaves(ceiling)[0].material, "oct9-alcove-ceiling"))


def ceiling_treatment(room, settings):
    """Photos64-68/118: charcoal felt continues across the sloped beam cover and a 61cm ceiling rectangle. Registered photo66 corners meet
    y=2.19 at x=.81/1.42,z=-.33; the far edge runs behind the beam's acoustic wedge."""
    reference, ceiling = find(room, "bass-trap-0"), find(room, "ceiling")
    if reference is None:
        return
    part = leaves(reference)[0]
    felt = part.material = changed(part.material, color="#343c46", normal_scale=(.9, .9), **sheen("#4b515c", .32))
    for node in [n for n in ceiling.descendants if n.label == "oct7-charcoal-beam-fascia"]:
        node.parent = None
    cover = Props("oct9-ceiling-felt-treatment")
    cover.b(.61, .009, .96, felt, 1.116, 2.1945, .153, .0014)
    # Raw mesh face samples run z=.60 at y=2.02 to z=.45 at y=2.19.
    # The solid white structural beam remains intact behind this felt-lined wedge.
    for a, b, z in ((-.51, 1.65, .619), (1.65, 2.88, .599)):
        face = bd.Face(bd.Wire.make_polygon([cad_pt(a, y, w) for w, y in ((z, 1.969), (z, 2.2), (z - .17, 2.2))], close=True))
        wedge = bd.Solid.extrude(face, cad_pt(b - a, 0, 0))
        cover.add(wedge if wedge.volume > 0 else bd.Solid(bd.Shell([-f for f in wedge.faces()])), felt)
    add(ceiling, cover.build())
    # Photo66 resolves the nearby wafers independently of the felt rectangle.
    # Move the complete trim/lens/halo with its corresponding downward light.
    pots = ((.82, .07, .73236, .11090), (2.11, .07, 1.97111, .12460))

    def moved(x, z, reach):
        return next(((nx - px, nz - pz) for px, pz, nx, nz in pots if math.hypot(x - px, z - pz) < reach), None)

    for node in list(ceiling.children):
        if node.label.startswith(("pot-trims", "pot-lenses")):
            def change(lo, hi, part, piece):
                by = moved(*((lo + hi) / 2)[[0, 2]], .09)
                return move(by[0], 0, by[1]) if by and hi[1] > 2.18 else True

            edit_pieces(node, change)
        elif node.label.startswith("ceiling-potlight-halo"):
            c = node.bounding_box().center()
            if by := moved(c.X / 1000, -c.Y / 1000, .01):
                shift(node, by[0], 0, by[1])
    for one in settings["lights"]:
        p = one["position"]
        if one["type"] == "SpotLight" and p[1] >= 2.15 and (by := moved(p[0], p[2], .002)):
            one["position"] = [p[0] + by[0], p[1], p[2] + by[1]]
            one["target"] = [one["target"][0] + by[0], one["target"][1], one["target"][2] + by[1]]


def neewer_softbox(stand):
    old = unit(v3(1, -.1, .03))
    before = np.linalg.inv(frame_at(v3(-.679, 1.491, .046) + old * .315, old))
    # Two-view rim fit44/46: 5.3mm radial RMS. Hub61/62 triangulation differs 0.1mm.
    face = frame_at(v3(-.419, 1.413, .040), unit(v3(.93573, -.25884, .23960)))
    if stand is None:
        return face
    stand.location = bd.Location()  # the October 7 move was measured on its own
    narrow = face @ mat4(scale=(.3188 / .33, .3188 / .33, 1)) @ before

    def change(lo, hi, part, piece):
        name = base_name(part.material)
        if name in ("blue-rim", "blue-face"):
            return False
        if (lo + hi)[1] > 2.2 and name != "stand-alu":
            return narrow if name in SOFT else rigid(face @ before)
        return move(-.034, 0, -.1156)

    edit_pieces(stand, change)
    b = Batch("neewer-diffuser")
    b.add(ngon_solid(.3188 * .98, None, 12, math.pi / 12, -.013, -.012),
          pbr("oct9-neewer-diffuser", color="#f3f2e9", map=tex(TEX + "neewer-diffuser-color.jpg"), normal_map=tex(TEX + "neewer-diffuser-normal.png"), normal_scale=.6,
              roughness=.96, fit=True), face)
    add(stand, *b.build().children)
    return face


def wrinkled_shell(b, m, nylon, silver):
    """Coated nylon gores sag between the supporting ribs. Photo72 also shows narrow
    tension creases across each gore, rather than an uninterrupted molded bowl."""
    sides, depth, radius = 16, .29, .40612

    def gore(k, inset=0.0):
        a, b_ = (k + .5) / sides * math.tau, (k + 1.5) / sides * math.tau

        def f(u, t):
            r = (.085 + .365 * math.sqrt(t)) * (1 - (1 - radius / .45) * t)
            p = r * ((1 - u) * v3(math.cos(a), math.sin(a), 0) + u * v3(math.cos(b_), math.sin(b_), 0))
            edge, long, phase = math.sin(math.pi * u), max(0, math.sin(math.pi * t)) ** .65, k * 1.37
            sag = .0105 * edge * max(0, math.sin(math.pi * min(1, t * 1.15))) ** .6
            crease = .0017 * edge * long * (math.sin(t * 42 + u * 5 + math.sin(u * 9) * .8 + phase) * .68 + math.sin(t * 73 - u * 10 + phase * .5) * .32)
            crease += .0011 * edge * long * math.sin(u * 17 - t * 23 + phase)
            size = np.linalg.norm(p)
            return p * (size - sag + crease - inset) / size + v3(0, 0, -depth * (1 - t))
        return f

    for k in range(sides):
        b.add(grid_geo(12, 30, gore(k)), nylon, m)
        b.add(grid_geo(6, 8, gore(k, .003), flip=True), silver, m)


def grid_softbox(room, grid):
    """The 90cm softbox hangs from the wall: inverted Amaran and wall boom verified33/36/72."""
    before = np.linalg.inv(frame_at(v3(1.93, 1.68, -.86), unit(v3(-.62, -.2, .76))))
    face = frame_at(v3(1.81197, 1.76047, -.60759), unit(v3(-.45399, -.152953, .87778))) @ mat4(rot=(0, 0, math.pi))
    if grid is None:
        return face
    k, found = .40612 / .45, {}
    # Side photo72 resolves the current 29cm bowl depth; keep the Amaran body unscaled.
    bowl = face @ mat4(scale=(k, k, .29 / .34)) @ before
    body = rigid(face @ mat4((0, 0, .05)) @ before)

    def change(lo, hi, part, piece):
        name, c = base_name(part.material), (lo + hi) / 2
        z = apply(before, c)[2]
        found[name] = part.material
        if name in ("stand-alu", "softbox-silver", "grid-wall", "grid-face") or name == "softbox-fabric" and z < -.004:
            return False
        if name == "stand-knob" and c[1] < 1.51 or name == "rubber" and c[1] < 1.2:
            return False
        return bowl if z > -.34 and name in (*SOFT, "speed-ring") else body

    edit_pieces(grid, change)
    b = Batch("grid-softbox")
    nylon = pbr("oct9-softbox-nylon", color="#191c20", map=tex(TEX + "softbox-nylon-color.jpg"), normal_map=tex(TEX + "softbox-nylon-normal.png"), normal_scale=.9, roughness=.59,
                sheen=.38, sheen_color="#3a3b40", sheen_roughness=.45, side=DOUBLE, fit=True)
    wrinkled_shell(b, face, nylon, changed(found["softbox-silver"], side=DOUBLE))
    # Current cloth lattice: 32mm cells seen in30/31/120.
    lattice(b, found["grid-wall"], face @ mat4(rot=(0, 0, .24)), .40612 * .955, .032, 4, 0, 16, math.pi / 16,
            lambda i, j, t: .034 - .009 * math.sin(math.pi * t) + .003 * math.sin(i * .8 + j * 1.6))
    b.add(ngon_solid(.40612 * .96, None, 16, math.pi / 16, Z0 - .002, Z0 - .001), pbr("oct9-grid-face", color="#c4c3b2"), face)
    add(grid, *b.build().children)
    grid.label = "grid-softbox-wall-boom"
    # Attach the whole head to its actual support so the wall cutaway never leaves it floating.
    attach(wall_group(room, 0), grid)
    return face


def lights(room):
    neewer = neewer_softbox(find(room, "neewer-softbox-stand"))
    grid = grid_softbox(room, find(room, "grid-softbox-stand"))
    # The old cord geometry included a floor-fed grid stand and a removed camera.
    # Current cords are routed along the visible boom and the relocated Neewer pole.
    remove(room, "light-cables")
    metal, hardware, rubber = std("#151718", .55, .55), std("#4a4d4d", .5, .7), std("#101112", .94)
    k = Props("oct9-grid-wall-boom")
    bar = lambda a, b, r, m: k.add(rod(a, b, r), m)
    # Photo33 rectangular four-bolt plate, twin hinge sockets, two nested black tubes.
    anchor = v3(2.845, 2.017, -1.478)
    k.b(.025, .155, .075, metal, *anchor, r=.001)
    for y in (-.055, .055):
        for z in (-.022, .022):
            bar((2.833, anchor[1] + y, anchor[2] + z), (2.853, anchor[1] + y, anchor[2] + z), .006, hardware)
    bar((2.81, 1.958, -1.478), (2.81, 2.09, -1.478), .018, hardware)
    receiver = apply(grid, v3(0, -.15, -.468))
    elbow = v3(receiver[0], 2.060, receiver[2])
    joint = anchor + (elbow - anchor) * .47
    joint[1] = 2.074
    bar((2.81, 2.074, -1.478), joint, .0215, metal)
    bar(joint, elbow, .017, metal)
    bar(joint + v3(.034, 0, 0), joint - v3(.034, 0, 0), .026, rubber)
    bar(joint - v3(0, .007, 0), joint - v3(0, .053, 0), .006, hardware)
    k.b(.033, .015, .043, rubber, *(joint - v3(0, .055, 0)), r=.001)
    bar(elbow, receiver, .009, hardware)
    bar(elbow - v3(.016, 0, 0), elbow + v3(.016, 0, 0), .025, hardware)
    # Thin tension rod joins the nested arm; split collar/hinge are visible in33/72.
    bar((2.816, 2.012, -1.478), joint - v3(0, .031, 0), .0038, hardware)
    k.b(.025, .012, .025, std("#8a2030", .9), 2.747, 2.074, -1.46, .001)
    c = apply(grid, v3(.035, .084, -.533))
    k.t([c, (c[0] - .025, 2.07, c[2]), (joint[0], 2.06, joint[2] - .015), (2.8, 2.055, -1.49), (2.827, 1.91, -1.475), (2.86, 1.86, -1.475)], .0032, rubber)
    add(wall_group(room, 0), k.build())
    k = Props("oct9-neewer-power-cords")
    k.t([apply(neewer, v3(.035, -.084, -.513)), (-.843, 1.15, -.083), (-.878, .8, -.057), (-.91, .4, -.043), (-1.0, .06, -.06), (-1.052, .28, .07)], .0032, rubber)
    k.t([(-.77, .87, .055), (-.795, .64, .085), (-.872, .32, .048), (-.99, .045, .10), (-.965, .06, -.06), (-1.05, .3, .10)], .0032, rubber)
    for i in range(3):
        k.t([(-.94, .18, .06 + i * .013), (-.965, .05, -.05 + i * .027), (-.83, .025, -.03 + i * .04), (-.87, .1, .13 + i * .013), (-1.025, .27, .09)], .0025, rubber)
    add(room, k.build())


def update_architecture(room, settings):
    alcove(room)
    ceiling_treatment(room, settings)
    lights(room)
