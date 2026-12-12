"""
The navy Persian rug under the desk (8x10 ft: 2.44 x 3.05 m, x -0.07..2.37, z -1.745..1.305).
Texture: `rug-diff.jpg` is rectified from the photos with the capture poses (see the HD report): the NW corner from photo 30, the west
border strip from photo 29 (white-balanced against the white-lit north border in photo 12, mirrored along each edge), and the field
quilted from the clean, white-lit field patches in photo 12. `rug-nor.jpg`: pile tufts + knot relief of the pattern.
Geometry: a 9 mm pile slab whose top rolls down into a serged, bound edge (navy binding cord).
"""
import math

import numpy as np

from packages.room_runtime_cad import materials as rm

from ._hd_gear_util import tex
from ._lounge_geo import Batch, _close, _rows_face, cyl, mat4

W, D, CX, CZ, T = 2.44, 3.05, 1.15, -0.22, 0.009


def _top(x, z):
    e = max(0.0, min(W / 2 - abs(x), D / 2 - abs(z)))  # distance to the edge
    roll = math.sqrt(max(0.0, 1 - (1 - e / 0.015) ** 2)) if e < 0.015 else 1.0
    # the rug is thin and slightly wavy (it's been walked on + a chair rolls over it)
    wave = 0.0012 * math.sin(x * 5.1 + 0.7) * math.sin(z * 3.7 + 1.9) + 0.0008 * math.sin(x * 11 + z * 7)
    return T * (0.35 + 0.65 * roll) + wave * roll


def build(_ctx):
    pile = rm.pbr("rug-pile", map=tex("rug-diff.jpg"), color="#9a9aa0",  # the photo texture carries the capture's exposure; the pile reads darker in the room
                  normal_map=tex("rug-nor.jpg"), normal_scale=0.9, roughness=0.97, sheen=0.35, sheen_roughness=0.8, sheen_color="#3c4260",
                  specular_intensity=0.25, fit=True)  # wool pile: no grazing-angle gloss haze
    binding = rm.pbr("rug-binding", color="#1d2233", roughness=0.85, sheen=0.4, sheen_roughness=0.6, sheen_color="#6b7390")

    # top: a grid whose outer 1.5 cm rolls down to the binding (UV = the whole rug)
    nx, nz = 60, 76
    xs, zs = np.linspace(-W / 2, W / 2, nx + 1), np.linspace(D / 2, -D / 2, nz + 1)
    top = _rows_face(np.array([[(x, _top(x, z), z) for x in xs] for z in zs]))
    base = -_rows_face(np.array([[(x, 0, z) for x in (-W / 2, W / 2)] for z in (D / 2, -D / 2)]))
    slab, edge = _close(top, base, W * D * T * 0.99e9)

    b = Batch("rug")
    b.add(slab, pile, name="rug-pile")
    # bound edge: a flat navy cord all the way around (the serging)
    r = 0.0048
    ring = [(-W / 2, -D / 2), (W / 2, -D / 2), (W / 2, D / 2), (-W / 2, D / 2)]
    for k in range(4):
        (ax, az), (bx, bz) = ring[k], ring[(k + 1) % 4]
        length = math.hypot(bx - ax, bz - az)
        b.add(cyl(r, r, length + 2 * r, 24), binding, mat4(((ax + bx) / 2, r * 0.95, (az + bz) / 2), (0, math.pi / 2 * (k % 2), math.pi / 2), (1, 1, 0.9), "YZX"),
              name="rug-binding")
    return b.done((CX, 0.0005, CZ))
