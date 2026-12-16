"""Run: python3 packages/room_runtime_cad/test_helpers.py (PYTHONPATH = repository root; needs build123d and cad)."""
import json
import math
import struct
import tempfile

import build123d as bd
import numpy as np
import threejs_materials  # noqa: F401  (must be loaded before the first material)

from packages.room_runtime_cad.helpers import arc, basis, box, cad_dir, cad_pt, catmull_rom, cushion, cylinder, group, lathe, location, look_at, pillow, sphere, sweep, tube
from packages.room_runtime_cad.materials import image_tex, materials, mulberry32, pbr
from packages.room_runtime_cad.walls import Opening, WallDef, build_wall, wall_point, wall_shadows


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


def _export_glb(shape, name="test"):
    from cad.engine import document, export

    tree = document.collect(shape, name)
    for part in tree.parts:
        part.shape = document.direct(part.shape)
        part.key = document.geometry_key(part.shape)
    document.merge(tree)
    doc = document.to_xcaf(tree)
    src = export.Source.built(doc, tree, None)
    with tempfile.NamedTemporaryFile(suffix=".glb") as f:
        export.translate(src, "glb", f.name)
        data = open(f.name, "rb").read()
    jlen, _ = struct.unpack_from("<II", data, 12)
    gltf = json.loads(data[20:20 + jlen])
    blen, _ = struct.unpack_from("<II", data, 20 + jlen)
    return gltf, data[28 + jlen:28 + jlen + blen]


def _accessor(gltf, blob, index):
    acc = gltf["accessors"][index]
    bv = gltf["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    dtype = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[acc["componentType"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
    arr = np.frombuffer(blob, dtype=dtype, count=acc["count"] * width, offset=off)
    return arr.reshape(acc["count"], width) if width > 1 else arr


def _prim_scale(gltf, prim):
    mat = gltf["materials"][prim["material"]]
    tex = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture", {})
    return tex.get("extensions", {}).get("KHR_texture_transform", {}).get("scale")


def _nodes_by_name(gltf):
    return {n["name"]: n for n in gltf.get("nodes", []) if "name" in n}


def _world_mats(gltf):
    def local(nd):
        if "matrix" in nd:
            return np.array(nd["matrix"], float).reshape(4, 4).T
        M = np.eye(4)
        t = nd.get("translation", [0, 0, 0])
        x, y, z, w = nd.get("rotation", [0, 0, 0, 1])
        s = nd.get("scale", [1, 1, 1])
        R = np.array([
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ])
        M[:3, :3] = R * np.array(s)
        M[:3, 3] = t
        return M

    out = []

    def walk(i, M):
        nd = gltf["nodes"][i]
        W = M @ local(nd)
        if "mesh" in nd:
            out.append((nd.get("name"), nd["mesh"], W))
        for ch in nd.get("children", []):
            walk(ch, W)

    for root in gltf["scenes"][gltf.get("scene", 0)]["nodes"]:
        walk(root, np.eye(4))
    return out


def _sample_curve(points, steps=40):
    if len(points) == 2:
        a, b = np.array(points[0], float), np.array(points[1], float)
        t = np.linspace(0, 1, steps)[:, None]
        return (1 - t) * a + t * b
    pts = []
    for a, b, c, d in catmull_rom(points):
        for t in np.linspace(0, 1, steps):
            pts.append((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d)
    return np.array(pts, float)


def _uv_rates(P, T, idx, kind, center=(0, 0, 0), cl=None):
    """Area-weighted median signed du, dv per metre along and around on side triangles."""
    tri = idx.reshape(-1, 3)
    p0, p1, p2 = P[tri[:, 0]], P[tri[:, 1]], P[tri[:, 2]]
    E1, E2 = p1 - p0, p2 - p0
    n = np.cross(E1, E2)
    area = np.linalg.norm(n, axis=1) / 2
    ok = area > 1e-12
    n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
    c = (p0 + p1 + p2) / 3
    dT1, dT2 = T[tri[:, 1]] - T[tri[:, 0]], T[tri[:, 2]] - T[tri[:, 0]]
    if kind == "tube":
        j = np.argmin(((c[:, None, :] - cl[None, :, :]) ** 2).sum(-1), axis=1)
        t = cl[np.minimum(j + 1, len(cl) - 1)] - cl[np.maximum(j - 1, 0)]
        along = t / np.maximum(np.linalg.norm(t, axis=1), 1e-30)[:, None]
        around = np.cross(n, along)
        around /= np.maximum(np.linalg.norm(around, axis=1), 1e-30)[:, None]
        cap = np.abs((n * along).sum(axis=1)) > 0.9
    else:
        r = c - np.array(center, float)
        r[:, 1] = 0
        around = np.cross([0, 1, 0], r)
        around /= np.maximum(np.linalg.norm(around, axis=1), 1e-30)[:, None]
        along = np.cross(n, around)
        cap = np.abs(n[:, 1]) > 0.98 if kind != "sphere" else np.zeros(len(c), bool)

    def rate(d):
        out = np.zeros((len(d), 2))
        for i in np.nonzero(ok)[0]:
            ab = np.linalg.lstsq(np.stack([E1[i], E2[i]], 1), d[i], rcond=None)[0]
            out[i] = ab[0] * dT1[i] + ab[1] * dT2[i]
        return out

    ra, rr = rate(along), rate(around)
    m = ~cap & ok
    w = area[m]

    def wmed(x):
        o = np.argsort(x)
        cw = np.cumsum(w[o])
        return float(x[o][np.searchsorted(cw, 0.5 * cw[-1])])

    return wmed(ra[m, 0]), wmed(ra[m, 1]), wmed(rr[m, 0]), wmed(rr[m, 1])


def _glb_uv_rates(shape, kind, cl=None):
    gltf, blob = _export_glb(shape, "uv")
    Ps, Ts, Is, off = [], [], [], 0
    prims = 0
    for _, mi, W in _world_mats(gltf):
        for pr in gltf["meshes"][mi]["primitives"]:
            prims += 1
            P = _accessor(gltf, blob, pr["attributes"]["POSITION"]).astype(float)
            P = (np.c_[P, np.ones(len(P))] @ W.T)[:, :3]
            tx = gltf["materials"][pr["material"]].get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("extensions", {}).get("KHR_texture_transform", {})
            rot = tx.get("rotation", 0.0)
            sx, sy = tx.get("scale", [1.0, 1.0])
            c, s = math.cos(rot), math.sin(rot)
            uv0 = _accessor(gltf, blob, pr["attributes"]["TEXCOORD_0"]).astype(float)
            T = np.c_[sx * (c * uv0[:, 0] + s * uv0[:, 1]), sy * (-s * uv0[:, 0] + c * uv0[:, 1])]
            Ps.append(P)
            Ts.append(T)
            Is.append(_accessor(gltf, blob, pr["indices"]).astype(int) + off)
            off += len(P)
    P, T, I = np.vstack(Ps), np.vstack(Ts), np.concatenate(Is)
    if (P.max(0) - P.min(0)).max() > 50:
        P = P / 1000
    center = ((P.max(0)[0] + P.min(0)[0]) / 2, 0.0, (P.max(0)[2] + P.min(0)[2]) / 2)
    if kind == "tube":
        alt = np.array([[x, -z, y] for x, y, z in cl])
        dist = lambda L: np.mean(np.min(((P[::max(1, len(P) // 200), None] - L[None]) ** 2).sum(-1), 1))
        cl = cl if dist(cl) <= dist(alt) else alt
    return _uv_rates(P, T, I, kind, center=center, cl=cl), prims, gltf, blob


def _three_lathe_rates(points, repeat, segments=32, sub=16):
    """Exact Three.js LatheGeometry(points, segments) formula: u = turn, v = j / (n - 1)."""
    ru, rv = repeat
    n = len(points)
    prof = []
    for j in range(n - 1):
        (r0, y0), (r1, y1) = points[j], points[j + 1]
        for s in range(sub if j < n - 2 else sub + 1):
            t = s / sub
            prof.append((r0 + (r1 - r0) * t, y0 + (y1 - y0) * t, (j + t) / (n - 1)))
    m = len(prof)
    P, T, idx = [], [], []
    for i in range(segments + 1):
        u = i / segments
        phi = u * 2 * math.pi
        for r, y, v in prof:
            P.append((r * math.sin(phi), y, r * math.cos(phi)))
            T.append((u * ru, v * rv))
    flip_n = math.dist(points[0], points[-1]) >= 1e-4 and points[-1][1] < points[0][1]
    for i in range(segments):
        for j in range(m - 1):
            a, b = i * m + j, (i + 1) * m + j
            idx.extend((a, a + 1, b, b, a + 1, b + 1) if flip_n else (a, b, a + 1, b, b + 1, a + 1))
    return _uv_rates(np.array(P, float), np.array(T, float), np.array(idx, int), "lathe")


def _three_sphere_rates(radius, scale, repeat, ws=24, hs=16):
    """Exact Three.js SphereGeometry(radius, ws, hs).scale(*scale) formula."""
    ru, rv = repeat
    P, T, idx = [], [], []
    for j in range(hs + 1):
        v = 1 - j / hs
        th = j / hs * math.pi
        for i in range(ws + 1):
            u = i / ws
            ph = u * 2 * math.pi
            P.append((-radius * math.cos(ph) * math.sin(th) * scale[0], radius * math.cos(th) * scale[1], radius * math.sin(ph) * math.sin(th) * scale[2]))
            T.append((u * ru, v * rv))
    row = ws + 1
    for j in range(hs):
        for i in range(ws):
            a, b = j * row + i, (j + 1) * row + i
            idx.extend((a, b, a + 1, b, b + 1, a + 1))
    return _uv_rates(np.array(P, float), np.array(T, float), np.array(idx, int), "sphere")


def test_round_parts_uv():
    """Round parts match Three.js repeats per metre along and around (within 10 %) and along axis; box/cushion/pillow keep metric."""
    import packages.room_runtime_cad.helpers as H

    ru, rv = 2.0, 3.0
    tex = image_tex(np.full((16, 16, 3), 128, dtype=np.uint8), repeat=(ru, rv), jpeg=False)
    mat = pbr("stripe", map=tex, fit=False)
    mat_fit = pbr("stripe-fit", map=tex, fit=True)

    bad = []

    def check(label, rates, want_axis, want_along, want_around):
        au, av, rru, rrv = rates
        along_rate, other_along = (au, av) if want_axis == "u" else (av, au)
        around_rate, other_around = (rrv, rru) if want_axis == "u" else (rru, rrv)
        want_along_glb = want_along if want_axis == "u" else -want_along
        want_around_glb = -want_around if want_axis == "u" else want_around
        if not (abs(along_rate) > abs(other_along) * 2):
            bad.append(f"{label}: expected along={want_axis}, got au={au:+.2f} av={av:+.2f}")
            return
        if not (abs(around_rate) > abs(other_around) * 2):
            bad.append(f"{label}: expected around={'v' if want_axis == 'u' else 'u'}, got ru={rru:+.2f} rv={rrv:+.2f}")
            return
        if along_rate * want_along_glb <= 0:
            bad.append(f"{label}: along={want_axis} sign {along_rate:+.2f} vs want {want_along_glb:+.2f}")
        elif abs(along_rate - want_along_glb) / abs(want_along_glb) > 0.10:
            err_a = abs(along_rate - want_along_glb) / abs(want_along_glb)
            bad.append(f"{label}: along={want_axis} {along_rate:+.2f} vs want {want_along_glb:+.2f} ({err_a:.1%} off)")
        if around_rate * want_around_glb <= 0:
            bad.append(f"{label}: around sign {around_rate:+.2f} vs want {want_around_glb:+.2f}")
        elif abs(around_rate - want_around_glb) / abs(want_around_glb) > 0.10:
            err_r = abs(around_rate - want_around_glb) / abs(want_around_glb)
            bad.append(f"{label}: around {around_rate:+.2f} vs want {want_around_glb:+.2f} ({err_r:.1%} off)")

    # 1. Lathe: 2, 3, 8 points; narrow/wide top; top-to-bottom; with wall (2 and 3 pts); closed rings (square and curved); fit=True
    vase8 = [(0.05, 0), (0.12, 0.05), (0.15, 0.15), (0.13, 0.25), (0.08, 0.32), (0.06, 0.38), (0.07, 0.42), (0.075, 0.45)]
    lathe_cases = [
        ("lathe-2", [(0.15, 0), (0.12, 0.3)], None, mat, 2),
        ("lathe-narrow-top", [(0.2, 0), (0.1, 0.3)], None, mat, 2),
        ("lathe-wide-top", [(0.1, 0), (0.2, 0.3)], None, mat, 1),
        ("lathe-top-down-narrow", [(0.1, 0.3), (0.2, 0)], None, mat, 2),
        ("lathe-top-down-wide", [(0.2, 0.3), (0.1, 0)], None, mat, 2),
        ("lathe-top-down-straight", [(0.1, 0.3), (0.1, 0)], None, mat, 2),
        ("lathe-top-down-soft", [(0.14, 0.4), (0.15, 0.2), (0.1, 0)], None, mat, 2),
        ("lathe-3-sharp", [(0.1, 0), (0.2, 0.2), (0.15, 0.4)], None, mat, 3),
        ("lathe-3-soft", [(0.1, 0), (0.15, 0.2), (0.14, 0.4)], None, mat, 2),
        ("lathe-8", vase8, None, mat, 2),
        ("lathe-8-fit", vase8, None, mat_fit, 2),
        ("lathe-wall-2", [(0.2, 0), (0.12, 0.25)], 0.005, mat, 2),
        ("lathe-wall-3", [(0.2, 0), (0.18, 0.15), (0.12, 0.3)], 0.005, mat, 3),
        ("lathe-ring-box", [(0.1, 0), (0.2, 0), (0.2, 0.2), (0.1, 0.2), (0.1, 0)], None, mat, 2),
        ("lathe-ring-arc", arc(0.2, 0.2, 0.05, 0, 2 * math.pi, steps=12), None, mat, 2),
    ]
    for label, pts, wall, m, want_prims in lathe_cases:
        _, want_a, want_r, _ = _three_lathe_rates(pts, (ru, rv))
        got, prims, _, _ = _glb_uv_rates(lathe(pts, m, label, wall=wall), "lathe")
        check(label, got, "v", want_a, want_r)
        if prims != want_prims:
            bad.append(f"{label}: expected {want_prims} primitive(s), got {prims}")

    # 2. Tube: 2, 3, 5, 8 points, faceted fallback, fit=True
    pts3 = [(0, 0, 0), (0.5, 0.2, 0), (1, 0, 0)]
    pts5 = [(0, 0, 0), (0.3, 0.2, 0.1), (0.6, 0.1, 0.3), (0.9, 0.3, 0.2), (1.2, 0, 0)]
    pts8 = [(0, 0, 0), (0.2, 0.1, 0), (0.4, 0, 0.1), (0.6, 0.15, 0.1), (0.8, 0, 0), (1, 0.1, -0.1), (1.2, 0, 0), (1.4, 0.1, 0)]
    tube_cases = [
        ("tube-2", [(0, 0, 0), (0, 0.5, 0)], 0.05, mat, False, 1),
        ("tube-2-tilted", [(0, 0, 0), (0.6, 0.2, 0.1)], 0.02, mat, False, 1),
        ("tube-3", pts3, 0.03, mat, False, 2),
        ("tube-3-fit", pts3, 0.03, mat_fit, False, 2),
        ("tube-5", pts5, 0.02, mat, False, None),
        ("tube-8", pts8, 0.015, mat, False, None),
        ("tube-faceted", pts5, 0.02, mat, True, None),
    ]
    for label, pts, radius, m, force_faceted, want_prims in tube_cases:
        cl = _sample_curve(pts, steps=80)
        length = float(np.linalg.norm(np.diff(cl, axis=0), axis=1).sum())
        want_a = ru / length
        want_r = rv / (2 * math.pi * radius)
        sw = H.bd.Solid.sweep
        if force_faceted:
            H.bd.Solid.sweep = lambda *a, **k: (_ for _ in ()).throw(ValueError("forced"))
        try:
            s = tube(pts, radius, m, label)
        finally:
            H.bd.Solid.sweep = sw
        got, prims, _, _ = _glb_uv_rates(s, "tube", cl=cl)
        check(label, got, "u", want_a, want_r)
        if want_prims is not None and prims != want_prims:
            bad.append(f"{label}: expected {want_prims} primitive(s), got {prims}")
        if force_faceted and prims > 25:
            bad.append(f"{label}: expected ring quads to share variants (<=25 prims), got {prims}")

    # 3. Cylinder & cone: 6, 8, 24 segments, fit=True; narrow and wide top cones; caps stay 0..1
    for label, rt, rb, seg, m, want_prims in (
        ("cyl-6", 0.2, None, 6, mat, 2),
        ("cyl-8", 0.2, None, 8, mat, 2),
        ("cyl-8-fit", 0.2, None, 8, mat_fit, 2),
        ("cyl-24", 0.2, None, 24, mat, 1),
        ("cyl-24-fit", 0.2, None, 24, mat_fit, 1),
        ("cone-narrow-top", 0.1, 0.2, 24, mat, 2),
        ("cone-wide-top", 0.2, 0.1, 24, mat, 1),
        ("cone-8-narrow-top", 0.1, 0.2, 8, mat, 2),
    ):
        h = 0.5
        r0 = rt if rb is None else rb
        r_med = math.sqrt((rt * rt + r0 * r0) / 2)
        want_a = rv / math.hypot(h, rt - r0)
        want_r = ru / (2 * math.pi * r_med) if seg > 8 else ru / (seg * 2 * r_med * math.sin(math.pi / seg))
        got, prims, gltf, blob = _glb_uv_rates(cylinder(rt, h, (0, 0, 0), m, segments=seg, radius_bottom=rb, name=label), "cylinder")
        check(label, got, "v", want_a, want_r)
        if prims != want_prims:
            bad.append(f"{label}: expected {want_prims} primitive(s), got {prims}")
        # caps stay 0..1 with full repeat [ru, rv]
        cap_checked = 0
        for _, mi, _ in _world_mats(gltf):
            for pr in gltf["meshes"][mi]["primitives"]:
                nor = _accessor(gltf, blob, pr["attributes"]["NORMAL"])
                uv = _accessor(gltf, blob, pr["attributes"]["TEXCOORD_0"])
                tris = _accessor(gltf, blob, pr["indices"]).reshape(-1, 3)
                nz = nor[tris][:, :, 2].mean(axis=1)
                for mask in (nz > 0.9, nz < -0.9):
                    if mask.any():
                        verts = np.unique(tris[mask])
                        near(uv[verts].min(axis=0), (0.0, 0.0), 1e-4)
                        near(uv[verts].max(axis=0), (1.0, 1.0), 1e-4)
                        if _prim_scale(gltf, pr) != [ru, rv]:
                            bad.append(f"{label} cap scale: {_prim_scale(gltf, pr)}")
                        cap_checked += 1
        if cap_checked != 2:
            bad.append(f"{label}: expected 2 caps, found {cap_checked}")

    # 4. Sphere: plain and scaled
    for label, sc in (("sphere", (1, 1, 1)), ("sphere-scaled", (1, 1.5, 0.8))):
        _, want_a, want_r, _ = _three_sphere_rates(0.2, sc, (ru, rv))
        got, prims, _, _ = _glb_uv_rates(sphere(0.2, (0, 0, 0), mat, scale=sc, name=label), "sphere")
        check(label, got, "v", want_a, want_r)
        if prims != 1:
            bad.append(f"{label}: expected 1 primitive, got {prims}")

    assert not bad, "\n".join(bad)

    # 5. Shared material was not mutated: box keeps metric UVs, cushion & pillow keep _metric variants
    assert not mat.pbr.normalize_uvs
    asm = group("metric-test", [
        box((0.5, 0.5, 0.5), (0, 0, 0), mat, name="bx"),
        cushion((0.4, 0.4, 0.4), (1, 0, 0), 0.05, mat, name="cush"),
        pillow((0.4, 0.4, 0.15), mat, name="pil"),
    ])
    gltf, blob = _export_glb(asm, "metric-test")
    nodes = _nodes_by_name(gltf)
    bx_prim = gltf["meshes"][nodes["bx"]["mesh"]]["primitives"][0]
    bx_uv = _accessor(gltf, blob, bx_prim["attributes"]["TEXCOORD_0"])
    near(bx_uv.max(axis=0) - bx_uv.min(axis=0), (0.5, 0.5), 1e-4)
    assert _prim_scale(gltf, bx_prim) == [ru, rv]
    for name in ("cush", "pil"):
        scales = [_prim_scale(gltf, p) for p in gltf["meshes"][nodes[name]["mesh"]]["primitives"]]
        assert any(s != [ru, rv] for s in scales), f"{name}: expected _metric variant scale != [2, 3], got {scales}"


def test_kilim_uv():
    """Kilim repeats once per metre (not stretched fit=True across a face)."""
    part = box((0.8, 0.2, 0.6), (0, 0, 0), materials().kilim, "kilim-box")
    gltf, blob = _export_glb(part, "kilim-box")
    prim = gltf["meshes"][0]["primitives"][0]
    scale = _prim_scale(gltf, prim) or [1, 1]
    assert scale == [1, 1], f"kilim scale: expected [1, 1], got {scale}"
    pos = _accessor(gltf, blob, prim["attributes"]["POSITION"])
    nor = _accessor(gltf, blob, prim["attributes"]["NORMAL"])
    uv = _accessor(gltf, blob, prim["attributes"]["TEXCOORD_0"])
    tris = _accessor(gltf, blob, prim["indices"]).reshape(-1, 3)
    top = np.unique(tris[nor[tris][:, :, 2].mean(axis=1) > 0.9])
    span_m = (pos[top].max(axis=0) - pos[top].min(axis=0))[:2] / 1000
    uv_span = uv[top].max(axis=0) - uv[top].min(axis=0)
    near(span_m, (0.8, 0.6), 1e-3)
    near(uv_span, (0.8, 0.6), 1e-3)


def test_window_glass_shadows():
    """Arched window glass has unique GLB node labels and shadow entries [False, True] via wall_shadows()."""
    w1 = WallDef("north", (0, 0, 0), (1, 0, 0), (0, 0, 1), 4, 0.2, [
        Opening("left", "arch", 0.5, 1.5, 0.8, spring=2.2),
        Opening("right", "arch", 2.5, 3.5, 0.8, spring=2.2),
    ], crown=False, ext=(0, 0))
    w2 = WallDef("east", (4, 0, 0), (0, 0, 1), (-1, 0, 0), 4, 0.2, [
        Opening("left", "arch", 0.5, 1.5, 0.8, spring=2.2),
    ], crown=False, ext=(0, 0))
    room = group("room", [build_wall(w1), build_wall(w2), box((0.2, 0.2, 0.2), (1, 0.1, 1), materials().glass, "glass")])
    gltf, _ = _export_glb(room, "room")
    node_names = [n["name"] for n in gltf["nodes"] if "name" in n]
    leaf = lambda s: s.rsplit("/", 1)[-1]
    is_part = lambda node, part: node == part or leaf(node) == part or node.endswith("/" + part)

    shadows = wall_shadows()
    want = {
        "window-north-left-glass": [False, True],
        "window-north-right-glass": [False, True],
        "window-east-left-glass": [False, True],
    }
    for k, v in want.items():
        assert shadows.get(k) == v, f"wall_shadows() missing {k}: {v}; got {shadows}"
        hits = [n for n in node_names if is_part(n, k)]
        assert len(hits) == 1, f"expected 1 GLB node matching {k}, got {hits}"
    assert "wall-north/window-left/window-north-left-glass" in node_names
    assert "wall-north/window-right/window-north-right-glass" in node_names
    assert "wall-east/window-left/window-east-left-glass" in node_names
    # non-window "glass" part is not matched by any entry in wall_shadows()
    assert not any(is_part("glass", k) for k in shadows), f"wall_shadows() matched unrelated 'glass' part: {shadows}"
    # single-wall export also matches every key for that wall
    w1_gltf, _ = _export_glb(build_wall(w1), "wall-north")
    w1_names = [n["name"] for n in w1_gltf["nodes"] if "name" in n]
    assert "window-left/window-north-left-glass" in w1_names
    assert any(is_part(n, "window-north-left-glass") for n in w1_names)


def test_lounge_geo_turned_uv():
    """A turned curved face in _lounge_geo has ru repeats per metre along its picture's x and rv along its y."""
    from demos.office_v2_cad.items._lounge_geo import Batch, rbox

    ru, rv = 2.0, 5.0
    tex = image_tex(np.full((16, 16, 3), 128, dtype=np.uint8), repeat=(ru, rv), jpeg=False)
    mat = pbr("lounge-stripe", map=tex, fit=False)
    b = Batch("turned")
    b.add(rbox(0.8, 0.4, 0.6, 0.12), mat)
    gltf, blob = _export_glb(b.build(), "turned")
    checked = 0
    for _, mi, W in _world_mats(gltf):
        for pr in gltf["meshes"][mi]["primitives"]:
            tx = gltf["materials"][pr["material"]].get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("extensions", {}).get("KHR_texture_transform", {})
            rot = tx.get("rotation", 0.0)
            if abs(rot) < 0.1:
                continue
            sx, sy = tx.get("scale", [1.0, 1.0])
            c, s = math.cos(rot), math.sin(rot)
            P = _accessor(gltf, blob, pr["attributes"]["POSITION"]).astype(float)
            P = (np.c_[P, np.ones(len(P))] @ W.T)[:, :3]
            if (P.max(0) - P.min(0)).max() > 50:
                P = P / 1000
            uv0 = _accessor(gltf, blob, pr["attributes"]["TEXCOORD_0"]).astype(float)
            T = np.c_[sx * (c * uv0[:, 0] + s * uv0[:, 1]), sy * (-s * uv0[:, 0] + c * uv0[:, 1])]
            tri = _accessor(gltf, blob, pr["indices"]).astype(int).reshape(-1, 3)
            p0, p1, p2 = P[tri[:, 0]], P[tri[:, 1]], P[tri[:, 2]]
            E1, E2 = p1 - p0, p2 - p0
            dT1, dT2 = T[tri[:, 1]] - T[tri[:, 0]], T[tri[:, 2]] - T[tri[:, 0]]
            n = np.cross(E1, E2)
            area = np.linalg.norm(n, axis=1) / 2
            n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
            # Per triangle, |grad u| = repeats per metre along picture's x, |grad v| = repeats per metre along picture's y
            gu, gv = [], []
            for i in np.nonzero(area > 1e-10)[0]:
                # orthonormal tangent basis (e1, e2) in the triangle plane
                e1 = E1[i] / np.linalg.norm(E1[i])
                e2 = np.cross(n[i], e1)
                J = np.array([[E1[i] @ e1, E1[i] @ e2], [E2[i] @ e1, E2[i] @ e2]])
                g = np.linalg.solve(J, np.vstack([dT1[i], dT2[i]]))  # 2x2: rows are e1, e2; cols are u, v
                gu.append(float(np.linalg.norm(g[:, 0])))
                gv.append(float(np.linalg.norm(g[:, 1])))
            med_u, med_v = float(np.median(gu)), float(np.median(gv))
            assert abs(med_u - ru) / ru < 0.10, f"turned face x rate {med_u:.2f} vs ru {ru:.2f}"
            assert abs(med_v - rv) / rv < 0.10, f"turned face y rate {med_v:.2f} vs rv {rv:.2f}"
            checked += 1
    assert checked > 0, "no turned face found on rbox"


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
