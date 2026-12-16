"""
Office v2 in CAD: rebuilt from the single-pass House Capture scan (2026-09-18 16.51).
The shell comes from shell.py; everything else is a module in parts/ and items/, each owning one area of the room.

    cad run demos/office_v2_cad/index.py        (PYTHONPATH = repository root)

writes build/room.glb and build/scene-settings.json. OFFICE_PARTS=desk,wing and OFFICE_ITEMS=aeron_chair limit which modules are built
(an empty value builds none).
"""
import importlib
import json
import math
import os
import sys
import traceback
from pathlib import Path

import threejs_materials  # noqa: F401  (must be loaded before the first material)
from cad import glb

from demos.office_v2_cad.materials import office_materials
from demos.office_v2_cad.parts.types import PartContext, light
from demos.office_v2_cad.shell import CEILING, POT_LIGHTS, POT_LIGHTS_OFF, SOFFIT, SOFFITS, WALLS, build_shell, inside_room, polygon, pot_height
from packages.room_runtime_cad.helpers import group
from packages.room_runtime_cad.materials import additive_names, materials

HERE = Path(__file__).resolve().parent
# pots whose shadows matter most (over the desk, the lounge chair, the wing bench, the built-ins, the doors).
# Light budget: every light costs on every lit pixel, and the other pots barely change the image.
SHADOWED = (0, 2, 4, 8, 9)


def base_lights():
    # low neutral fill: the room's own environment capture does the bounce light
    # (dim sky, warm floor-colored ground: ceilings and soffit undersides get the floor's bounce, photos 0, 91)
    lights = [light("HemisphereLight", "fill", "#9a9ea6", 0.8, (0, 1, 0), groundColor="#f0dcc0")]
    shadow = {"mapSize": [1024, 1024], "focus": 0.72, "near": 0.05, "far": 6, "bias": -0.0006, "normalBias": 0.015, "radius": 10, "blurSamples": 16, "intensity": 1}
    for i in SHADOWED:
        x, z, role = POT_LIGHTS[i]
        # 4" LED wafer: a wide cone with full penumbra is close to its Lambertian (cos) beam
        lights.append(light("SpotLight", f"pot-{role}", "#fff0de", 16, (x, pot_height(x, z) - 0.015, z), look=(x, 0, z), shadow=dict(shadow),
                            distance=0, decay=2, angle=math.radians(84), penumbra=1))
    # daylight through the two east windows: soft area lights filling the window openings
    wall = WALLS[0]
    for o in wall.openings:
        h = o.v1 - o.v0
        x, y, z = wall.origin[0] - 0.02, o.v0 + h / 2, wall.origin[2] + (o.u0 + o.u1) / 2
        lights.append(light("RectAreaLight", f"daylight-{o.id}", "#e6efff", 3.5, (x, y, z), look=(x - 1, y - 0.25, z), width=o.u1 - o.u0, height=h))
    return lights


def walk_floor(step=0.1):
    """Walkable cells: the cell's centre and 0.2 m to each side are inside the room."""
    xs, zs = zip(*polygon)
    x0, z0 = min(xs), min(zs)
    cols, rows = math.ceil((max(xs) - x0) / step), math.ceil((max(zs) - z0) / step)
    cells = []
    for j in range(rows):
        runs, state = [0], False
        for i in range(cols):
            x, z = x0 + (i + 0.5) * step, z0 + (j + 0.5) * step
            free = all(inside_room(x + a, z + b) for a, b in ((0, 0), (0.2, 0), (-0.2, 0), (0, 0.2), (0, -0.2)))
            if free != state:
                runs.append(0)
                state = free
            runs[-1] += 1
        cells.append(runs)
    return {"floor": {"origin": [x0, 0, z0], "du": [step, 0, 0], "dv": [0, 0, step], "cols": cols, "rows": rows, "cells": cells}}


def scene_settings(ctx):
    windows = [o.id for o in WALLS[0].openings]
    no_cast = ["floor", "pot-lenses", "pot-lenses-off", "pot-trims", *(f"soffit-{k + 1}" for k in range(len(SOFFITS))), *windows]
    no_shadow = [*(f"ceiling-potlight-halo-{role}" for i, (_, _, role) in enumerate(POT_LIGHTS) if i not in POT_LIGHTS_OFF), *(f"{w}-view" for w in windows)]
    return {
        "version": 1, "units": "metre", "up": "+Y", "handedness": "right",
        "lights": ctx.lights,
        "renderer": {"toneMapping": "Neutral", "toneMappingExposure": 1.0, "outputColorSpace": "srgb",
                     "shadowMap": {"enabled": True, "type": "VSMShadowMap", "autoUpdate": False, "renderOnce": True}},
        "postprocessing": {"ao": {"radius": 0.45, "distanceExponent": 1.6, "thickness": 1.2, "scale": 1.15, "samples": 16, "intensity": 0.9, "halfRes": True},
                           "bloom": {"strength": 0.25, "radius": 0.3, "threshold": 4.5}},
        "environment": {"recipe": "cube-capture-pmrem", "center": [0.8, 1.2, 0.2], "intensity": 1.0, "size": 512, "bounces": 2, "neutral": True},
        "cameras": {"orbit": [5.5, 6.5, 6], "target": [0, 0.8, 0], "walk": [-0.3, 1.6, -1.1], "walkLook": [1.2, 1.3, 2.5]},
        "walls": [{"part": f"wall-{w.name}", "origin": list(w.origin), "u": list(w.u), "n": list(w.n), "length": w.length} for w in WALLS],
        "ceiling": ["ceiling"], "wallTop": CEILING,
        "walk": walk_floor(),
        "shadows": {**dict.fromkeys(no_cast, [False, True]), **dict.fromkeys(no_shadow, [False, False]), **ctx.shadows},
        "models": ctx.models,
        "additive": additive_names(),
        "reference": False,
    }


def build_modules(kind, ctx):
    """Build every module of a folder. Files that begin with _ are libraries."""
    only = os.environ.get(f"OFFICE_{kind.upper()}")
    built = []
    for path in sorted((HERE / kind).glob("*.py")):
        name = path.stem
        if name == "types" or name.startswith("_") or (only is not None and name not in only.split(",")):
            continue
        try:
            part = importlib.import_module(f"demos.office_v2_cad.{kind}.{name}").build(ctx)
        except Exception:  # one broken part shouldn't take the room down
            print(f'office-v2 part "{name}" failed', file=sys.stderr)
            traceback.print_exc()
            continue
        if part is not None and part.children:
            part.label = part.label or name
            built.append(part)
    return built


def build_office(revision=None):
    """(room compound, scene settings)"""
    walls, ceiling, floor = build_shell()
    ctx = PartContext(walls=WALLS, materials=materials(), office=office_materials(), ceiling=CEILING, soffit=SOFFIT, soffits=SOFFITS,
                      inside_room=inside_room, revision=revision, wall_children=[parts for _, parts in walls], lights=base_lights())
    modules = [group(kind, built) for kind in ("parts", "items") if (built := build_modules(kind, ctx))]
    room = group("office-v2", [floor, ceiling, *(group(f"wall-{w.name}", parts) for w, parts in walls), *modules])
    return room, scene_settings(ctx)


@glb("build/room.glb")
def office_v2():
    room, settings = build_office()
    out = HERE / "build" / "scene-settings.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(settings, indent=1))
    return room


if __name__ == "__main__":
    office_v2()
