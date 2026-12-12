"""
The workstation in the middle of the main area. Most of it lives in items/: desk, desk_gear, aeron_chair, rug, floor_pile, mac_pro, pheasant.
Here are the power bars under the desk and the boom rod on its back edge.

Measured from the fused scan (mesh probes) and triangulated from the posed photos: desk top 0.825.
"""
from packages.room_runtime_cad.helpers import Parts, box, location, rod
from packages.room_runtime_cad.materials import basic, pbr

# desk slab (room coords)
SLAB = {"x0": 0.245, "x1": 2.07, "back": -0.865, "top": 0.825, "thick": 0.052}  # measured in items/desk


def build(ctx):
    b = Parts()
    frame_black = pbr("frame", color="#1b1b1d", roughness=0.45, metalness=0.5)
    plastic_black = pbr("plasticBlack", color="#161618", roughness=0.55)
    steel = pbr("steel", color="#c2c4c7", roughness=0.28, metalness=1)
    led = basic("led", "#39ff7a")
    top = SLAB["top"]

    # under-desk network switch / power bar with LEDs (photos 23, 25)
    b.add(box((0.48, 0.045, 0.18), (1.64, top - SLAB["thick"] - 0.05, 0.03), plastic_black))
    for i in range(7):
        b.add(box((0.006, 0.006, 0.002), (1.46 + i * 0.05, top - SLAB["thick"] - 0.05, 0.121), led))
    b.add(box((0.4, 0.045, 0.18), (1.7, top - SLAB["thick"] - 0.1, 0.0), plastic_black))

    y = top + 0.004  # things resting on the desk
    # the long NEEWER boom rod lying on the back edge (not part of the monitor mount)
    b.add(rod((1.18, y + 0.02, -0.64), (0.73, y + 0.018, -0.71), 0.013, frame_black))
    b.add(box((0.05, 0.04, 0.05), (0, 0, 0), steel), at=location((0.7, y + 0.02, -0.715), (0, 0.15, 0)))
    b.add(box((0.04, 0.03, 0.035), (0, 0, 0), frame_black), at=location((0.67, y + 0.02, -0.73), (0, 0.15, 0)))
    return b.build("desk-extras")
