"""
Office, October 7, in CAD: the detailed office with the changes that the October photographs show.

    cad run demos/office_latest_cad/index.py        (PYTHONPATH = repository root)

writes build/room.glb and build/scene-settings.json. OFFICE_PARTS and OFFICE_ITEMS limit which modules are built, as in office_v2_cad.
"""
import json
from pathlib import Path

import threejs_materials  # noqa: F401  (must be loaded before the first material)
from cad import glb

from demos.office_latest_cad.bench_updates import update_bench
from demos.office_latest_cad.changes import apply_october_changes
from demos.office_latest_cad.desk_updates import update_desk
from demos.office_latest_cad.room_updates import update_room
from demos.office_latest_cad.softbox_grid import refine_softbox
from demos.office_v2_cad.index import build_office as build_detailed_office
from packages.room_runtime_cad.materials import additive_names

from packages.room_runtime_cad.tree import tidy

def fill_light(settings, sky, ground, intensity):
    for one in settings["lights"]:
        if one["type"] == "HemisphereLight":
            one.update(color=sky, groundColor=ground, intensity=intensity)


def build_office():
    """(room compound, scene settings)"""
    room, settings = build_detailed_office(revision="october-7")
    room.label = "office-october-7"
    update_desk(room, settings)
    apply_october_changes(room, settings)
    refine_softbox(room)
    update_bench(room, settings)
    update_room(room, settings)
    # Today's studio lamps are off; neutral daylight replaces their old saturated wash.
    fill_light(settings, "#b4bac3", "#d8d3ca", 1.0)
    settings["renderer"]["toneMappingExposure"] = 1.05
    settings["cameras"].update(walk=[0.8, 1.6, 1.94], walkLook=[1.26, 1.29, 0.015])
    settings["additive"] = additive_names()
    return tidy(room), settings


@glb("build/room.glb")
def office_latest():
    room, settings = build_office()
    out = Path(__file__).resolve().parent / "build" / "scene-settings.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(settings, indent=1))
    return room


if __name__ == "__main__":
    office_latest()
