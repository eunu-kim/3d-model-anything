import math

import build123d as bd

from demos.office_v2_cad.items._hd_gear_util import physical, standard
from demos.office_v2_cad.items._lounge_geo import mat4
from demos.office_v2_cad.items.desk import plane, torus
from demos.office_v2_cad.items.printer_bench import Kit
from packages.room_runtime_cad.helpers import group
from packages.room_runtime_cad.materials import tex
from packages.room_runtime_cad.tree import add, changed, find, remove, restyle, scale, set_position, shift, twin

Y = 0.826


def update_desk(room, settings):
    """Current desk inventory from October photographs 65, 110 and 120."""
    gear = find(room, "desk-gear")
    remove(gear, "nalgene", "waveshare-box", "focusrite-2i2", "trimmer", "laptop-black", "laptop-dock", "water-bottle", "white-cup", "hydroflask",
           "vitamins", "walnut-stand", "desk-papers", "desk-cables")
    settings["models"] = [m for m in settings["models"] if m["name"] != "dewalt-drill"]
    screens = {"screenWide": tex("/textures/office-latest/monitor-wide.jpg"), "screenTall": tex("/textures/office-latest/monitor-tall.jpg")}

    def monitor(name, old):
        if name == "monRim":
            return changed(old, color="#34383c")
        if name in screens:
            return changed(old, {"emissive": screens[name]}, emissive_intensity=0.9)

    restyle(find(room, "desk-monitors"), monitor)
    set_position(find(room, "desk-keyboard"), 1.126, 0.828, -0.046)
    set_position(find(room, "desk-mouse"), 1.376, 0.828, -0.035)
    # Camera and its support moved left; keep their internal measured geometry together.
    for name in ("travel-tripod", "sony-fx3", "camera-cables"):
        shift(find(gear, name), -0.161)
    set_position(find(gear, "headphones"), 1.35, 0.826, -0.22)

    props = []
    white = standard("oct7-white", color="#e9e6dd", roughness=0.65)
    black = physical("oct7-black", color="#111215", roughness=0.42, clearcoat=0.18, clearcoat_roughness=0.2)
    steel = standard("oct7-steel", color="#b0b1b2", metalness=0.8, roughness=0.28)
    navy = standard("oct7-navy", color="#172b45", roughness=0.48, metalness=0.15)
    # Two flat devices on a white packaging tray, seen at the front right in photo120.
    k = Kit("oct7-tablets")
    k.rbox(white, (0.34, 0.023, 0.255), 0.003, (0, 0.0115, 0))
    k.rbox(black, (0.305, 0.004, 0.22), 0.003, (0, 0.025, 0))
    k.rbox(steel, (0.282, 0.011, 0.21), 0.003, (-0.024, 0.034, -0.024))
    k.rbox(black, (0.276, 0.003, 0.204), 0.003, (-0.024, 0.041, -0.024))
    k.rbox(black, (0.255, 0.008, 0.186), 0.003, (-0.045, 0.049, -0.045), (0, 0.08, 0))
    props.append(k.done((1.846, Y, 0.075), -0.10))
    # The gray rear of a small display lies beside it, with a circular kickstand.
    gray = standard("oct7-display-gray", color="#b5b8ac", roughness=0.66)
    k = Kit("oct7-display-back")
    k.rbox(gray, (0.235, 0.012, 0.185), 0.003, (0, 0.007, 0))
    k.cyl(gray, 0.039, 0.008, (0.026, 0.017, 0.003), rb=0.041)
    k.rbox(gray, (0.037, 0.014, 0.08), 0.002, (0.026, 0.019, -0.026), (0, 0, 0.18))
    props.append(k.done((1.59, Y, -0.06), 0.1))
    # Shallow white plate/charging dish: raised rim and recessed center, no solid cylinder silhouette.
    k = Kit("oct7-white-dish")
    k.lathe(white, [[0, 0.003], [0.074, 0.003], [0.09, 0.009], [0.096, 0.016], [0.095, 0.019], [0.088, 0.02], [0.077, 0.009], [0, 0.008]], (0, 0, 0))
    props.append(k.done((1.811, Y, -0.244)))
    k = Kit("oct7-frame-retail-box")
    k.rbox(white, (0.19, 0.054, 0.27), 0.003, (0, 0.027, 0))
    k.add(plane(0.187, 0.266), standard("oct7-frame-package", map=tex("/textures/office-latest/frame-package.jpg"), color="#adadad", roughness=1),
          mat4((0, 0.0545, 0), (-math.pi / 2, 0, 0)))
    props.append(k.done((1.905, Y, -0.497), -0.06))
    # Navy insulated tumbler with rolled stainless base/rim and dark clear lid.
    remove(gear, "syntax-tumbler")
    k = Kit("oct7-navy-tumbler")
    k.lathe(navy, [[0, 0], [0.03, 0], [0.032, 0.012], [0.038, 0.165], [0.037, 0.171], [0.033, 0.171], [0.029, 0.02], [0, 0.02]], (0, 0, 0))
    k.cyl(steel, 0.033, 0.013, (0, 0.009, 0), rb=0.031)
    k.add(torus(0.036, 0.003), steel, mat4((0, 0.17, 0), (math.pi / 2, 0, 0)))
    k.cyl(physical("oct7-tumbler-lid", color="#343c41", roughness=0.2, clearcoat=0.6, clearcoat_roughness=0.1), 0.033, 0.004, (0, 0.17, 0))
    k.rbox(black, (0.024, 0.004, 0.009), 0.002, (0.007, 0.173, 0))
    props.append(k.done((1.158, Y, 0.134)))
    # Separate narrow camera post behind the portrait screen (110/121).
    k = Kit("oct7-rear-camera-post")
    k.cyl(black, 0.01, 0.815, (0, 0.4075, 0), rb=0.012)
    k.cyl(black, 0.024, 0.025, (0, 0.833, 0), rb=0.021)
    k.add(bd.Solid.make_sphere(21), black, mat4((0, 0.858, 0)))
    k.rbox(black, (0.066, 0.014, 0.034), 0.003, (0, 0.883, 0))
    k.cyl(steel, 0.01, 0.02, (0.023, 0.852, 0), (0, 0, math.pi / 2))
    props.append(k.done((0.724, Y, -0.633)))
    # Same detailed small travel tripod, now a second empty one at the keyboard's left.
    tripod = find(gear, "travel-tripod")
    if tripod is not None:
        second = twin(tripod, "oct7-empty-mini-tripod")
        scale(second, 0.75)
        set_position(second, 0.701, Y, -0.041)
        props.append(second)
    # Compact desk phone clamp visible directly in front of the camera tripod (photo120).
    k = Kit("oct7-phone-holder")
    k.cyl(standard("oct7-olive", color="#626951", roughness=0.8), 0.037, 0.009, (0, 0.0045, 0), rb=0.042)
    k.cyl(black, 0.01, 0.12, (0, 0.07, 0), rb=0.013)
    k.add(bd.Solid.make_sphere(15), black, mat4((0, 0.139, 0)))
    k.rbox(black, (0.059, 0.074, 0.018), 0.003, (0, 0.173, 0), (-0.15, 0, 0))
    for x in (-0.035, 0.035):
        k.rbox(black, (0.009, 0.07, 0.027), 0.003, (x, 0.173, 0.003))
    props.append(k.done((1.531, Y, -0.229)))
    # Yellow USB lead loops over the gray display then runs to the desk camera.
    k = Kit("oct7-leads")
    k.tube(standard("oct7-yellow-lead", color="#f8c918", roughness=0.48),
           [(1.72, Y + 0.004, -0.54), (1.79, Y + 0.08, -0.39), (1.7, Y + 0.02, -0.23), (1.45, Y + 0.03, -0.05), (1.45, Y + 0.035, 0.08),
            (1.69, Y + 0.04, 0.095), (1.79, Y + 0.055, -0.06), (1.64, Y + 0.03, -0.12), (1.59, Y + 0.025, -0.055)], 0.0035)
    k.tube(white, [(1.96, Y + 0.02, 0.06), (2.04, Y, 0.11), (2.05, 0.55, 0.13), (2.11, 0.2, 0.12), (2.32, 0.018, 0.03)], 0.0025)
    props.append(k.build())
    add(room, group("october-desk-props", props))
