"""October 7 photograph-confirmed changes, applied to a fresh v2 build. Photo audit: data/captures/office-2026-10-07/hd/photo-audit.md."""
import math

import build123d as bd

from demos.office_v2_cad.items._lounge_geo import _box, mat4
from demos.office_v2_cad.items.desk import plane, torus
from demos.office_v2_cad.items.printer_bench import Kit
from demos.office_v2_cad.shell import WALLS
from packages.room_runtime_cad.helpers import group
from packages.room_runtime_cad.materials import basic, canvas_tex, pbr, tex
from packages.room_runtime_cad.tree import add, changed, find, leaves, pose, remove, restyle, scale, twin


def std(name, color, roughness=0.55, metalness=0.0, **values):
    return pbr(f"oct7-{name}", color=color, roughness=roughness, metalness=metalness, fit=True, **values)


def wall_group(room, i):
    return find(room, f"wall-{WALLS[i].name}")


def sheen(color, strength):
    """GLB holds no strength of the sheen: pbr folds it into the colour."""
    return {"sheen": 1, "sheen_color": pbr("sheen", sheen=strength, sheen_color=color).pbr.values.sheen_color}


def apply_october_changes(room, settings):
    update_october_paint(room)
    pose(find(room, "aeron-chair"), (1.2275, 0, 0.7289), (0, 0.8, 0))
    # Reuse the historical rectified pattern; neutralize its old blue material tint/sheens.
    # This does not invent an unoccluded new photograph of the whole carpet.
    for name, color in (("rug:rug-pile", "#d4d1ca"), ("rug:rug-binding", "#292b2b")):
        restyle(find(room, name), lambda _, old, color=color: changed(old, color=color, **sheen("#686661", 0.18)))
    # Photos 20/44/100: the floor in front of the shelves has been cleared.
    remove(room, "builtins-floor-clutter")
    # Photo 60 has a small angular equipment pouch; the old large round backpack is absent.
    remove(find(room, "floor-pile"), "backpack")
    # Broad floor photo116 supersedes occluded110: Calendar and closed laptop remain.
    # The old open laptop shapes and Dell/TRMNL cartons are absent from this exposed floor.
    remove(room, "dell-box", "trmnl-box", "lego-car", "lego-brick", "surface-laptop", "macbook-pro")
    update_east_floor(room)

    # Photos 0/65/70/110: both studio lights are off, while ceiling pots and shelf lighting are on.
    for one in settings["lights"]:
        if one["type"] in ("SpotLight", "PointLight") and one["position"][1] < 1.9 and one["position"][2] < 0.6:
            one["intensity"] = 0
    off = {"grid-wall": "#101112", "grid-face": "#94958f", "blue-face": "#dddcd4", "cob-lens": "#dddcd4"}

    def unlit(name, old):
        if name == "blue-rim":  # a plain unlit color: here it is the emission
            return changed(old, emissive="#deded5", emissive_intensity=1)
        if name in off:
            return changed(old, {"emissive": None}, color=off[name], emissive="#000000", emissive_intensity=0)

    restyle(find(room, "softboxes"), unlit)

    # Photos 44/80: taxidermy display has moved from the rug to the center cabinet top shelf.
    pose(find(room, "pheasant"), (0.91, 1.61, 2.96), (0, math.pi / 2, 0))
    # Photo 70: helmet is on the ottoman, and the lounge chair carries an open shipping carton.
    pose(find(room, "motorcycle-helmet"), (1.46, 0.38, -2.13), (0, -0.4, 0))
    remove(room, "chrome-pillow", "green-cap", "black-cap")
    add(room, lounge_carton())
    # Photo 55 identifies the rear round device as a cord reel, not a second robot vacuum.
    remove(room, "roomba-1")
    add(room, cord_reel())

    # Photo 95 shows an empty ballhead on the beam, not the old suspended box camera.
    remove(room, "ceiling-camera")
    k, black = Kit("oct7-empty-camera-ballhead"), std("ballhead", "#161719", 0.5, 0.35)
    k.cyl(black, 0.055, 0.015, (0.5, 1.955, 0.77))
    k.cyl(black, 0.017, 0.045, (0.5, 1.925, 0.77))
    k.add(bd.Solid.make_sphere(26), black, mat4((0.5, 1.89, 0.77)))
    k.cyl(black, 0.027, 0.012, (0.5, 1.856, 0.77))
    k.box(black, (0.025, 0.015, 0.015), (0.536, 1.892, 0.77))
    k.box(black, (0.028, 0.012, 0.11), (0.5, 1.958, 0.715))
    # Registered photo 110 mount-plate ray intersected with the beam underside y=1.968.
    add(room, k.done((0.65, 0, 0.244)), ceiling_speakers())


def lounge_carton():
    k = Kit("oct7-open-carton-on-lounge")
    brown, inside = std("carton", "#a7804e", 0.94), std("carton-inside", "#b89764", 1)
    W, D, H, t = 0.42, 0.33, 0.26, 0.004
    k.box(inside, (W, t, D), (0, 0, 0))
    k.box(brown, (W, H, t), (0, H / 2, -D / 2))
    k.box(brown, (W, H, t), (0, H / 2, D / 2))
    k.box(brown, (t, H, D), (-W / 2, H / 2, 0))
    k.box(brown, (t, H, D), (W / 2, H / 2, 0))
    # Four hinged flaps: the front flap hangs outside, rear and sides spread open.
    for s in (-1, 1):
        k.add(_box(W, t, D * 0.53), brown, mat4((0, H, s * D / 2), (1.08 if s > 0 else 0.3, 0, 0)) @ mat4((0, 0, s * D * 0.265)))
        k.add(_box(W * 0.42, t, D), inside, mat4((s * W / 2, H, 0), (0, 0, s * 0.42)) @ mat4((s * W * 0.21, 0, 0)))
    return k.done((2.08, 0.42, -2.42), -0.4)


def cord_reel():
    k = Kit("oct7-illuminated-cord-reel")
    gray, dark, white = std("reel-gray", "#999b9f"), std("reel-dark", "#343639", 0.8), std("reel-white", "#e1e1dc")
    blue = std("reel-blue", "#328cfb", 0.45, emissive="#008fff", emissive_intensity=2)
    k.cyl(dark, 0.172, 0.06, (0, 0.03, 0), rb=0.164)
    k.cyl(gray, 0.178, 0.014, (0, 0.067, 0))
    k.cyl(dark, 0.094, 0.006, (0, 0.077, 0))
    k.add(torus(0.095, 0.004), blue, mat4((0, 0.081, 0), (math.pi / 2, 0, 0)))
    k.box(white, (0.05, 0.036, 0.057), (0.02, 0.093, 0))
    for a in (0, 2.1, 4.2):
        k.push(mat4((math.cos(a) * 0.134, 0.075, math.sin(a) * 0.134), (math.pi / 2, 0, -a)))
        k.cyl(dark, 0.008, 0.052, (0, 0, 0))
        for s in (-1, 1):
            k.add(bd.Solid.make_sphere(8), dark, mat4((0, s * 0.026, 0)))
        k.pop()
    k.tube(std("reel-orange", "#e74d18", 0.54), [(0.015, 0.115, 0), (0.13, 0.045, -0.07), (0.15, 0.02, 0.13), (-0.15, 0.02, 0.11), (-0.12, 0.015, -0.18),
                                                (0.13, 0.025, -0.24), (0.23, 0.12, -0.44), (0.25, 0.3, -0.59)], 0.006)
    return k.done((2.62, 0, -1.91))


def ceiling_speakers():
    body, grille = std("speaker-body", "#25262a", 0.72), std("speaker-grille", "#101113", 0.95)
    silver = std("speaker-silver", "#bcbec2", 0.4, 0.65)
    k = Kit("oct7-ceiling-speakers")
    # Photo 110: rays through the mount plates intersect the measured ceiling y=2.19.
    for x, z, yaw in ((0.297, -0.795, 0.25), (2.122, -0.601, -0.18)):
        k.push(mat4((x, 2.19, z)))
        k.cyl(body, 0.035, 0.012, (0, 0, 0))
        k.cyl(silver, 0.007, 0.065, (0, -0.036, 0), rb=0.008)
        k.add(bd.Solid.make_sphere(16), body, mat4((0, -0.07, 0)))
        k.push(mat4((0, -0.19, 0), (0.1, yaw, 0)))
        k.box(body, (0.155, 0.225, 0.135), (0, 0, 0))
        k.box(grille, (0.14, 0.211, 0.007), (0, 0, 0.072))
        # Fine horizontal grille channels catch the overhead highlights without an emissive face.
        for i in range(37):
            k.box(body, (0.134, 0.0007, 0.001), (0, -0.101 + i * 0.0055, 0.076))
        k.box(silver, (0.02, 0.006, 0.0015), (0, -0.094, 0.077))
        k.pop()
        k.pop()
    return k.build()


def paint_slab(room, i, color):
    """Keep all trim and mounted frames intact; only the slab's paint is changed."""
    restyle(find(wall_group(room, i), "slab"), lambda name, old: changed(old, color=color) if name == "wall" else None)


def update_october_paint(room):
    # Source 20: this short wall is cream, not charcoal lit by the now-disabled low studio lamp.
    paint_slab(room, 8, "#d8d4c8")
    paint = {"cabinet-paint": "#414347", "cabinet-paint-mold": "#414347", "cabinet-paint-inside": "#353739"}
    restyle(room, lambda name, old: changed(old, color=paint[name]) if name in paint else None)

    # Crown strip only, identified by geometry height: leave yellow-green cubby/neon untouched.
    def fade(c, w, h):
        g = c.create_linear_gradient(0, 128, 0, 0)
        for at, a in ((0, 1), (0.25, 0.55), (0.6, 0.15), (1, 0)):
            g.add_color_stop(at, f"rgba(255,241,217,{a * 0.2})")
        c.fill_style = g
        c.fill_rect(0, 0, w, h)

    for part in leaves(find(room, "builtins-cabinetry-glow")):
        if part.bounding_box().min.Z < 2180 - 1e-6:
            continue
        if part.material.pbr.maps.emissive or part.material.pbr.maps.color:
            picture = canvas_tex(32, 128, fade)
            part.material = basic(part.material.pbr.name, "#ffffff", map=picture, alpha=picture)
        else:
            part.material = changed(part.material, emissive="#eee5d7", emissive_intensity=1)


def update_east_floor(room):
    floor = find(room, "floor-pile")
    if floor is None:
        return
    remove(floor, "parts-bag-1", "parts-bag-2")
    # Centers/rays measured in photo116 at the object top plane.
    calendar = find(floor, "calendar-box")
    if calendar is not None:
        scale(calendar, 1.14, 1.8, 1.06)
        pose(calendar, (2.126, 0.009, 1.048), (0, -0.732, 0))
        cover = tex("/textures/office-latest/calendar-top.jpg")
        restyle(calendar, lambda name, old: changed(old, {"color": cover}, color="#dededb", roughness=0.87, clearcoat=0) if name == "calendarCover" else None)
    original = find(find(room, "desk-gear"), "laptop-stickers")
    if original is not None:
        closed = twin(original, "oct7-closed-floor-laptop")
        pose(closed, (2.577, 0.012, 1.175), (0, -1.263, 0))
        add(floor, closed)
    prompter = find(floor, "prompter-bin")
    if prompter is not None:
        # Photo116 separates the clear equipment bin from the hooded prompter on the right.
        k = Kit("oct7-equipment")
        rubber, steel = std("leg-rubber", "#16191b", 0.8), std("leg-steel", "#c6c9c8", 0.35, 0.75)
        # Visible collapsed articulated tripods and metal adapters within the clear bin.
        bead = bd.Solid.make_sphere(12)
        for i in range(4):
            leg = mat4((-0.12 + i * 0.073, 0.025, -0.04 + (i % 2) * 0.075), (1.0, -0.3 + i * 0.4, 1.05))
            for n in range(8):
                k.add(bead, rubber if n % 2 else steel, leg @ mat4((0, n * 0.024, 0)))
        box = group("oct7-clear-equipment-bin", k.build().children)
        add(floor, box)
        for part in [c for c in prompter.children if c.material is not None and c.material.pbr.name.startswith("binClear")]:
            part.parent = None
            part.material = changed(part.material, opacity=0.11, color="#a6b5af", clearcoat=0, roughness=0.38)
            add(box, part)
        pose(box, (2.521, 0.009, 0.308), (0, -0.6, 0))
        scale(prompter, 0.76, 0.6, 0.76)
        pose(prompter, (2.44, 0.009, 0.902), (0, -0.6, 0))
    k = Kit("oct7-white-floor-display")
    k.box(std("display-shell", "#e4e3d9"), (0.274, 0.025, 0.195), (0, 0, 0))
    # Actual observed display content, perspective-rectified from photo116.
    k.add(plane(0.237, 0.157), basic("oct7-display", "#d9d9d9", map=tex("/textures/office-latest/floor-display.jpg"), fit=True),
          mat4((0, 0.013, 0), (-math.pi / 2, 0, 0)))
    add(floor, k.done((2.192, 0.022, 0.506), -0.634))
