import functools
import math

import build123d as bd
import numpy as np

from demos.office_v2_cad.items._lounge_geo import Batch, apply, tube
from demos.office_v2_cad.items.softboxes import Mats, frame_at, make_materials, solid, unit, v3
from packages.room_runtime_cad.helpers import cad_pt
from packages.room_runtime_cad.tree import add, changed, edit_pieces, find, leaves, restyle, shift

Z0, THICK = -0.011, 0.0006
OFF = {"emissive": "#000000", "emissive_intensity": 0}


def lattice(b, material, m, radius, cell, steps, turn, sides, half, top, bow=lambda k, j, t: 0.0):
    """Fabric egg crate in front of a softbox face at the frame m, two families of walls from Z0 up to top(k, j, t), bent sideways by bow;
    k counts the walls, j the cells along a wall, t goes 0..1 through a cell. sides, half: the n-gon to fill and the turn of its corners."""
    def inside(p):
        sector = 2 * math.pi / sides
        local = (math.atan2(p[1], p[0]) - half) % sector - sector / 2
        return math.hypot(*p) * math.cos(local) <= radius * math.cos(math.pi / sides)

    count = math.ceil(radius / cell)
    for family in (0, 1):
        a = turn + family * math.pi / 2
        along, across = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        for k in range(-count, count + 1):
            run = []
            for j in range(-count, count):
                for q in range(steps):
                    x, y = (j + q / steps) * cell, k * cell + bow(k, j, q / steps)
                    if inside(along * x + across * y):
                        run.append((x, y - k * cell, top(k, j, q / steps)))
            if len(run) > 1:
                at = np.eye(4)
                at[:2, 0], at[:2, 1], at[:2, 3] = along, across, across * k * cell
                b.add(_wall(tuple(run)), material, m @ at)


@functools.cache
def _wall(run):
    """Wall along +x through the points [x, sideways, height]."""
    if any(p[1] for p in run):
        sheet = [bd.Face(bd.Wire.make_polygon([cad_pt(*p) for p in ((*a[:2], Z0), (*c[:2], Z0), c, a)], close=True)) for a, c in zip(run, run[1:])]
        return bd.Compound([solid(bd.Solid.extrude(f, cad_pt(0, THICK, 0))) for f in sheet])
    outline = [(run[0][0], Z0), *((x, h) for x, _, h in run), (run[-1][0], Z0)]
    return solid(bd.Solid.extrude(bd.Face(bd.Wire.make_polygon([cad_pt(x, -THICK / 2, z) for x, z in outline], close=True)), cad_pt(0, THICK, 0)))


def refine_softbox(room):
    """The unlit 90cm softbox in Oct 7 photo70 has a finer fabric lattice than the old model.
    Call after the latest room's lights-off changes."""
    relocate_neewer(room)
    stand = find(room, "grid-softbox-stand")
    if stand is None:
        return
    walls = [p for p in leaves(stand) if p.material.pbr.name == "grid-wall"]
    if walls:
        material = changed(walls[0].material, {"emissive": None}, color="#101112", **OFF)
        for part in walls:
            part.parent = None
        b = Batch("grid-softbox")
        lattice(b, material, frame_at(v3(1.93, 1.68, -0.86), unit(v3(-0.62, -0.2, 0.76))), 0.45 * 0.955, 0.04, 5, -math.pi / 4, 16, math.pi / 16,
                lambda k, j, t: Z0 + 0.05 - 0.012 * math.sin(math.pi * t))
        add(stand, *b.build().children)
    restyle(stand, lambda name, old: changed(old, {"emissive": None}, color="#656963", **OFF) if name == "grid-face" else None)


def relocate_neewer(room):
    """Same leg hub triangulated in latest photos20(631,895) and0(214,1183): (-.528,.373,.045), ray disagreement2.1cm. Independent three-foot
    floor intersections in photo20 average(-.524,0,.071). Historical modeled pole=(-.826,0,.0416).
    The .30m X move is supported by both measurements; preserve floor height and aim."""
    offset = v3(0.30, 0, 0.01)
    shift(find(room, "neewer-softbox-stand"), *offset)
    cables = find(room, "light-cables")
    if cables is None:
        return
    # The two cords of this light are the only ones with negative x. Their ends at the wall outlet stay, the hanging leads follow the pole.
    edit_pieces(cables, lambda lo, hi, part, piece: part.material.pbr.name != "cable" or lo[0] > -0.3)

    def follow(p):
        t = min(max((p[1] - 0.32) / 0.35, 0), 1)
        return v3(*p) + offset * (t * t * (3 - 2 * t))

    ma = frame_at(v3(-0.679, 1.491, 0.046), unit(v3(1, -0.1, 0.03)))
    c0, pole = apply(ma, v3(0.035, -0.084, -0.198)), apply(ma, v3(0, -0.15, -0.108))
    low, aim = v3(-0.8, 0.86, 0.14), unit(v3(-0.25, -0.85, 0.45))
    k, cable = Batch("light-cables"), Mats(make_materials()).cable
    for pts in ([c0, pole + v3(-0.03, -0.3, 0.02), v3(pole[0] - 0.05, 1.0, pole[2]), v3(-1.02, 0.5, 0.1), v3(-1.06, 0.3, 0.09)],
                [low - aim * 0.16, v3(low[0] - 0.12, 0.6, low[2] - 0.02), v3(-1.0, 0.35, 0.12), v3(-1.06, 0.3, 0.1)]):
        k.add(tube([follow(p) for p in pts], 0.0035), cable)
    add(cables, *k.build().children)
