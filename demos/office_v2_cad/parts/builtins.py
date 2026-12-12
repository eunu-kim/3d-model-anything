"""
The south-wall built-ins live in items/: builtins_cabinetry, shelf_props, east_shelf_props, skateboards, builtins_floor_clutter,
menu_signs, plant.
(Kept as an empty part so OFFICE_PARTS=builtins still resolves.)
"""
from packages.room_runtime_cad.helpers import group


def build(ctx):
    return group("builtins", [])
