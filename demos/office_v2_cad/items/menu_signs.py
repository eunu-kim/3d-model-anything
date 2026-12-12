import math

import numpy as np

from demos.office_v2_cad.items._hd_gear_util import M, Batch, extruded, lathe, physical, planar, rrect, tex
from demos.office_v2_cad.parts.types import PartContext

# The two round red menu boards on wall 4 (x = -0.51) by the rubber plant: "Ham Steak / Pork Chops /
# Hot Hamburg / Logger's Club Sandwich" above, "Northr'n Fried Chick'n / Platter / Snack / Party-Packs" below.
# The painted faces are the real boards: rectified from photos 51 (upper) and 53 (lower) onto the wall
# plane, the ellipse warped to a circle, leaves painted out along the planks (photo 53's lower right
# is hidden behind the plant). Board: 52 cm red-stained plank disc, 3.5 cm thick with a slightly
# rounded rim, hung on a pale dowel through the top and bottom.


def build(ctx: PartContext):
    R, T = 0.26, 0.035
    rim_wood = physical("menu-rim", color="#7a3219", roughness=0.62, clearcoat=0.15, clearcoat_roughness=0.6)
    dowel = physical("menu-dowel", color="#c9a06b", roughness=0.6)
    faces = [physical(f"menu-face-{i}", map=tex(f), roughness=0.55, clearcoat=0.2, clearcoat_roughness=0.5)
             for i, f in enumerate(("decor-menu-hamsteak.jpg", "decor-menu-chicken.jpg"))]
    # rim: lathe profile (flat back, rounded front arris), axis -> +z
    prof = [(0.0, 0), (R - 0.004, 0), (R, 0.004)]
    for k in range(6):
        a = k / 5 * (math.pi / 2)
        prof.append((R - 0.006 + math.cos(a) * 0.006, T - 0.006 + math.sin(a) * 0.006))
    rim = lathe(prof, 72)
    fr = R - 0.005  # the printed face is a disc of this radius
    face = planar(extruded(rrect(2 * fr, 2 * fr, fr), 0.0004), lambda p: np.c_[p[:, 0] / (2 * fr) + 0.5, p[:, 1] / (2 * fr) + 0.5])
    cap = lathe([(0.011 * math.cos(a), 0.011 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 7)], 12)  # upper half sphere
    for i, mat in enumerate(faces):
        b = Batch(f"menu-sign-{i}")
        b.add(rim, rim_wood, M(rx=math.pi / 2), name="rim")
        b.add(face, mat, M(z=T), name="face")
        for s in (-1, 1):
            b.cyl(dowel, 0.011, 0.075, (0, s * (R + 0.03), 0.018), seg=12)
            b.add(cap, dowel, M(0, s * (R + 0.0675), 0.018, rx=math.pi if s < 0 else 0))
        ctx.on_wall(4, b.build(), 3.22 - 2.15, 1.74 if i == 0 else 1.07, 0)
    return None
