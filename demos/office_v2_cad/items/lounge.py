"""
The lounge corner (NE corner, photos 9-12, 30-31, 107-111):
- Eames lounge chair 670 + ottoman 671 at real size (84 x 84 x 84 cm, seat 38 cm, arms 57 cm; ottoman 66 x 53 x 43 cm): black leather tufted
  cushions with piping + buttons + creases, rosewood-figured veneer plywood shells with ply edges, black cast 5-star / 4-star bases with
  glides, aluminium spines and rubber shock mounts.
- GitHub varsity jacket draped over the ottoman (navy melton body, white leather sleeves, striped rib collar/cuffs/waistband, chenille
  "GitHub" script cut from photo 110).
- Chrome pillow + green cap + black cap on the seat, black full-face helmet on the floor, two Roomba 650s with their docks and a box on top,
  a massage gun on the rug.
"""
import math

import build123d as bd
import numpy as np
from scipy.ndimage import convolve1d

from packages.room_runtime_cad.materials import DOUBLE, LazyPalette, height_tex, image_tex, mulberry32, pbr, tex

from ._lounge_geo import (
    Batch, CatmullRom, _cad_matrix, _location, apply, bend_around_x, bend_around_y, curve, cyl, extruded, grid_geo, lathe, loft, mat4,
    plywood_plate, rbox, sd_round_rect, sd_round_rect_n, thick_surface, tufted_cushion, vec,
)
from ._lounge_tex import (
    box_label_texture, cap_logo_texture, cap_patch_texture, chrome_pillow_texture, ply_edge_texture, rib_stripe_texture, roomba_top_texture,
)
from .aeron_chair import eased, spline_face, swept, trimmed_face

PI = math.pi
deg = math.radians


def _t(file, repeat=1):
    return tex(f"office-v2/lounge-{file}", repeat)


def smooth(e0, e1, x):
    t = min(1, max(0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def unit(v):
    return v / np.linalg.norm(v)


# ---------------------------------------------------------------------------------------------
# materials


def redrawn(texture, w, h, uv):
    """The picture that shows `texture` at uv(s, t) -> (u, v) on a face with the parameters s, t in 0..1."""
    im = np.asarray(texture.image().convert("RGB"))
    s, t = np.meshgrid((np.arange(w) + 0.5) / w, 1 - (np.arange(h) + 0.5) / h)
    u, v = uv(s, t)
    return image_tex(im[np.minimum(((1 - v) % 1 * im.shape[0]).astype(int), im.shape[0] - 1), np.minimum((u % 1 * im.shape[1]).astype(int), im.shape[1] - 1)])


COLLAR = [(0.26, 0.4, "#eceae3"), (0.55, 0.69, "#eceae3")]
CUFF = [(0.3, 0.42, "#eceae3"), (0.55, 0.67, "#eceae3")]


def _bulge(s):
    """Where a picture sits on a puffed sheet whose rows bunch toward the rim (see `puffed`)."""
    return (1 - np.cos(PI * s)) / 2


def _rib(name, stripes, uv, w=512, h=256):
    """Striped knit rib: stripes and knit relief (30 x 8 repeats) in one fitted picture."""
    return pbr(name, map=redrawn(rib_stripe_texture(stripes, "#1b2350"), w, h, uv),
               normal_map=redrawn(_t("knit_nor.jpg"), 4 * w, 2 * h, lambda s, t: np.multiply(uv(s, t), [[[30]], [[8]]])),
               normal_scale=0.8, roughness=0.95, side=DOUBLE, fit=True)


def _patch():
    logo = _t("github-patch.png")
    lum = np.asarray(logo.image().convert("L")) / 255
    return pbr("chenille-patch", color="#d8d8d8", map=logo, normal_map=height_tex(lum, 2.5), alpha_test=0.5, roughness=0.95, side=DOUBLE, fit=True)


def _cloth(name, color, sheen, sheen_color, roughness=0.95, repeat=12):
    return pbr(name, color=color, normal_map=_t("wool_nor.jpg", repeat), roughness=roughness, sheen=1, sheen_color=_times(sheen_color, sheen), sheen_roughness=1, side=DOUBLE)


def lounge_materials():
    coat = dict(clearcoat=0.14, clearcoat_roughness=0.38, specular_intensity=0.6)
    square = lambda s, t: (_bulge(s), _bulge(t))
    chrome = redrawn(chrome_pillow_texture(), 1024, 1024, square)
    wool10 = redrawn(_t("wool_nor.jpg"), 1280, 1280, lambda s, t: (10 * _bulge(s), 10 * _bulge(t)))
    return LazyPalette({
        # the roughness map averages ~0.37, so the factor > 1 lands the leather at a soft satin (~0.48):
        # deep black with broad, low highlights instead of a grey gloss in bright light
        "leather": lambda: pbr("leather", color="#050506", roughness=1.0, roughness_map=_scaled(_t("leather_rough.jpg", 7), 1.3),
                               normal_map=_t("leather_nor.jpg", 7), normal_scale=0.3, **coat),
        "leather_piping": lambda: pbr("leather-piping", color="#070708", roughness=0.52, **coat),
        "walnut_veneer": lambda: pbr("walnut-veneer", color="#8f6a5c", map=_t("veneer_diff.jpg", 1.3), normal_map=_t("veneer_nor.jpg", 1.3),
                                     normal_scale=0.4, roughness_map=_t("veneer_rough.jpg", 1.3), roughness=0.7, clearcoat=0.8, clearcoat_roughness=0.18),
        "ply_edge": lambda: pbr("ply-edge", map=ply_edge_texture().repeated((6, 1)), roughness=0.55, clearcoat=0.5, clearcoat_roughness=0.3, fit=True),
        "black_alu": lambda: pbr("black-alu", color="#141416", metalness=0.55, roughness=0.32, clearcoat=0.6, clearcoat_roughness=0.2),
        "rubber": lambda: pbr("rubber", color="#0b0b0c", roughness=0.85),
        "navy_wool_jacket": lambda: pbr("navy-wool-jacket", color="#0f1744", map=_t("wool_diff.jpg", 4), normal_map=_t("wool_nor.jpg", 4), normal_scale=0.9,
                                        roughness_map=_t("wool_rough.jpg", 4), roughness=1, sheen=1, sheen_color=_times("#26306a", 0.2), sheen_roughness=0.6, side=DOUBLE),
        "navy_wool_seam": lambda: pbr("navy-wool-seam", color=_times("#0f1744", ((np.asarray(_t("wool_diff.jpg").image().convert("RGB")) / 255) ** 2.2).mean((0, 1))), roughness=0.9, sheen=1,
                                      sheen_color=_times("#26306a", 0.2),
                                      sheen_roughness=0.6, side=DOUBLE),  # piping too thin to show the weave
        "grey_lining": lambda: pbr("grey-lining", color="#8d8f93", map=_t("wool_diff.jpg", 6), normal_map=_t("wool_nor.jpg", 6), roughness=1, side=DOUBLE),
        "white_leather_sleeve": lambda: pbr("white-leather-sleeve", color="#ebe9e3", roughness_map=_t("leatherw_rough.jpg", 3), roughness=0.62,
                                            normal_map=_t("leatherw_nor.jpg", 3), normal_scale=0.9, clearcoat=0.25, clearcoat_roughness=0.4, side=DOUBLE),
        "rib_collar": lambda: _rib("rib-collar", COLLAR, lambda s, t: (0.33 * s, t)),
        "rib_collar_end": lambda: _rib("rib-collar-end", COLLAR, lambda s, t: (s, t), 256, 128),
        "rib_cuff": lambda: _rib("rib-cuff", CUFF, lambda s, t: (0.16 * t, 0.8 * _bulge(s)), 256, 128),
        "rib_waistband": lambda: pbr("rib-waistband", color="#1f2a5e", normal_map=_t("knit_nor.jpg", (30, 8)), roughness=0.95, side=DOUBLE),
        "chenille_patch": _patch,
        "chrome_pillow": lambda: pbr("chrome-pillow", color="#d4d4d4", map=chrome, normal_map=wool10, normal_scale=0.5, roughness=0.95, fit=True),
        "pillow_plush": lambda: pbr("pillow-plush", color="#d2d1cc", normal_map=wool10, normal_scale=0.5, roughness=0.95, sheen=1, sheen_color="#ffffff",
                                    sheen_roughness=0.7, fit=True),
        "cap_green": lambda: _cloth("cap-green", "#137a45", 0.8, "#3fbf7a"),
        "cap_black": lambda: _cloth("cap-black", "#101012", 0.15, "#44464f", 0.9),
        "cap_logo": lambda: pbr("cap-logo", map=cap_logo_texture(), roughness=0.9, fit=True),
        "cap_patch": lambda: pbr("cap-patch", map=cap_patch_texture(), roughness=0.7, fit=True),
        "helmet_shell": lambda: pbr("helmet-shell", color="#060608", roughness=0.2, clearcoat=1, clearcoat_roughness=0.1),
        "helmet_visor": lambda: pbr("helmet-visor", color="#050507", roughness=0.12, metalness=0.3, clearcoat=1, clearcoat_roughness=0.1),
        "helmet_trim": lambda: pbr("helmet-trim", color="#0e0e10", roughness=0.75),
        "helmet_seam": lambda: pbr("helmet-seam", color="#010102", roughness=0.95),
        "helmet_liner": lambda: pbr("helmet-liner", color="#1a1a1c", map=_t("wool_diff.jpg", 10), roughness=1, side=DOUBLE, fit=True),
        "helmet_badge": lambda: pbr("helmet-badge", color="#d8d8d4", roughness=0.4, metalness=0.4),
        "strap_metal": lambda: pbr("strap-metal", color="#b9bcc0", roughness=0.3, metalness=1),
        "roomba_top": lambda: pbr("roomba-top", map=roomba_top_texture(), roughness=0.55, clearcoat=0.3, clearcoat_roughness=0.4, fit=True),
        "roomba_body": lambda: pbr("roomba-body", color="#141416", roughness=0.6),
        "roomba_bumper": lambda: pbr("roomba-bumper", color="#1a1a1c", roughness=0.35, clearcoat=0.5, clearcoat_roughness=0.25),
        "roomba_dock": lambda: pbr("roomba-dock", color="#161618", roughness=0.4, clearcoat=0.4),
        "cardboard_box": lambda: pbr("cardboard-box", map=box_label_texture(), roughness=0.9, fit=True),
        "massage_gun": lambda: pbr("massage-gun", color="#09090a", roughness=0.55, clearcoat=0.3, clearcoat_roughness=0.5),
        "massage_gun_foam": lambda: pbr("massage-gun-foam", color="#161617", roughness=1, normal_map=_t("wool_nor.jpg", 20), normal_scale=0.6, fit=True),
        "massage_gun_grip": lambda: pbr("massage-gun-grip", color="#0d0d0e", roughness=0.9, normal_map=_t("leather_nor.jpg", 12)),
    })


def _times(color, k):
    """A colour times a factor in linear light. The export drops the strength of a sheen: it goes into the sheen's colour."""
    c = (np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)]) / 255) ** 2.2 * k
    return "#" + "".join(f"{round(v * 255):02x}" for v in c ** (1 / 2.2))


def _scaled(texture, k):
    """GLB holds a roughness factor up to 1: the rest goes into the map."""
    return image_tex(np.clip(np.asarray(texture.image().convert("L")) * k, 0, 255), texture.repeat, jpeg=True)


# ---------------------------------------------------------------------------------------------
# shared: sheets, tubes, cushions + shells into a batch


def sheet(nu, nv, f, flip=False, soften=0):
    """Smooth face through f(u, v), both 0..1; front side = du x dv. soften: passes that even out steps inside the sheet; its rim stays."""
    G = np.array([[f(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)])
    for _ in range(soften):
        G[1:-1, 1:-1] = convolve1d(convolve1d(G, [0.25, 0.5, 0.25], 0), [0.25, 0.5, 0.25], 1)[1:-1, 1:-1]
    face = spline_face(G)
    return -face if flip else face


def piped(pts, r, n, closed=False, up=None, start=0.0):
    """Round tube through points as one smooth side: `up` is a direction that the path never takes."""
    c = CatmullRom(pts, closed)
    ts = np.arange(n) / n if closed else np.linspace(0, 1, n + 1)
    a = np.arange(16) / 16 * 2 * PI + start
    return swept(c.point_at(ts), c.frames(ts)[1] if up is None else up, np.c_[np.cos(a), np.sin(a)] * r, closed, ring=16)


def aim(at, y, z=None):
    """Matrix that puts +Y along y, and +Z as near to z as it can be."""
    y = unit(np.asarray(y, float))
    x = unit(np.cross(y, (0, 0, 1) if z is None else z) if z is not None or abs(y[2]) < 0.9 else np.cross(y, (1, 0, 0)))
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = np.array([x, y, np.cross(x, y)]).T, at
    return m


SUNK = np.eye(4)
SUNK[2, 3] = -0.003


def add_cushion(b, m, frame, /, **o):
    c = tufted_cushion(**o)
    b.add(c.body, m.leather, frame)
    b.add(c.piping, m.leather_piping, frame)
    for g in c.buttons:  # 3 mm down in its dimple: only the top shows
        b.add(g, m.leather, frame @ SUNK)


def add_plate(b, m, a, bb, r, thick, frame, deform=None):
    b.add(plywood_plate(a, bb, r, thick, 28, deform), m.walnut_veneer, frame, {"edge": m.ply_edge})


def rubber_mount(b, m, at, direction, r=0.02, h=0.012):
    b.add(cyl(r, r * 1.08, h, 14), m.rubber, aim(at, direction))


def star_base(b, m, legs, reach, hub_y, foot_y, phase, col_top):
    """cast star base: legs lofted from the hub out to glides"""
    glide = lathe(eased([(0, 0), (0.018, 0.001), (0.024, 0.006), (0.025, 0.014), (0.02, 0.02), (0, 0.021)]), 18)  # domed puck under the leg tip
    th = np.linspace(0, 2 * PI, 361)[:-1]
    leg = np.c_[np.cos(th), np.sin(th)]
    leg = np.sign(leg) * np.abs(leg) ** (2 / 3.2)  # superellipse
    for k in range(legs):
        a = phase + k / legs * PI * 2
        d = vec(math.sin(a), 0, math.cos(a))
        c = CatmullRom([d * r + vec(0, y) for r, y in ((0.02, hub_y + 0.004), (reach * 0.35, hub_y - 0.012), (reach * 0.75, foot_y + 0.022), (reach, foot_y + 0.01))])
        b.add(swept(c.point_at(np.linspace(0, 1, 21)), (0, 1, 0), leg, scale=lambda t: (0.027 - 0.009 * t, 0.019 - 0.007 * t), strips=12), m.black_alu)
        b.add(glide, m.rubber, mat4(d * (reach - 0.012) + vec(0, foot_y - 0.012)))
    b.add(lathe(eased([(0, hub_y - 0.03), (0.045, hub_y - 0.028), (0.056, hub_y - 0.012), (0.052, hub_y + 0.018), (0.036, hub_y + 0.03), (0.03, hub_y + 0.04),
                 (0.027, col_top - 0.02), (0.034, col_top - 0.008), (0.07, col_top - 0.004), (0.072, col_top + 0.004), (0, col_top + 0.006)]), 28), m.black_alu)


# ---------------------------------------------------------------------------------------------
# Eames lounge chair 670 (local: floor at y 0, swivel at origin, +z front, +x = sitter's left)

SEAT_Y = 0.25  # seat shell mid-plane at z = 0
SEAT_TILT = deg(12)
BACK_TILT = deg(27)
HEAD_TILT = deg(14)


def chair_frames():
    seat = mat4((0, SEAT_Y, 0), (-SEAT_TILT, 0, 0))
    back = mat4((0, 0.275, -0.25), (-BACK_TILT, 0, 0))
    head = mat4(apply(back, (0, 0.415, -0.004)), (-HEAD_TILT, 0, 0))
    return seat, back, head


# cushion local (x, y, z-up) -> a frame whose y is up and z is front: rotate -90 degrees about x (local +y -> back)
LAY = mat4(rot=(-PI / 2, 0, 0))


def build_chair(m, arm_top=0.497):
    b = Batch("eames-lounge-chair")
    seat, back, head = chair_frames()

    # --- seat shell: a molded tub (bottom + side walls rising to the arms), built in the seat frame
    cos_a, sin_a = math.cos(SEAT_TILT), math.sin(SEAT_TILT)
    bw, rc = 0.29, 0.05
    W = bw + rc
    z0, z1 = -0.27, 0.305

    def tub(u, v):
        z = z0 + (z1 - z0) * v
        htop = (arm_top - SEAT_Y - z * sin_a) / cos_a  # arm-pad underside, level in chair space
        htop = lerp(htop, 0.02, smooth(0.1, 0.305, z))
        hw = max(0, htop - rc)
        la, lb = PI * rc / 2, 2 * bw
        s = u * (2 * hw + 2 * la + lb)
        if s < hw:
            x, y = -W, htop - s
        elif (s := s - hw) < la:
            x, y = -bw - rc * math.cos(s / rc), rc - rc * math.sin(s / rc)
        elif (s := s - la) < lb:
            x, y = -bw + s, 0
        elif (s := s - lb) < la:
            x, y = bw + rc * math.sin(s / rc), rc - rc * math.cos(s / rc)
        else:
            x, y = W, rc + s - la
        y = min(y, max(htop, 0.02))
        y -= 1.1 * max(0, z - 0.2) ** 2  # front lip rolls down
        return apply(seat, (x, y, z))

    b.add(thick_surface(56, 36, tub, 0.013, True), m.walnut_veneer, paint={"edge": m.ply_edge})

    # --- seat cushion (lies in the tub, front rolls over the lip)
    def roll_over(p):
        p = np.array(p, float)
        if p[1] < -0.12:
            p[2] -= 1.1 * (p[1] + 0.12) ** 2
        return p

    add_cushion(
        b, m, seat @ mat4((0, 0.007, 0.012)) @ LAY, a=0.3, b=0.285, r=0.09, t=0.1, seam=0.028, roll=0.075, n=52, seed=3,
        buttons=[(-0.105, 0.075), (0.105, 0.075)],
        creases=[
            ((-0.105, 0.075), (0.105, 0.075), 0.006, 0.012),
            ((-0.105, 0.075), (-0.29, 0.1), 0.01, 0.012),
            ((0.105, 0.075), (0.29, 0.1), 0.01, 0.012),
            ((-0.105, 0.075), (-0.12, 0.28), 0.006, 0.01),
            ((0.105, 0.075), (0.12, 0.28), 0.006, 0.01),
        ],
        wrinkle=0.0016, bulge=lambda _x, y: 1 + 0.12 * max(0, -y / 0.285), deform=roll_over)

    # --- back: shell + cushion, both wrapped around a vertical axis
    back_bend = bend_around_y(0.8)
    add_plate(b, m, 0.325, 0.205, 0.14, 0.013, back @ mat4((0, 0.2, 0)), back_bend)
    add_cushion(
        b, m, back @ mat4((0, 0.2, 0.0065)), a=0.305, b=0.19, r=0.13, t=0.1, seam=0.03, roll=0.07, n=48, seed=5,
        buttons=[(-0.1, -0.035), (0.1, -0.035)],
        creases=[
            ((-0.1, -0.035), (0.1, -0.035), 0.007, 0.012),
            ((-0.1, -0.035), (-0.3, -0.02), 0.006, 0.012),
            ((0.1, -0.035), (0.3, -0.02), 0.006, 0.012),
        ],
        wrinkle=0.0014, bulge=lambda _x, y: 1 + 0.12 * max(0, -y / 0.19), deform=back_bend)

    # --- headrest
    head_bend = bend_around_y(0.5)
    add_plate(b, m, 0.31, 0.142, 0.125, 0.013, head @ mat4((0, 0.14, 0)), head_bend)
    add_cushion(
        b, m, head @ mat4((0, 0.14, 0.0065)), a=0.296, b=0.13, r=0.12, t=0.092, seam=0.028, roll=0.065, n=44, seed=9,
        buttons=[(-0.09, 0.004), (0.09, 0.004)],
        creases=[
            ((-0.09, 0.004), (0.09, 0.004), 0.004, 0.01),
            ((-0.09, 0.004), (-0.29, 0.01), 0.003, 0.01),
            ((0.09, 0.004), (0.29, 0.01), 0.003, 0.01),
        ],
        wrinkle=0.0012, deform=head_bend)

    # --- aluminium spines behind the back + headrest, with rubber shock mounts
    nrm = vec(0, math.sin(BACK_TILT), math.cos(BACK_TILT))
    for x in (-0.11, 0.11):
        c = CatmullRom([apply(back, (x, 0.03, -0.012)), apply(back, (x, 0.38, -0.012)), apply(head, (x, 0.03, -0.004)), apply(head, (x, 0.24, -0.004))],
                       False, "catmullrom", 0.3)
        b.add(loft(c, lambda t: (0.021, 0.006, 4), 24, 12, nrm), m.black_alu)
        for y, f in ((0.08, back), (0.33, back), (0.06, head), (0.2, head)):
            rubber_mount(b, m, apply(f, (x, y, -0.006)), nrm, 0.016, 0.01)

    # --- arm pads (leather over aluminium arms), brackets to the back shell
    for s in (-1, 1):
        add_cushion(b, m, mat4((s * 0.366, 0.497, 0.035), (deg(-3), 0, 0)) @ LAY, a=0.056, b=0.255, r=0.052, t=0.07, seam=0.012, roll=0.05, n=36,
                    seed=20 + s, wrinkle=0.0012, bulge=lambda _x, y: 1 + 0.1 * max(0, -y / 0.255), deform=bend_around_x(-1.6))
        br = curve([(s * 0.37, 0.505, -0.17), (s * 0.365, 0.48, -0.26), (s * 0.34, 0.435, -0.325)])
        b.add(loft(br, lambda t: (0.02 - 0.006 * t, 0.009, 3), 14, 10), m.black_alu)
        rubber_mount(b, m, (s * 0.335, 0.43, -0.33), nrm, 0.018, 0.012)

    # --- base + swivel + mounts under the seat
    star_base(b, m, 5, 0.36, 0.105, 0.035, PI, 0.2)
    for x, z in ((-0.06, -0.05), (0.06, -0.05), (-0.06, 0.06), (0.06, 0.06)):
        top = apply(seat, (x, -0.0065, z))
        b.add(cyl(0.02, 0.022, max(0.01, top[1] - 0.205), 14), m.rubber, mat4((top[0], (top[1] + 0.205) / 2, top[2])))
    return b.build()


# ---------------------------------------------------------------------------------------------
# ottoman 671 (local: +z away from the chair) with the varsity jacket draped over it

OTT_A, OTT_B, OTT_TOP = 0.33, 0.265, 0.43


def build_ottoman(m):
    b = Batch("eames-ottoman")
    shell_bend = bend_around_x(-1.3)
    add_plate(b, m, 0.335, 0.27, 0.12, 0.013, mat4((0, 0.323, 0)) @ LAY, shell_bend)
    add_cushion(b, m, mat4((0, 0.33, 0)) @ LAY, a=0.325, b=0.26, r=0.115, t=0.095, seam=0.03, roll=0.07, n=48, seed=31, buttons=[(-0.1, 0), (0.1, 0)],
                creases=[((-0.1, 0), (0.1, 0), 0.01), ((-0.1, 0), (-0.32, 0), 0.01), ((0.1, 0), (0.32, 0), 0.01)], deform=shell_bend)
    star_base(b, m, 4, 0.3, 0.1, 0.035, PI / 4, 0.3)
    for x in (-0.05, 0.05):
        for z in (-0.05, 0.05):
            b.add(cyl(0.018, 0.02, 0.012, 12), m.rubber, mat4((x, 0.31, z)))
    return b.build()


def ridge(x):
    """cloth-fold profile: rounded ridges, sharp valleys, ~zero mean"""
    return abs(math.sin(x)) - 0.637


def make_drape(seed):
    """
    cloth drape over the ottoman top: planar jacket coords (x across, z collar -> hem) -> 3D.
    A nearly flat top panel (the melton lies on the cushion), a rolled edge over the cushion's rim, then the cloth hangs and tucks in toward
    the floor with ridge folds that bunch at the corners.
    """
    er = 0.085  # rolled edge radius of the cushion (plus the jacket's padding)
    ai, bi, rci = OTT_A - er + 0.045, OTT_B - er + 0.045, 0.05
    rnd = mulberry32(seed)
    folds = [(12 + rnd() * 30, rnd() * 6.28, 0.003 + rnd() * 0.005) for _ in range(6)]
    bumps = [((rnd() - 0.5) * 34, (rnd() - 0.5) * 34, rnd() * 6.28, 0.0012 + rnd() * 0.0016) for _ in range(7)]
    # broad soft creases across the top panel (melton is thick: wide, shallow valleys)
    creases = []
    for _ in range(8):
        a, cx, cz = rnd() * PI, (rnd() - 0.5) * 0.5, (rnd() - 0.5) * 0.4
        creases.append((math.cos(a), math.sin(a), cx, cz, 0.08 + rnd() * 0.16, 0.01 + rnd() * 0.014, 0.003 + rnd() * 0.004))

    def y_top(x, z):
        return OTT_TOP + 0.04 - 0.22 * (z + 0.03) ** 2 - 0.08 * x * x

    def crease(px, pz):
        c = 0
        for nx, nz, cx, cz, length, w, d in creases:
            dx, dz = px - cx, pz - cz
            c -= d * math.exp(-((-dx * nz + dz * nx) / w) ** 2) * math.exp(-((dx * nx + dz * nz) / length) ** 4)
        return c

    def f(px, pz, plain=False):
        """plain = no folds/bumps/creases (things lying on the cloth, like the sleeves, don't copy its folds)"""
        sd = float(sd_round_rect(px, pz, ai, bi, rci))
        bump = 0 if plain else sum(math.sin(px * kx + pz * kz + ph) * amp for kx, kz, ph, amp in bumps)
        if sd <= 0:
            return vec(px, y_top(px, pz) + bump + (0 if plain else crease(px, pz)), pz)
        nx, nz = sd_round_rect_n(px, pz, ai, bi, rci)
        cx, cz = px - nx * sd, pz - nz * sd
        l1 = er * PI / 2
        if sd < l1:
            h, dr = er * math.sin(sd / er), er * (1 - math.cos(sd / er))
        else:
            g = sd - l1
            h, dr = er + 0.1 * g - 1.1 * max(0, g - 0.08) ** 2, er + g * 0.985
        # ridge folds grow as the cloth hangs, stronger toward the corners (where it bunches)
        angle = math.atan2(cz / bi, cx / ai)
        corner = abs(math.sin(2 * angle))
        fold = 0 if plain else sum(ridge(angle * 0.3 * k + ph + 0.8 * math.sin(sd * 9 + ph)) * amp for k, ph, amp in folds)
        h += fold * smooth(0.02, 0.2, sd) * (0.8 + 1.1 * corner) + bump + (0 if plain else crease(cx, cz) * (1 - smooth(0, 0.06, sd)))
        y = y_top(cx, cz) - dr
        if y < 0.012:
            h += (0.012 - y) * 0.9
            y = 0.012
        return vec(cx + nx * h, y, cz + nz * h)

    def normal(px, pz, plain=False):
        e = 0.004
        dx = f(px + e, pz, plain) - f(px - e, pz, plain)
        dz = f(px, pz + e, plain) - f(px, pz - e, plain)
        return unit(np.cross(dz, dx))

    return f, normal


def build_jacket(m):
    b = Batch("github-varsity-jacket")
    f, normal = make_drape(17)
    ZN, ZH = -0.275, 0.62  # collar line -> hem (planar)
    HB, HF = 0.29, 0.6  # back panel half width (planar), front panels reach
    RIB = 0.05

    def off(x, z, d, plain=False):
        return f(x, z, plain) + normal(x, z, plain) * d

    def neck(x):
        return ZN + 0.015 * abs(x) / 0.3

    def surf(x0, x1, z_top, z_bot, nu, nv, offset=0):
        def at(u, v):
            x = x0 + (x1 - x0) * u
            z = z_top(x) + (z_bot(x) - z_top(x)) * v
            return off(x, z, offset) if offset else f(x, z)
        return sheet(nu, nv, at, True, 1 if nv > 5 else 0)

    def hem_z(x):
        return ZH - 0.05 * (abs(x) / HF) ** 2

    def rib_z(x):
        return hem_z(x) - RIB

    # back panel + both front panels (from the armpit down), waistband rib along the hem
    b.add(surf(-HB, HB, neck, rib_z, 44, 56), m.navy_wool_jacket)
    for x0, x1 in ((-HF, -HB), (HB, HF)):  # from the shoulder seam, under the sleeves
        b.add(surf(x0, x1, lambda x: neck(x) + 0.01 + 0.15 * ((abs(x) - HB) / (HF - HB)) ** 2, rib_z, 20, 44), m.navy_wool_jacket)
    b.add(surf(-HF, HF, rib_z, hem_z, 90, 5, 0.002), m.rib_waistband)
    # hem edge thickness: a soft rolled bead along the bottom
    b.add(piped([off(x, hem_z(x), -0.004) for x in np.linspace(-HF, HF, 61).tolist()], 0.008, 80), m.rib_waistband)
    # side edges of the front panels (placket / zip side hanging down)
    for s in (-1, 1):
        b.add(piped([f(s * HF, 0.12 + (hem_z(HF) - 0.14) * i / 20) for i in range(21)], 0.007, 24), m.navy_wool_seam)

    # chenille patch, conforming to the back just below the collar
    PW, PZ = 0.29, 0.03
    PH = PW / 2.245
    b.add(sheet(40, 18, lambda u, v: off(-PW / 2 + PW * u, PZ + PH / 2 - PH * v, 0.0035)), m.chenille_patch)

    # striped rib collar, standing up and folding toward the chair; grey lining inside the neck
    def collar(u, v):
        x = -0.16 + 0.32 * u
        z = neck(x) + 0.004
        w = 0.07 * (0.75 + 0.25 * math.sin(PI * u))
        # rises off the surface then curls over toward the chair
        return off(x, z, 0.012 + w * 0.55 * v - w * 0.25 * v * v) + vec(0, 0, -w * 0.75 * v)
    b.add(thick_surface(40, 6, collar, 0.008), m.rib_collar, paint={"edge": m.rib_waistband})
    # collar ends dive into the front panels
    for s in (-1, 1):
        e = curve([(s * 0.16, 0, neck(0.16) + 0.004), (s * 0.185, 0, neck(0.16) + 0.012), (s * 0.2, 0, neck(0.16) + 0.03)])
        b.add(piped([off(p[0], p[2], 0.014) for p in e.point_at(np.linspace(0, 1, 11))], 0.016, 12, up=(0, 1, 0), start=PI / 2), m.rib_collar_end)
    b.add(sheet(24, 8, lambda u, v: off(-0.14 + 0.28 * u, ZN - 0.005 - 0.035 * v, -0.002 + 0.006 * math.sin(u * PI)), flip=True), m.grey_lining)

    # white leather sleeves: sewn into the armholes along the back panel's side edges (a navy welt covers the
    # seam), then lying flattened down the ottoman's sides toward the hem, puffy, with elbow creases
    for s in (-1, 1):
        rnd = mulberry32(41 if s > 0 else 43)
        # folded back along the body: the sleeve runs down the ottoman's long side from the shoulder (at the
        # collar end) toward the hem, its upper edge on the armhole seam
        p0, p1 = np.array([HB + 0.1, ZN + 0.055]), np.array([HB + 0.11, 0.07])
        p2 = np.array([HB + 0.24 + rnd() * 0.02, 0.24 + rnd() * 0.03])
        # rounded shoulder cap at the start, then the upper arm, tapering to the cuff
        creases = [(0.25 + rnd() * 0.65, (rnd() - 0.5) * 0.8, 0.003 + rnd() * 0.0045) for _ in range(5)]

        def half_w(t):
            return lerp(0.055, 0.11, smooth(0, 0.2, t)) - 0.015 * smooth(0.2, 1, t)

        def puff(t, a):
            q = max(0, 1 - a * a)
            h = 0.08 * q ** 0.6 * math.sqrt(smooth(0, 0.2, t)) * (1 - 0.45 * smooth(0.3, 1, t)) * (1 + 0.12 * math.exp(-((t - 0.22) / 0.12) ** 2))
            for tk, tilt, d in creases:
                h -= d * math.exp(-((t - tk + tilt * a * 0.1) / 0.034) ** 2) * (0.4 + 0.6 * q)
            h += 0.002 * math.sin(t * 57 + a * 3) * math.sin(a * 7 + t * 13)
            return max(0.0015, h + 0.003)

        def planar(t, a):
            cx, cz = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2
            tx, tz = unit(2 * (1 - t) * (p1 - p0) + 2 * t * (p2 - p1))
            # perpendicular: across the sleeve (s flips so the grid winds outward on both sides)
            w = half_w(t) * a
            return s * (cx - tz * w), cz + tx * w

        def side(t0, t1, top, nt):
            def at(u, v):
                t, a = t0 + (t1 - t0) * v, -math.cos(PI * u)  # rows bunch toward the rim, where the puff starts upright
                return off(*planar(t, a), (puff(t, a) if top else 0.0015) + 0.004, plain=True)
            return sheet(22, nt, at, flip=(s > 0) == top)

        T1 = 0.94
        b.add(side(0, T1, True, 44), m.white_leather_sleeve)
        b.add(side(0, T1, False, 10), m.white_leather_sleeve)
        b.add(side(T1, 1, True, 3), m.rib_cuff)
        # armhole welt along the back panel's side edge
        b.add(piped([off(s * HB, ZN + 0.07 + 0.24 * i / 16, 0.002) for i in range(17)], 0.004, 24), m.navy_wool_seam)
    return b.build()


# ---------------------------------------------------------------------------------------------
# Chrome pillow + caps


def build_pillow(m):
    b = Batch("chrome-pillow")
    W, H, TK, n = 0.27, 0.25, 0.07, 36
    rnd = mulberry32(8)
    wr = [((rnd() - 0.5) * 50, (rnd() - 0.5) * 50, rnd() * 6.28) for _ in range(6)]

    def at(sx, sy, sgn=0):
        e = max(0, 1 - abs(sx) ** 2.2) ** 0.7 * max(0, 1 - abs(sy) ** 2.2) ** 0.7
        w = sum(math.sin(sx * kx + sy * ky + ph) * 0.0012 for kx, ky, ph in wr)
        # sides pull in between the corners (the corners poke out)
        return vec(sx * (W / 2) * (1 - 0.06 * (1 - sy * sy)), sy * (H / 2) * (1 - 0.06 * (1 - sx * sx)), sgn * (TK * e + w * e + 0.004))

    def side(sgn):
        return sheet(n, n, lambda u, v: at(-math.cos(PI * u), -math.cos(PI * v), sgn), flip=sgn < 0)
    b.add(side(1), m.chrome_pillow)
    b.add(side(-1), m.pillow_plush)
    seam = []
    for i in range(64):
        c, s = math.cos(i / 32 * PI), math.sin(i / 32 * PI)
        k = max(abs(c), abs(s))
        seam.append(at(c / k, s / k))
    b.add(piped(seam, 0.005, 96, True, (0, 0, 1)), m.pillow_plush)
    return b.build()


def build_cap(m, crown_mat, name, seed, logo=False, crumple=0, brim=0.072, brim_drop=0):
    """6-panel baseball cap: local origin at the crown's rim center, +z = front (brim), +y = up"""
    b = Batch(name)
    rnd = mulberry32(seed)
    noise = [(np.array([rnd() - 0.5, rnd() - 0.5, rnd() - 0.5]) * 40, rnd() * 6.28) for _ in range(5)]

    def deform(p):
        if not crumple:
            return p
        d = sum(math.sin(p @ k + ph) for k, ph in noise)
        p = p * (1, 1 - 0.45 * crumple * smooth(-0.02, 0.1, p[2] + 0.05), 1)
        return p + unit(p) * d * 0.004 * crumple

    RX, RZ, HT = 0.094, 0.104, 0.112

    def crown(u, v):
        a, el = u * PI * 2, v * (PI / 2)
        # panel seams: slight grooves every 60 degrees
        r = 1 - 0.012 * math.cos(a * 3) ** 40 * math.sin(el * 2)
        front = max(0, math.cos(a)) ** 2  # taller, flatter front panels
        ce = math.cos(el) if v < 1 else 0
        return deform(vec(math.sin(a) * ce * RX * r, math.sin(el) ** (0.85 - 0.15 * front) * HT * r, math.cos(a) * ce * RZ * r * (1 - 0.1 * front * math.sin(el))))
    b.add(grid_geo(48, 16, crown, "metric"), crown_mat)
    b.add(bd.scale(bd.Solid.make_sphere(9, angle1=-90, angle2=90), by=(1, 1, 0.5)), crown_mat, mat4(deform(vec(0, HT + 0.001, 0)) - (0, 0.004 if crumple else 0, 0)))

    # brim: from the front rim out ~7.5 cm, bent down across its width
    def visor(u, v):
        a = (u - 0.5) * PI * 0.92
        rim = vec(math.sin(a) * RX * 0.99, 0, math.cos(a) * RZ * 0.99)
        outer = vec(math.sin(a) * RX * 1.02, 0, math.cos(a) * RZ + brim * math.cos(a * 0.9))
        p = lerp(rim, outer, v)
        # pre-curved across its width; a crushed brim also folds down along its length
        p[1] = -0.25 * p[0] * p[0] - (0.02 + brim_drop) * v * v
        p[2] -= brim_drop * 0.35 * v * v
        return deform(p)
    b.add(thick_surface(24, 6, visor, 0.006), crown_mat)
    if logo:
        grid = np.array([crown(u, v) for u in np.linspace(0, 1, 144, False) for v in np.linspace(0, 0.97, 60)])
        far = np.linalg.norm(grid, axis=1)

        def on_crown(a, el, k=1.0):
            """Upstream's point of the picture, lifted to 0.7 mm over the crown."""
            p = unit(vec(math.sin(a) * math.cos(el) * RX * 1.012, math.sin(el) * HT * 1.01, math.cos(a) * math.cos(el) * RZ * 1.012 * k))
            w = np.exp((grid @ p / far - 1) / 4e-4)
            return p * ((w * far).sum() / w.sum() + 0.0007)
        b.add(sheet(8, 8, lambda u, v: on_crown((u - 0.5) * 0.9, 0.25 + v * 0.55, 0.97)), m.cap_logo)
        b.add(sheet(6, 6, lambda u, v: on_crown(PI / 2 + (u - 0.5) * 0.45, 0.2 + v * 0.42)), m.cap_patch)
    return b.build()


# ---------------------------------------------------------------------------------------------
# helmet: glossy black full-face (local: origin on the floor, +z = face, +y = crown)


def build_helmet(m):
    b = Batch("motorcycle-helmet")
    A, BH, C = 0.12, 0.135, 0.17  # half width, half height, half length
    CY = 0.14

    def shell_pt(a, el, k=1.0):
        # a: around the vertical axis (0 = face), el: -0.55 pi .. pi/2
        ce = math.cos(el) if el < PI / 2 - 1e-9 else 0
        x, y, z = math.sin(a) * ce * A, math.sin(el) * BH, math.cos(a) * ce * C
        # chin bar juts forward, back of the head rounder
        if math.cos(a) > 0 and el < 0:
            z *= 1 + 0.12 * math.cos(a) * -math.sin(el)
        return vec(x * k, CY + y * k, z * k)

    EL0 = -0.42 * PI
    b.add(grid_geo(64, 40, lambda u, v: shell_pt(u * PI * 2, EL0 + v * (PI / 2 - EL0))), m.helmet_shell)
    # visor: a slightly proud patch over the eye port with a raised rim seam
    b.add(sheet(28, 10, lambda u, v: shell_pt((u - 0.5) * 1.95, -0.2 + v * 0.62, 1.018)), m.helmet_visor)
    for el in (-0.2, 0.42):
        b.add(piped([shell_pt((i / 20 - 0.5) * 1.95, el, 1.02) for i in range(21)], 0.0042, 30, up=(0, 1, 0)), m.helmet_visor)
    b.add(piped([shell_pt(1.95 / 2, -0.2 + i / 8 * 0.62, 1.02) for i in range(9)], 0.0042, 12), m.helmet_visor)
    # visor pivots + badge on one side, rubber trim around the neck opening, liner inside
    for s in (-1, 1):
        piv = shell_pt(s * 1.45, 0.08, 1.02)
        b.add(cyl(0.022, 0.024, 0.008, 18), m.helmet_trim, mat4(piv, (0, 0, PI / 2)))
        if s > 0:
            b.add(cyl(0.012, 0.012, 0.003, 16), m.helmet_badge, mat4(piv + vec(0.005), (0, 0, PI / 2), (1, 1, 1.5)))
    b.add(piped([shell_pt(i / 48 * PI * 2, EL0) for i in range(48)], 0.008, 64, True, (0, 1, 0)), m.helmet_trim)
    b.add(grid_geo(32, 6, lambda u, v: shell_pt(u * PI * 2, EL0 + v * 0.3, 0.9), flip=True), m.helmet_liner)
    # modular chin bar: a dark parting line from the visor's lower corners back to the pivots, then down
    # behind the jaw to the neck roll (breaks the gloss reflections like the real gap does)
    for s in (-1, 1):
        seam = [(0.93, -0.215), (1.12, -0.17), (1.32, -0.08), (1.43, 0.0), (1.5, -0.12), (1.47, -0.3), (1.36, EL0 + 0.04)]
        b.add(piped([shell_pt(s * a, el, 1.004) for a, el in seam], 0.0024, 40, up=(1, 0, 0)), m.helmet_seam)

    def on_shell(a, el, lift=0.004):
        """frame of a pad on the shell: +z out of the shell, +y up the shell"""
        p = shell_pt(a, el)
        n = unit(shell_pt(a, el, 1.1) - p)
        up = shell_pt(a, el + 0.05) - p
        return aim(p + n * lift, up - n * (up @ n), n)

    # twin top vent sliders on the forehead, each with two slots
    for s in (-1, 1):
        b.add(rbox(0.022, 0.04, 0.008, 0.0035, 2), m.helmet_trim, on_shell(s * 0.3, 0.66, 0.002))
        for dx in (-0.005, 0.005):
            b.add(rbox(0.003, 0.022, 0.003, 0.0003), m.helmet_seam, on_shell(s * 0.3, 0.66, 0.0055) @ mat4((dx, 0.003, 0)))
    # rear exhaust spoiler with three slots
    b.add(rbox(0.1, 0.028, 0.02, 0.008, 2), m.helmet_trim, on_shell(PI, 0.32))
    for dx in (-0.028, 0, 0.028):
        b.add(rbox(0.018, 0.005, 0.006, 0.0003), m.helmet_seam, on_shell(PI, 0.32, 0.013) @ mat4((dx, 0, 0)))
    # chin vent: raised grille pad with slots, visor lift tab, chin-bar release button underneath
    b.add(rbox(0.06, 0.03, 0.012, 0.005, 2), m.helmet_trim, on_shell(0, -0.4, 0.003))
    for dy in (-0.007, 0.0, 0.007):
        b.add(rbox(0.044, 0.003, 0.004, 0.0003), m.helmet_seam, on_shell(0, -0.4, 0.009) @ mat4((0, dy, 0)))
    b.add(rbox(0.024, 0.012, 0.008, 0.003, 1), m.helmet_visor, on_shell(0, -0.235, 0.008))
    b.add(cyl(0.008, 0.008, 0.005, 14), m.helmet_trim, on_shell(0, -0.6, 0.002) @ mat4(rot=(PI / 2, 0, 0)))
    # chin strap hanging out of the neck opening with double D-rings
    x, y, z = shell_pt(-1.3, EL0, 0.95)
    strap = curve([(x, y, z), (x - 0.04, y - 0.04, z - 0.02), (x - 0.1, 0.012, z - 0.05), (x - 0.17, 0.006, z - 0.06)])
    b.add(loft(strap, lambda t: (0.012, 0.0015, 2), 20, 8), m.helmet_trim)
    end = strap.point_at(0.7)
    for k in (0, 0.012):
        b.add(bd.Solid.make_torus(11, 1.8), m.strap_metal, mat4(end + vec(-k, 0.002, 0)))
    return b.build()


# ---------------------------------------------------------------------------------------------
# Roomba 650 (local: origin floor center, +z front bumper)


def build_roomba(m, name):
    b = Batch(name)
    R = 0.17
    r = R - 0.016
    b.add(lathe(eased([(0, 0.012), (R - 0.02, 0.012), (R - 0.006, 0.02), (R, 0.035), (R - 0.002, 0.062), (R - 0.008, 0.074), (r, 0.078)]) + [(0, 0.078)], 48), m.roomba_body)
    # top disc, parametrized by x and z: the faceplate picture lies on it as seen from above
    a = np.arange(64) / 64 * 2 * PI
    b.add(-trimmed_face(lambda x, z: vec(x, 0.078 + 0.008 * (1 - (x * x + z * z) / (r * r)), z), (-r, -r), (r, r), np.c_[np.cos(a), np.sin(a)] * r, 12, 12), m.roomba_top)
    # front bumper: a glossy half band around the front
    b.add(lathe(eased([(R + 0.002, 0.016), (R + 0.006, 0.03), (R + 0.006, 0.06), (R + 0.001, 0.074), (R - 0.012, 0.079)]), 32, -PI * 0.47, PI * 0.94), m.roomba_bumper)
    b.add(cyl(0.012, 0.012, 0.01, 10), m.roomba_body, mat4((0.12, 0.006, 0.1)))  # side brush
    return b.build()


def build_dock(m, name):
    b = Batch(name)
    # the side outline, 6 mm larger all round as upstream's bevel makes it
    t = np.linspace(0, 1, 9)[:, None]
    slope = (1 - t) ** 2 * (0.075, 0) + 2 * t * (1 - t) * (0.065, 0.04) + t * t * (0.025, 0.075)
    d = np.gradient(slope, axis=0)
    out = slope + 0.006 * np.c_[d[:, 1], -d[:, 0]] / np.linalg.norm(d, axis=1, keepdims=True)
    for k, y in ((0, -0.006), (-1, 0.081)):  # on to the bottom and the top line
        out[k] += d[k] / d[k][1] * (y - out[k][1])
    P = [bd.Vector(x * 1000, 0, y * 1000) for x, y in [*out, (-0.006, 0.081), (-0.006, -0.006)]]
    grown = bd.Face(bd.Wire([bd.Edge.make_spline(P[:9]), *(bd.Edge.make_line(P[a], P[b]) for a, b in ((8, 9), (9, 10), (10, 0)))]))
    b.add(extruded(grown, 0.162, 0.0059), m.roomba_dock, mat4(rot=(0, -PI / 2, 0)) @ mat4((0, 0, -0.081)))  # the slope faces the room
    return b.build()


# ---------------------------------------------------------------------------------------------
# massage gun (local: body along +x, handle down -y, lying on its side later)


def build_massage_gun(m):
    b = Batch("massage-gun")
    b.add(lathe(eased([(0, -0.105), (0.024, -0.104), (0.031, -0.095), (0.032, 0.06), (0.028, 0.075), (0.017, 0.08), (0.015, 0.11), (0, 0.112)]), 24),
          m.massage_gun, mat4(rot=(0, 0, -PI / 2)))
    b.add(bd.Solid.make_sphere(27, angle1=-90, angle2=90), m.massage_gun_foam, mat4((0.135, 0, 0)))
    hc = curve([(-0.035, -0.02, 0), (-0.045, -0.08, 0), (-0.055, -0.14, 0)])
    b.add(loft(hc, lambda t: (0.02 + 0.002 * t, 0.024, 2.6), 12, 16, (0, 0, 1)), m.massage_gun_grip)
    b.cyl(m.massage_gun, 0.03, 0.02, (-0.056, -0.15, 0), seg=20)
    b.cyl(m.massage_gun_grip, 0.02, 0.006, (-0.108, 0, 0), axis="x")
    return b.build()


# ---------------------------------------------------------------------------------------------


def build(_ctx):
    m = lounge_materials()
    parts = []

    def put(shape, *frames):
        a = np.eye(4)
        for f in frames:
            a = a @ f
        parts.append(shape.moved(_location(_cad_matrix(a))))

    def at(pos, rot=(0, 0, 0)):
        return mat4(pos, rot, order="YXZ")

    # chair: RoomPlan puts it at (2.21, -2.50) facing south-west; photos 9-11, 107-111 refine it
    chair = at((2.06, 0, -2.55), (0, -1.1, 0))
    put(build_chair(m), chair)
    # pillow leaning against the back, caps beside it (chair-local placement)
    put(build_pillow(m), chair, at((-0.08, 0.47, -0.12), (deg(-16), deg(-6), deg(3))))
    put(build_cap(m, m.cap_green, "green-cap", 3, crumple=2, brim=0.05, brim_drop=0.045), chair, at((0.05, 0.415, -0.03), (deg(-24), deg(200), deg(-12))))
    put(build_cap(m, m.cap_black, "black-cap", 5, logo=True), chair, at((0.2, 0.47, -0.08), (deg(-10), deg(80), deg(62))))

    # ottoman + jacket (one body: the jacket is draped over it); local -z (collar) toward the chair
    put(bd.Compound(label="eames-ottoman-with-jacket", children=[build_ottoman(m), build_jacket(m)]), at((1.47, 0, -2.13), (0, math.atan2(-0.77, 0.34), 0)))

    # helmet on the floor in front of the ottoman (photos 107-111, 30-31)
    put(build_helmet(m), at((1.04, 0, -2.05), (-0.35, -0.5, 0.25)))

    # two Roomba 650s by the east wall with their docks, a flat box across them (photos 9-12)
    for i, (x, z, r) in enumerate(((2.62, -1.91, 1.9), (2.55, -1.55, 1.3)), 1):
        put(build_roomba(m, f"roomba-{i}"), at((x, 0, z), (0, r, 0)))
    for z, side in ((-1.93, "lounge-side"), (-1.5, "desk-side")):  # side: the neighbor the dock is nearer
        put(build_dock(m, f"roomba-dock-{side}"), at((2.86, 0, z)))
    box = bd.Solid.make_box(280, 170, 60, bd.Plane((-140, -85, -30)))
    box.label, box.material = "parts-box", m.cardboard_box
    put(box, mat4((2.57, 0.118, -1.64), (0.12, 0.35, 0.03)))

    # massage gun lying on the rug by the softbox stand (photos 9, 11, 12)
    put(build_massage_gun(m), at((1.98, 0.032, -1.3), (PI / 2, 0.5 + PI, 0)))
    return bd.Compound(label="lounge", children=parts)
