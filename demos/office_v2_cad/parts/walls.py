"""
Wall treatments, photo lights and the lounge corner live in items/: acoustic_panels, wall_decor, softboxes, lounge.
(Kept as an empty part so OFFICE_PARTS=walls still resolves.)
"""
from packages.room_runtime_cad.helpers import group


def build(ctx):
    return group("walls", [])
