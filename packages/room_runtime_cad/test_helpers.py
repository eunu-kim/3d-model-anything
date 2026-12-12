"""Run: python3 packages/room_runtime_cad/test_helpers.py (PYTHONPATH = repository root; needs build123d and cad)."""
import math

import build123d as bd

from packages.room_runtime_cad.helpers import basis, cad_dir, cad_pt, location, lathe, look_at, sweep
from packages.room_runtime_cad.materials import materials, mulberry32
from packages.room_runtime_cad.walls import Opening, WallDef, build_wall, wall_point


def near(a, b, eps=1e-6):
    a, b = tuple(a), tuple(b)
    assert len(a) == len(b) and all(abs(x - y) < eps for x, y in zip(a, b)), f"{a} != {b}"


def moved(loc, p):
    return (loc * bd.Location(cad_pt(*p))).position


def test_frame():
    near(cad_pt(1, 2, 3), (1000, -3000, 2000))
    near(cad_dir((0, 0, 1)), (0, -1, 0))
    near(moved(location((1, 0, 0), (0, math.pi / 2, 0)), (0, 0, 1)), cad_pt(2, 0, 0))  # +90 degrees about y turns +z to +x


def test_rotation():
    # new THREE.Vector3(1, 2, 3).applyEuler(new THREE.Euler(.4, -.9, 1.3, order)).add(new THREE.Vector3(.5, .6, .7))
    for order, want in (("XYZ", (-2.881615536637, 1.760315196768, 1.803786667126)), ("YXZ", (-3.153232665287, 0.812006307089, 1.480348908523))):
        loc = location((.5, .6, .7), (.4, -.9, 1.3), order)
        near(moved(loc, (1, 2, 3)), cad_pt(*want))
    near(moved(basis((0, 0, 0), (0, 0, 1), (0, 1, 0), (-1, 0, 0)), (1, 2, 3)), cad_pt(-3, 2, 1))
    near(moved(look_at((1, 1, 1), (1, 1, 5)), (0, 0, 2)), cad_pt(1, 1, 3))


def test_mulberry32():
    rand = mulberry32(7)  # the TypeScript function in node
    near([rand() for _ in range(5)], (0.011704753153026104, 0.06195825757458806, 0.97690763277933, 0.6990287057124078, 0.5214452685322613), 1e-15)


def test_solids():
    square = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
    s = sweep([(0, 0), (0, .01), (.02, .01), (.02, 0)], square, (0, 0, 1), closed=True)  # the left side is the inside
    assert s.is_valid and abs(s.volume - (1 - .96 ** 2) * .01 * 1e9) < 1
    near(lathe([(.1, 0), (.1, .2)], materials().brass).bounding_box().max, (100, 100, 200), 1e-3)


def test_wall():
    """The texture of a wall slab is in metres: u along the wall, whatever way the wall faces. Opening faces are trim."""
    w = WallDef("t", (2, 0, 1), (0, 0, 1), (-1, 0, 0), 3, .15, [Opening("door", "rect", 1, 2, 0, 2, casing=True)], height=2.5, crown=False, ext=(0, 0))
    near(wall_point(w, 1, 2, .5), (1.5, 2, 2))
    wall = build_wall(w)
    b = wall.children[0].bounding_box()
    near((*b.min, *b.max), (2000, -4000, 0, 2150, -1000, 2500), 1e-3)
    assert [c.label for c in wall.children] == ["slab", "baseboard-start", "baseboard-after-door", "casing-door"]
    from cad.engine.uv import planar
    p = planar([(2000, -1000, 0), (2000, -4000, 2500)], (-1, 0, 0))  # facing the wall, 3 m to the right and 2.5 m up
    near(p[1] - p[0], (3, -2.5))
    assert materials().wall.pbr.texture_repeat == (0.5, 0.5) and not materials().wall.pbr.normalize_uvs


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
