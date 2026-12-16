"""CAD counterpart of room-runtime/helpers.ts: the same names and argument order, real solids instead of triangles.

Arguments are in the ROOM frame: metres, +Y up. Returned shapes are in the CAD frame: millimetres, +Z up.
cad_pt and cad_dir are the only crossing.
"""
import math

import build123d as bd
import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_RightCorner
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Dir, gp_Pnt, gp_Vec

SOFT = math.radians(35)  # profile corners up to this angle are rounded; sharper corners and repeated points stay hard
_C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)  # room -> CAD


# --- frames -----------------------------------------------------------------------------------

def cad_pt(x, y=None, z=None):
    """Room point (metres) -> CAD point (millimetres). Takes x, y, z or one triple."""
    x, y, z = x if y is None else (x, y, z)
    return bd.Vector(1000 * x, -1000 * z, 1000 * y)


def cad_dir(x, y=None, z=None):
    """Room direction -> CAD direction (no scale)."""
    x, y, z = x if y is None else (x, y, z)
    return bd.Vector(x, -z, y)


def _location(pos, matrix):
    m = _C @ matrix @ _C.T
    return bd.Plane(cad_pt(*pos), x_dir=bd.Vector(*m[:, 0]), z_dir=bd.Vector(*m[:, 2])).location


def location(pos=(0, 0, 0), rot=(0, 0, 0), order="XYZ"):
    """bd.Location of a three.js position and Euler rotation (radians, same order letters)."""
    if not any(rot):
        return bd.Location(cad_pt(*pos))
    axis = {}
    for i, name in enumerate("XYZ"):
        c, s, j, k = math.cos(rot[i]), math.sin(rot[i]), (i + 1) % 3, (i + 2) % 3
        m = np.eye(3)
        m[j, j] = m[k, k] = c
        m[k, j], m[j, k] = s, -s
        axis[name] = m
    return _location(pos, axis[order[0]] @ axis[order[1]] @ axis[order[2]])


def basis(pos, x, y, z):
    """bd.Location of three.js makeBasis(x, y, z) at pos: the directions the local axes get. They must be right-handed."""
    m = np.column_stack([np.array(tuple(v), float) / np.linalg.norm(tuple(v)) for v in (x, y, z)])
    if np.linalg.det(m) < 0.99:
        raise ValueError("basis: x, y, z must be perpendicular and right-handed")
    return _location(pos, m)


def look_at(pos, target, up=(0, 1, 0)):
    """bd.Location of three.js Object3D.lookAt: local +z points to the target."""
    z = np.array(tuple(target), float) - np.array(tuple(pos), float)
    x = np.cross(up, z)
    return basis(pos, x, np.cross(z, x), z)


# --- labels, materials, groups ----------------------------------------------------------------

_variants = {}


# kernel parameters in one unit of the GLB's v: cylinder and cone are in metres already, a sphere has half a turn, a torus a turn
_V_UNIT = {bd.GeomType.CYLINDER: 0, bd.GeomType.CONE: 0, bd.GeomType.SPHERE: math.pi, bd.GeomType.TORUS: 2 * math.pi}


def _metric(shape, material):
    """Paint curved faces so that the texture keeps its size per metre: there the GLB's UV runs 0..1 per turn
    or per kernel parameter. Measured in the middle of the face. Faces narrower than 2 cm stay as they are: every painted face
    carries a full copy of its textures through the build."""
    from cad.build123d import paint

    p = material.pbr
    ru, rv = p.texture_repeat
    by = {}
    for f in shape.faces():
        kind = f.geom_type
        if kind == bd.GeomType.PLANE:
            continue
        surface, at, du, dv = BRepAdaptor_Surface(f.wrapped), gp_Pnt(), gp_Vec(), gp_Vec()
        surface.D1((surface.FirstUParameter() + surface.LastUParameter()) / 2, (surface.FirstVParameter() + surface.LastVParameter()) / 2, at, du, dv)
        turn = 2 * math.pi if kind in _V_UNIT else 1.0
        k = (turn * du.Magnitude() / 1000, _V_UNIT.get(kind, 1) * dv.Magnitude() / 1000 or 1.0)
        if min(k[0], dv.Magnitude() * abs(surface.LastVParameter() - surface.FirstVParameter()) / 1000) < 0.02:
            continue
        repeat = tuple(float(f"{max(a * b, 0.01):.2g}") for a, b in zip((ru, rv), k))
        by.setdefault(repeat, []).append(f)
    for repeat, faces in by.items():
        key = (id(material), repeat)
        if key not in _variants:
            from bd_materials import FinishedMaterial
            q = p.override()
            q.texture_repeat = repeat
            q.name = q.id = f"{p.name}-{repeat[0]:g}x{repeat[1]:g}"
            _variants[key] = (FinishedMaterial(material.material, pbr=q), material)  # keeps the key's object alive
        paint(shape, faces, _variants[key][0])


def _sig3(x):
    return float(f"{x:.3g}")


def _fitted(material, repeat=None, rotation=0):
    """Variant of material with normalize_uvs=True (0..1 per face, times repeat) for round shapes whose upstream geometry has 0..1 UVs."""
    if material is None or not material.pbr.texture_repeat:
        return material
    p = material.pbr
    rep = tuple(_sig3(v) for v in repeat) if repeat is not None else tuple(p.texture_repeat)
    base_rot = (p.texture_rotation or 0) % 360
    rot = (base_rot + rotation) % 360
    same_rep = rep == tuple(p.texture_repeat)
    same_rot = rot == base_rot
    if p.normalize_uvs and same_rep and same_rot:
        return material
    key = (id(material), "fit", None if same_rep else rep, 0 if same_rot else rot)
    if key not in _variants:
        from bd_materials import FinishedMaterial
        q = p.override()
        q.normalize_uvs = True
        if not same_rep:
            q.texture_repeat = rep
        if not same_rot:
            q.texture_rotation = rot
        if not same_rep or not same_rot:
            q.name = q.id = f"{p.name}-{rep[0]:g}x{rep[1]:g}" + (f"r{rot:g}" if not same_rot else "")
        _variants[key] = (FinishedMaterial(material.material, pbr=q), material)  # keeps the key's object alive
    return _variants[key][0]


def _paint_fitted(shape, material, groups, rotation=0):
    if material is None or not material.pbr.texture_repeat or not groups:
        return
    items = [((k[0], k[1]) if isinstance(k[0], tuple) else (k, rotation), faces) for k, faces in groups.items()]
    if len(items) == 1:
        (rep, rot), faces = items[0]
        if len(faces) == len(list(shape.faces())):
            shape.material = _fitted(material, rep, rot)
            return
    from cad.build123d import paint
    for (rep, rot), faces in items:
        v = _fitted(material, rep, rot)
        if v is not shape.material:
            paint(shape, faces, v)


def _revolved_uv(face, dr, dz):
    """Return (u_sign, rot) so a revolved face's v follows (dr, dz) and u goes CCW around +Z."""
    from cad.engine import document

    surface, at, du, dv = BRepAdaptor_Surface(TopoDS.Face(document.direct(face.wrapped))), gp_Pnt(), gp_Vec(), gp_Vec()
    surface.D1((surface.FirstUParameter() + surface.LastUParameter()) / 2, (surface.FirstVParameter() + surface.LastVParameter()) / 2, at, du, dv)
    r = math.hypot(at.X(), at.Y())
    if r < 1e-6:
        return 1, 0
    rx, ry = at.X() / r, at.Y() / r
    dv_r, dv_z = dv.X() * rx + dv.Y() * ry, dv.Z()
    rot = 180 if dv_r * dr + dv_z * dz < 0 else 0
    du_around = -du.X() * ry + du.Y() * rx
    if rot:
        du_around = -du_around
    return (-1 if du_around < 0 else 1), rot


def mesh(shape, material, name=None, metric=True):
    """Give a shape its material and label. metric: textures keep their size per metre on curved faces too."""
    if name:
        shape.label = name
    if material is None:
        return shape
    shape.material = material
    if metric and material.pbr.texture_repeat and not material.pbr.normalize_uvs:
        _metric(shape, material)
    return shape


def place(obj, pos, rot_y=0):
    """Move a shape that was built at the origin."""
    return obj.moved(location(pos, (0, rot_y, 0)))


def group(name, children, at=None):
    """Labelled compound. Children without a label take the name of their material; equal labels get -2, -3."""
    children = [c for c in children if c is not None]
    used = {}
    for c in children:
        m = getattr(c, "material", None)
        base = label = c.label or (m.pbr.name if m is not None else "part")
        while label in used:
            used[base] += 1
            label = f"{base}-{used[base]}"
        used[label] = 1
        c.label = label
    g = bd.Compound(label=name, children=children)
    return g if at is None else g.moved(at)


class Parts:
    """Collects solids by material, like the upstream batches: one labelled part per plain material.

    Solids with a texture stay separate parts, because a texture follows each part's own frame.
    push(location) / pop(): nested frames for everything that is added in between.
    """

    def __init__(self):
        self._items, self._stack = [], [bd.Location()]

    def _frame(self, at):
        return self._stack[-1] if at is None else self._stack[-1] * (at if isinstance(at, bd.Location) else location(at))

    def push(self, at):
        """at: a bd.Location, or a room position (x, y, z)."""
        self._stack.append(self._frame(at))
        return self

    def pop(self):
        self._stack.pop()
        return self

    def add(self, shape, material=None, at=None, name=None):
        """name: keep this shape as a part of its own with this label."""
        if material is not None:
            mesh(shape, material)
        if name:
            shape.label = name
        self._items.append(shape.moved(self._frame(at)))
        return self

    def children(self):
        out, plain = [], {}
        for s in self._items:
            m = getattr(s, "material", None)
            if s.label or s.children or m is None or m.pbr.texture_repeat:
                out.append(s)
            else:
                plain.setdefault(id(m), []).append(s)
        for shapes in plain.values():
            part = shapes[0]
            if len(shapes) > 1:
                part = bd.Compound([solid for s in shapes for solid in (s.solids() or s.faces())])
                part.material = shapes[0].material
            part.label = part.material.pbr.name
            out.append(part)
        return out

    def build(self, name, at=None):
        return group(name, self.children(), at)


# --- 2D ---------------------------------------------------------------------------------------

def arc(cx, cy, r, a0, a1, steps=6):
    """Points of a circle for profiles: center, radius, from -> to angle (radians). sweep, lathe and outline make a true arc of them."""
    return [(cx + math.cos(a0 + (a1 - a0) * i / steps) * r, cy + math.sin(a0 + (a1 - a0) * i / steps) * r) for i in range(steps + 1)]


def _edge_spans(points, closed=False, soft=SOFT):
    """Edges through points (millimetres, 2D or 3D) with the number of point intervals each edge covers."""
    P, hard = [], []
    for p in points:
        p = np.array([*p, 0.0][:3], float)
        if P and np.linalg.norm(p - P[-1]) < 1e-4:
            hard[-1] = True
            continue
        P.append(p)
        hard.append(False)
    if closed:
        if np.linalg.norm(P[0] - P[-1]) > 1e-4:
            P.append(P[0])
            hard.append(hard[0])
        P[-1] = P[0]
    n = len(P)
    D = [P[i + 1] - P[i] for i in range(n - 1)]
    L = [np.linalg.norm(d) for d in D]
    D = [d / k for d, k in zip(D, L)]
    angle = lambda a, b: math.acos(np.clip(a @ b, -1, 1))
    turn = [0.0] + [angle(D[i - 1], D[i]) for i in range(1, n - 1)] + [0.0]
    same = lambda a, b: abs(a - b) < 1e-3 * a

    def goes_on(i):  # corner i turns like corner i-1
        return (not hard[i] and not hard[i - 1] and abs(turn[i] - turn[i - 1]) < 1e-3 and same(L[i], L[i - 1]) and same(L[i - 1], L[i - 2])
                and np.cross(D[i - 1], D[i]) @ np.cross(D[i - 2], D[i - 1]) > 0.999 * math.sin(turn[i]) * math.sin(turn[i - 1]))

    arcs, in_arc, i = {}, [False] * n, 0  # first point -> last point of a circle
    while i < n - 3:
        j = i + 1
        if 1e-3 < turn[j] < math.radians(46):
            while j + 1 < n - 1 and goes_on(j + 1) and (j + 2 - i) * turn[i + 1] < 5:
                j += 1
        if j - i >= 2:
            arcs[i] = j + 1
            in_arc[i:j + 2] = [True] * (j + 2 - i)
            i = j + 1
        else:
            i += 1

    def tangent(k):  # direction and handle length of the curve at a soft point k
        ends = k in (0, n - 1)
        if (ends and not closed) or hard[k] or in_arc[k]:
            return None
        before, after = (n - 2, 0) if ends else (k - 1, k)
        if not 1e-3 < angle(D[before], D[after]) <= soft:
            return None
        t = D[before] * L[after] + D[after] * L[before]  # the shorter side leads, so a long straight side stays straight
        return t / np.linalg.norm(t), min(L[before], L[after]) / 3

    v = lambda p: bd.Vector(*p)
    out, i = [], 0
    while i < n - 1:
        if i in arcs:
            j = arcs[i]
            out.append((bd.ThreePointArc(v(P[i]), v(P[(i + j) // 2]), v(P[j])), j - i))
            i = j
            continue
        a, b = tangent(i), tangent(i + 1)
        if a or b:
            (ta, ha), (tb, hb) = a or (D[i], L[i] / 3), b or (D[i], L[i] / 3)
            out.append((bd.Bezier(v(P[i]), v(P[i] + ta * ha), v(P[i + 1] - tb * hb), v(P[i + 1])), 1))
        else:
            out.append((bd.Line(v(P[i]), v(P[i + 1])), 1))
        i += 1
    return out


def _edges(points, closed=False, soft=SOFT):
    """Edges through points (millimetres, 2D or 3D). Points of a circle become one arc, soft corners a smooth curve through the point."""
    return [e for e, _ in _edge_spans(points, closed=closed, soft=soft)]


def outline(points, holes=(), soft=0.0):
    """Flat face from points [x, y] (metres), for extrude(). holes: more point lists. soft: round corners up to this angle (radians)."""
    wire = lambda pts: bd.Wire(_edges([(1000 * p[0], 1000 * p[1]) for p in pts], closed=True, soft=soft))
    face = bd.Face(wire(points), [wire(h) for h in holes])
    return face if face.normal_at().Z > 0 else -face


def rrect(w, h, r, center=(0, 0)):
    """Rounded rectangle face for extrude() (metres)."""
    r = min(r, w / 2 - 1e-5, h / 2 - 1e-5)
    f = bd.RectangleRounded(1000 * w, 1000 * h, 1000 * r) if r > 1e-5 else bd.Rectangle(1000 * w, 1000 * h)
    return bd.Pos(1000 * center[0], 1000 * center[1]) * f.face()


# --- solids -----------------------------------------------------------------------------------

def _block(size):
    w, d, h = 1000 * size[0], 1000 * size[2], 1000 * size[1]
    return bd.Solid.make_box(w, d, h, plane=bd.Plane((-w / 2, -d / 2, -h / 2)))


def box(size, center, material, name=None):
    """Box by center + size"""
    return mesh(_block(size), material, name).moved(location(center))


def box_span(min, max, material, name=None):
    """Box spanning min..max corners"""
    return box([b - a for a, b in zip(min, max)], [(a + b) / 2 for a, b in zip(min, max)], material, name)


def cushion(size, center, radius, material, name=None):
    """Soft upholstered block: a box with every edge rounded"""
    r = min(radius, *(s / 2 - 0.001 for s in size))
    s = _block(size)
    if r > 1e-5:
        s = s.fillet(1000 * r, s.edges())
    return mesh(s, material, name).moved(location(center))


def extrude(face, depth, material, name=None, bevel=0.0):
    """Extrude a flat face (outline(), rrect(), or any sketch on bd.Plane.XY in millimetres) from room z = 0 to z = depth.
    The sketch's x, y are room x, y. bevel: chamfer of the front and back edges, inside the outline."""
    solids = [bd.Solid.extrude(f, bd.Vector(0, 0, 1000 * depth)) for f in face.faces()]
    if bevel:
        solids = [s.chamfer(1000 * bevel, None, [e for e in s.edges() if e.bounding_box().size.Z < 1e-3]) for s in solids]
    solids = [bd.Plane.XZ.location * s for s in solids]
    return mesh(solids[0] if len(solids) == 1 else bd.Compound(solids), material, name)


def sweep(profile, path, plane_normal, closed=False):
    """
    Sweep a 2D profile along a polyline with mitered corners. Returns a solid without material: pass it to mesh().
    Profile points are [s, t]: s is the in-plane offset to the left of the travel direction (plane_normal x direction),
    t is the offset along plane_normal. Repeat a profile point to get a hard edge there.
    Path points of a circle (arc()) become a true arc.
    """
    n = cad_dir(*tuple(plane_normal)).normalized()
    pts = [tuple(cad_pt(*tuple(p))) for p in path]
    if closed:  # start in the middle of a side: a miter at the seam stays open
        mid = tuple((a + b) / 2 for a, b in zip(pts[0], pts[-1]))
        pts = [mid, *pts, mid]
    edges = _edges(pts)
    section = bd.Face(bd.Wire(_profile(profile)))
    across = lambda at, d: bd.Plane(at, x_dir=n.cross(d), z_dir=d) * section
    if all(e.geom_type == bd.GeomType.LINE for e in edges):
        return _mitered(edges, across, 1000 * max(abs(p[0]) for p in profile), closed)
    pipe = BRepOffsetAPI_MakePipeShell(bd.Wire(edges).wrapped)
    pipe.SetMode(gp_Dir(*tuple(n)))
    pipe.SetTransitionMode(BRepBuilderAPI_RightCorner)
    pipe.Add(across(edges[0] @ 0, edges[0] % 0).outer_wire().wrapped, False, False)
    pipe.Build()
    pipe.MakeSolid()
    return _outward(_solid(bd.Solid(pipe.Shape())))


def _mitered(edges, across, reach, closed):
    """Straight runs cut on the miter planes. The kernel's own mitered sweep fails on curved profiles."""
    runs = []
    for i, e in enumerate(edges):
        d, a, b = e % 0, e @ 0, e @ 1
        cuts = []
        for j, at in ((i - 1, a), (i + 1, b)):
            if 0 <= j < len(edges):
                normal = d + edges[j] % 0
                over = reach * (d.cross(edges[j] % 0).length / (1 + d.dot(edges[j] % 0))) + 1
                cuts.append((bd.Plane(at, z_dir=normal), bd.Keep.TOP if j < i else bd.Keep.BOTTOM))
                a, b = (a - d * over, b) if j < i else (a, b + d * over)
        run = bd.Solid.extrude(across(a, d), b - a)
        for plane, keep in cuts:
            run = run.split(plane, keep=keep).solid()
        runs.append(run)
    if len(runs) == 1:
        return runs[0]
    s = runs[0].fuse(*runs[1:]).clean()
    return s.solid() if len(s.solids()) == 1 and s.solid().is_valid else bd.Compound(runs)


def _profile(profile):
    edges = _edges([(1000 * p[0], 1000 * p[1]) for p in profile])
    a, b = edges[-1] @ 1, edges[0] @ 0
    return edges if (a - b).length < 1e-4 else [*edges, bd.Line(a, b)]


def _solid(shape):
    s = shape.solids()
    if len(s) != 1 or not s[0].is_valid:
        raise ValueError(f"no valid solid ({len(s)} solids)")
    return s[0]


def lathe(points, material, name=None, wall=None, angle=2 * math.pi):
    """Solid of revolution from [radius, y] pairs, around the room's y axis. Corners up to 35 degrees are smooth.

    An open profile is closed to the axis (a solid body). If the last point repeats the first one, the profile is a ring.
    wall: thickness (metres) of a thin open body such as a lamp shade; it is added on the axis side.
    """
    pts = [(1000 * p[0], 1000 * p[1]) for p in points]
    (r0, y0), (r1, y1), n = pts[0], pts[-1], len(points)
    if wall:
        inner = _offset(pts, 1000 * wall)[::-1]
        outer_spans, inner_spans = _edge_spans(pts), _edge_spans(inner)
        profile_spans = [(*x, 1) for x in outer_spans] + [(*x, -1) for x in inner_spans]
        edges = [*[e for e, _ in outer_spans], bd.Line(pts[-1], inner[0]), *[e for e, _ in inner_spans], bd.Line(inner[-1], pts[0])]
    elif math.dist(pts[0], pts[-1]) < 1e-4:
        profile_spans = [(*x, 1) for x in _edge_spans(pts, closed=True)]
        edges = [e for e, _, _ in profile_spans]
    else:
        profile_spans = [(*x, 1) for x in _edge_spans(pts)]
        edges = [e for e, _, _ in profile_spans]
        if r1 > 1e-4:
            edges.append(bd.Line((r1, y1), (0, y1)))
        if abs(y1 - y0) > 1e-4:
            edges.append(bd.Line((0, y1), (0, y0)))
        if r0 > 1e-4:
            edges.append(bd.Line((0, y0), (r0, y0)))
    face = bd.Plane.XZ * bd.Face(bd.Wire(edges))
    s = _outward(bd.Solid.revolve(face, math.degrees(angle), bd.Axis.Z))
    s = mesh(bd.Rot(0, 0, -90) * s, _fitted(material), name)  # three starts a turn at +z
    if material is not None and material.pbr.texture_repeat and n > 1:
        ru, rv = material.pbr.texture_repeat
        half = bd.Rot(0, 0, math.degrees(angle) / 2 - 90) * bd.Plane.XZ.location
        faces = list(s.faces())
        by = {}
        for e, k, sign in profile_spans:
            m = e @ 0.5
            if m.X < 1e-4:
                continue
            v = bd.Vertex((half * bd.Location(m)).position)
            f = min(faces, key=lambda f: f.distance_to(v))
            if f.distance_to(v) < 1e-2:
                if f.geom_type == bd.GeomType.PLANE:
                    u_sign, rot = 1, 0
                else:
                    t = e % 0.5
                    u_sign, rot = _revolved_uv(f, sign * t.X, sign * t.Y)
                if k == n - 1 and u_sign == 1 and rot == 0:
                    continue
                by.setdefault(((_sig3(u_sign * ru), _sig3(rv * k / (n - 1))), rot), []).append(f)
        _paint_fitted(s, material, by)
    return s


def _outward(s):
    return s if s.volume > 0 else bd.Solid(s.wrapped.Reversed())


def _offset(pts, d):
    """Polyline moved by d to the side of the axis (x = 0)."""
    P = np.array(pts, float)
    P = P[[True, *(np.linalg.norm(np.diff(P, axis=0), axis=1) > 1e-6)]]
    T = np.diff(P, axis=0)
    length = np.linalg.norm(T, axis=1)
    T /= length[:, None]
    N = np.column_stack([-T[:, 1], T[:, 0]])
    if N[:, 0] @ length > 0:
        N = -N
    M = np.vstack([N[:1], *[[(a + b) / (1 + a @ b)] for a, b in zip(N, N[1:])], N[-1:]])
    Q = P + d * M
    Q[:, 0] = np.maximum(Q[:, 0], 0)
    return [tuple(q) for q in Q]


def catmull_rom(points, closed=False):
    """Bezier control points (4 per segment) of three's centripetal CatmullRomCurve3 through points."""
    P = [np.array(tuple(p), float) for p in points]
    n = len(P)
    at = (lambda i: P[i % n]) if closed else (lambda i: 2 * P[0] - P[1] if i < 0 else 2 * P[-1] - P[-2] if i >= n else P[i])
    out = []
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = (at(i + k) for k in (-1, 0, 1, 2))
        t0, t1, t2 = (math.sqrt(np.linalg.norm(b - a)) for a, b in ((p0, p1), (p1, p2), (p2, p3)))
        if t1 < 1e-4:
            continue
        t0, t2 = t0 if t0 >= 1e-4 else t1, t2 if t2 >= 1e-4 else t1
        m1 = ((p1 - p0) / t0 - (p2 - p0) / (t0 + t1) + (p2 - p1) / t1) * t1
        m2 = ((p2 - p1) / t1 - (p3 - p1) / (t1 + t2) + (p3 - p2) / t2) * t1
        out.append((p1, p1 + m1 / 3, p2 - m2 / 3, p2))
    return out


def tube(points, radius, material, name=None, closed=False):
    """Round rod along a smooth curve through the points (three's CatmullRomCurve3 + TubeGeometry)."""
    if len(points) == 2:
        m = _fitted(material, rotation=270) if material is not None and material.pbr.texture_repeat else material
        return rod(points[0], points[1], radius, m, name)
    beziers = catmull_rom(points, closed)
    wire = bd.Wire([bd.Bezier(*(cad_pt(*p) for p in b)) for b in beziers])
    faceted = False
    try:
        ring = bd.Plane(wire @ 0, z_dir=wire % 0) * bd.Face(bd.Wire.make_circle(1000 * radius))
        s = _solid(bd.Solid.sweep(ring, path=wire, transition=bd.Transition.TRANSFORMED))
    except Exception:  # a bend tighter than the radius: straight pieces
        s = _faceted_tube(beziers, radius, closed)
        faceted = True
    if material is None or not material.pbr.texture_repeat:
        return mesh(s, material, name)
    ru, rv = material.pbr.texture_repeat
    if faceted:
        P, rings = _faceted_rings(beziers, radius, closed)
        sides = len(rings[0])
        lens = np.linalg.norm(np.diff(P, axis=0), axis=1)
        shares = lens / lens.sum()
        mid_P = (P[:-1] + P[1:]) / 2
        vmap = {}
        for k, ring in enumerate(rings):
            for q in ring:
                vmap.setdefault((round(float(q[0]), 1), round(float(q[1]), 1), round(float(q[2]), 1)), set()).add(k)
        by = {}
        for f in s.faces():
            if len(f.edges()) != 4:
                continue
            counts = {}
            for vt in f.vertices():
                for k in vmap.get((round(vt.X, 1), round(vt.Y, 1), round(vt.Z, 1)), ()):
                    counts[k] = counts.get(k, 0) + 1
            hit = [k for k in counts if counts[k] >= 2 and counts.get(k + 1, 0) >= 2]
            i = hit[0] if hit else int(np.argmin(np.linalg.norm(mid_P - np.array(tuple(f.center())), axis=1)))
            by.setdefault((_sig3(ru * shares[i]), _sig3(rv / sides)), []).append(f)
        s = mesh(s, _fitted(material), name)
        _paint_fitted(s, material, by, rotation=270)
        return s
    fs = [f for f in s.faces() if f.geom_type != bd.GeomType.PLANE]
    if len(fs) == 1:
        return mesh(s, _fitted(material, (ru, rv), 270), name)
    A = sum(f.area for f in fs)
    by = {}
    for f in fs:
        by.setdefault((_sig3(ru * f.area / A), _sig3(rv)), []).append(f)
    s = mesh(s, _fitted(material), name)
    _paint_fitted(s, material, by, rotation=270)
    return s


def _faceted_rings(beziers, radius, closed, steps=6, sides=12):
    t = np.linspace(0, 1, steps + 1)[:-1, None]
    P = np.vstack([(1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d for a, b, c, d in beziers] + [beziers[-1][3][None]])
    P = np.array([tuple(cad_pt(*p)) for p in P])
    T = np.gradient(P, axis=0)
    if closed:
        T[0] = T[-1] = P[1] - P[-2]
    T /= np.linalg.norm(T, axis=1)[:, None]
    x = np.cross(T[0], (0, 0, 1) if abs(T[0][2]) < 0.9 else (1, 0, 0))
    a = np.arange(sides)[:, None] * 2 * math.pi / sides
    rings = []
    for p, d in zip(P, T):
        x = x - d * (x @ d)
        x /= np.linalg.norm(x)
        rings.append(p + 1000 * radius * (np.cos(a) * x + np.sin(a) * np.cross(d, x)))
    return P, rings


def _faceted_tube(beziers, radius, closed, steps=6, sides=12):
    _, rings = _faceted_rings(beziers, radius, closed, steps=steps, sides=sides)
    wires = [bd.Wire.make_polygon([bd.Vector(*q) for q in ring]) for ring in rings]
    return bd.Solid.make_loft(wires, ruled=True)


def rod(a, b, radius, material, name=None, radius_b=None):
    """Cylinder (or cone) from point a to point b."""
    p, q = cad_pt(*a), cad_pt(*b)
    h, r0, r1 = (q - p).length, 1000 * radius, 1000 * (radius if radius_b is None else radius_b)
    s = bd.Solid.make_cylinder(r0, h) if r0 == r1 else bd.Solid.make_cone(r0, r1, h)
    return mesh(s, material, name).moved(bd.Plane(p, z_dir=q - p).location)


def cylinder(radius, height, center, material, segments=24, radius_bottom=None, name=None):
    """Upright cylinder; radius is the top radius. Up to 8 segments it is a prism (hexagon heads and the like)."""
    r1, h = 1000 * radius, 1000 * height
    r0 = r1 if radius_bottom is None else 1000 * radius_bottom
    if segments <= 8:
        turns = [2 * math.pi * i / segments for i in range(segments)]
        s = bd.Solid.make_loft([bd.Wire.make_polygon([(r * math.cos(a), r * math.sin(a), z) for a in turns]) for r, z in ((r0, 0), (r1, h))], ruled=True)
    else:
        s = bd.Solid.make_cylinder(r0, h) if abs(r0 - r1) < 1e-6 else bd.Solid.make_cone(r0, r1, h)
    s = mesh(bd.Pos(0, 0, -h / 2) * bd.Rot(0, 0, -90) * s, _fitted(material), name)  # three starts a turn at +z
    if material is not None and material.pbr.texture_repeat:
        ru, rv = material.pbr.texture_repeat
        by = {}
        if segments <= 8:
            side = [f for f in s.faces() if abs(f.normal_at().Z) < 0.999]
            by[((_sig3(ru / segments), _sig3(rv)), 0)] = side
        else:
            for f in s.faces():
                if f.geom_type == bd.GeomType.PLANE:
                    continue
                u_sign, rot = _revolved_uv(f, r1 - r0, h)
                if u_sign != 1 or rot != 0:
                    by.setdefault(((_sig3(u_sign * ru), _sig3(rv)), rot), []).append(f)
        _paint_fitted(s, material, by)
    return s.moved(location(center))


def sphere(radius, center, material, scale=(1, 1, 1), name=None):
    s = bd.Solid.make_sphere(1000 * radius, bd.Plane((0, 0, 0), x_dir=(-1, 0, 0), z_dir=(0, 0, 1)), angle1=-90, angle2=90, angle3=360)  # a picture starts at -x, as in three.js
    if tuple(scale) != (1, 1, 1):
        s = bd.scale(s, by=(scale[0], scale[2], scale[1])).solid()
    return mesh(s, _fitted(material), name).moved(location(center))


def pillow(size, material, name=None):
    """
    Pillow: an ellipsoid whose round footprint is stretched onto a square,
    so it's puffy in the middle with pinched corners. size = [w, h, thickness]; it stands in the room's xy plane.
    """
    a = np.linspace(-math.pi / 2, math.pi / 2, 17)
    X, Y = np.meshgrid(np.sin(a), np.sin(a), indexing="ij")
    Z = np.outer(np.cos(a), np.cos(a))
    Z[[0, -1], :] = Z[:, [0, -1]] = 0
    # thinner toward the seams; sides pulled in so the corners poke out
    K = np.minimum(*np.meshgrid(np.cos(a), np.cos(a), indexing="ij")) * 0.7 + 0.3
    bulge = 1 + 0.04 * (1 - Z * Z)
    px = X * (1 - 0.07 * (1 - Y * Y)) * bulge * size[0] * 500
    py = Y * (1 - 0.07 * (1 - X * X)) * bulge * size[1] * 500
    pz = Z * size[2] * K * 500
    half = lambda sign: bd.Face.make_surface_from_array_of_points(
        [[bd.Vector(px[i, j], -sign * pz[i, j], py[i, j]) for j in range(17)] for i in range(17)], min_deg=3, max_deg=3)
    return mesh(_outward(bd.Solid(bd.Shell([half(1), half(-1)]))), material, name)
