"""Helpers for the wing-floor items: textures and the collector. Batch.box, span, cyl, rounded and tube take the material first."""
from packages.room_runtime_cad import materials as rm
from packages.room_runtime_cad.materials import canvas_tex  # noqa: F401

from ._lounge_geo import Batch  # noqa: F401


def tex(url, color=True, repeat=(1, 1)):
    """Texture by its web path, '/textures/...'. `color` has no effect: the map slot decides."""
    return rm.tex(url, repeat)


def pbr(name, repeat=(1, 1)):
    """The maps textures/office-v2/<name>_diff, _nor, _rough as keywords: materials.pbr(label, **pbr(name, (2, 2)), roughness=...)."""
    return {k: tex(f"/textures/office-v2/{name}_{f}.jpg", repeat=repeat) for k, f in (("map", "diff"), ("normal_map", "nor"), ("roughness_map", "rough"))}
