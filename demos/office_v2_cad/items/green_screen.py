"""
Green screen: a chroma-green muslin backdrop still sleeved on its crossbar, the bar leaning from the printer bench down to the floor
by the north wall; both flaps hang to the floor, fold and pool, and the tail heaps on the floor past the bar's foot. The drape is a cloth
simulation baked into models/office-v2/green-screen/cloth.bin: a mesh, so it goes to the room as a GLB of its own, written beside room.glb.
The bar's ridge follows the scan mesh's green vertices.
"""
import json
from pathlib import Path

import numpy as np

from packages.room_runtime_cad.materials import WEB_ASSETS, pbr

from ._lounge_geo import Batch, lathe
from .lounge import aim, unit

CLOTH_GLB = Path(__file__).resolve().parents[1] / "build" / "green-screen-cloth.glb"
TILE = 0.09  # meters of fabric per texture tile


def load_cloth():
    """(positions, uv, triangles), smoothed: the simulation leaves a few-mm zigzag at grid scale that reads as stripes."""
    buf = (WEB_ASSETS / "models/office-v2/green-screen/cloth.bin").read_bytes()
    nu, nv = np.frombuffer(buf, "<i4", 2)
    n = nu * nv
    mask = np.frombuffer(buf, "u1", n, 8).reshape(nu, nv) > 0
    off = 8 + n + -n % 4
    pos = np.frombuffer(buf, "<f4", n * 3, off).reshape(nu, nv, 3).astype(float)
    uv = np.frombuffer(buf, "<f4", n * 2, off + n * 12).reshape(nu, nv, 2)

    def neighbours(a):
        p = np.pad(a, ((1, 1), (1, 1), (0, 0)))
        return p[2:, 1:-1] + p[:-2, 1:-1] + p[1:-1, 2:] + p[1:-1, :-2]

    count = neighbours(mask[..., None].astype(float))
    inner = mask & (count[..., 0] >= 3)  # keep hems and edges
    for k in (0.6, -0.63) * 6:
        mean = neighbours(np.where(mask[..., None], pos, 0)) / np.maximum(count, 1)
        new = pos + (mean - pos) * k
        new[..., 1] = np.maximum(0.004, new[..., 1])
        pos = np.where(inner[..., None], new, pos)

    at = np.where(mask, np.cumsum(mask).reshape(nu, nv) - 1, -1)
    tri = []
    for a, b, c, d in zip(*(g.ravel().tolist() for g in (at[:-1, :-1], at[1:, :-1], at[1:, 1:], at[:-1, 1:]))):
        if min(a, b, d) >= 0:
            tri.append((a, b, d))
        if min(b, c, d) >= 0:
            tri.append((b, c, d))
    return pos[mask], uv[mask], np.array(tri)


def write_cloth(path):
    """The cloth with its muslin as a GLB in metres, room coordinates."""
    pos, uv, tri = load_cloth()
    nor = np.zeros_like(pos)
    face = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    for k in range(3):
        np.add.at(nor, tri[:, k], face)
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    uv = np.column_stack([uv[:, 0] / TILE, 1 - uv[:, 1] / TILE])  # glTF counts v from the top of the picture

    views, blob = [], b""

    def view(data, **more):
        nonlocal blob
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), **more})
        blob += data + b"\0" * (-len(data) % 4)
        return len(views) - 1

    def accessor(a, kind, dtype, code, target, **more):
        return {"bufferView": view(a.astype(dtype).tobytes(), target=target), "componentType": code, "count": a.size if kind == "SCALAR" else len(a), "type": kind, **more}

    p32 = pos.astype("<f4")
    accessors = [
        accessor(p32, "VEC3", "<f4", 5126, 34962, min=p32.min(0).tolist(), max=p32.max(0).tolist()),
        accessor(nor, "VEC3", "<f4", 5126, 34962), accessor(uv, "VEC2", "<f4", 5126, 34962), accessor(tri, "SCALAR", "<u4", 5125, 34963),
    ]
    images = [{"mimeType": "image/jpeg", "bufferView": view((WEB_ASSETS / f"textures/office-v2/wingfloor-muslin_{f}.jpg").read_bytes())} for f in ("diff", "nor", "rough")]

    def linear(color, k=1.0):
        c = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
        return (np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) * k).round(6).tolist()

    doc = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "green-screen-cloth", "mesh": 0}],
        "meshes": [{"name": "green-screen-cloth", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "material": 0}]}],
        "materials": [{
            "name": "green-screen-cloth", "doubleSided": True, "normalTexture": {"index": 1, "scale": 0.25},
            "pbrMetallicRoughness": {"baseColorFactor": [*linear("#086628"), 1], "baseColorTexture": {"index": 0}, "metallicFactor": 0, "roughnessFactor": 0.82,
                                     "metallicRoughnessTexture": {"index": 2}},
            "extensions": {"KHR_materials_sheen": {"sheenColorFactor": linear("#3fcf68", 0.25), "sheenRoughnessFactor": 0.45}},
        }],
        "textures": [{"source": i, "sampler": 0} for i in range(3)], "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "images": images, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}], "extensionsUsed": ["KHR_materials_sheen"],
    }
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    u32 = lambda *v: np.array(v, "<u4").tobytes()  # noqa: E731
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(b"glTF" + u32(2, 28 + len(text) + len(blob), len(text)) + b"JSON" + text + u32(len(blob)) + b"BIN\0" + blob)


def build(ctx):
    write_cloth(CLOTH_GLB)
    ctx.add_model({"url": f"/cad-glb/{CLOTH_GLB.name}", "name": "green-screen-cloth", "position": [0, 0, 0], "shadows": False})

    # the crossbar's exposed top end: aluminium tube + white end cap poking out of the sleeve
    b = Batch("green-screen")
    tip = np.array([-2.62, 1.44 - 0.0165, -2.14])
    way = -unit(np.array([-2.49, 1.29 - 0.0165, -2.26]) - tip)
    b.add(lathe([(0, -0.04), (0.0125, -0.04), (0.0125, 0.04), (0, 0.04)], 16), pbr("green-screen-bar", color="#c8ccd1", metalness=1, roughness=0.35), aim(tip, way))
    b.add(lathe([(0, -0.0175), (0.0155, -0.0175), (0.016, 0.0175), (0, 0.0175)], 18), pbr("green-screen-cap", color="#f2f2ef", roughness=0.45), aim(tip + way * 0.05, way))
    return b.build()
