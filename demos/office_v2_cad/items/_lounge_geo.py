"""Geometry kit of the office items: the part collector, curves, primitives, lofts, tubes, thick sheets and tufted cushions.

Arguments are metres in the room frame (+Y up), as upstream. Shapes come back in the CAD frame (mm, +Z up). Matrices are 4x4
numpy arrays in the ROOM frame, so `frame @ mat4(...)` and `push` chain as upstream; `Batch` does the crossing.
"""
import copy
import math

import build123d as bd
import numpy as np
from bd_materials import FinishedMaterial
from cad.build123d import paint as paint_faces
from PIL import Image

from packages.room_runtime_cad.helpers import cad_pt
from packages.room_runtime_cad.materials import Texture, encode, mulberry32

_C = np.array([tuple(cad_pt(e)) for e in np.eye(3)]).T  # metres in the room -> mm in CAD
_C4 = np.block([[_C, np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]])
_C4I = np.linalg.inv(_C4)


def vec(x=0.0, y=0.0, z=0.0):
    return np.array([x, y, z], float)


def _unit(v):
    return v / max(np.linalg.norm(v), 1e-12)


def _cad(points):
    return np.asarray(points, float) @ _C.T


def _vectors(points):
    return [bd.Vector(*map(float, p)) for p in _cad(points)]


# ---------------------------------------------------------------------------------------------
# matrices


def _turn(axis, angle):
    c, s = math.cos(angle), math.sin(angle)
    i, j = {"X": (1, 2), "Y": (2, 0), "Z": (0, 1)}[axis]
    r = np.eye(3)
    r[i, i] = r[j, j] = c
    r[i, j], r[j, i] = -s, s
    return r


def mat4(pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), order="XYZ"):
    """Position, Euler rotation and scale as a room-frame matrix; `order` as in THREE.Euler."""
    angle = dict(zip("XYZ", rot))
    m = np.eye(4)
    m[:3, :3] = np.linalg.multi_dot([_turn(a, angle[a]) for a in order]) @ np.diag(np.broadcast_to(scale, 3).astype(float))
    m[:3, 3] = pos
    return m


def apply(m, p):
    """Vector3.applyMatrix4."""
    return m[:3, :3] @ np.asarray(p, float) + m[:3, 3]


def _cad_matrix(m):
    if isinstance(m, bd.Location):  # a toolbox location is in the CAD frame already
        pl, out = bd.Plane(m), np.eye(4)
        out[:3, :] = np.array([tuple(pl.x_dir), tuple(pl.y_dir), tuple(pl.z_dir), tuple(pl.origin)]).T
        return out
    return _C4 @ m @ _C4I


def _location(a):
    return bd.Location(bd.Plane(origin=tuple(a[:3, 3]), x_dir=tuple(a[:3, 0]), z_dir=tuple(a[:3, 2])))


# ---------------------------------------------------------------------------------------------
# the collector

_SIDES = {"right": (1, 0, 0), "left": (-1, 0, 0), "top": (0, 1, 0), "bottom": (0, -1, 0), "front": (0, 0, 1), "back": (0, 0, -1)}
_cache = {}


def _derived(material, repeat, fitted=True, turn=0):
    """The finish with another repeat. Fitted sizes are rounded, so that like faces share one material: each one holds its own copy of the pictures."""
    if fitted:
        repeat = tuple(math.copysign(1.05 ** round(math.log(abs(r), 1.05)), r) if r else r for r in repeat)
    key = (id(material), repeat, fitted, turn)
    if key not in _cache:
        pbr = material.pbr.override()
        pbr.texture_repeat, pbr.normalize_uvs, pbr.texture_rotation = repeat, fitted, (pbr.texture_rotation or 0) + turn
        pbr.name = pbr.id = f"{material.pbr.name}-{len(_cache) + 1}"
        _cache[key] = (FinishedMaterial(material.material, pbr=pbr), material)  # keeps `material` alive: its id is the key
    return _cache[key][0]


def _fitted(shape, face, material, scale):
    """The finish with its pattern in metres on a curved face, upright as on the flat faces beside it."""
    (w, h), (ru, rv), turn = _face_size(face), material.pbr.texture_repeat or (1, 1), 0
    if min(w, h) < 0.004:  # a narrower strip shows no pattern
        return None
    if getattr(shape, "_kit_boxed", False):
        n = face.normal_at()
        up = bd.Vector(0, 1, 0) if abs(n.Z) > 0.9 else bd.Vector(0, 0, 1)
        du, dv = (face.position_at(*b) - face.position_at(*a) for a, b in (((0.4, 0.5), (0.6, 0.5)), ((0.5, 0.4), (0.5, 0.6))))
        turn = 90 if abs(du.normalized().dot(up)) > abs(dv.normalized().dot(up)) + 0.1 else 0
    size = (h * ru, w * rv) if turn else (w * ru, h * rv)
    if not material.pbr.maps.color:  # relief only: neither the direction nor the exact length shows
        size, turn = (4.0 ** round(math.log(size[0] * size[1], 16)),) * 2, 0
    elif min(size) < 0.15:  # a small part of a tile
        size = tuple(0.07 if s < 0.15 else 2.0 ** round(math.log2(s)) for s in size)
    return _derived(material, tuple(s * scale for s in size), turn=turn)


def _has_maps(material):
    return any(isinstance(v, str) and v for v in vars(material.pbr.maps).values())


def _face_size(face):
    """Length in metres of a face along its own two parameters."""
    s = np.linspace(0, 1, 9)

    def length(at):
        return float(np.mean([sum((at(p, w) - at(q, w)).length for p, q in zip(s, s[1:])) for w in (0.25, 0.5, 0.75)])) / 1000

    return length(lambda t, w: face.position_at(t, w)), length(lambda t, w: face.position_at(w, t))


def _tag(shape, **tags):
    for k, v in tags.items():
        setattr(shape, "_kit_" + k, v)
    return shape


def _cropped(face, material, picture):
    """The finish with its maps redrawn as `picture` (room points -> u, v) lays them on this face; None when that is the whole picture as it is."""
    if face.geom_type == bd.GeomType.PLANE:  # the exporter lays a fitted picture upright: up is +Z, or +Y on a level face
        n = face.normal_at()
        up = bd.Vector(0, 1, 0) if abs(n.Z) > 0.999 else (bd.Vector(0, 0, 1) - n * n.Z).normalized()
        right, at = up.cross(n), [e @ t for e in face.edges() for t in np.linspace(0, 1, 9)]
        (a0, a1), (b0, b1) = ((min(p.dot(x) for p in at), max(p.dot(x) for p in at)) for x in (right, up))
        ns, nt, o = 2, 2, n * at[0].dot(n)
        points = [o + right * a + up * b for b in (b0, b1) for a in (a0, a1)]
    else:  # ... and on a curved one along the two parameters
        ns, nt = 33, 9
        points = [face.position_at(s, t) for t in np.linspace(0, 1, nt) for s in np.linspace(0, 1, ns)]
    C = picture(np.array([tuple(p) for p in points]) @ np.linalg.inv(_C).T).reshape(nt, ns, 2)
    S, T = np.linspace(0, 1, ns), np.linspace(0, 1, nt)
    if abs(C - np.dstack(np.meshgrid(S, T))).max() < 0.01:
        return None
    key = (id(material), np.round(C, 3).tobytes())
    if key not in _cache:
        pbr, (ru, rv) = material.pbr.override(), material.pbr.texture_repeat or (1, 1)
        pbr.maps, pbr.texture_repeat = copy.copy(pbr.maps), (1, 1)
        wrap = (lambda x: x % 1) if max(ru, rv) > 1 else (lambda x: np.clip(x, 0, 1))

        def redraw(uri):
            im = np.asarray(Texture(uri).image())
            h, w = im.shape[:2]
            px = C * (w * ru, h * rv)
            nx, ny = (int(np.clip(math.ceil(np.linalg.norm(np.diff(px, axis=a), axis=2).sum(a).max()), 1, 2048)) for a in (1, 0))
            s, t = (np.arange(nx) + 0.5) / nx, (np.arange(ny)[::-1] + 0.5) / ny
            rows = np.array([[np.interp(s, S, row[:, k]) for k in (0, 1)] for row in C])  # nt x 2 x nx
            j = np.clip(np.searchsorted(T, t) - 1, 0, nt - 2)
            f = (t * (nt - 1) - j)[:, None, None]
            u, v = np.moveaxis(rows[j] * (1 - f) + rows[j + 1] * f, 1, 0)
            x, y = wrap(u * ru), wrap(v * rv)
            return encode(Image.fromarray(im[np.minimum(((1 - y) * h).astype(int), h - 1), np.minimum((x * w).astype(int), w - 1)]))

        for slot, uri in list(vars(pbr.maps).items()):
            if isinstance(uri, str) and uri.startswith("data:"):
                setattr(pbr.maps, slot, redraw(uri))
        pbr.redraw = redraw  # tree.changed lays another picture on the face in the same way
        pbr.name = pbr.id = f"{material.pbr.name}-{len(_cache) + 1}"
        _cache[key] = (FinishedMaterial(material.material, pbr=pbr), material)
    return _cache[key][0]


def _face_materials(shape, material, paint):
    """Material of each face, None where the part's own material is right."""
    paint = dict(paint or {})
    edge, scale, picture, out = getattr(shape, "_kit_edge", ()), getattr(shape, "_kit_scale", 1), getattr(shape, "_kit_picture", None), []
    if [k for k in paint if k != "edge" and k not in _SIDES]:
        raise ValueError(f"paint takes {sorted(_SIDES)} and edge, not {sorted(paint)}")
    if "edge" in paint and not edge:
        raise ValueError("this shape has no edge faces")
    for i, face in enumerate(shape.faces()):
        mine = None
        if i in edge:
            mine = paint.get("edge")
        elif paint:
            n = face.normal_at()
            for side, d in _SIDES.items():
                if side in paint and n.dot(bd.Vector(*_unit(_C @ d))) > 0.9:
                    mine = paint[side]
        m = mine or material
        if _has_maps(m):
            ru, rv = m.pbr.texture_repeat or (1, 1)
            if m.pbr.normalize_uvs and picture:
                mine = _cropped(face, m, picture) or mine
            elif mine is not None and i in edge:  # layers: metres along the edge, the picture once across
                mine = _derived(m, (_face_size(face)[0] * ru, rv))
            elif not m.pbr.normalize_uvs or hasattr(shape, "_kit_scale"):
                if face.geom_type != bd.GeomType.PLANE:
                    mine = _fitted(shape, face, m, scale) or mine
                elif scale != 1 or m.pbr.normalize_uvs:
                    mine = _derived(m, (ru * scale, rv * scale), fitted=False)
        out.append(mine)
    return out


class Batch:
    """Collects shapes by material, with a transform stack, and gives one labelled part per material or per named piece.

    Upstream's Batch and Prop in one class. The local origin is the thing's own; `done` places it in the room.
    """

    def __init__(self, name="item"):
        self.name, self._stack, self._items = name, [np.eye(4)], []

    def push(self, m):
        self._stack.append(self._stack[-1] @ (_C4I @ _cad_matrix(m) @ _C4))
        return self

    def pop(self):
        self._stack.pop()
        return self

    def add(self, shape, material, m=None, paint=None, name=None):
        """Add a shape at placement `m` (room matrix or bd.Location). `paint` = {side: material} for some faces, side being "edge" (the
        layers of a sheet) or top, bottom, left, right, front (+z), back (-z) of the shape before `m`. `name` makes it a part of its own."""
        a = _C4 @ self._stack[-1] @ _C4I
        if m is not None:
            a = a @ _cad_matrix(m)
        if not np.isfinite(a).all() or abs(np.linalg.det(a[:3, :3])) < 1e-12:
            raise ValueError(f"{self.name}: the placement is not finite or has no volume")
        lin, scale = a[:3, :3], float(np.cbrt(np.linalg.det(a[:3, :3])))
        if not np.allclose(lin.T @ lin, np.eye(3), atol=1e-6) or scale < 0:  # a Location cannot scale or mirror: bake it into the shape
            tags = {k: v for k, v in vars(shape).items() if k.startswith("_kit_")}
            if scale > 0 and np.allclose(lin.T @ lin, np.eye(3) * scale ** 2, atol=1e-6):
                shape, a = bd.scale(shape, by=scale), a.copy()
                a[:3, :3] = lin / scale
            else:
                shape, a = shape.transform_geometry(bd.Matrix(a[:3].tolist())), np.eye(4)
            vars(shape).update(tags)
        self._items.append((shape, material, a, paint, name))
        return shape

    # sugar of the wing-floor lib: (material, size, center, ...)
    def box(self, material, size, center, rot_y=0, rot_x=0, rot_z=0, paint=None):
        return self.add(_box(*size), material, mat4(center, (rot_x, rot_y, rot_z), order="YZX"), paint)

    def span(self, material, lo, hi):
        return self.box(material, np.subtract(hi, lo), np.add(hi, lo) / 2)

    def cyl(self, material, r, h, center, axis="y", seg=16, r_bottom=None, open=False):
        rot = {"x": (0, 0, math.pi / 2), "y": (0, 0, 0), "z": (math.pi / 2, 0, 0)}[axis]
        return self.add(cyl(r, r if r_bottom is None else r_bottom, h, seg, open), material, mat4(center, rot))

    def rounded(self, material, size, radius, center, rot_y=0, rot_x=0, rot_z=0, paint=None):
        return self.add(rbox(*size, min(radius, min(size) / 2 - 0.001)), material, mat4(center, (rot_x, rot_y, rot_z), order="YZX"), paint)

    def tube(self, material, points, radius, closed=False):
        return self.add(tube(points, radius, closed=closed), material)

    @property
    def empty(self):
        return not self._items

    def build(self, name=None):
        """The labelled Compound, at the local origin."""
        name, groups, labels, parts = name or self.name, {}, {}, []
        for shape, material, a, paint, piece in self._items:
            mats, frame = _face_materials(shape, material, paint), np.eye(4)
            if any(_has_maps(x) for x in (material, *mats) if x is not None):
                frame[:3, :3] = a[:3, :3]  # a pattern follows the part's own frame: only shapes turned alike can share a part
            key = (piece, id(material), tuple(np.round(frame[:3, :3], 5).ravel() + 0.0))
            groups.setdefault(key, (material, piece, frame, []))[3].append((shape.moved(_location(frame.T @ a)), mats))
        for material, piece, frame, items in groups.values():
            part = items[0][0] if len(items) == 1 else bd.Compound([s for s, _ in items])
            part.material, by_material = material, {}
            for face, x in zip(part.faces(), [x for _, mats in items for x in mats], strict=True):
                if x is not None:
                    by_material.setdefault(id(x), (x, []))[1].append(face)
            for x, faces in by_material.values():
                paint_faces(part, faces, x)
            if not np.allclose(frame, np.eye(4)):
                part = part.moved(_location(frame))
            label = f"{name}:{piece or material.pbr.name}"
            labels[label] = labels.get(label, 0) + 1
            part.label = label if labels[label] == 1 else f"{label}-{labels[label]}"
            parts.append(part)
        self._items = []
        if not parts:
            raise ValueError(f"{name}: nothing was added")
        return bd.Compound(label=name, children=parts)

    def done(self, pos=(0, 0, 0), rot_y=0, rot=None):
        """build() placed in the room: pos = base centre; `rot` = (x, y, z) in YXZ order instead of `rot_y`."""
        return self.build().moved(_location(_cad_matrix(mat4(pos, rot or (0, rot_y, 0), order="YXZ"))))


# ---------------------------------------------------------------------------------------------
# curves


class CatmullRom:
    """THREE.CatmullRomCurve3; `point_at` and `tangent_at` take the fraction of the arc length."""

    def __init__(self, points, closed=False, kind="centripetal", tension=0.5):
        P = np.array(points, float)
        if len(P) < 2 or not np.isfinite(P).all():
            raise ValueError("a curve needs two or more finite points")
        self.closed, n = closed, len(P)
        Q = np.vstack([P[-1], P, P[0], P[1]]) if closed else np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
        out, t = [], np.linspace(0, 1, 33)[:-1, None]
        for i in range(n if closed else n - 1):
            p0, p1, p2, p3 = Q[i:i + 4]
            if kind == "catmullrom":
                m1, m2 = tension * (p2 - p0), tension * (p3 - p1)
            else:
                power = 0.5 if kind == "chordal" else 0.25
                d0, d1, d2 = (((q - p) @ (q - p)) ** power for p, q in ((p0, p1), (p1, p2), (p2, p3)))
                d1 = d1 if d1 >= 1e-4 else 1.0
                d0, d2 = (d if d >= 1e-4 else d1 for d in (d0, d2))
                m1 = ((p1 - p0) / d0 - (p2 - p0) / (d0 + d1) + (p2 - p1) / d1) * d1
                m2 = ((p2 - p1) / d1 - (p3 - p1) / (d1 + d2) + (p3 - p2) / d2) * d1
            out.append(p1 + m1 * t + (-3 * p1 + 3 * p2 - 2 * m1 - m2) * t ** 2 + (2 * p1 - 2 * p2 + m1 + m2) * t ** 3)
        p = np.vstack([*out, P[0] if closed else P[-1]])
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        keep = np.r_[True, np.diff(s) > 1e-9]
        self.p, self.s, self.length = p[keep], s[keep], float(s[-1])
        if self.length < 1e-6:
            raise ValueError("the curve has no length")

    def point_at(self, t):
        return np.array([np.interp(np.asarray(t) * self.length, self.s, self.p[:, k]) for k in range(3)]).T

    def tangent_at(self, t):
        e, t = 1e-3, np.asarray(t, float)
        wrap = (lambda x: x % 1.0) if self.closed else (lambda x: np.clip(x, 0, 1))
        d = self.point_at(wrap(t + e)) - self.point_at(wrap(t - e))
        return d / np.linalg.norm(d, axis=-1, keepdims=True)

    def frames(self, ts):
        """Frames without twist at the fractions `ts`: (tangents, normals, binormals), as computeFrenetFrames."""
        T = self.tangent_at(np.asarray(ts, float))
        N = [np.cross(T[0], _unit(np.cross(T[0], np.eye(3)[np.argmin(np.abs(T[0]))])))]
        for p, q in zip(T, T[1:]):
            ax = np.cross(p, q)
            s = np.linalg.norm(ax)
            N.append(N[-1] if s < 1e-9 else _about(N[-1], ax / s, math.atan2(s, p @ q)))
        if self.closed:
            th = math.atan2(np.cross(N[-1], N[0]) @ T[0], N[-1] @ N[0])
            N = [_about(n, t, th * i / (len(T) - 1)) for i, (n, t) in enumerate(zip(N, T))]
        return T, np.array(N), np.cross(T, N)


def _about(v, axis, angle):
    c, s = math.cos(angle), math.sin(angle)
    return v * c + np.cross(axis, v) * s + axis * (axis @ v) * (1 - c)


def curve(pts, tension=0.5):
    return CatmullRom(pts, False, "catmullrom", tension)


# ---------------------------------------------------------------------------------------------
# primitives shared by all item files


def _box(w, h, d):
    return bd.Solid.make_box(w * 1000, d * 1000, h * 1000, bd.Plane((-w * 500, -d * 500, -h * 500)))


def _outward(s):
    return s if s.volume > 0 else bd.Solid(bd.Shell([-f for f in s.faces()]))


def rbox(w, h, d, r, seg=3):
    """Rounded box, centred. `seg` has no effect."""
    if min(w, h, d) <= 0.0004:
        raise ValueError("a rounded box needs sides over 0.4 mm")
    b = _box(w, h, d)
    return _tag(b.fillet(max(0.0002, min(r, w / 2 - 0.0002, h / 2 - 0.0002, d / 2 - 0.0002)) * 1000, b.edges()), boxed=True)


def cyl(rt, rb, h, seg=24, open=False):
    """Cylinder or cone, centred, +y up: top radius, bottom radius, height. `seg` of 3 or 4 gives a prism or pyramid, else it is round."""
    if min(rt, rb) < 0 or max(rt, rb) <= 0 or h <= 0:
        raise ValueError("cyl needs a height and a radius over 0")
    rt, rb, h = rt * 1000, rb * 1000, h * 1000
    at = lambda z: bd.Plane((0, 0, z), x_dir=(0, -1, 0), z_dir=(0, 0, 1))  # the seam is at +z of the room, as upstream
    if seg <= 4:
        ring = lambda r, z: bd.Vertex(0, 0, z) if r == 0 else (at(z) * bd.RegularPolygon(r, seg)).wire()
        s = bd.Solid.make_loft([ring(rb, -h / 2), ring(rt, h / 2)], ruled=True)
    else:
        s = bd.Solid.make_cylinder(rb, h, at(-h / 2)) if rt == rb else bd.Solid.make_cone(rb, rt, h, at(-h / 2))
    if not open:
        return s
    side = [f for f in s.faces() if f.geom_type != bd.GeomType.PLANE or abs(f.normal_at().Z) < 0.999]
    return side[0] if len(side) == 1 else bd.Shell(side)


def lathe(pts, seg=32, phi_start=0.0, phi_length=2 * math.pi):
    """Solid of revolution about +y from [r, y] points. A profile that starts and ends on the axis, or closes on itself, gives a solid;
    any other gives the open surface that upstream has. Gentle turns are smoothed, turns over 35 degrees stay sharp."""
    P = [(max(0.0, float(r)) * 1000, float(y) * 1000) for r, y in pts]
    P = [(0.0, y) if r < 1.01 and i in (0, len(P) - 1) and max(P)[0] > 10 else (r, y) for i, (r, y) in enumerate(P)]  # 1 mm stands for 0
    P = [p for i, p in enumerate(P) if i == 0 or math.dist(p, P[i - 1]) > 1e-3]
    if len(P) < 2:
        raise ValueError("a lathe profile needs two or more points")
    d = np.diff(np.array(P), axis=0)
    size, ang = np.hypot(*d.T), np.arctan2(d[:, 1], d[:, 0])
    cuts = [0]
    for i in range(1, len(P) - 1):
        turn = abs((ang[i] - ang[i - 1] + math.pi) % (2 * math.pi) - math.pi)
        if turn > math.radians(35) or max(size[i] / size[i - 1], size[i - 1] / size[i]) > 3:  # a spline beside a long straight run bulges
            cuts.append(i)
    edges = []
    for p, q in zip(cuts, cuts[1:] + [len(P) - 1]):
        run = [bd.Vector(0, -r, y) for r, y in P[p:q + 1]]  # the half plane at +z of the room, where upstream starts
        if max(abs(v.Y) for v in run) < 1e-3:
            continue
        e = bd.Edge.make_spline(run) if len(run) > 2 else None
        smooth = e is not None and max((e @ t).Y for t in np.linspace(0, 1, 30)) < 1e-3  # else it crosses the axis
        edges += [e] if smooth else [bd.Edge.make_line(u, v) for u, v in zip(run, run[1:]) if max(abs(u.Y), abs(v.Y)) > 1e-3]
    start, angle = bd.Rot(Z=math.degrees(phi_start)), math.degrees(phi_length)
    if P[0][0] < 1e-3 and P[-1][0] < 1e-3 or math.dist(P[0], P[-1]) < 1e-3:
        if math.dist(P[0], P[-1]) > 1e-3:
            edges.append(bd.Edge.make_line((0, 0, P[-1][1]), (0, 0, P[0][1])))
        s = _outward(bd.revolve(start * bd.Face(bd.Wire(edges)), bd.Axis.Z, revolution_arc=angle).solids()[0])
        if not s.is_valid or s.volume <= 0:
            raise ValueError("the lathe profile crosses itself")
        return s
    out = []
    for e in edges:
        f, t, e = bd.Face.revolve(start * e, angle, bd.Axis.Z), e % 0.5, start * e
        front = (start * bd.Edge.make_line((0, 0, 0), (0, -t.Z, t.Y))) % 0.5  # upstream's front side: right of the travel along the profile
        out.append(f if f.normal_at(e @ 0.5).dot(front) > 0 else -f)
    return out[0] if len(out) == 1 else bd.Shell(out)


def _stations(c, r, step):
    """Fractions of the curve where a ruled tube needs a ring: every `step` degrees of turn, farther apart where rings would cross."""
    n = int(np.clip(c.length / (r * 0.35), 60, 1500))
    t = np.linspace(0, 1, n + 1)
    P, T, out, i = c.point_at(t), c.tangent_at(t), [0], 0
    half = lambda i, j: math.acos(float(np.clip(T[i] @ T[j], -1, 1))) / 2
    crosses = lambda i, j: np.linalg.norm(P[j] - P[i]) < 2.1 * r * math.sin(half(i, j))
    while i < n:
        j = i + 1
        while j < n and T[j + 1] @ T[i] > math.cos(math.radians(step)):
            j += 1
        while j < n and crosses(i, j):
            j += 1
        out.append(j)
        i = j
    if len(out) > 2 and crosses(out[-2], n):
        del out[-2]
    if any(crosses(i, j) or half(i, j) > math.radians(40) for i, j in zip(out, out[1:])):
        raise ValueError(f"tube radius {r * 1000:.1f} mm is over the bend radius of its path")
    return t[out]


def tube_along(c, r, step=None):
    """Round solid tube of radius r along a curve. A closed curve gives a ring. `step`: degrees of turn between two rings; by default finer for a
    thick tube."""
    if r <= 0:
        raise ValueError("a tube needs a radius over 0")
    ts = _stations(c, r, step or min(5, max(3, 0.03 / r)))
    if c.closed and len(ts) < 5:
        raise ValueError("a closed tube needs a path with a wider bend")
    T, N, _ = c.frames(ts)
    P = _vectors(c.point_at(ts))
    rings = [bd.Wire.make_circle(r * 1000, bd.Plane(p, x_dir=tuple(_cad(n)), z_dir=tuple(_cad(t)))) for p, n, t in zip(P, N, T)]
    try:
        if c.closed:  # two halves: a loft that ends on its first ring has no volume
            m = len(rings) // 2
            halves = bd.Shell.make_loft(rings[:m + 1], ruled=True).faces() + bd.Shell.make_loft([*rings[m:-1], rings[0]], ruled=True).faces()
            s = _outward(bd.Solid(bd.Shell(halves)))
        else:
            s = bd.Solid.make_loft(rings, ruled=True)
    except Exception as e:  # the kernel's own error types, on rings that touch
        raise ValueError("the tube runs into itself: use a thinner tube or a wider path") from e
    if not 0.8 < s.volume / (math.pi * r * r * c.length * 1e9) < 1.1:
        raise ValueError("the tube runs into itself: use a thinner tube or a wider path")
    return s


def tube(pts, r, seg=0, radial=5, closed=False, step=None):
    """Round solid tube through points (centripetal Catmull-Rom). `seg` and `radial` have no effect: rings follow the bends."""
    pts = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i - 1]) > 1e-4]
    return tube_along(CatmullRom(pts, closed), r, step)


def rod(a, b, r0, r1=None, seg=12):
    """Cylinder or cone between two points: radius r0 at a, r1 at b."""
    A, B = _vectors([a, b])
    h, r0, r1 = (B - A).length, r0 * 1000, (r0 if r1 is None else r1) * 1000
    if h < 1e-3:
        raise ValueError("a rod needs two different points")
    pl = bd.Plane(A, z_dir=B - A)
    return bd.Solid.make_cylinder(r0, h, pl) if r0 == r1 else bd.Solid.make_cone(r0, r1, h, pl)


def rrect(w, h, r):
    """Rounded rectangle, centred: a face in the room's x/y plane, for `extruded`."""
    r = min(max(r, 0.0001), w / 2, h / 2)
    if r < min(w, h) / 2 - 1e-6:
        s = bd.RectangleRounded(w * 1000, h * 1000, r * 1000)
    else:
        s = bd.Circle(r * 1000) if abs(w - h) < 1e-6 else bd.SlotOverall(max(w, h) * 1000, min(w, h) * 1000, rotation=0 if w > h else 90)
    return (bd.Plane.XZ * s).face()


def extruded(shape, depth, bevel=0.0):
    """ExtrudeGeometry: a face of the x/y plane pushed `depth` toward +z. `bevel` rounds both rims inside that outline and depth."""
    s = _outward(bd.Solid.extrude(shape, bd.Vector(0, -depth * 1000, 0)))
    if bevel <= 0:
        return _tag(s, boxed=True)
    if bevel >= depth / 2:
        raise ValueError("the bevel must be under half the depth")
    return _tag(s.fillet(bevel * 1000, [e for f in s.faces() if abs(f.normal_at().Y) > 0.999 for e in f.edges()]), boxed=True)


def box_uv(shape, scale=1):
    """Pattern in metres, `scale` times as dense. Needed for a fitted material (fit=True) or another density only: else metres are the rule."""
    return _tag(shape, scale=scale)


def planar(shape, uv):
    """A picture (material with fit=True) laid over the shape: uv(points) gives the u, v in 0..1 of n room points. Place the shape afterwards."""
    return _tag(shape, picture=uv)


# ---------------------------------------------------------------------------------------------
# grids


def _cells(G):
    """Area of every cell of a point grid."""
    p, q, r, s = G[:-1, :-1], G[:-1, 1:], G[1:, :-1], G[1:, 1:]
    return (np.linalg.norm(np.cross(q - p, r - p), axis=-1) + np.linalg.norm(np.cross(q - s, r - s), axis=-1)) / 2


def _rows_face(G, linear=False):
    """One smooth face through the grid G[j][i] (room metres), u along i and v along j, front side = du x dv."""
    G = np.asarray(G, float)
    nv, nu = G.shape[0] - 1, G.shape[1] - 1
    seg = np.linalg.norm(np.diff(G, axis=1), axis=2)
    point = seg.sum(1) < 1e-6
    if not np.isfinite(G).all():
        raise ValueError("the grid has a point that is not a finite number")
    if point[1:-1].any() or point.all():
        raise ValueError("a row of the grid has no length")
    if (seg[~point] < 1e-6).any():
        raise ValueError("two neighbours on a row of the grid are the same point")
    closed = nu > 2 and np.linalg.norm(G[:, 0] - G[:, -1], axis=1).max() < 1e-6
    par = np.linspace(0, 1, nu + 1) if linear else np.r_[0, np.cumsum(seg[~point] / seg[~point].sum(1, keepdims=True), 1).mean(0)]

    def row(j):
        P = _vectors(G[j])
        if point[j]:
            return bd.Vertex(*P[0])
        if nu == 1:
            return bd.Wire([bd.Edge.make_line(*P)])
        return bd.Wire([bd.Edge.make_spline(P[:-1] if closed else P, periodic=closed, parameters=[float(t) for t in par])])

    faces = bd.Shell.make_loft([row(j) for j in range(nv + 1)]).faces()
    ratio = sum(f.area for f in faces) / (_cells(G).sum() * 1e6)
    if len(faces) != 1 or not 0.93 < ratio < 1.1:
        raise ValueError(f"the surface waves between the rows of the grid (area ratio {ratio:.2f}): use an even grid or another number of rows")
    f, i, j = faces[0], max(nu // 2, 1), max(nv // 2, 1)
    front = np.cross(_cad(G[j, i] - G[j, i - 1] + G[j - 1, i] - G[j - 1, i - 1]), _cad(G[j, i] - G[j - 1, i] + G[j, i - 1] - G[j - 1, i - 1]))
    return f if f.normal_at(_vectors([G[j, i]])[0]).dot(bd.Vector(*front)) > 0 else -f


def grid_geo(nu, nv, f, uv="param", flip=False, uv_scale=1):
    """Smooth open face from f(u, v) -> point, u and v in 0..1. No thickness: give it a two-sided material, or use thick_surface.
    uv = "param" fits a picture once by u and v; "metric" is for patterns in metres. u may close on itself; the first or last row may be one point."""
    last = None
    for k in (1.0, 0.87, 1.15, 0.7):  # now and then a loft waves between its sections; another count cures it
        n = max(1, round(nv * k))
        try:
            return grid_from_points(nu, n, [f(i / nu, j / n) for j in range(n + 1) for i in range(nu + 1)], uv, flip, uv_scale)
        except ValueError as e:
            last = e
    raise last


def grid_from_points(nu, nv, pts, uv="param", flip=False, uv_scale=1):
    """grid_geo from (nu + 1) x (nv + 1) points, row by row."""
    face = _rows_face(np.array(pts, float).reshape(nv + 1, nu + 1, 3), linear=uv == "param")
    face = -face if flip else face
    return box_uv(face, uv_scale) if uv == "metric" else face


# ---------------------------------------------------------------------------------------------
# rounded-rectangle outlines


def sd_round_rect(x, y, a, b, r):
    """Signed distance to a rounded rect centred at 0 with half extents (a, b) and corner radius r. Takes arrays too."""
    qx, qy = np.abs(x) - a + r, np.abs(y) - b + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def sd_round_rect_n(x, y, a, b, r):
    """Outward normal of sd_round_rect."""
    e = 1e-4
    gx = sd_round_rect(x + e, y, a, b, r) - sd_round_rect(x - e, y, a, b, r)
    gy = sd_round_rect(x, y + e, a, b, r) - sd_round_rect(x, y - e, a, b, r)
    n = math.hypot(gx, gy) or 1
    return gx / n, gy / n


def square_to_round_rect(sx, sy, a, b, r, warp=lambda p: p):
    """Map (sx, sy) in [-1, 1]^2 into a rounded rect: square rings become scaled copies of the outline."""
    rho0 = max(abs(sx), abs(sy))
    if rho0 < 1e-9:
        return 0.0, 0.0
    px, py = qx, qy = sx / rho0 * a, sy / rho0 * b
    cx, cy = a - r, b - r
    if abs(qx) > cx and abs(qy) > cy:
        ox, oy = math.copysign(cx, qx), math.copysign(cy, qy)
        n = math.hypot(qx - ox, qy - oy) or 1
        px, py = ox + (qx - ox) / n * r, oy + (qy - oy) / n * r
    rho = warp(rho0)
    return px * rho, py * rho


def square_loop(n):
    """Perimeter of an n x n grid, counter-clockwise, as (i, j) pairs."""
    k = range(n)
    return [(i, 0) for i in k] + [(n, j) for j in k] + [(n - i, n) for i in k] + [(0, n - j) for j in k]


def loop_strip(A, B, flip=False, uv_across=1):
    """Band between two closed loops of equal length. Open face: it has no thickness."""
    if len(A) != len(B):
        raise ValueError("the two loops need the same number of points")
    f = _rows_face(np.array([[*A, A[0]], [*B, B[0]]], float))
    return _tag(-f if flip else f, edge=(0,))


def _outline_grid(a, b, r, step):
    """x and y of a grid whose four sides run from the middle of one corner arc to the next, so that its rim is the rounded outline."""
    def side(L, n):
        q = r * math.pi / 4
        qw = max(q, 10 * (L + 2 * q) / (n - 1))  # at least 10 steps on each corner arc
        s = np.interp(np.linspace(0, L + 2 * qw, n), [0, qw, qw + L, 2 * qw + L], [0, q, q + L, 2 * q + L])
        f1, f2 = np.clip(q - s, 0, q) / r, np.clip(s - q - L, 0, q) / r
        return -L / 2 - r * np.sin(f1) + np.clip(s - q, 0, L) + r * np.sin(f2), r * (2 - np.cos(f1) - np.cos(f2))
    ns, nt = max(32, int(2 * a / step) + 1), max(32, int(2 * b / step) + 1)
    ub, wb = side(2 * (a - r), ns)
    ul, wl = side(2 * (b - r), nt)
    T, S = np.meshgrid(np.linspace(0, 1, nt), np.linspace(0, 1, ns), indexing="ij")
    return ub[None, :] + (2 * S - 1) * (a - wl[:, None] - ub[-1]), ul[:, None] + (2 * T - 1) * (b - wb[None, :] - ul[-1])


def _close(A, B, nominal):
    """Solid between two faces with matching rims: ruled walls join their edges. Returns (solid, ordinals of the walls)."""
    walls = []
    rims = [[e for e in f.edges() if e.is_closed] or [e for e in f.edges() if e.length > 1e-3] for f in (A, B)]  # a ring has a seam besides its rims
    for e in rims[0]:
        mate = min(rims[1], key=lambda o: (o @ 0.5 - e @ 0.5).length + (o @ 0.25 - e @ 0.25).length * e.is_closed + abs(o.length - e.length) * 1e-3)
        both = [bd.Face.make_surface_from_curves(e, m) for m in (mate, mate.reversed())]
        walls.append(min(both, key=lambda f: (round(sum(x.length for x in f.edges()), 2), f.area)))  # the other one is twisted
    s = _outward(bd.Solid(bd.Shell([A, B, *walls])))
    if not (s.is_valid and len(s.faces()) == len(walls) + 2 and 0.85 < s.volume / nominal < 1.15):
        raise ValueError(f"not one sound solid (volume ratio {s.volume / nominal:.2f}): it is too thick for its bends or folds over itself")
    ends = [f.center() for f in (A, B)]
    return s, tuple(i for i, f in enumerate(s.faces()) if min((f.center() - c).length for c in ends) > 1e-3)


def _deformed(P, deform):
    P = np.asarray(P, float)
    return P if deform is None else np.array([deform(p.copy()) for p in P.reshape(-1, 3)], float).reshape(P.shape)


# ---------------------------------------------------------------------------------------------
# tufted leather cushion


class Cushion:
    """body: one solid (crown, rolled edge, flat back); piping: solid ring; buttons: list; seam_loop: points of the seam after the bend."""

    def __init__(self, body, piping, buttons, seam_loop):
        self.body, self.piping, self.buttons, self.seam_loop = body, piping, buttons, seam_loop


def tufted_cushion(a, b, r, t, seam=None, roll=None, n=48, buttons=(), button_depth=None, creases=(), wrinkle=0.0012, seed=7,
                   bulge=None, deform=None, piping_radius=0.0042):
    """Cushion in local x/y, crown toward +z, back plane at z = 0. a, b = half extents, r = corner radius, t = crown height, seam = height of
    the piping. creases = [(from, to, depth, width=0.01)]. `deform(p)` returns the moved point and runs last (see bend_around_y)."""
    if not (0.01 <= r <= min(a, b) + 1e-9 and 0 < t <= 2 * min(a, b)):
        raise ValueError("cushion range: corner radius from 10 mm to half the short side, height up to the short side")
    seam = t * 0.3 if seam is None else seam
    if not 0 < seam < t:
        raise ValueError("the seam must lie between the back and the crown")
    roll = min(t * 1.1, min(a, b) * 0.5) if roll is None else roll
    r = min(r, min(a, b) - 1e-4)
    rnd, waves = mulberry32(seed), []
    for _ in range(9):
        ang, k = rnd() * math.pi, 70 + rnd() * 160
        waves.append((math.cos(ang) * k, math.sin(ang) * k, rnd() * 6.28, (0.3 + rnd() * 0.5) * wrinkle * 0.15))
    for _ in range(4):
        ang, k = rnd() * math.pi, 8 + rnd() * 10
        waves.append((math.cos(ang) * k, math.sin(ang) * k, rnd() * 6.28, (0.5 + rnd()) * 0.0002))
    depth0 = t * 0.35 if button_depth is None else button_depth

    def height(x, y):
        d = np.maximum(0, -sd_round_rect(x, y, a, b, r))
        k = np.minimum(d / roll, 1)
        full = np.vectorize(bulge, otypes=[float])(x, y) if bulge else 1
        z = seam + (t - seam) * (1 - (1 - k) ** 4) * full  # a quarter circle starts upright, and a spline through that rings
        inner, rim = np.minimum(1, d / (roll * 1.5)), np.minimum(1, d / 0.012) ** 2
        for bx, by in buttons:
            dd = np.hypot(x - bx, y - by)
            z = z - rim * depth0 * (0.55 * np.exp(-(dd / 0.035) ** 2) + 0.45 * np.exp(-(dd / 0.012) ** 2))
        for (fx, fy), (tx, ty), depth, *w in creases:
            ax, ay = tx - fx, ty - fy
            s = np.clip(((x - fx) * ax + (y - fy) * ay) / (ax * ax + ay * ay or 1), 0, 1)
            dd = np.hypot(x - fx - ax * s, y - fy - ay * s)
            z = z - rim * depth * np.exp(-(dd / (w[0] if w else 0.01)) ** 2) * (1 - 0.6 * s) * (0.3 + 0.7 * inner)
        return z + sum(np.sin(x * kx + y * ky + ph) * amp for kx, ky, ph, amp in waves) * (0.25 + 0.75 * inner)

    last = None
    for k in (1.0, 1.12, 0.88, 1.3):  # see grid_geo
        X, Y = _outline_grid(a, b, r, k * max(0.0045, 2 * math.sqrt(a * b) / 96))
        Z = height(X, Y)
        if Z.min() <= 0.1 * seam:
            raise ValueError("buttons or creases are deeper than the cushion")
        top = _deformed(np.dstack([X, Y, Z]), deform)
        back = _deformed(np.dstack([X * 0.985, Y * 0.985, 0 * X]), deform)
        try:
            body, _ = _close(_rows_face(top), -_rows_face(back), float((_cells(np.dstack([X, Y, 0 * X])) * Z[:-1, :-1]).sum()) * 1e9)
            break
        except ValueError as e:
            last = e
    else:
        raise last
    seam_loop = np.vstack([top[0, :-1], top[:-1, -1], top[-1, :0:-1], top[:0:-1, 0]])
    piping, out = tube_along(CatmullRom(seam_loop, True, "catmullrom", 0.2), piping_radius), []
    for bx, by in buttons:
        z = float(height(np.float64(bx), np.float64(by)))
        p, q = _deformed([[bx, by, z + 0.001], [bx, by, z + 0.01]], deform)
        dome = bd.scale(bd.Solid.make_sphere(8.5, angle1=-90, angle2=90), by=(1, 1, 0.45))
        out.append(dome.moved(bd.Location(bd.Plane(_vectors([p])[0], z_dir=tuple(_cad(q - p))))))
    return Cushion(body, piping, out, seam_loop)


# ---------------------------------------------------------------------------------------------
# sheets


def plywood_plate(a, b, r, thick, n=32, deform=None, z=0.0):
    """Rounded-rect sheet in local x/y (half extents a, b), bent by `deform`. One solid; its layered side is `paint={"edge": ...}` of Batch.add."""
    if not (0 < r <= min(a, b) + 1e-9 and 0 < thick < min(a, b)):
        raise ValueError("plate range: 0 < corner radius <= half the short side, thickness under half the short side")
    if deform is None:
        s = extruded(rrect(2 * a, 2 * b, r), thick).moved(bd.Location((0, -(z - thick / 2) * 1000, 0)))
        return _tag(s, edge=tuple(i for i, f in enumerate(s.faces()) if abs(f.normal_at().Y) < 0.9))
    r, last = min(r, min(a, b) - 1e-4), None
    for k in (1.0, 1.2, 0.8):
        X, Y = _outline_grid(a, b, r, k * max(a, b) / 24)
        F, B = (_deformed(np.dstack([X, Y, 0 * X + z + s * thick / 2]), deform) for s in (1, -1))
        try:
            front, back = _rows_face(F), -_rows_face(B)
            s, edge = _close(front, back, (front.area + back.area) / 2 * thick * 1000)
            return _tag(s, edge=edge)
        except ValueError as e:
            last = e
    raise last


def thick_surface(nu, nv, f, thick, flip=False):
    """Sheet of real thickness from its mid-surface f(u, v) -> point. One solid; its sides are `paint={"edge": ...}` of Batch.add.
    u may close on itself (a ring); v may not. `flip` has no effect: a solid has no wrong side."""
    last = None
    for k in (1.0, 0.87, 1.15):
        m = max(1, round(nv * k))
        G = np.array([[f(i / nu, j / m) for i in range(nu + 1)] for j in range(m + 1)], float)
        ring = np.linalg.norm(G[:, 0] - G[:, -1], axis=1).max() < 1e-6
        du = np.gradient(np.concatenate([G[:, -2:-1], G, G[:, 1:2]], axis=1), axis=1)[:, 1:-1] if ring else np.gradient(G, axis=1)
        N = np.cross(du, np.gradient(G, axis=0))
        size = np.linalg.norm(N, axis=2, keepdims=True)
        if (size < 1e-12).any():
            raise ValueError("the mid-surface has a point without a normal: end it before the pole")
        N = N / size * thick / 2
        try:
            A, B = _rows_face(G + N), -_rows_face(G - N)
            s, edge = _close(A, B, (A.area + B.area) / 2 * thick * 1000)
            return _tag(s, edge=edge)
        except ValueError as e:
            last = e
    raise last


# ---------------------------------------------------------------------------------------------
# bends


def bend_around_y(R):
    """Wrap around a vertical axis in front of the piece (+z side) at distance R: concave toward +z."""
    def bend(p):
        th, rr = p[0] / R, R - p[2]
        return np.array([rr * math.sin(th), p[1], R - rr * math.cos(th)])
    return bend


def bend_around_x(R):
    """Wrap around a horizontal x axis at y = 0, centre on +z at distance R: concave toward +z."""
    def bend(p):
        th, rr = p[1] / R, R - p[2]
        return np.array([p[0], rr * math.sin(th), R - rr * math.cos(th)])
    return bend


# ---------------------------------------------------------------------------------------------
# lofts and tubes


def _mesh_volume(s):
    """Volume of the mesh of a solid: the kernel's `volume` is up to 10 % off on a loft of closed splines."""
    v, t = copy.deepcopy(s).tessellate(s.bounding_box().diagonal * 2e-4, 0.2)  # on a copy: a shape keeps its mesh
    v, t = np.array([tuple(p) for p in v]), np.array(t)
    v = v - v.mean(0)
    return float(np.einsum("ij,ij->i", v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum()) / 6


def _through(rings, centers, caps):
    """Solid (or open side) through closed plane rings of points, checked against the volume between the rings."""
    wires = [bd.Wire([bd.Edge.make_spline(_vectors(R), periodic=True)]) for R in rings]
    area = np.array([np.linalg.norm(np.cross(R - c, np.roll(R, -1, 0) - c).sum(0)) / 2 for R, c in zip(rings, centers)])
    nominal = float(((area[1:] + area[:-1]) / 2 * np.linalg.norm(np.diff(centers, axis=0), axis=1)).sum()) * 1e9
    for ruled in (False, True):
        s = bd.Solid.make_loft(wires, ruled=ruled)
        ratio = abs(_mesh_volume(s)) / nominal
        if s.is_valid and 0.93 < ratio < 1.07:
            s = _outward(s)
            if caps:
                return s
            side = [f for f in s.faces() if f.geom_type != bd.GeomType.PLANE]
            return side[0] if len(side) == 1 else bd.Shell(side)
    raise ValueError(f"the sections of the loft cross (volume ratio {ratio:.2f}): thinner section or wider bend")


def loft(c, section, nt=24, nr=16, up_hint=(0, 1, 0), caps=True):
    """Loft a superellipse along a curve; section(t) -> (half width, half height, exponent). Half height lies toward `up_hint`."""
    rings, ts, nr = [], np.linspace(0, 1, nt + 1), max(nr, 32)
    P, T, th = c.point_at(ts), c.tangent_at(ts), np.linspace(0, 2 * math.pi, 721)
    for t, p, tan in zip(ts, P, T):
        side = np.cross(tan, up_hint)
        side = _unit(side) if np.linalg.norm(side) > 1e-3 else vec(1, 0, 0)
        up = _unit(np.cross(side, tan))
        hw, hh, e = section(float(t))
        if min(hw, hh) <= 0:
            raise ValueError("a section needs a width and a height over 0")
        x, y = (np.sign(w) * np.abs(w) ** (2 / e) * h for w, h in ((np.cos(th), hw), (np.sin(th), hh)))
        s = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]  # points at even distances: even angles leave the corners bare
        x, y = (np.interp(np.arange(nr) / nr * s[-1], s, v) for v in (x, y))
        rings.append(p + x[:, None] * side + y[:, None] * up)
    return _through(rings, P, caps)


def var_tube(c, radius, nt=40, nr=16, closed_ends=True):
    """Tube along a curve whose radius(t, a) may change along it and around it."""
    ts, th, rings = np.linspace(0, 1, nt + 1), np.arange(nr) / nr * 2 * math.pi, []
    P, (_, N, B) = c.point_at(ts), c.frames(ts)
    for t, p, n, b in zip(ts, P, N, B):
        r = np.array([radius(float(t), float(w)) for w in th])
        if r.min() <= 0:
            raise ValueError("radius(t, a) must stay over 0")
        rings.append(p + (np.cos(th) * r)[:, None] * n + (np.sin(th) * r)[:, None] * b)
    return _through(rings, P, closed_ends)
