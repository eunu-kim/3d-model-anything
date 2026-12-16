"""
Office v4, October 9, in CAD: the October 7 office with the changes that the photographs of this session show.

    cad run demos/office_v4_cad/index.py        (PYTHONPATH = repository root)

writes build/room.glb and build/scene-settings.json. OFFICE_PARTS and OFFICE_ITEMS limit which modules are built, as in office_v2_cad.
"""
import json
from pathlib import Path

import threejs_materials  # noqa: F401  (must be loaded before the first material)
from cad import glb

from demos.office_latest_cad.changes import paint_slab, sheen
from demos.office_latest_cad.index import build_office as build_latest_office
from demos.office_latest_cad.index import fill_light
from demos.office_v2_cad.shell import WALLS
from demos.office_v4_cad.architecture_updates import update_architecture
from demos.office_v4_cad.desk_updates import update_desk
from demos.office_v4_cad.room_updates import update_room
from packages.room_runtime_cad.materials import additive_names, tex
from packages.room_runtime_cad.tree import changed, restyle, tidy


def surfaces(room):
    # The picture already carries the fabric's gray albedo; avoid tinting it twice.
    # Current photos show a low-contrast weave, with relief in the normal map.
    fabric = tex("/office-v4/textures/acoustic-fabric-color.jpg")
    # The October 9 glass view shows the corrugated window well and autumn garden.
    garden = tex("/office-v4/textures/window-view.jpg")

    def look(name, old):
        if name == "panel-herringbone":
            return changed(old, {"color": fabric}, color="#b8bbc0", normal_scale=(.4, .4), **sheen("#a8abb0", .45))
        if name.startswith("outside"):
            return changed(old, {"emissive": garden}, emissive=(1, 1, 1), emissive_intensity=1.05)

    restyle(room, look)
    for i in range(len(WALLS)):
        if i != 8:
            paint_slab(room, i, "#59636a")


def build_office():
    """(room compound, scene settings)"""
    room, settings = build_latest_office()
    room.label = "office-v4-october-9"
    update_desk(room, settings)
    update_room(room, settings)
    surfaces(room)
    update_architecture(room, settings)
    # The October 9 photographs have broad neutral daylight throughout the room.
    # Rebalance bounce illumination against the ceiling keys instead of adding a light for every visible fixture.
    fill_light(settings, "#dfe7ef", "#ded8ce", 3)
    for one in settings["lights"]:
        if one["type"] == "SpotLight" and one["position"][1] > 1.9:
            one["intensity"] = 12
            if "shadow" in one:
                one["shadow"]["focus"] = 1
                one["shadow"]["radius"] = 3
    settings["environment"]["intensity"] = .75
    settings["renderer"]["toneMappingExposure"] = 1.12
    settings["additive"] = additive_names()
    return tidy(room), settings


@glb("build/room.glb")
def office_v4():
    room, settings = build_office()
    out = Path(__file__).resolve().parent / "build" / "scene-settings.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(settings, indent=1))
    return room


if __name__ == "__main__":
    office_v4()
