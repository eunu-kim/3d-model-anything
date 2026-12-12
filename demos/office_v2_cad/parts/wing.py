"""
The north-west wing lives in items/: printer_bench, green_screen, filament_rack, wing_floor, door_corner.
(Kept as an empty part so OFFICE_PARTS=wing still resolves.)
"""
from packages.room_runtime_cad.helpers import group


def build(ctx):
    return group("wing", [])
