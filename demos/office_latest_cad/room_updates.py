import math

from demos.office_latest_cad.bench_updates import std
from demos.office_latest_cad.changes import paint_slab, sheen, wall_group
from demos.office_v2_cad.items._lounge_geo import Batch
from demos.office_v2_cad.items.desk import plane
from demos.office_v2_cad.shell import WALLS
from packages.room_runtime_cad.helpers import location
from packages.room_runtime_cad.tree import add, attach, changed, find, restyle, scale, set_position


def update_room(room, settings):
    # The old studio rig used polished metal. Today's photos show much softer satin finishes.
    def satin_metal(name, old):
        values = old.pbr.values
        opacity = 1 if values.opacity is None else values.opacity
        if (values.metalness or 0) < 0.5 or opacity < 1 or name == "mirror":
            return None
        # Roughness maps multiply the scalar; the inherited dark maps made even
        # nominally brushed aluminium behave like polished chrome.
        return changed(old, {"roughness": None}, roughness=max(1 if values.roughness is None else values.roughness, 0.65),
                       **({"clearcoat": 0} if values.clearcoat else {}))

    restyle(room, satin_metal)
    # Current neutral paint under daylight, compared in photos20/35/70/110.
    for i in range(len(WALLS)):
        if i != 8:
            paint_slab(room, i, "#4a4e53")
    ceiling = find(room, "ceiling")
    # The desk-facing fascia of the cross beam is charcoal; its reverse remains white (20/110).
    for x0, x1, z in ((-0.51, 1.65, 0.618), (1.65, 2.88, 0.598)):
        b = Batch("oct7-charcoal-beam-fascia")
        b.add(plane(x1 - x0, 0.23), std("#41454a", 0.93))
        add(ceiling, b.build().moved(location(((x0 + x1) / 2, 2.085, z), (0, math.pi, 0))))
    # Beam mount size from photo110; scale about the mounting plate rather than room origin.
    mount = find(room, "oct7-empty-camera-ballhead")
    scale(mount, 0.72)
    set_position(mount, 1.15 - 0.5 * 0.72, 1.96 - 1.96 * 0.72, 1.014 - 0.77 * 0.72)
    # Shelf-mounted display and ceiling fixtures must hide with their supporting surfaces
    # in Dollhouse mode; otherwise cutaway leaves them floating in midair.
    for name, support in (("pheasant", wall_group(room, 2)), ("oct7-empty-camera-ballhead", ceiling), ("oct7-ceiling-speakers", ceiling)):
        node = find(room, name)
        if node is not None:
            attach(support, node)
    # Current trash-can footprint from the unobstructed entrance photograph29.
    set_position(find(find(room, "wing-floor"), "trash-can"), -1.09, 0, -1.02)

    # Jacket is hanging on the wall today; the ottoman carries a gray loose cloth and helmet.
    def cloth(name, old):
        values = old.pbr.values
        return changed(old, color="#565657", roughness=0.98, **({"clearcoat": 0} if values.clearcoat else {}),
                       **(sheen("#555555", 1) if values.sheen else {}))

    restyle(find(room, "github-varsity-jacket"), cloth)
