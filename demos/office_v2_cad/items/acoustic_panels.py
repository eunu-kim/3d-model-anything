import math

import build123d as bd

from demos.office_v2_cad.items._lounge_geo import Batch, extruded, mat4, plywood_plate
from demos.office_v2_cad.parts.types import PartContext
from packages.room_runtime_cad.materials import pbr, tex

# Fabric-wrapped acoustic panels + the grey felt corner bass traps.
#
# Panels: the jacquard is the real fabric - `decor-herringbone_*` was built from photo 80 (a near-frontal
# close-up of the east panel): rectified onto the panel plane with the capture pose, then the herringbone
# lattice (3.49 cm V-pair x 1.47 cm brick step, confirmed on photo 22) median-averaged over 60 repeats into
# one clean motif, tiled 4x10 (14 x 15 cm), plus periodic yarn noise; the normal map raises the light outline
# threads. The fabric wraps round the rounded edges and sides (box-projected UVs keep the pattern running
# over the edge, like photo 49).
# Bass traps: right-triangle felt prisms in the wall/ceiling corner with softened edges (photos 40, 41, 21).

# [wall, u center, v center, width, height, depth, standoff] - positions from the scan + photos (unchanged)
PANELS = [
    (1, 1.997, 1.13, 0.94, 1.26, 0.085, 0),  # north, right of the wing jog (x -1.35...-0.41)
    (5, 1.227, 1.18, 0.96, 1.24, 0.07, 0),  # north-east, behind the lounge chair (x 1.57...2.54)
    (0, 1.203, 1.29, 0.97, 1.26, 0.09, 0),  # east, north of window 1 (z -2.20...-1.23)
    (0, 3.783, 1.295, 0.95, 1.29, 0.09, 0.03),  # east, between the windows (z 0.38...1.35), stands off more (photo 22: 0.94 x 1.28)
    (4, 1.896, 1.305, 0.99, 1.23, 0.085, 0),  # west wall of the south part (z 0.83...1.82)
]


def build(ctx: PartContext):
    # box-projected UVs of upstream are metres: the metric materials of the toolbox do the same
    fabric = pbr("panel-herringbone", color="#58575d", map=tex("office-v2/decor-herringbone_diff.jpg", (1 / 0.1396, 1 / 0.147)),
                 normal_map=tex("office-v2/decor-herringbone_nor.jpg", (1 / 0.1396, 1 / 0.147)), normal_scale=0.7, roughness=0.9,
                 sheen=0.45, sheen_roughness=0.55, sheen_color="#6e6d74", specular_intensity=0.35)
    felt = pbr("bass-trap-felt", color="#727378", map=tex("office-v2/decor-felt_diff.jpg", 3.5), normal_map=tex("office-v2/decor-felt_nor.jpg", 3.5),
               normal_scale=1.1, roughness_map=tex("office-v2/decor-felt_rough.jpg", 3.5), roughness=1,
               sheen=0.6, sheen_roughness=0.7, sheen_color="#8a8c94", specular_intensity=0.3)

    # ------------------------------------------------------------------ panels
    for wall, u, v, w, h, d, off in PANELS:
        b = Batch(f"acoustic-panel-{wall}-{u:.2f}")
        b.rounded(fabric, (w, h, d), 0.009, (0, 0, d / 2))
        # the wrapped fabric pillows a few mm over the rigid core on the face
        lift, t = 0.0025, 0.012  # the toolbox plate wants a thickness near its volume: the lens reaches into the core
        z0 = d - t / 2

        def pillow(p, w=w, h=h, z0=z0):
            if p[2] > z0:
                p[2] += lift * (1 - (p[0] / (w / 2)) ** 2) * (1 - (p[1] / (h / 2)) ** 2)
            return p
        b.add(plywood_plate(w / 2 - 0.009, h / 2 - 0.009, 0.004, t, 32, pillow, z0), fabric)
        ctx.on_wall(wall, b.build(), u, v, off)

    # ------------------------------------------------------------------ bass traps
    # right triangle in the wall/ceiling corner (legs: `down` on the wall, `outward` on the ceiling), 3 mm edge round-over
    def trap(wall, u0, u1, down, outward):
        L, H, r = u1 - u0, ctx.ceiling, 0.006
        b = Batch(f"bass-trap-{wall}")
        tri = bd.Face(bd.Wire.make_polygon([(1000 * x, 0, 1000 * y) for x, y in ((0, H), (0, H - down), (outward, H))], close=True))  # room x/y plane
        # extruded along +z, turned so that its length runs along the wall, centred on u
        b.add(extruded(tri, L, r), felt, mat4((L / 2, 0, 0), (0, -math.pi / 2, 0)))
        ctx.on_wall(wall, b.build(), (u0 + u1) / 2, 0, 0)

    trap(7, 0.0, 0.9, 0.29, 0.26)  # along wall 7 (z 0.61 -> -0.29), end cap at the wing corner (photos 40, 41, 97)
    trap(8, 0.0, 0.56, 0.3, 0.26)  # along wall 8 over the prints (photos 40, 41)
    trap(0, 3.2, 3.52, 0.28, 0.27)  # east wall between window 1 and the beam box (photos 21, 22)
    return None
