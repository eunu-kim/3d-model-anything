"""What a part or item module gets from the room."""
from dataclasses import dataclass, field
from typing import Any, Callable

import build123d as bd

from packages.room_runtime_cad.walls import wall_location


def light(type, name, color, intensity, position, *, look=None, shadow=None, **values):
    """One entry of scene-settings.json `lights`, with the names and units of the three.js light. look: the point the light looks at.
    shadow: the light casts shadows with these values (mapSize, bias, normalBias, radius, blurSamples, near, far, intensity: all are needed)."""
    quaternion = [0.0, 0.0, 0.0, 1.0]
    if look is not None:
        z = (bd.Vector(*position) - bd.Vector(*look)).normalized()  # a light looks along its local -z
        up = bd.Vector(0, 1, 0) if abs(z.Y) < 1 - 1e-9 else bd.Vector(0, 0, 1)
        turn = bd.Plane((0, 0, 0), x_dir=up.cross(z), z_dir=z).location.wrapped.Transformation().GetRotation()
        quaternion = [turn.X(), turn.Y(), turn.Z(), turn.W()]
        if type in ("SpotLight", "DirectionalLight"):
            values["target"] = [float(v) for v in look]
    return {"type": type, "name": name, "color": color, "intensity": intensity, "castShadow": shadow is not None,
            "position": [float(v) for v in position], "quaternion": quaternion, **values, **({"shadow": shadow} if shadow else {})}


@dataclass
class PartContext:
    """
    Everything a part needs from the room. All coordinates are room coordinates (meters, floor y=0).

    build(ctx) returns a labelled compound with the floor-standing things; wall-mounted things go through on_wall.
    """
    walls: list  # WallDef by index (see scan.json / the plan): origin = interior face, left end; u along; n into room
    materials: Any  # generic palette (brass, silver, dark_wood, oak, glass, mirror, ...)
    office: Any  # office palette (wall, trim, walnut, ...)
    ceiling: float
    soffit: float
    soffits: list
    inside_room: Callable
    revision: str = None  # historical build is default; "october-7" may override measured item configurations
    wall_children: list = field(default_factory=list)  # parts per wall, filled by on_wall and attach_to_wall
    lights: list = field(default_factory=list)
    models: list = field(default_factory=list)
    shadows: dict = field(default_factory=dict)  # part label -> [cast, receive], for scene-settings.json

    def on_wall(self, wall, obj, u, v, out=0.0):
        """place obj on wall `wall` (local +x along the wall, +y up, +z into the room) and attach it to that wall's group"""
        return self.attach_to_wall(wall, obj.moved(wall_location(self.walls[wall], u, v, out)))

    def attach_to_wall(self, wall, obj):
        """attach something already positioned in room coords to a wall's group (hides with the wall in cutaway)"""
        self.wall_children[wall].append(obj)
        return obj

    def add_light(self, light, keep=False):
        """light: one entry of scene-settings.json `lights` (make it with light()). Lights of items that are not marked `keep` are left out:
        every light costs on every lit pixel."""
        if keep:
            self.lights.append(light)

    def add_model(self, model):
        """model: one entry of scene-settings.json `models`, for a mesh file that CAD cannot hold."""
        self.models.append(model)
