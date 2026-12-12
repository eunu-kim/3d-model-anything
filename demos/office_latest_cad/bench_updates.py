import functools
import math

import build123d as bd
import numpy as np

from demos.office_v2_cad.items._lounge_geo import CatmullRom, _box, cyl, extruded, lathe, mat4, rbox, rod, rrect, tube
from demos.office_v2_cad.items.printer_bench import Kit
from packages.room_runtime_cad.helpers import cad_pt, group
from packages.room_runtime_cad.materials import DOUBLE, canvas_tex, pbr
from packages.room_runtime_cad.tree import add, find, pose, remove, scale, set_position

FLAT = (-math.pi / 2, 0, 0)  # lays a profile of the x/y plane on the floor, its depth goes up


@functools.cache
def std(color, roughness=0.55, metalness=0.0, **values):
    name = f"props-{color[1:]}-r{roughness}-m{metalness}" + "".join(f"-{k}{v}" for k, v in sorted(values.items()))
    return pbr(name, color=color, roughness=roughness, metalness=metalness, **values)


def _tubes(pts, r):
    """A tube, or tubes that meet in a ball where the path turns sharper than a solid tube can."""
    try:
        return [tube(pts, r)]
    except ValueError:
        path = CatmullRom(pts)
        n = max(2, int(path.length / (r * 2)))
        p = path.point_at(np.linspace(0, 1, n + 1))
        d = np.diff(p, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        k = 1 + int(np.argmin((d[1:] * d[:-1]).sum(1)))
        ball = bd.Solid.make_sphere(r * 1000).moved(bd.Location(cad_pt(p[k])))
        return [ball, *(one for part in (p[:k + 1], p[k:]) for one in (_tubes(part.tolist(), r) if len(part) > 2 else [rod(*part.tolist(), r)]))]


class Props(Kit):
    """The item helpers of the October updates: shape sizes, material, centre, turn (x, y, z)."""

    def b(self, w, h, d, m, x=0, y=0, z=0, r=0.002, rot=(0, 0, 0)):
        shape = _box(w, h, d) if min(w, h, d) < 0.0005 else rbox(w, h, d, min(r, w / 3, h / 3, d / 3))
        return self.add(shape, m, mat4((x, y, z), rot))

    def c(self, r, h, m, x=0, y=None, z=0, rot=(0, 0, 0)):
        return self.add(cyl(r, r, h, 32), m, mat4((x, h / 2 if y is None else y, z), rot))

    def l(self, pts, m, at=(0, 0, 0)):
        return self.add(lathe(pts, 40), m, mat4(at))

    def t(self, pts, r, m):
        for one in _tubes(pts, r):
            self.add(one, m)

    def at(self, pos, rot=(0, 0, 0)):
        self.push(mat4(pos, rot))


def wrap(r, h, start, length):
    """Open part of a cylinder for a label, theta from `start` over `length` as in CylinderGeometry: the picture runs once over it."""
    a = start - math.pi / 2
    s = bd.Solid.make_cylinder(r * 1000, h * 1000, bd.Plane((0, 0, -h * 500), x_dir=(math.cos(a), math.sin(a), 0), z_dir=(0, 0, 1)), math.degrees(length))
    return next(f for f in s.faces() if f.geom_type == bd.GeomType.CYLINDER)


def update_bench(room, settings):
    """October 7 tabletop, checked against photos 34-35. Furniture and printer stay intact.
    Positions back-projected from photo 34 onto the measured 0.98m bench plane.
    Small printed prototypes are approximate silhouettes, rather than old colored toy blocks."""
    # Floor audited across October photos 25-32, including clear downward views 27-32.
    # The drink cases did not all disappear: Pepsi moved beside the fridge, while the
    # white bin moved behind the lamp stand (photo29). The yellow rag remains (31/32).
    wing = find(room, "wing-floor")
    if wing is not None:
        remove(wing, "drpepper-flat", "kirkland-water", "wing-cords")
        pose(find(wing, "pepsi-flat"), (-2.23, 0, -1.42), (0, -0.18, 0))
        pose(find(wing, "white-bin"), (-0.91, 0, 0.45))
        set_position(find(wing, "tape-roll"), -0.33, 0, -2.49)
        # Preserve navy bag, DeWalt organizer and open parts carton: all are visible25-28.
    bench = find(room, "printer-bench")
    if bench is None:
        return
    # These objects occupy clearly visible tabletop in both current views and have changed.
    remove(bench, "clear-bin-0", "clear-bin-1", "cream-tub", "tall-clear-box", "black-mug", "pen-cup-black", "white-box", "parts-plate", "printed-chassis",
           "orange-coil", "tape-measure", "drill-battery", "teal-spool", *(f"printed-part-{i}" for i in range(6)))
    for name, size, at in (("cutting-mat", (1.57, 1, 1.55), (-2.39, 0.9815, -1.98)), ("amber-bottle", (0.86, 0.59, 0.86), (-2.36, 0.98, -1.58)),
                           ("tablet-stand", (0.82, 0.82, 0.82), (-2.71, 0.98, -1.60))):
        scale(find(bench, name), *size)
        set_position(find(bench, name), *at)

    props = []

    def item(name, x, z, y=0.984, yaw=0.0):
        k = Props(name)
        props.append((k, (x, y, z), yaw))
        return k

    white, gray, black, steel = std("#eeece4"), std("#9eaaa5", 0.9), std("#191c1c"), std("#aeb5b5", 0.3, 0.75)
    clear = std("#b9c7cd", 0.36, opacity=0.095, side=DOUBLE)
    rim = std("#cbd4d4", 0.5, opacity=0.5)

    # Open, tapered translucent storage bins: the front stack is empty in both views.
    def storage_bin(k, w, h, d, sy=1.0):
        def ring(width, depth, height, y, m, t=0.002):
            face = (rrect(width, depth, 0.017) - rrect(width - 2 * t, depth - 2 * t, 0.017 - t)).faces()[0]
            k.add(extruded(face, height * sy), m, mat4((0, y * sy, 0), FLAT))

        k.b(w - 0.008, 0.002 * sy, d - 0.008, clear, 0, 0.001 * sy, 0, 0.014)
        ring(w, d, h, 0, clear)
        for y in (0.004, h):
            ring(w + 0.006, d + 0.006, 0.005, y, rim, 0.004)
        # Molded ribs, low-opacity edge highlights, and two snap catches.
        for s in (-1, 1):
            for i in range(-2, 3):
                k.b(0.0018, h * 0.62 * sy, 0.002, rim, s * w / 2, h * 0.36 * sy, i * d / 7)
            k.b(0.004, 0.025 * sy, 0.036, rim, s * (w / 2 + 0.003), (h - 0.014) * sy, 0)

    for i in range(2):
        storage_bin(item(f"oct7-empty-bin-{i}", -2.57, -1.81, 0.984 + i * 0.161), 0.195, 0.198, 0.205, 0.82)
    k = item("oct7-filament-container", -2.53, -2.12)
    storage_bin(k, 0.22, 0.24, 0.245)
    across = (math.pi / 2, 0, 0)
    for z in (-0.06, 0.01, 0.065):
        k.at((0, 0.105, z))
        for s in (-1, 1):
            k.c(0.099, 0.005, std("#b19b76", 0.9), 0, 0, s * 0.027, across)
        k.c(0.083, 0.048, std("#a2947a" if z < 0 else "#edab36", 0.5), 0, 0, 0, across)
        k.c(0.021, 0.058, black, 0, 0, 0, across)
        k.pop()
    k = item("oct7-bin-lid", -2.46, -1.985, yaw=0.1)
    k.b(0.19, 0.008, 0.2, rim, 0, 0.004, 0)
    k = item("oct7-open-filament-carton", -2.53, -2.12, 1.23, -0.12)
    k.b(0.245, 0.003, 0.25, white)
    blue = std("#2f91b5")
    for s in (-1, 1):
        k.b(0.003, 0.065, 0.25, white, s * 0.122, 0.032, 0)
        k.b(0.245, 0.065, 0.003, white, 0, 0.032, s * 0.123)
        # A thin printed blue border replaces the previous featureless solid lid.
        k.b(0.002, 0.028, 0.218, blue, s * 0.124, 0.035, 0)
    k.b(0.24, 0.002, 0.21, white, 0, 0.1, -0.025, rot=(-0.36, 0, 0))
    k = item("oct7-isopropyl-alcohol", -2.55, -1.62)
    k.l([[0, 0], [0.034, 0], [0.037, 0.009], [0.037, 0.135], [0.028, 0.155], [0.017, 0.162], [0.017, 0.187], [0, 0.187]], white)
    k.c(0.019, 0.025, white, 0, 0.198)

    def label(c, w, h):
        def text(color, font, words, x, y):
            c.fill_style = color
            c.font = font
            c.fill_text(words, x, y)

        c.fill_style = "#f3f3e9"
        c.fill_rect(0, 0, 256, 384)
        text("#477c70", "20px Arial", "Equate", 15, 30)
        c.text_align = "center"
        for i, s in enumerate(("Isopropyl", "ALCOHOL", "99%")):
            text("#333", "bold 24px Arial", s, 128, 115 + i * 35)
        c.fill_style = "#c33935"
        c.fill_rect(8, 242, 240, 30)
        text("#fff", "17px Arial", "ANTISEPTIC", 128, 263)
        text("#555", "12px Arial", "500 mL", 128, 350)

    k.add(wrap(0.0375, 0.126, -math.pi * 0.62, math.pi * 1.25), pbr("props-alcohol-label", map=canvas_tex(256, 384, label), roughness=0.7, fit=True),
          mat4((0, 0.079, 0), (0, math.pi / 2, 0)))
    # Google Home: white sloping shell on woven gray foot, clearly visible at front right.
    k = item("oct7-google-home", -2.18, -2.12)
    k.l([[0, 0], [0.046, 0], [0.048, 0.008], [0.047, 0.056], [0, 0.056]], gray)
    tall = cyl(0.0432, 0.047, 0.1247, 48).moved(bd.Location(cad_pt(0, 0.01335, 0)))
    shell = tall.split(bd.Plane(cad_pt(0, 0.049, 0), z_dir=cad_pt(0.3, 1, 0)), keep=bd.Keep.BOTTOM)
    k.add(shell.solids()[0], white, mat4((0, 0.105, 0)))
    # Print plate with today's white prototype parts and empty organizer packaging.
    k = item("oct7-print-plate", -2.23, -1.86, yaw=0.06)
    k.b(0.255, 0.005, 0.28, std("#776f63", 0.7), 0, 0.003, 0)
    for s in (-1, 1):
        k.b(0.009, 0.007, 0.25, steel, s * 0.125, 0.006, 0)
    for i in range(3):
        k.at(((i - 1) * 0.07, 0.009, (i % 2 - 0.5) * 0.12), (0, i * 0.7, 0))
        k.b(0.054, 0.009, 0.042, white, 0, 0.005, 0)
        k.b(0.011, 0.048, 0.035, white, -0.02, 0.03, 0)
        k.b(0.046, 0.012, 0.015, white, 0.008, 0.05, 0)
        k.c(0.01, 0.034, white, 0.012, 0.025, 0.008)
        k.pop()
    k.at((-0.075, 0.006, -0.095))
    k.t([(0, 0, 0), (0.02, 0.045, 0), (-0.004, 0.08, 0.01), (0.011, 0.122, 0)], 0.007, white)
    for i in range(3):
        k.b(0.034, 0.008, 0.018, white, 0.012, 0.033 + i * 0.03, 0.003)
    k.pop()
    k = item("oct7-open-white-parts-tray", -2.20, -1.66)
    k.b(0.082, 0.002, 0.085, white, 0, 0.001, 0)
    for s in (-1, 1):
        k.b(0.002, 0.042, 0.085, white, s * 0.04, 0.021, 0)
        k.b(0.082, 0.042, 0.002, white, 0, 0.021, s * 0.041)
    k = item("oct7-driver-bit-set", -2.42, -1.66)
    k.b(0.043, 0.012, 0.13, black, 0, 0.006, 0)
    for i in range(10):
        k.c(0.003, 0.024, steel, 0, 0.024, -0.056 + i * 0.012)
        k.b(0.009, 0.014, 0.007, std("#c7aa38"), 0, 0.015, -0.056 + i * 0.012)
    k = item("oct7-cable-adapter-bin", -2.24, -2.27)
    k.b(0.085, 0.068, 0.125, black, 0, 0.034, 0)
    # upstream draws this lead four times in the same place
    k.t([(-0.08, 0.10, -0.025), (0.03, 0.12, -0.11), (0.07, 0.105, 0.015), (-0.04, 0.085, 0.085), (-0.09, 0.09, 0.01)], 0.0022, white)
    k.b(0.07, 0.016, 0.03, white, 0, 0.086, 0)
    k = item("oct7-drinking-glass", -2.68, -1.69)
    k.l([[0, 0], [0.026, 0], [0.03, 0.094], [0.027, 0.094], [0.023, 0.007], [0, 0.007]], clear)

    add(bench, group("october-printer-bench-props", [k.done(at, yaw) for k, at, yaw in props]))
