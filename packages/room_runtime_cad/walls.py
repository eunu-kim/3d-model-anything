"""CAD counterpart of room-runtime/walls.ts: wall slab with openings, panels, crown, baseboard, casings, arched windows."""
import math
from dataclasses import dataclass, field

import build123d as bd

from .helpers import arc, basis, box, extrude, group, mesh, outline, sweep
from .materials import materials

WALL_TOP = 3.24  # Legacy default; rooms can supply WallDef.height.
UP = (0, 1, 0)


@dataclass
class Opening:
    """id: required, short word [a-z0-9-]+, unique within one wall. Parts are named from it.
    kind "rect" uses v1 and casing, kind "arch" uses spring."""
    id: str
    kind: str
    u0: float
    u1: float
    v0: float
    v1: float = 0.0
    casing: bool = False
    spring: float = 0.0


@dataclass
class WallDef:
    """origin: interior face, left end, floor. u: along the wall, left -> right when facing it from the room. n: into the room."""
    name: str
    origin: tuple
    u: tuple
    n: tuple
    length: float
    thickness: float
    openings: list = field(default_factory=list)
    panels: list = field(default_factory=list)  # picture-frame panel moldings [u0, v0, u1, v1]
    baseboard_gaps: list = field(default_factory=list)  # extra [u0, u1] ranges without baseboard (casing openings are added automatically)
    height: float = WALL_TOP
    crown: bool = True
    ext: tuple = None  # how far the slab runs past each end (start, end) (default 0.3 both; 0 at outside corners)
    material: object = None
    trim_material: object = None


def wall_point(w, u, v, out=0.0):
    """Room point at u along the wall, v up, out into the room."""
    return tuple(w.origin[i] + w.u[i] * u + UP[i] * v + w.n[i] * out for i in range(3))


def wall_location(w, u=0.0, v=0.0, out=0.0):
    """bd.Location that maps local (x along the wall, y up, z into the room) to the room."""
    return basis(wall_point(w, u, v, out), w.u, UP, w.n)


# --- profiles ([s, t] -- s: into the molding's field, t: out from the surface) ---

PANEL_PROFILE = [(0, 0), (0, 0.006), (0.004, 0.011), (0.01, 0.015), (0.018, 0.016), (0.026, 0.013), (0.03, 0.009), (0.036, 0.006), (0.042, 0.002), (0.045, 0)]
CASING_PROFILE = [
    (-0.004, 0), (-0.004, 0.026), (-0.004, 0.026), (0.006, 0.028), (0.02, 0.027), (0.024, 0.022), (0.03, 0.022), (0.07, 0.018), (0.08, 0.014), (0.09, 0.01),
    (0.095, 0.004), (0.095, 0)]
BASEBOARD_PROFILE = [(0, 0.162), (0.006, 0.158), (0.012, 0.15), (0.012, 0.145), (0.014, 0.138), (0.018, 0.13), (0.018, 0), (0, 0)]
# crown hangs from the ceiling: t is negative (down), s into the room
CROWN_PROFILE = [(0, -0.11), (0.01, -0.11), (0.01, -0.1), (0.018, -0.095), *arc(0.1, -0.095, 0.082, math.pi, math.pi / 2, 8), (0.105, -0.008), (0.11, 0), (0, 0)]


def wall_shape(w, ext=0.3):
    """Wall outline with its openings cut out, as a flat face for extrude()."""
    e0, e1 = w.ext or (ext, ext)  # run past the corners so slabs overlap
    # Openings that reach the floor are notches in the outline (holes can't touch the edge)
    notches = sorted((o for o in w.openings if o.kind == "rect" and o.v0 == 0), key=lambda o: o.u0)
    shape = [(-e0, 0)]
    for o in notches:
        shape += [(o.u0, 0), (o.u0, o.v1), (o.u1, o.v1), (o.u1, 0)]
    shape += [(w.length + e1, 0), (w.length + e1, w.height), (-e0, w.height)]
    holes = []
    for o in w.openings:
        if o in notches:
            continue
        if o.kind == "rect":
            holes.append([(o.u0, o.v0), (o.u0, o.v1), (o.u1, o.v1), (o.u1, o.v0)])
        else:
            r = (o.u1 - o.u0) / 2
            holes.append([(o.u0, o.v0), *arc(o.u0 + r, o.spring, r, math.pi, 0, 24), (o.u1, o.v0)])
    return outline(shape, holes)


def _run_namer(w):
    """
    Name for a trim run starting at u: `<kind>` on a wall without openings, else
    `<kind>-start` before the first opening and `<kind>-after-<id>` after opening <id>.
    A second run in the same span gets `-2`, `-3`.
    """
    used = {}

    def name(kind, u):
        base = kind
        if w.openings:
            before = max((o for o in w.openings if o.u1 <= u + 1e-6), key=lambda o: o.u1, default=None)
            base = f"{kind}-after-{before.id}" if before else f"{kind}-start"
        used[base] = used.get(base, 0) + 1
        return base if used[base] == 1 else f"{base}-{used[base]}"
    return name


def wall_parts(w, m=None, ext=0.3):
    """The parts of build_wall as a list, for a wall that gets more parts."""
    from cad.build123d import paint

    m = m or materials()
    top, trim = w.height, w.trim_material or m.trim
    parts = []
    slab = extrude(wall_shape(w, ext), w.thickness, w.material or m.wall, "slab")
    # The opening faces are trim. The slab's ends stay paint: at outside corners they're visible, and real paint wraps around the corner.
    ends = slab.bounding_box()
    jambs = [f for f in slab.faces() if f.bounding_box().size.Y > 1 and not any(
        abs(f.center().X - x) < 0.01 and f.bounding_box().size.X < 0.01 for x in (ends.min.X, ends.max.X))]
    if jambs:
        paint(slab, jambs, trim)
    parts.append(slab.moved(wall_location(w, out=-w.thickness)))

    at = lambda u, v, out=0.0: wall_point(w, u, v, out)
    run_name = _run_namer(w)
    for u0, v0, u1, v1 in w.panels:
        path = [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]
        parts.append(mesh(sweep(PANEL_PROFILE, path, w.n, closed=True), trim, run_name("panel", min(u0, u1))))

    # crown + baseboard: straight runs that overlap in the corners, which reads as a miter.
    # Runs go toward -u so the profile's "left" points into the room.
    if w.crown:
        parts.append(mesh(sweep(CROWN_PROFILE, [at(w.length, top), at(0, top)], UP), trim, "crown"))
    gaps = [tuple(g) for g in w.baseboard_gaps] + [(o.u0 - 0.095, o.u1 + 0.095) for o in w.openings if o.kind == "rect" and o.casing and o.v0 == 0]
    start = 0.0
    for g0, g1 in [*sorted(gaps), (w.length, w.length)]:
        if g0 - start > 0.01:
            parts.append(mesh(sweep(BASEBOARD_PROFILE, [at(g0, 0), at(start, 0)], UP), trim, run_name("baseboard", start)))
        start = g1

    for o in w.openings:
        if o.kind == "arch":
            parts.append(_build_window(w, o, m))
        elif o.casing:
            # a window has casing all the way around (path order keeps the profile's left side outward)
            path = [at(o.u0, o.v0), at(o.u0, o.v1), at(o.u1, o.v1), at(o.u1, o.v0)]
            parts.append(mesh(sweep(CASING_PROFILE, path, w.n, closed=o.v0 != 0), trim, f"casing-{o.id}"))
    return parts


def build_wall(w, m=None, ext=0.3):
    """Labelled compound wall-<name>: slab, panels, crown, baseboard, casings, windows."""
    return group(f"wall-{w.name}", wall_parts(w, m, ext))


_WINDOW_GLASS = []  # labels of arched window glass parts (castShadow = false upstream)


def wall_shadows():
    """Entries for scene-settings.json `shadows`: GLB cannot hold castShadow, so the viewer sets it by part label."""
    return {label: [False, True] for label in sorted(set(_WINDOW_GLASS))}


def _build_window(w, o, m):
    """Arched double-hung window with transom, set into the wall reveal"""
    r = (o.u1 - o.u0) / 2
    cu = o.u0 + r
    at = lambda u, v, out=0.0: wall_point(w, u, v, out)
    put = lambda size, u, v, out, name: box(size, (0, 0, 0), m.trim, name).moved(wall_location(w, u, v, out))
    parts = []

    # casing around the arch, stopping on the stool
    stool = o.v0 - 0.01
    path = [at(o.u0, stool), *(at(u, v) for u, v in arc(cu, o.spring, r, math.pi, 0, 24)), at(o.u1, stool)]
    parts.append(mesh(sweep(CASING_PROFILE, path, w.n), m.trim, "casing"))
    parts.append(put((o.u1 - o.u0 + 0.28, 0.03, 0.2 + 0.05), cu, stool - 0.015, 0.05 - 0.1, "stool"))  # interior sill
    parts.append(put((o.u1 - o.u0 + 0.19, 0.09, 0.02), cu, stool - 0.075, 0.01, "apron"))

    # sash frame, set back in the reveal
    depth, bar = -0.12, 0.045
    h, w0 = o.spring - o.v0, o.u1 - o.u0
    for name, u, v, du, dv in (
            ("stile-left", o.u0 + bar / 2, o.v0 + h / 2, bar, h), ("stile-right", o.u1 - bar / 2, o.v0 + h / 2, bar, h),
            ("bottom-rail", cu, o.v0 + bar / 2, w0, bar),
            ("transom-bar", cu, o.spring - bar / 2, w0, bar * 1.4),  # at the springline
            ("meeting-rail", cu, 2.0, w0, bar * 1.6),  # between sash and transom lights
            ("mullion", cu, o.v0 + (2.0 - o.v0) / 2, bar * 0.8, 2.0 - o.v0),
            ("transom-mullion", cu, 2.0 + (o.spring - 2.0) / 2, bar * 0.6, o.spring - 2.0)):
        parts.append(put((du, dv, 0.045), u, v, depth, name))
    head = [at(u, v, depth) for u, v in arc(cu, o.spring, r - bar / 2, math.pi, 0, 24)]
    parts.append(mesh(sweep([(-bar / 2, -0.022), (bar / 2, -0.022), (bar / 2, 0.022), (-bar / 2, 0.022)], head, w.n), m.trim, "arched-head"))

    glass_label = f"window-{w.name}-{o.id}-glass"
    _WINDOW_GLASS.append(glass_label)
    glass = outline([(o.u0, o.v0), *arc(cu, o.spring, r, math.pi, 0, 24), (o.u1, o.v0)])
    parts.append(extrude(glass, 0.003, m.glass, glass_label).moved(wall_location(w, out=depth - 0.0065)))
    return group(f"window-{o.id}", parts)
