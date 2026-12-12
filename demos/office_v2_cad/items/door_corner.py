"""
Beside the black-lever door (north-east wall 5 + the jog wall 9): the framed coffin print (the print is a
rectified crop of photo 90 behind a real glass pane), a cast bronze bird hook with two black nylon bomber
jackets hanging from it (sleeves, rib-knit cuffs/hem, one hood with a yellow lining), the grey/black
backpack leaning in the corner with cables at its foot, and two wooden yardsticks hanging on the jog.
Jacket/backpack extents from the scan mesh (x 0.95..1.6, y 0.15..1.1; pack x 0.65..1.0, top y about 0.56).

The cloth is displaced procedurally: pinched folds radiating from the hook, long drape folds lower down,
fbm crumple stretched along the drape, gathered pleats above the rib hem, ring creases along the sleeves,
grooves at the shoulder seams and the zip, plus a canvas crinkle normal map for the fine wrinkles.
"""
import functools
import math

import build123d as bd
import numpy as np

from packages.room_runtime_cad.materials import Texture, image_tex, mulberry32

from ._hd_gear_util import M, cyl, physical, rbox, standard
from ._lounge_geo import CatmullRom, _cad_matrix, _location, mat4
from ._patch_geo import part, sheet, tube_solid
from ._wingfloor_lib import Batch, canvas_tex, pbr, tex
from .desk import plane

TAU = 2 * math.pi


def sstep(x, a, b):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def bell(t, c, w):
    return np.exp(-((t - c) / w) ** 2)


def ridge(s):
    """cloth-fold profile: rounded ridges, sharp valleys, about zero mean"""
    return np.abs(np.sin(s)) - 0.637


def power(v, e):
    return np.sign(v) * np.abs(v) ** e


# ---------------------------------------------------------------------------------------------
# value noise


def hash3(x, y, z, s):
    u32 = 0xFFFFFFFF
    mul = lambda v, k: (np.asarray(v).astype(np.int64) & u32).astype(np.uint64) * np.uint64(k) & np.uint64(u32)
    h = (mul(x, 374761393) + mul(y, 668265263) + mul(z, 1274126177) + mul(s, 144665)) & np.uint64(u32)
    h = (h ^ (h >> np.uint64(13))) * np.uint64(1274126177) & np.uint64(u32)
    h = h ^ (h >> np.uint64(16))
    return (h & np.uint64(0xFFFFFF)).astype(float) / 0xFFFFFF


def vnoise(x, y, z, s, px=0, py=0):
    """3D value noise in -1..1; px / py > 0 make it periodic in x / y (tileable textures)"""
    x, y, z = np.broadcast_arrays(*(np.asarray(v, float) for v in (x, y, z)))
    xi, yi, zi = (np.floor(v).astype(np.int64) for v in (x, y, z))
    ux, uy, uz = (f * f * (3 - 2 * f) for f in (x - xi, y - yi, z - zi))

    def c(i, j, k):
        return hash3((xi + i) % px if px else xi + i, (yi + j) % py if py else yi + j, zi + k, s)

    def mix(a, b, t):
        return a + (b - a) * t

    return mix(*(mix(mix(c(0, 0, k), c(1, 0, k), ux), mix(c(0, 1, k), c(1, 1, k), ux), uy) for k in (0, 1)), uz) * 2 - 1


def fbm(x, y, z, s, octaves=3):
    return sum(0.5 ** (i + 1) * vnoise(*(np.asarray(v) * 2.03 ** i for v in (x, y, z)), s + i * 17) for i in range(octaves))


def crinkle_normal_map(size, seed, strength, repeat):
    """tileable crinkle normal map: creases elongated along v (the drape direction)"""
    P, PY = 10, 2  # lattice periods across u / along v
    u, v = np.meshgrid(np.arange(size) / size * P, np.arange(size) / size * PY)
    # ridged noise: thin crease lines
    h = sum(0.55 ** o * (1 - np.abs(vnoise(u * 2 ** o, v * 2 ** o, o * 3.1, seed + o, P * 2 ** o, PY * 2 ** o))) for o in range(4))
    n = np.dstack([-(np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength, np.ones_like(h)])
    return image_tex(n / np.linalg.norm(n, axis=2, keepdims=True) * 127.5 + 127.5, repeat)


def rib_normal_map(repeat):
    """knit rib: vertical ribs as a normal map (u runs around the band)"""
    nx = np.sin(np.arange(64) / 64 * TAU * 4) * 0.6
    return image_tex(np.tile(np.c_[nx, 0 * nx, np.sqrt(1 - nx * nx)] * 127.5 + 127.5, (8, 1, 1)), repeat)


# ---------------------------------------------------------------------------------------------
# geometry utils: grids G[j][i] of room points


def normals(G):
    """computeVertexNormals of the triangles (a, b, a + 1), (b, b + 1, a + 1): front side = dv x du"""
    a, a1, b, b1 = G[:-1, :-1], G[:-1, 1:], G[1:, :-1], G[1:, 1:]
    n1, n2 = np.cross(b - a, a1 - a), np.cross(b1 - b, a1 - b)
    N = np.zeros_like(G)
    N[:-1, :-1] += n1
    N[1:, :-1] += n1 + n2
    N[:-1, 1:] += n1 + n2
    N[1:, 1:] += n2
    return N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)


def displace(G, d, N=None, closed=False):
    """push every point along its normal by d(p, n)"""
    N = normals(G) if N is None else N
    out = G + N * d(G, N)[..., None]
    for j in (0, -1):
        if np.ptp(G[j], axis=0).max() < 1e-9:  # a pole stays one point
            out[j] = out[j].mean(0)
    if closed:
        out[:, 0] = out[:, -1] = (out[:, 0] + out[:, -1]) / 2
    return out


def soft(G):
    """Points on the uniform cubic B-spline with G as its control points (closed along u): its slopes are the central
    differences that averaged vertex normals show, so creases shade as softly as on the triangle mesh"""
    ring = np.pad(G[:, :-1], ((0, 0), (1, 1), (0, 0)), "wrap")
    out = (ring[:, :-2] + 4 * ring[:, 1:-1] + ring[:, 2:]) / 6
    out = np.concatenate([out, out[:, :1]], 1)
    out[1:-1] = (out[:-2] + 4 * out[1:-1] + out[2:]) / 6
    return out


def arc_angles(pt, a0, n, K=256):
    """angles a0 .. a0 + 2 pi for n + 1 points spaced evenly by arc length around a closed section pt(a) -> (x, z)
    (superellipse sections bunch their points in the corners when sampled by angle)"""
    a = a0 + np.arange(K + 1) / K * TAU
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(np.array(pt(a)), axis=1)))]
    return np.interp(np.arange(n + 1) / n * L[-1], L, a)


def soft_rings(curve, r, nt, nr, squash=1.0, up=(0, 0, 1)):
    """rings of a tube with a radius r(t, angle) and a squash of the local "binormal" axis"""
    t, a = np.linspace(0, 1, nt + 1), np.arange(nr + 1) % nr / nr * TAU
    T = curve.tangent_at(t)
    S = np.cross(T, up)
    S /= np.linalg.norm(S, axis=1, keepdims=True)
    U = np.cross(S, T)
    rr = np.broadcast_to(r(t[:, None], a[None]), (nt + 1, nr + 1))[..., None]
    return curve.point_at(t)[:, None] + S[:, None] * np.cos(a)[None, :, None] * rr + U[:, None] * np.sin(a)[None, :, None] * rr * squash


def soft_tube(curve, r, nt, nr, squash=1.0, up=(0, 0, 1)):
    """the same as a solid; pictures go twice around and 5 times per metre along"""
    return tube_solid(soft_rings(curve, r if callable(r) else lambda t, a: np.full_like(t, r), nt, max(nr, 12), squash, up), (2, curve.length * 5))


# ---------------------------------------------------------------------------------------------
# jacket


def jacket_geo(L, W, D, seed, dx, dz, sleeve_l, hood=False, lean=0.0, front=False, tent=0.2):
    """
    A bomber hung by its collar loop, in hook-local coords (origin at the hook, +z out of the wall, y up).
    Body = lofted section (a narrow pinch at the loop widening into the shoulders, flat against the wall),
    rib-knit band at the hem; sleeves hang down the sides a little in front of the body.
    lean: one front corner hangs lower (+ = the +x side). front: the front one gets the zip tape, puller and
    sleeve pocket. tent: t where the shoulder tent reaches full width (smaller = squarer shoulders).
    Returns shapes by finish; a plain shape comes as (shape, placement).
    """
    out = {k: [] for k in ("body", "sleeves", "pocket", "knit", "lining", "zip", "tape")}
    rnd = mulberry32(seed)
    S = seed * 13
    HEM = 0.9  # t where the rib band starts

    def width(t):
        # a tent from the loop: straight shoulder lines out to the shoulder points, then the body
        sh = np.minimum(1, t / tent)
        w = 0.03 + (W / 2 * 0.9 - 0.03) * np.where(sh < 0.8, sh, 0.8 + 0.2 * np.sin((sh - 0.8) / 0.2 * math.pi / 2))
        w = w * (1 + 0.1 * sstep(t, 0.3, 0.75))  # flares a little toward the hem
        w = w * (1 + 0.035 * bell(t, 0.85, 0.05))  # blouses above the band
        return w * (1 - 0.1 * sstep(t, HEM - 0.01, HEM + 0.03))  # the rib band cinches it

    def depth(t):
        return (0.02 + (D / 2 - 0.02) * sstep(t, 0, 0.3)) * (1 + 0.18 * bell(t, 0.85, 0.06)) * (1 - 0.15 * sstep(t, HEM, HEM + 0.03))

    def in_front(a):
        return np.maximum(0, np.sin(a))

    def base(a, t):
        a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float))
        d, ca = depth(t), np.cos(a)
        z = np.maximum(power(np.sin(a), 0.9) * d, -d * 0.3) + d * 0.3 + 0.006  # the back lies flat against the wall
        # collar points and the uneven hem: fronts hang longer, one corner lower
        hem = 1 + 0.035 * in_front(a) * sstep(t, 0.6, 1) + lean * ca * sstep(t, 0.4, 1)
        y = -t * L * hem - 0.025 * np.abs(ca) * (1 - sstep(t, 0, 0.15))
        return np.stack([power(ca, 0.5) * width(t) + dx, y, z + dz], -1)

    def waves(*ranges):
        ks = [lo + rnd() * span for lo, span in ranges]
        return [(k, rnd() * 6.28) for k in ks]

    fk = waves((9, 3), (15, 4), (23, 5))
    dk = waves((10, 4), (18, 5), (29, 6))
    mk2 = [(k, (rnd() - 0.5) * 30, rnd() * 6.28) for k in [55 + rnd() * 20, 80 + rnd() * 25]]
    sw = W / 2 * 0.8  # shoulder seam end

    def cloth(p, n, a, t):
        px, py, pz = p[..., 0] - dx, p[..., 1], p[..., 2]
        fm = sstep(n[..., 2], -0.3, 0.5)
        warp = 1.4 * fbm(px * 5, py * 2.5, 0, S)
        phi = np.arctan2(px, -py + 0.02)  # pinched folds radiating from the hook
        pinch = sum(ridge(phi * k + ph + warp) * 0.015 for k, ph in fk) * (1 - sstep(t, 0.04, 0.4)) * sstep(t, 0, 0.05)
        drape = sum(ridge(px * k + ph + warp * 1.3) * 0.0095 for k, ph in dk) * sstep(t, 0.22, 0.7)  # long drape folds lower down
        # smaller folds and buckles everywhere below the shoulders
        drape = drape + sum(ridge(px * k + py * ky + ph + warp * 2) * 0.0035 * sstep(t, 0.12, 0.35) for k, ky, ph in mk2)
        # crumple, stretched along the drape
        crumple = sum(d * fbm(px * kx, py * ky, pz * kx, S + s) for d, kx, ky, s in ((0.0065, 9, 3.5, 5), (0.003, 20, 9, 7), (0.0008, 40, 22, 9)))
        pleat = 0.008 * ridge(px * 52 + warp * 2) * bell(t, 0.85, 0.04)  # gathered pleats above the rib band
        seam = 0  # shoulder seams (collar -> shoulder point) and the front opening
        for s in (-1, 1):
            ax, ay = s * 0.035, -0.03
            vx, vy = s * sw - ax, -0.2 - ay
            q = np.clip(((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy), 0, 1)
            seam = seam - 0.0028 * np.exp(-(np.hypot(px - ax - vx * q, py - ay - vy * q) / 0.005) ** 2) * fm
        seam = seam - 0.006 * np.exp(-(px / 0.012) ** 2) * in_front(a) * sstep(t, 0.1, 0.2) * (1 - sstep(t, HEM, HEM + 0.02))
        return (pinch + drape + crumple + pleat) * (0.25 + 0.75 * fm) + seam

    NA, NT, U0 = 52, 44, -math.pi / 2

    def section_rows(t0, t1, nt):
        """angles and t of a grid with even spacing across the front"""
        t = np.linspace(t0, t1, nt + 1)
        return np.array([arc_angles(lambda a: base(a, v)[:, [0, 2]].T, U0, NA) for v in t]), np.repeat(t[:, None], NA + 1, 1)

    def ring_closed(G):
        G[:, -1] = G[:, 0]
        return G

    a, t = section_rows(0, HEM, NT)
    out["body"] += sheet(soft(displace(base(a, t), lambda p, n: cloth(p, n, a, t), closed=True)), (26, 22), (3, 3.6), flip=True, closed=True)
    # rib band: small vertical ribs instead of the cloth relief
    out["knit"] += sheet(ring_closed(base(*section_rows(HEM, 1, 5))), (13, 2), (36, 1), flip=True, closed=True)
    # collar rib standing around the loop
    q = base(U0 + np.arange(NA + 1) / NA * TAU, 0.012)
    collar = [np.c_[dx + (q[:, 0] - dx) * (1.1 + 0.15 * j), q[:, 1] + 0.018 * j, q[:, 2] * (1.05 + 0.05 * j)] for j in (0, 0.5, 1)]
    out["knit"] += sheet(ring_closed(np.array(collar)), (13, 1), (12, 1), flip=True, closed=True)

    if front:  # zip tape + teeth down the front opening, puller at the top
        zp = base(math.pi / 2, np.arange(7, 45) / NT) - (0, 0, 0.002)
        zc = CatmullRom(zp)
        out["tape"].append(soft_tube(zc, 0.008, 40, 6, 0.18))
        out["zip"].append(soft_tube(zc, 0.0028, 40, 4, 0.8))
        out["zip"].append((rbox(0.01, 0.026, 0.004, 0.0015), M(*(zp[0] + (0.002, -0.022, 0.004)))))

    # sleeves: from the shoulder point down the sides, a little in front of the body, ring creases
    for s in (-1, 1):
        def at(t, off, fw=1.05):
            return np.array([dx + s * (width(t) + off), base(math.pi / 2, t)[1], dz + depth(t) * 2 * 0.55 * fw + 0.004])

        y_end = -L * 0.18 - sleeve_l
        pts = [at(0.14, -0.035, 0.5), at(0.3, -0.03), at(0.55, -0.022 + rnd() * 0.012), at(0.8, -0.026), at(min(1.05, -y_end / L), -0.034)]
        pts[-1][1] = y_end
        curve = CatmullRom(pts)
        ck = waves((24, 6), (41, 8))

        def radius(t, a):
            r = sstep(t, 0, 0.1) * (0.037 - 0.006 * t) + 0.012 * (1 - sstep(t, 0, 0.1))
            # ring creases (compression wrinkles), crooked around the sleeve
            r = r + sum(0.0042 * ridge(t * k + 1.6 * np.sin(a + ph) + ph) * sstep(t, 0.1, 0.25) for k, ph in ck)
            r = r + 0.0025 * fbm(t * 9, np.cos(a) * 1.5, np.sin(a) * 1.5, S + s * 3)
            return r * (1 + 0.08 * bell(t, 0.55, 0.08))  # elbow bunching

        rings = soft_rings(curve, radius, 32, 14, 0.72)
        rings = (rings + soft(rings)) / 2  # half way: the creases also show in the outline
        out["sleeves"] += sheet(rings, (7, 32), (3, curve.length * 2.5), flip=True, closed=True)
        end, tan = curve.point_at(1), curve.tangent_at(1)
        cuff = CatmullRom([end - tan * 0.045, end + tan * 0.004])
        out["knit"] += sheet(soft_rings(cuff, lambda t, a: 0.03 + 0 * t, 3, 18, 0.8), (6, 1), (2, cuff.length * 5), flip=True, closed=True)
        if front and s > 0:  # MA-1 utility pocket on the left sleeve (viewer's right when hung facing out)
            pc = curve.point_at(0.3)
            out["pocket"].append((rbox(0.05, 0.1, 0.012, 0.004), mat4(pc + (0.004, 0, 0.026), (0, 0, -0.08))))
            out["zip"].append((rbox(0.036, 0.004, 0.004, 0.0003), M(*(pc + (0.004, 0.036, 0.033)))))
    if hood:
        # hood hanging down the back of the collar, its yellow lining showing at the opening
        def bag(r, scale, nu, nv, theta, z):
            ph, th = np.meshgrid(np.arange(nu + 1) % nu / nu * TAU, np.linspace(0, theta, nv + 1))
            n = np.dstack([-np.cos(ph) * np.sin(th), -np.cos(th), -np.sin(ph) * np.sin(th)])
            N = n / np.array(scale)
            return n * r * np.array(scale) + (dx + 0.02, -0.14, dz + z), N / np.linalg.norm(N, axis=2, keepdims=True)

        G, N = bag(0.1, (1, 1.25, 0.55), 26, 16, math.pi * 0.62, 0.02)
        G = displace(G, lambda p, n: 0.006 * fbm(p[..., 0] * 20, p[..., 1] * 10, p[..., 2] * 20, S + 21)
                     + 0.004 * ridge(np.arctan2(p[..., 0] - dx - 0.02, p[..., 1] + 0.02) * 11), N, closed=True)
        out["body"] += sheet(G, (13, 8), closed=True)
        out["lining"] += sheet(bag(0.09, (1, 1.2, 0.5), 20, 12, math.pi * 0.55, 0.03)[0], (5, 3), closed=True)
    return out


# ---------------------------------------------------------------------------------------------


def stick_picture(seed):
    def draw(c, w, h):
        r = mulberry32(seed)
        grd = c.create_linear_gradient(0, 0, w, 0)
        for at, color in ((0, "#c89a5e"), (0.5, "#d9b27a"), (1, "#c6965a")):
            grd.add_color_stop(at, color)
        c.fill_style = grd
        c.fill_rect(0, 0, w, h)
        for _ in range(90):
            c.stroke_style = f"rgba(120,80,40,{0.05 + r() * 0.1})"
            c.begin_path()
            x = r() * w
            c.move_to(x, 0)
            c.bezier_curve_to(x + (r() - 0.5) * 8, h / 3, x + (r() - 0.5) * 8, 2 * h / 3, x + (r() - 0.5) * 6, h)
            c.stroke()
        c.fill_style = "#2a1d12"
        for k in range(36 * 8 + 1):
            c.fill_rect(0, h - k / (36 * 8) * h, 18 if k % 8 == 0 else 11 if k % 4 == 0 else 7 if k % 2 == 0 else 4, 1.2)
        c.font = "bold 13px Arial"
        for n in range(1, 36):
            c.fill_text(str(n), 22, h - n / 36 * h + 5)
        c.save()
        c.translate(46, h * 0.45)
        c.rotate(-math.pi / 2)
        c.fill_style = "#6a1c14"
        c.font = "bold 20px Georgia"
        c.fill_text("HOME HARDWARE" if seed % 2 else "LUMBER · CO.", 0, 0)
        c.restore()
        c.fill_style = "#1a1411"  # hanging hole
        c.begin_path()
        c.arc(w / 2, 14, 5, 0, TAU)
        c.fill()
    return canvas_tex(64, 1024, draw)


def build(ctx):
    nylon = pbr("wingfloor-nylon", (2, 2))
    crinkle = crinkle_normal_map(256, 3, 5, (1.5, 1.5))
    rib = rib_normal_map((3, 1))
    std = functools.cache(lambda name, color, roughness=0.6, metalness=0.0, **p: physical(name, color=color, roughness=roughness, metalness=metalness, **p))

    # ================================================================ coffin print
    aw, ah, fd = 0.5, 0.71, 0.028  # outer frame size, frame depth
    fw = 0.011  # frame face width
    frame = std("coffin-frame", "#c3c6ca", 0.28, 1)
    b = Batch("coffin-print")
    for s in (-1, 1):  # thin aluminium profile: four slightly rounded bars
        b.rounded(frame, (aw, fw, fd), 0.0025, (0, s * (ah / 2 - fw / 2), fd / 2))
        b.rounded(frame, (fw, ah - 0.002, fd), 0.0025, (s * (aw / 2 - fw / 2), 0, fd / 2))
    b.box(std("coffin-board", "#e9e9e4", 0.9), (aw - 0.004, ah - 0.004, 0.004), (0, 0, 0.004))  # backing board
    b.add(plane(aw - 2 * fw + 0.002, ah - 2 * fw + 0.002),
          standard("coffin-picture", map=tex("/textures/office-v2/wingfloor-coffin-print.jpg"), color="#c4c4c4", roughness=0.85), M(z=0.008))
    # glass: thin clear pane reflecting the room
    b.add(plane(aw - 2 * fw + 0.004, ah - 2 * fw + 0.004),
          physical("coffin-glass", color="#000000", roughness=0.03, opacity=0.22, clearcoat=1, clearcoat_roughness=0.02), M(z=fd - 0.006))
    ctx.on_wall(5, b.build(), 0.37, 1.575, 0)

    # ================================================================ bronze hook + jackets
    bronze = std("bronze", "#5a4632", 0.45, 0.85, clearcoat=0.2)
    b = Batch("hook")
    # back plate + curled hook with a little bird head on top
    b.rounded(bronze, (0.028, 0.06, 0.008), 0.004, (0, 0.01, 0.004))
    b.tube(bronze, [(0, 0.03, 0.006), (0, 0.045, 0.03), (0, 0.03, 0.05), (0, 0.0, 0.055), (0, -0.012, 0.04)], 0.007)
    b.add(bd.Solid.make_sphere(12), bronze, mat4((0, 0.055, 0.035), scale=(1, 1.1, 1.3)))
    b.add(cyl(0, 0.004, 0.02, 8), bronze, M(0, 0.053, 0.055, rx=math.pi / 2))
    coat = list(b.build().children)

    # satin-ish black nylon: no clearcoat, broad soft sheen on the fold ridges, crinkle normal map
    satin = dict(color="#0b0e1b", normal_scale=0.25, roughness=0.55, specular_intensity=0.6, sheen=0.6, sheen_color="#2e3858", sheen_roughness=0.45, side=2)
    turned = lambda t: Texture(t.uri, t.repeat, 90)  # on the sleeves the creases of the crinkle map run around, not along
    mats = {
        "body": physical("jacket-nylon", fit=False, map=nylon["map"], normal_map=crinkle, **satin),
        "sleeves": physical("jacket-sleeve", fit=False, map=turned(nylon["map"]), normal_map=turned(crinkle), **satin),
        "pocket": physical("jacket-pocket", map=nylon["map"], normal_map=crinkle, **satin),
        "knit": standard("jacket-knit", fit=False, color="#08090d", roughness=0.92, normal_map=rib, normal_scale=0.8, side=2),
        "lining": standard("jacket-lining", color="#a8952f", roughness=0.8, side=2),
        "zip": std("jacket-zip", "#2c2d30", 0.3, 0.8),
        "tape": standard("jacket-tape", fit=False, color="#060608", roughness=0.85, normal_map=rib, normal_scale=0.4),
    }
    b = Batch("jacket")
    # back jacket (hung first, against the wall, hooded) then the front one over it
    for name, jacket in (("back", jacket_geo(0.8, 0.47, 0.07, 7, 0.125, 0.0, 0.76, hood=True, lean=0.06, tent=0.12)),
                         ("front", jacket_geo(0.72, 0.43, 0.07, 3, 0.03, 0.035, 0.68, lean=0.08, front=True))):
        for finish, shapes in jacket.items():
            sheets = [s for s in shapes if not isinstance(s, tuple)]
            for s in shapes:
                if isinstance(s, tuple):
                    b.add(s[0], mats[finish], s[1])
            if sheets:
                coat.append(part(f"jacket-{name}-{finish}", sheets, mats[finish]))
    ctx.on_wall(5, bd.Compound(label="coats", children=[*coat, *b.build().children]), 0.36, 1.08, 0)

    # ================================================================ yardsticks on the jog (wall 9)
    b = Batch("yardsticks")
    for u, v, seed in ((0.1, 1.025, 1), (0.19, 0.99, 2)):
        b.add(rbox(0.029, 0.914, 0.005, 0.0015), std("yardstick", "#c89a5e", 0.7), M(u, v, 0.0035, rz=0.004 if seed == 1 else -0.006),
              paint={"front": standard(f"yardstick-{seed}", map=stick_picture(seed), roughness=0.65)}, name=f"yardstick-{seed}")
        b.cyl(std("nail", "#9a9da2", 0.4, 1), 0.0022, 0.02, (u, v + 0.457 - 0.014, 0.01), "z", 8)
    ctx.on_wall(9, b.build(), 0, 0, 0.001)

    # ================================================================ backpack leaning in the corner
    def fabric(name, color, scale, roughness, **p):
        return physical(name, fit=False, color=color, map=nylon["map"], normal_map=nylon["normal_map"], normal_scale=scale, roughness=roughness, **p)

    black_fab = fabric("pack-black", "#15171c", 0.35, 0.78, sheen=0.35, sheen_color="#4a5060", sheen_roughness=0.5)
    grey_fab = fabric("pack-grey", "#8a8f97", 0.3, 0.82, sheen=0.5, sheen_color="#d0d4d8", sheen_roughness=0.6)
    strap_mat = fabric("pack-strap", "#23262e", 0.3, 0.72, sheen=0.4, sheen_color="#5a6070", sheen_roughness=1)
    web_mat, buckle = (standard(name, fit=fit, color="#0e0f12", roughness=0.7, normal_map=rib, normal_scale=0.3) for name, fit in (("pack-webbing", False), ("pack-buckle", True)))
    b, web, straps = Batch("backpack"), [], []
    # body: soft pack slumped on itself, sides puffed, the roll-top folded over backwards and squashed,
    # a slight banana lean; grey lower compartment / charcoal upper with a piped seam between
    W, H, D = 0.29, 0.56, 0.18
    SPLIT = 0.46  # t of the grey / black seam

    def pack_shape(x, y, z):
        x, y, z = np.broadcast_arrays(*(np.asarray(v, float) for v in (x, y, z)))
        t = (y + H / 2) / H
        puff = 1 + 0.12 * np.maximum(np.sin(math.pi * np.minimum(1, t * 1.08)), 0) ** 0.8
        top = sstep(t, 0.72, 1)  # top: roll folded back over, rounded like a pillow, pressed down
        X, Y, Z = x * puff * (1 - 0.12 * top), y - 0.05 * top * top, z * puff * (1 - 0.35 * top)
        Z = Z - 0.03 * top * top  # flops away from the straps
        X = X + 0.018 * np.sin(math.pi * t) + 0.012 * top  # banana slump to one side
        # sagging mid-body: horizontal slump rolls on the front, a waist where the compression straps pull
        Z = Z + np.sign(z) * 0.006 * ridge(t * 26 + 2 * vnoise(x * 12, t * 3, 0, 44)) * bell(t, 0.62, 0.18) * np.abs(z / (D / 2))
        roll = 1 - 0.06 * bell(t, 0.84, 0.025)  # crease under the rolled-over top
        return np.stack([X * (1 - 0.04 * bell(t, 0.55, 0.04)) * roll, Y + H / 2, Z * roll], -1)

    # rounded-rect sections stacked up, domed top, flatter bottom, rows concentrated at the ends
    RB, RT, NU = 0.03, 0.07, 44
    rows = np.array([*(RB / H * (1 - math.cos(j / 6 * math.pi / 2)) for j in range(7)), *(RB / H + (1 - (RB + RT) / H) * j / 18 for j in range(1, 18)),
                     *(1 - RT / H * (1 - math.sin(j / 9 * math.pi / 2)) for j in range(10))])
    outline = lambda a, e=0.4, k=1.0: (power(np.cos(a), e) * (W / 2) * k, power(np.sin(a), e) * (D / 2) * k)
    angles = arc_angles(outline, -math.pi / 2, NU)  # seam at the back, against the wall

    def body_part(j0, j1):
        v = rows[j0:j1 + 1, None]
        dome = lambda d, r: np.sqrt(np.maximum(0, 1 - (1 - np.minimum(d, r) / r) ** 2))
        x, z = outline(angles[None], k=np.minimum(dome(H * v, RB), dome(H - H * v, RT)))
        G = displace(pack_shape(x, H * v - H / 2, z), lambda q, n: 0.005 * fbm(q[..., 0] * 14, q[..., 1] * 8, q[..., 2] * 14, 61)
                     + 0.0018 * fbm(q[..., 0] * 40, q[..., 1] * 30, q[..., 2] * 40, 63), closed=True)
        return sheet(G, (NU // 2, j1 - j0), (0.94 * 3, (rows[j1] - rows[j0]) * H * 3), flip=True, closed=True)

    split = int(np.argmax(rows >= SPLIT))
    bodies = [part("backpack-lower", body_part(0, split), grey_fab), part("backpack-upper", body_part(split, len(rows) - 1), black_fab)]
    x, z = outline(np.arange(40) / 40 * TAU, 0.45, 1.01)
    b.tube(buckle, pack_shape(x, SPLIT * H - H / 2, z), 0.004, closed=True)  # piping along the seam
    # padded back panel (charcoal heather), following the body's front, pillowed toward its middle. Its front side looks into the pack, as upstream
    u, v = np.meshgrid(np.linspace(0, 1, 15), np.linspace(0, 1, 19))
    xn, t = (u * 2 - 1) * 0.8, 0.12 + 0.7 * v
    panel = pack_shape(xn * (W / 2), t * H - H / 2, (D / 2) * np.maximum(0, 1 - np.abs(xn) ** 5) ** 0.2)
    panel[..., 2] += 0.003 + 0.014 * np.maximum(np.sin(math.pi * u) * np.sin(math.pi * v), 0) ** 0.35
    panel = displace(panel, lambda q, n: 0.002 * fbm(q[..., 0] * 30, q[..., 1] * 20, 0, 71) - 0.0025 * np.exp(-((q[..., 1] - H * 0.47) / 0.006) ** 2))
    straps += sheet(panel, (7, 9), (1.5, 2), flip=True)

    def front_at(x, t, off):
        return pack_shape(x, t * H - H / 2, D / 2) + (0, 0, off)

    # shoulder straps: padded, lying loose with slack (S-curves, one twisted outward), webbing tails + buckles
    for s in (-1, 1):
        curve = CatmullRom([front_at(s * 0.065, 0.93, 0.02), front_at(s * 0.078, 0.8, 0.034), front_at(s * (0.06 + (0.035 if s > 0 else 0)), 0.58, 0.046),
                            front_at(s * (0.1 + (0.025 if s > 0 else -0.01)), 0.36, 0.04), front_at(s * 0.118, 0.18, 0.028), front_at(s * 0.115, 0.08, 0.02)])
        straps.append(soft_tube(curve, lambda t, a: 0.028 * (1 - 0.35 * sstep(t, 0.7, 1)) * (1 + 0.04 * np.sin(t * 30)), 28, 8, 0.3))
        # webbing from the strap's end down to the bottom corner, slack loop hanging off the side
        e = curve.point_at(1)
        web.append(soft_tube(CatmullRom([e, e + (s * 0.01, -0.03, 0.004), front_at(s * 0.128, 0.03, 0.004)]), 0.011, 12, 6, 0.18))
        b.add(rbox(0.03, 0.02, 0.007, 0.002), buckle, M(*(e + (0, 0.012, 0.002))))
    # loose strap end hanging from the right side in a slack loop (photo 108)
    a = front_at(0.145, 0.34, 0.0)
    loop_c = CatmullRom([a, *(a + d for d in ((0.045, -0.03, 0.02), (0.065, -0.09, 0.03), (0.04, -0.14, 0.01), (0.012, -0.16, -0.03)))])
    web.append(soft_tube(loop_c, 0.012, 24, 6, 0.2, (1, 0, 0)))
    b.add(rbox(0.02, 0.032, 0.01, 0.003), buckle, M(*loop_c.point_at(0.35)))
    # sternum strap: slack between the straps
    web.append(soft_tube(CatmullRom([front_at(-0.07, 0.64, 0.05), front_at(0.01, 0.6, 0.042), front_at(0.1, 0.62, 0.05)]), 0.009, 12, 6, 0.2))
    # roll-top buckle strap over the fold + side compression straps following the body
    over = [front_at(0, 0.99, -0.005), pack_shape(0, H / 2 + 0.01, 0) + (0, 0.012, 0), pack_shape(0, H * 0.4, -D / 2) - (0, 0, 0.008)]
    web.append(soft_tube(CatmullRom(over), 0.018, 16, 6, 0.2, (1, 0, 0)))
    for s in (-1, 1):
        i = np.arange(13)  # around the side of the rounded-rect section, wrapping a little onto the front and back
        x, z = outline((0 if s > 0 else math.pi) + (i / 12 - 0.5) * 2.2 * s, k=1.03)
        ring = pack_shape(x, H * 0.05, z)
        ring[:, 1] -= 0.006 * np.sin(math.pi * i / 12)
        web.append(soft_tube(CatmullRom(ring), 0.01, 12, 5, 0.25, (1, 0, 0)))
    h0, h1 = front_at(-0.04, 0.95, 0.0), front_at(0.04, 0.95, 0.0)  # grab handle
    web.append(soft_tube(CatmullRom([h0, (h0 + h1) / 2 + (0, 0.01, 0.028), h1]), 0.008, 12, 6, 0.5, (0, 1, 0)))
    pack = bd.Compound(label="backpack", children=[*bodies, part("backpack-straps", straps, strap_mat), part("backpack-webbing", web, web_mat), *b.build().children])
    # lean back against wall 5 in the corner by the jog: yaw so the straps face the room (south-west), then lean back into the corner
    pack = pack.moved(_location(_cad_matrix(mat4((0.8, 0, -2.68), (-0.24, -0.6, 0.03), order="YXZ"))))

    # cables coiled at its foot (yellow, white, black), traced from photo 104
    cords = Batch("backpack-cords")

    def loop(m, cx, cz, rx, rz, turns, seed, r=0.0045):
        rr, pts = mulberry32(seed), []
        for i in range(turns * 20 + 1):
            a, k = i / 20 * TAU, 0.85 + 0.3 * rr()
            pts.append((cx + math.cos(a) * rx * k, r + (i * 5 % 3) * r * 0.7, cz + math.sin(a) * rz * k))
        curve = CatmullRom(pts)
        cords.add(tube_solid(soft_rings(curve, lambda t, a: r + 0 * t, 2 * len(pts), 12, up=(0, 1, 0))), m)

    loop(std("cord-yellow", "#f3cf12", 0.35), 0.71, -2.76, 0.08, 0.1, 2, 4)
    loop(std("cord-white", "#eeeeea", 0.4), 0.77, -2.7, 0.06, 0.08, 2, 5, 0.004)
    loop(std("cord-black", "#18191b", 0.45), 0.74, -2.73, 0.09, 0.11, 2, 6, 0.004)
    return bd.Compound(label="door-corner", children=[pack, cords.build()])
