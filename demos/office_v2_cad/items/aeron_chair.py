"""
Herman Miller Aeron (classic, size B) in graphite with the polished-aluminium base and arm brackets, at the desk (photos 25-28, 87-89).

Built in chair space (origin on the floor under the gas cylinder, +z = the way the sitter faces, +y up), then placed where the fused scan
has it: column at (1.20, 0.43), facing ~46 degrees (south-east), seat top 0.575, back reclined ~14 degrees with its top at 1.06.

Parts: tapered + curved Pellicle back (woven, see-through mesh texture with alpha) in a swept graphite frame; seat pan mesh in its frame with
the waterfall front; the "Y" back support and PostureFit butterfly pad behind the mesh; tilt housing with tension knob and levers; black gas
cylinder with the chrome rod; five-star polished base with arched legs; dual-wheel casters; arms (polished bracket, black slotted post,
urethane pad).
"""
import math

import build123d as bd
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire, BRepBuilderAPI_Sewing
from OCP.BRepLib import BRepLib
from OCP.Geom import Geom_BSplineSurface
from OCP.Geom2dAPI import Geom2dAPI_Interpolate
from OCP.gp import gp_Pnt, gp_Pnt2d
from OCP.ShapeFix import ShapeFix_Face
from OCP.collections import Array1_double, Array1_int, Array2_gp_Pnt, HArray1_double, HArray1_gp_Pnt2d
from scipy.interpolate import CubicSpline, make_interp_spline

from packages.room_runtime_cad.helpers import cad_pt
from packages.room_runtime_cad.materials import DOUBLE, canvas_tex, height_tex, image_tex, mulberry32, pbr

from ._lounge_geo import Batch, CatmullRom, cyl, lathe, mat4, rbox, vec

# ---------------------------------------------------------------------------------------------
# textures (drawn once)

# tile width in meters: 16 elastomer strands at 9 mm (about 48 strands across the top of the back, counted in photo 27)
PELLICLE_TILE = 0.144
STRANDS = 16


def pellicle_textures(strand_w, fill, weft_a, seed, tone):
    """
    Pellicle, computed per texel (u = across the strands, v = along them): round elastomer strands wrapped by yarn (the "beaded chain" look: a
    bead per wrap, staggered strand to strand like a twill), fine weft threads bridging the see-through gaps. Each strand's normal is a full
    half-cylinder across its width, so a light catches it as a thin bright line along the strand. The roughness map is glossy on the strand
    crowns, matte in the yarn wraps and gaps.
    """
    N = 512
    P = N / STRANDS
    wp = P * 0.5
    rand, sw, ph, tones = mulberry32(seed), [], [], []
    for i in range(STRANDS):
        sw.append(P * strand_w * (1 + (rand() - 0.5) * 0.05))
        ph.append((i * 0.41 + rand() * 0.08) % 1)
        tones.append(0.9 + rand() * 0.2)
    y, x = np.mgrid[0:N, 0:N].astype(float)
    i = (x // P).astype(int)
    sw, ph, tones = np.array(sw)[i], np.array(ph)[i], np.array(tones)[i]
    u = (x + 0.5 - (i + 0.5) * P) / (sw / 2)
    # the yarn wraps spiral round the strand: skew the bead phase across its width (twisted look)
    t = ((y + 0.5 + np.clip(u, -1, 1) * sw * 0.08) / wp + ph) % 1
    bead = 0.5 - 0.5 * np.cos(2 * np.pi * t)  # 0 at a wrap, 1 mid-bead
    c = np.sqrt(np.clip(1 - u * u, 0, 1))
    on = np.abs(u) < 1
    # gap: weft threads cross where this strand wraps (thin, slightly fuzzy)
    w = np.maximum(0, 1 - np.minimum(t, 1 - t) * wp / 1.3)
    # wraps pinch the strand; yarn fuzz across the bead
    h = np.where(on, c ** 0.75 * (0.94 + 0.06 * np.sqrt(bead)) * (sw / 2) * 0.55, w * 2.2)
    alb = np.where(on, (0.012 + 0.03 * c * (0.7 + 0.3 * bead)) * tones * tone, 0.02 + 0.012 * w)
    a = np.where(on, 1, fill + (weft_a - fill) * w)
    r = np.where(on, 0.6 - 0.32 * c * c * (0.6 + 0.4 * bead), 0.78)

    def srgb(v):
        return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055) * 255

    def up(m):  # upstream's rows count v from the bottom
        return m[::-1]

    color = np.dstack([srgb(alb), srgb(alb), srgb(alb * 1.06), a * 255])
    return {"map": image_tex(up(color)), "roughness_map": image_tex(up(r * 255), jpeg=True), "normal_map": height_tex(up(h))}


def grain_normal(seed, size, blobs, strength, repeat):
    """fine stipple for the textured graphite plastic / urethane arm pads"""
    def draw(c, *_):
        c.fill_style = "#808080"
        c.fill_rect(0, 0, size, size)
        rand = mulberry32(seed)
        for _i in range(blobs):
            r = 0.6 + rand() * 1.8
            c.fill_style = "rgba(0,0,0,0.18)" if rand() < 0.5 else "rgba(255,255,255,0.18)"
            x, y = rand() * size, rand() * size
            for ox, oy in ((0, 0), (size, 0), (0, size), (-size, 0), (0, -size)):
                if -r < x + ox < size + r and -r < y + oy < size + r:
                    c.begin_path()
                    c.arc(x + ox, y + oy, r, 0, math.pi * 2)
                    c.fill()
    height = np.asarray(canvas_tex(size, size, draw).image().convert("L")) / 255
    return height_tex(height, 2 * strength, repeat)


def brushed():
    def draw(c, *_):
        r = mulberry32(3)
        c.fill_style = "#c8c8c8"
        c.fill_rect(0, 0, 256, 256)
        for _i in range(900):
            v = int(150 + r() * 105)
            c.fill_style = f"rgb({v},{v},{v})"
            c.fill_rect(r() * 256, r() * 256, 20 + r() * 90, 1)
    return canvas_tex(256, 256, draw, (6, 1))


# ---------------------------------------------------------------------------------------------
# geometry helpers


def _fit(G, closed):
    """(knots, multiplicities, coefficients) of the cubic spline through G along axis 0, evenly parametrized 0..1."""
    if closed:
        G = np.concatenate([G, G[:1]])
    x = np.linspace(0, 1, len(G))
    slope = CubicSpline(x, G, bc_type="periodic" if closed else "natural")
    s = make_interp_spline(x, G, k=3, bc_type=([(1, slope(0, 1))], [(1, slope(1, 1))]))
    return *np.unique(s.t, return_counts=True), s.c


def spline_surface(G, closed_u=False, closed_v=False):
    """Smooth surface through the grid G[i][j] (room metres): u along i, v along j, both 0..1. A closed direction does not repeat its first points."""
    ku, mu, C = _fit(np.asarray(G, float), closed_u)
    kv, mv, C = _fit(C.swapaxes(0, 1), closed_v)
    C = C.swapaxes(0, 1)
    poles = Array2_gp_Pnt(1, C.shape[0], 1, C.shape[1])
    for i, row in enumerate(C, 1):
        for j, p in enumerate(row, 1):
            poles.SetValue(i, j, gp_Pnt(*tuple(cad_pt(*map(float, p)))))
    arrays = []
    for kind, values in ((Array1_double, ku), (Array1_double, kv), (Array1_int, mu), (Array1_int, mv)):
        a = kind(1, len(values))
        for i, v in enumerate(values.tolist(), 1):
            a.SetValue(i, v)
        arrays.append(a)
    return Geom_BSplineSurface(poles, *arrays, 3, 3, False, False)


def spline_face(G, closed_u=False, closed_v=False):
    return bd.Face(BRepBuilderAPI_MakeFace(spline_surface(G, closed_u, closed_v), 1e-4).Face())


def trimmed_face(f, lo, hi, loop, nu=40, nv=40):
    """Part of the smooth surface f(a, b) -> point over lo..hi that lies inside the closed loop of (a, b) points."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    surface = spline_surface([[f(a, b) for b in np.linspace(lo[1], hi[1], nv)] for a in np.linspace(lo[0], hi[0], nu)])
    pts = HArray1_gp_Pnt2d(1, len(loop))
    for i, p in enumerate((np.array(loop) - lo) / (hi - lo), 1):
        pts.SetValue(i, gp_Pnt2d(*map(float, p)))
    even_steps = HArray1_double(1, len(loop) + 1)  # as in spline_face, so that a band through the same loop meets this rim
    for i in range(len(loop) + 1):
        even_steps.SetValue(i + 1, i / len(loop))
    curve = Geom2dAPI_Interpolate(pts, even_steps, True, 1e-9)
    curve.Perform()
    wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve.Curve(), surface).Edge()).Wire()
    face = BRepBuilderAPI_MakeFace(surface, wire, True).Face()
    BRepLib.BuildCurves3d_s(face)
    fix = ShapeFix_Face(face)
    fix.FixOrientation()
    return bd.Face(fix.Face())


def solid_of(faces, name):
    """One solid from faces whose rims agree within 0.05 mm."""
    sewing = BRepBuilderAPI_Sewing(0.05)
    for f in faces:
        sewing.Add(f.wrapped)
    sewing.Perform()
    shells = bd.Compound(sewing.SewedShape()).shells() if len(faces) > 1 else [bd.Shell(faces)]
    if len(shells) != 1 or sewing.NbFreeEdges():
        raise ValueError(f"{name}: the faces do not close")
    s = bd.Solid(shells[0])
    s = s if s.volume > 0 else bd.Solid(s.wrapped.Reversed())
    if not s.is_valid or s.volume <= 0:
        raise ValueError(f"{name}: no sound solid")
    return s


def rrect(w, h, r, seg=12):
    """CCW rounded rectangle (a across, b up), centred"""
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    out = []
    for cx, cy, a0 in ((w / 2 - r, -h / 2 + r, -0.5), (w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 0.5), (-w / 2 + r, -h / 2 + r, 1)):
        a = np.pi * (a0 + np.linspace(0, 0.5, seg + 1))
        out.append(np.c_[cx + np.cos(a) * r, cy + np.sin(a) * r])
    return np.vstack(out)


def eased(pts, share=0.35):
    """Lathe profile with its corners rounded: upstream's averaged normals make a coarse profile look like that."""
    P = np.array(pts, float)
    out = [P[0]]
    for a, p, b in zip(P, P[1:], P[2:]):
        u, v = a - p, b - p
        cut = share * min(np.linalg.norm(u), np.linalg.norm(v))
        u, v = p + unit(u) * cut, p + unit(v) * cut
        out += [(1 - t) ** 2 * u + 2 * t * (1 - t) * p + t * t * v for t in np.linspace(0, 1, 6)]
    return [tuple(p) for p in [*out, P[-1]]]


def even(loop, n):
    """n points at even distances on a closed polyline."""
    p = np.vstack([loop, loop[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    t = np.arange(n) / n * s[-1]
    return np.array([np.interp(t, s, p[:, k]) for k in range(p.shape[1])]).T


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def swept(path, normals, profile, closed=False, scale=None, ring=40, strips=1):
    """
    Sweep a closed CCW profile (a -> binormal, b -> normal) along a path. normals[i] orients the profile (projected perpendicular to the
    tangent). scale(t) -> (sa, sb) varies the section. Open paths get flat ends.
    strips: cut the side lengthwise into so many faces; the mesh of a shiny part is then even enough for its highlights.
    """
    path, n = np.array(path, float), len(path)
    T = np.roll(path, -1, 0) - np.roll(path, 1, 0) if closed else np.vstack([path[1] - path[0], path[2:] - path[:-2], path[-1] - path[-2]])
    T, N = unit(T), np.broadcast_to(np.asarray(normals, float), path.shape)
    N = unit(N - (N * T).sum(1, keepdims=True) * T)
    B = np.cross(T, N)
    S = np.array([scale(i / (n if closed else n - 1)) for i in range(n)]) if scale else np.ones((n, 2))
    prof = even(profile, ring)
    G = path[:, None] + B[:, None] * (prof[None, :, :1] * S[:, None, :1]) + N[:, None] * (prof[None, :, 1:] * S[:, None, 1:])
    if strips == 1:
        sides = [spline_face(G, closed_u=closed, closed_v=True)]
        ends = [] if closed else [[e] for e in sides[0].edges() if e.is_closed]
    else:
        surface, v = spline_surface(G, closed, True), np.linspace(0, 1, strips + 1).tolist()
        sides = [bd.Face(BRepBuilderAPI_MakeFace(surface, 0.0, 1.0, a, b, 1e-4).Face()) for a, b in zip(v, v[1:])]
        ends = [[min(f.edges(), key=lambda e: (e @ 0.5 - f.position_at(u, 0.5)).length) for f in sides] for u in (0, 1)]
    return solid_of([*sides, *(bd.Face(bd.Wire(e)) for e in ends)], "swept")


def plate(f, outline, section, crown=None):
    """Solid plate with a shaped rim over a CCW outline: f(a, b, h) -> point at height h over the bent plane. section = [(outward offset, height)]
    from the rim of the upper face to the rim of the lower one. crown(a, b) lifts the upper face."""
    outline = even(np.array(outline), len(outline))
    out = outline - inset(outline, 1.0)
    side = spline_face([[f(*(p + d * o), h) for o, h in section] for p, d in zip(outline, out)], closed_u=True)
    lo, hi = outline.min(0) - 0.004, outline.max(0) + 0.004
    top = trimmed_face(lambda a, b: f(a, b, section[0][1] + (crown(a, b) if crown else 0)), lo, hi, outline)
    low = trimmed_face(lambda a, b: f(a, b, section[-1][1]), lo, hi, outline)
    return solid_of([side, top, low], "plate")


def mirrored_outline(half, samples):
    """closed smooth outline through mirrored right-half control points (x >= 0), resampled evenly, CCW"""
    pts = [(x, y, 0) for x, y in half] + [(-x, y, 0) for x, y in half[-2:0:-1]]
    p = CatmullRom(pts, True).point_at(np.arange(samples) / samples)[:, :2]
    q = np.roll(p, -1, 0)
    return p if (p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum() > 0 else p[::-1]


def inset(pts, d):
    """inset a CCW polygon by d (average of edge normals)"""
    t = unit(np.roll(pts, -1, 0) - np.roll(pts, 1, 0))
    return pts + d * np.c_[-t[:, 1], t[:, 0]]


def half_width_at(pts, y):
    """half-width of a symmetric outline at height y (right side intersection)"""
    (x0, y0), (x1, y1) = pts.T, np.roll(pts, -1, 0).T
    with np.errstate(divide="ignore", invalid="ignore"):
        x = np.where(((y0 - y) * (y1 - y) <= 0) & (y0 != y1), x0 + (y - y0) / (y1 - y0) * (x1 - x0), 0)
    return float(x.max())


def smooth(pts, n):
    return CatmullRom(pts).point_at(np.linspace(0, 1, n + 1))


def smoothstep(x, a, b):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------------------------
# dimensions (chair space, meters): Aeron size B, as set up at the desk

SEAT_Y = 0.575  # top of the seat frame (flat part)
SEAT_ZC = 0.045  # seat centre ahead of the column
BACK_Y0, BACK_Z0 = 0.565, -0.19  # bottom of the back frame
BACK_H = 0.526
RECLINE = math.radians(14)


def _back(X, Y):
    zb = 0.8 * X * X + 0.02 * math.exp(-(((Y - 0.12) / 0.1) ** 2)) - 0.035 * max(0, (Y - 0.3) / 0.22) ** 2
    c, s = math.cos(RECLINE), math.sin(RECLINE)
    return vec(X, BACK_Y0 + Y * c + zb * s, BACK_Z0 - Y * s + zb * c)


def back_n(X, Y, e=1e-3):
    return unit(np.cross(_back(X + e, Y) - _back(X - e, Y), _back(X, Y + e) - _back(X, Y - e)))


def back_p(X, Y, off=0.0):
    """back surface: X across, Y up the back (unreclined) -> chair space"""
    return _back(X, Y) + (back_n(X, Y) * off if off else 0)


def seat_y(x, z):
    """seat surface: x across, z fore-aft -> height (waterfall front, slight rearward pitch)"""
    zl = z - SEAT_ZC
    y = SEAT_Y + zl * 0.04
    if zl > 0.13:
        y -= 3.6 * (zl - 0.13) ** 2
    return y + 0.012 * (abs(x) / 0.25) ** 3  # sides roll up a touch


def seat_n(x, z, e=1e-3):
    dz = vec(0, seat_y(x, z + e) - seat_y(x, z - e), 2 * e)
    dx = vec(2 * e, seat_y(x + e, z) - seat_y(x - e, z), 0)
    return unit(np.cross(dz, dx))


def seat_p(x, z, off=0.0):
    return vec(x, seat_y(x, z), z) + (seat_n(x, z) * off if off else 0)


# ---------------------------------------------------------------------------------------------


def pellicle(name, w, h, opaque=False, **o):
    """See-through mesh, w x h tiles on its face."""
    maps = {k: t.repeated((float(w), float(h))) for k, t in pellicle_textures(**o).items()}
    if opaque:
        maps["map"] = image_tex(maps["map"].image().convert("RGB"), maps["map"].repeat)
    return pbr(name, **maps, roughness=1, specular_intensity=0.75, side=DOUBLE, opacity=None if opaque else 0.999, fit=True)  # under 1 selects blending


def _materials():
    plastic_nor = grain_normal(11, 256, 5000, 1.2, 20)
    return {
        "frame": pbr("graphite", color="#1e1f22", specular_intensity=0.6, roughness=0.46, clearcoat=0.12, clearcoat_roughness=0.32,
                     normal_map=plastic_nor, normal_scale=0.35),
        "black_plastic": pbr("blackPlastic", color="#0d0d0f", specular_intensity=0.4, roughness=0.56, clearcoat=0.08, clearcoat_roughness=0.4,
                             normal_map=plastic_nor, normal_scale=0.3),
        # tilt housing sits right under the see-through seat: keep it matte so it doesn't catch the pot light
        "mech": pbr("mech", color="#050506", roughness=0.9, specular_intensity=0.05),
        "pad": pbr("armPad", color="#0f0f11", specular_intensity=0.5, roughness=0.44, clearcoat=0.22, clearcoat_roughness=0.28,
                   normal_map=grain_normal(23, 256, 9000, 0.9, 12), normal_scale=0.4),
        "polished": pbr("polishedAlu", color="#c4c6ca", metalness=1, roughness=0.3, roughness_map=brushed(), fit=True),
        "chrome": pbr("chrome", color="#e8e8ea", metalness=1, roughness=0.1),
        # hard nylon twin-wheel casters: glossy tread, matte moulded hub
        "wheel": pbr("caster", color="#101012", roughness=0.34, specular_intensity=0.6, clearcoat=0.3, clearcoat_roughness=0.22),
        "hub": pbr("casterHub", color="#1c1c1f", roughness=0.6, specular_intensity=0.4, normal_map=plastic_nor, normal_scale=0.3),
    }


def _base(B, m):
    B.add(lathe(eased([(0, 0.092), (0.034, 0.092), (0.043, 0.1), (0.046, 0.125), (0.044, 0.16), (0.036, 0.178), (0.03, 0.182), (0, 0.182)]), 40), m["polished"])
    rand, R = mulberry32(5), 0.315
    # arched leg along +z: leaves the hub level, sweeps down to the caster boss
    t = np.linspace(0, 1, 15)
    path = np.c_[0 * t, 0.145 - 0.06 * t ** 1.6 + 0.012 * np.sin(t * np.pi) * (1 - t), 0.02 + t * (R - 0.02)]
    prof = rrect(1, 1, 0.42)
    prof[:, 1] += 0.08 * (prof[:, 1] > 0)
    leg = swept(path, (0, 1, 0), prof, scale=lambda t: (0.054 - 0.022 * t, 0.042 - 0.016 * t), strips=12)
    boss = lathe(eased([(0, 0.066), (0.016, 0.066), (0.019, 0.072), (0.019, 0.094), (0.015, 0.1), (0, 0.101)]), 20)
    # twin-wheel hard caster, swivelled: two nylon wheels either side of a moulded body whose hood arches over them from the stem socket;
    # recessed hubs with a chrome axle cap. Caster space: x = axle, y up from the axle, z = trail direction (the stem stands at z = -off)
    off, WR = 0.022, 0.03  # trailing axle; wheel radius (60 mm wheels)
    rim = [(0.012, -0.0078), (0.022, -0.0082), (0.0265, -0.0072), (0.0292, -0.0045), (WR, -0.0012), (WR, 0.0012), (0.0292, 0.0045), (0.0265, 0.0072),
           (0.022, 0.0082), (0.012, 0.0078)]
    tire = lathe([*rim, rim[0]], 22)
    hub_disc = lathe([(0, 0.0062), (0.0125, 0.0062), (0.0128, 0.0078), (0.0128, -0.0078), (0.0125, -0.0062), (0, -0.0062)], 16)
    axle_cap = lathe([(0, 0.0012), (0.0045, 0.0012), (0.005, 0), (0.0045, -0.0012), (0, -0.0012)], 12)
    body = swept(smooth([(0, -0.004, 0.004), (0, 0.012, -0.006), (0, 0.03, -off)], 8), (1, 0, 0), rrect(0.026, 0.009, 0.004))
    ang = np.pi * (0.5 + np.linspace(-0.15, 0.8, 15) * 0.62)  # over the top, rear -> front
    arc = np.c_[0 * ang, np.sin(ang), np.cos(ang)]
    hood = swept(arc * (WR + 0.0045), arc, rrect(0.043, 0.004, 0.0018), scale=lambda t: (1 - 0.12 * abs(t - 0.4), 1))
    stem = cyl(0.006, 0.006, 0.02, 10)
    for k in range(5):
        a = k / 5 * math.pi * 2 + 0.35
        B.push(mat4(rot=(0, a, 0)))
        B.add(leg, m["polished"])
        B.add(boss, m["polished"], mat4((0, 0, R)))
        B.add(stem, m["chrome"], mat4((0, 0.064, R)))
        B.pop()
        sw = a + math.pi + (rand() - 0.5) * 1.6
        B.push(mat4((math.sin(a) * R + math.sin(sw) * off, WR, math.cos(a) * R + math.cos(sw) * off), (0, sw, 0)))
        for side in (-1, 1):
            wx = side * 0.0135
            for shape, mat, x in ((tire, "wheel", wx), (hub_disc, "hub", wx), (axle_cap, "chrome", wx + side * 0.0068)):
                B.add(shape, m[mat], mat4((x, 0, 0), (0, 0, math.pi / 2)))
        # body between the wheels (axle boss -> stem socket) + the hood over both wheels
        B.add(body, m["black_plastic"])
        B.add(hood, m["black_plastic"])
        B.pop()


def _tilt(B, m):
    """gas cylinder and the tilt housing under the seat"""
    black, mech = m["black_plastic"], m["mech"]
    B.add(lathe([(0, 0.175), (0.03, 0.175), (0.032, 0.185), (0.03, 0.195), (0, 0.195)], 28), black)  # dust boot
    B.add(lathe([(0, 0.19), (0.0145, 0.19), (0.0145, 0.262), (0, 0.262)], 24), m["chrome"])
    B.add(lathe([(0, 0.258), (0.024, 0.258), (0.0265, 0.264), (0.0265, 0.43), (0, 0.43)], 28), black)
    B.add(rbox(0.2, 0.062, 0.29, 0.018), mech, mat4((0, 0.47, 0.005), (math.radians(-3), 0, 0)))
    # cross rails from the housing to the seat frame sides
    for s in (-1, 1):
        for pts in (((0.08, 0.5, -0.08), (0.15, 0.522, -0.095), (0.178, 0.548, -0.1)), ((0.08, 0.5, 0.14), (0.19, 0.525, 0.17), (0.225, 0.545, 0.17))):
            B.add(swept(smooth([(s * x, y, z) for x, y, z in pts], 10), (0, 0, 1), rrect(0.026, 0.018, 0.007)), mech)
    # tension knob pointing forward under the front, with its knurl ribs
    knob = lathe([(0, 0), (0.026, 0), (0.03, 0.006), (0.031, 0.04), (0.028, 0.048), (0, 0.05)], 28)
    B.add(knob, black, mat4((0, 0.452, 0.145), (math.pi / 2, 0, 0)))
    rib = rbox(0.006, 0.006, 0.034, 0.002, 1)
    for i in range(16):
        a = i / 16 * math.pi * 2
        B.add(rib, black, mat4((math.cos(a) * 0.03, 0.452 + math.sin(a) * 0.03, 0.172), (0, 0, a)))
    # levers: height + tilt lock on the right, forward tilt on the left
    for x, z, length, droop in ((-0.1, 0.06, 0.085, 0.2), (-0.1, -0.06, 0.075, 0.1), (0.1, 0.02, 0.07, 0.15)):
        s = math.copysign(1, x)
        pts = [(x, 0.465, z), (x + s * length * 0.6, 0.462 - droop * 0.02, z + 0.01), (x + s * length, 0.455 - droop * 0.05, z + 0.02)]
        B.add(swept(smooth(pts, 6), (0, 1, 0), rrect(0.03, 0.009, 0.004)), black)


def _seat(B, m):
    # centreline of the seat frame rim (x across, z fore-aft)
    half = ((0, -0.172), (0.12, -0.17), (0.185, -0.155), (0.205, -0.115), (0.215, -0.02), (0.228, 0.1), (0.232, 0.17), (0.222, 0.215), (0.185, 0.238),
            (0.1, 0.25), (0, 0.253))
    outline = mirrored_outline([(x, z + SEAT_ZC) for x, z in half], 100)
    ring = outline[::-1]  # so that the profile's +a points outward
    # seat frame section (a -> outward, b -> up): a flat, softly crowned top face, a full round on the outside rolling into a deep skirt, and
    # a small lip on the inside that the mesh carrier tucks under
    prof = CatmullRom([(a, b, 0) for a, b in (
        (-0.008, -0.04), (0.004, -0.043), (0.012, -0.036), (0.0165, -0.018), (0.0175, -0.004), (0.016, 0.004), (0.0105, 0.0068), (0, 0.0074),
        (-0.009, 0.0062), (-0.0145, 0.003), (-0.0167, -0.002), (-0.0152, -0.0058), (-0.0122, -0.0072), (-0.0116, -0.02), (-0.011, -0.033))], True)

    def scale(t):
        # wider at the front (waterfall roll), slimmer along the back edge
        z = ring[round(t * len(ring)) % len(ring)][1] - SEAT_ZC
        front, rear = smoothstep(z, 0.08, 0.24), smoothstep(-z, 0.1, 0.17)
        return 1 + 0.25 * front - 0.12 * rear, 1 + 0.2 * front

    B.add(swept([seat_p(x, z) for x, z in ring], [seat_n(x, z) for x, z in ring], prof.point_at(np.arange(80) / 80)[:, :2], True, scale), m["frame"])

    # the mesh, tucked into the rim, sagging a little in the middle
    inner = inset(outline, 0.013)

    def pan(x, z):
        s, zn = x / max(half_width_at(inner, float(np.clip(z, -0.09, 0.24))), 0.15), (z - SEAT_ZC) / 0.2
        return seat_p(x, z, -0.014 * (1 - s * s) * max(0, 1 - zn * zn * 0.8) - 0.005)

    lo, hi = inner.min(0), inner.max(0)
    # alpha-to-coverage with alphaTest 0.02 draws every gap of the seat solid upstream: an opaque picture looks the same
    mat = pellicle("pellicleSeat", *((hi - lo) / PELLICLE_TILE), opaque=True, strand_w=0.68, fill=0.28, weft_a=0.9, seed=9, tone=1.15)
    B.add(trimmed_face(pan, lo - 0.002, hi + 0.002, inner), mat, name="pellicleSeat")


def _back_rest(B, m):
    half = ((0, 0), (0.09, 0.004), (0.138, 0.03), (0.153, 0.08), (0.16, 0.14), (0.176, 0.22), (0.206, 0.31), (0.231, 0.38), (0.243, 0.43), (0.241, 0.47),
            (0.224, 0.498), (0.18, 0.515), (0.09, 0.523), (0, BACK_H))
    outline = mirrored_outline(half, 110)

    def scale(t):
        low = 1 - smoothstep(outline[round(t * len(outline)) % len(outline)][1], 0.05, 0.3)
        return 1 + 0.35 * low, 1 + 0.5 * low

    B.add(swept([back_p(x, y) for x, y in outline], [back_n(x, y) for x, y in outline], rrect(0.033, 0.036, 0.012) - (0, 0.013), True, scale), m["frame"])

    inner, tiles = inset(outline, 0.01), 3  # 48 strands across the top, converging toward the waist

    def width(y):  # the strands run on straight past the rounded ends
        return half_width_at(inner, float(np.clip(y, 0.06, 0.45)))

    loop = np.array([(x / width(y), y) for x, y in inner])
    lo, hi = loop.min(0), loop.max(0)
    mat = pellicle("pellicleBack", (hi[0] - lo[0]) / 2 * tiles, (hi[1] - lo[1]) / PELLICLE_TILE, strand_w=0.76, fill=0.3, weft_a=0.88, seed=7, tone=1.3)
    B.add(trimmed_face(lambda s, y: back_p(s * width(y), y, -0.002), lo - 0.002, hi + 0.002, loop), mat, name="pellicleBack")

    # "Y" back support: stem from the tilt housing, forks up behind the mesh to the frame sides
    stem = [(0, 0.47, -0.08), (0, 0.478, -0.16), (0, 0.505, -0.215), back_p(0, 0, -0.045), back_p(0, 0.06, -0.04)]
    stem = smooth(stem, 20)
    turn = np.gradient(stem, axis=0) @ np.array([[0, 0, 0], [0, 0, 1], [0, -1, 0]])  # the path turns through the vertical, the section with it
    B.add(swept(stem, turn, rrect(0.09, 0.028, 0.012), scale=lambda t: (1 - 0.25 * t, 1)), m["frame"])
    for s in (-1, 1):
        ts = np.linspace(0, 1, 13)
        at = [(s * (0.02 + 0.13 * t ** 0.85), 0.05 + 0.2 * t) for t in ts]
        B.add(swept([back_p(x, y, -0.038 + 0.02 * t) for (x, y), t in zip(at, ts)], [back_n(x, y) for x, y in at], rrect(0.028, 0.013, 0.005),
                    scale=lambda t: (1.15 - 0.35 * t, 1)), m["frame"])
    # PostureFit: butterfly pad low on the back, pressing the mesh from behind
    bevel = np.linspace(0, np.pi / 2, 5)
    section = [*zip(0.003 * np.sin(bevel), 0.003 * (1 - np.cos(bevel))), (0.003, 0.0057)]
    section += [(o, 0.014 - h) for o, h in section[::-1]]
    for s in (-1, 1):
        a = np.arange(48) / 48 * 2 * np.pi
        wing = np.c_[s * (0.075 + np.cos(a) * 0.065), 0.08 + np.sin(a) * 0.045 * (1 + 0.25 * np.cos(a) * s)][::s]
        B.add(plate(lambda x, y, h: back_p(x, y, -0.009 - h), wing, section), m["black_plastic"])
    # centre hub + adjuster knob
    n = back_n(0, 0.08)
    B.add(cyl(0.022, 0.024, 0.02, 24), m["black_plastic"], mat4(back_p(0, 0.08, -0.03), (math.atan2(n[2], n[1]), 0, 0)))


def _arms(B, m):
    L0, L1, T, R = -0.14, 0.145, 0.028, 0.012
    half = []
    for i in range(21):
        t = i / 20
        z = L0 + (L1 - L0) * t
        e = max(0, 1 - (z - L0) / 0.045, 1 - (L1 - z) / 0.05)
        half.append(((0.046 + 0.009 * t + 0.003 * math.sin(t * math.pi)) * math.sqrt(max(0, 1 - e * e)), z))
    mid = inset(mirrored_outline(half, 72), R)  # rim centreline
    r = 0.0115
    section = [(R * math.sin(a), T - r + r * math.cos(a)) for a in np.linspace(0, np.pi / 2, 7)]
    section += [(o, T - h) for o, h in section[::-1]]

    def crown(x, z):
        hw = max(half_width_at(mid, z), 0.02)
        return 0.005 * max(0, 1 - (x / hw) ** 2) ** 2 * max(0, 1 - ((z - 0.0025) / 0.1305) ** 2) ** 2  # flat along the whole rim

    for s in (-1, 1):
        X = s * 0.262

        def bowed(x, z, h):
            return vec(x + s * 0.006 * math.sin((z - L0) / (L1 - L0) * math.pi), h, z)

        # polished bracket from the Y stem out under the seat and up
        br = [(s * 0.035, 0.49, -0.175), (s * 0.12, 0.485, -0.182), (s * 0.2, 0.482, -0.18), (s * 0.24, 0.49, -0.176), (X - s * 0.004, 0.515, -0.172), (X, 0.54, -0.17)]
        B.add(swept(smooth(br, 26), (0, 0, 1), rrect(0.034, 0.02, 0.008), strips=12), m["polished"])
        # black slotted arm post, rising then curving forward into the pad
        post = [(X, 0.52, -0.172), (X, 0.58, -0.17), (X, 0.63, -0.162), (X, 0.665, -0.138), (X, 0.683, -0.1), (X, 0.688, -0.06)]
        B.add(swept(smooth(post, 18), (s, 0, 0), rrect(0.05, 0.026, 0.01), scale=lambda t: (1 - 0.15 * t, 1)), m["frame"])
        # the height-adjust slot on the outside of the post
        B.add(rbox(0.004, 0.075, 0.016, 0.0015, 1), m["black_plastic"], mat4((X + s * 0.0135, 0.585, -0.169)))
        yaw = math.radians(16 if s > 0 else -4)  # pads swivel; the desk-side one is turned out
        # arm pad: long rounded kidney, wider at the front, bowed outward, gently crowned
        B.add(plate(bowed, mid, section, crown), m["pad"], mat4((X, 0.684, 0.005), (0, yaw, 0)))
        B.add(rbox(0.06, 0.012, 0.24, 0.005, 2), m["frame"], mat4((X, 0.68, 0), (0, yaw, 0)))  # pad under-plate


def build(_ctx):
    B, m = Batch("aeron-chair"), _materials()
    for part in (_base, _tilt, _seat, _back_rest, _arms):
        part(B, m)
    return B.done((1.2, 0, 0.43), 0.8)
