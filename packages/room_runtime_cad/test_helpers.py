"""Run: python3 packages/room_runtime_cad/test_helpers.py (PYTHONPATH = repository root; needs build123d and cad)."""
import json
import math
import struct
import tempfile

import build123d as bd
import numpy as np
import threejs_materials  # noqa: F401  (must be loaded before the first material)

from packages.room_runtime_cad.helpers import basis, box, cad_dir, cad_pt, cushion, cylinder, group, lathe, location, look_at, pillow, sphere, sweep, tube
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


def test_round_parts_uv():
    """Round parts (lathe, tube, cylinder + caps, sphere) use 0..1 UVs times repeat; box, cushion fillets and pillow keep metric/_metric."""
    tex = image_tex(np.full((16, 16, 3), 128, dtype=np.uint8), repeat=(2, 3), jpeg=False)
    mat = pbr("stripe", map=tex, fit=False)
    asm = group("round-test", [
        cylinder(0.2, 0.5, (0, 0, 0), mat, name="cyl"),
        sphere(0.2, (1, 0, 0), mat, scale=(1, 1.5, 0.8), name="sph"),
        lathe([(0.1, 0), (0.2, 0.2), (0.15, 0.4)], mat, name="lat"),
        lathe([(0.1, 0), (0.15, 0.2), (0.14, 0.4)], mat, name="lat-soft"),
        tube([(2, 0, 0), (2.5, 0.2, 0), (3, 0, 0)], 0.05, mat, name="tub"),
        tube([(3.5, 0, 0), (3.5, 0.5, 0)], 0.05, mat, name="tub2"),
        box((0.5, 0.5, 0.5), (4.5, 0, 0), mat, name="bx"),
        cushion((0.4, 0.4, 0.4), (5.5, 0, 0), 0.05, mat, name="cush"),
        pillow((0.4, 0.4, 0.15), mat, name="pil"),
    ])
    gltf, blob = _export_glb(asm, "round-test")
    nodes = _nodes_by_name(gltf)

    for name in ("cyl", "sph", "lat", "lat-soft", "tub", "tub2"):
        prims = gltf["meshes"][nodes[name]["mesh"]]["primitives"]
        assert len(prims) == 1, f"{name}: expected 1 primitive (no _metric face variants), got {len(prims)}"
        scale = _prim_scale(gltf, prims[0])
        assert scale == [2, 3], f"{name}: expected KHR_texture_transform scale [2, 3], got {scale}"
        uv = _accessor(gltf, blob, prims[0]["attributes"]["TEXCOORD_0"])
        idx = _accessor(gltf, blob, prims[0]["indices"])
        u = uv[idx]
        near(u.min(axis=0), (0.0, 0.0), 1e-4)
        near(u.max(axis=0), (1.0, 1.0), 1e-4)

    # cylinder: verify side, top cap, and bottom cap each span 0..1 separately
    cyl_prim = gltf["meshes"][nodes["cyl"]["mesh"]]["primitives"][0]
    pos = _accessor(gltf, blob, cyl_prim["attributes"]["POSITION"])
    nor = _accessor(gltf, blob, cyl_prim["attributes"]["NORMAL"])
    uv = _accessor(gltf, blob, cyl_prim["attributes"]["TEXCOORD_0"])
    tris = _accessor(gltf, blob, cyl_prim["indices"]).reshape(-1, 3)
    nz = nor[tris][:, :, 2].mean(axis=1)
    for region, mask in (("side", np.abs(nz) < 0.5), ("top_cap", nz > 0.9), ("bot_cap", nz < -0.9)):
        verts = np.unique(tris[mask])
        assert len(verts) > 0, f"cyl {region} has no triangles"
        near(uv[verts].min(axis=0), (0.0, 0.0), 1e-4)
        near(uv[verts].max(axis=0), (1.0, 1.0), 1e-4)
    near(((pos[:, 2].max() - pos[:, 2].min()) / 1000,), (0.5,), 1e-3)

    # shared material was not mutated: box keeps metric UVs (0.5 m span), cushion & pillow keep _metric variants
    assert not mat.pbr.normalize_uvs
    bx_prim = gltf["meshes"][nodes["bx"]["mesh"]]["primitives"][0]
    bx_uv = _accessor(gltf, blob, bx_prim["attributes"]["TEXCOORD_0"])
    near(bx_uv.max(axis=0) - bx_uv.min(axis=0), (0.5, 0.5), 1e-4)
    assert _prim_scale(gltf, bx_prim) == [2, 3]
    for name in ("cush", "pil"):
        scales = [_prim_scale(gltf, p) for p in gltf["meshes"][nodes[name]["mesh"]]["primitives"]]
        assert any(s != [2, 3] for s in scales), f"{name}: expected _metric variant scale != [2, 3], got {scales}"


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


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
