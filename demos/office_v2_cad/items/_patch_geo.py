"""Freeform sheets with an even mesh: one B-spline surface through a grid of points, cut into patches.

The mesher sets few and long triangles on a large soft face, which shows as streaks in the light. Patches give it the corner points of
upstream's grid. All patches lie on one surface, so the picture runs through: its u, v are the surface's own parameters.
"""
import build123d as bd
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.Geom import Geom_BSplineSurface
from OCP.gp import gp_Pnt
from OCP.OCP.collections import Array1_double, Array1_int, Array2_gp_Pnt
from scipy.interpolate import make_interp_spline

from ._lounge_geo import _cad, _outward


def _knots(t):
    values, counts = np.unique(t, return_counts=True)
    K, M = Array1_double(1, len(values)), Array1_int(1, len(values))
    for i, (v, c) in enumerate(zip(values, counts), 1):
        K.SetValue(i, float(v))
        M.SetValue(i, int(c))
    return K, M


def _spline(G, size, closed):
    """(poles, knots, degree) of the spline through G along axis 0, its parameter from 0 to `size`"""
    n = len(G) - 1
    x, k = np.linspace(0, size, n + 1), min(3, n)
    if not closed:
        s = make_interp_spline(x, G, k)
        return s.c, s.t, k
    pad = 4  # a ring: some points more at both ends give one smooth seam
    s = make_interp_spline(np.arange(-pad, n + pad + 1) * size / n, np.concatenate([G[n - pad:n], G, G[1:pad + 1]]), k)
    for end in (0.0, size):  # cut there
        while np.count_nonzero(np.isclose(s.t, end, atol=size * 1e-9)) < k + 1:
            s = s.insert_knot(end)
    a, b = np.flatnonzero(np.isclose(s.t, 0, atol=size * 1e-9))[0], np.flatnonzero(np.isclose(s.t, size, atol=size * 1e-9))[-1]
    t = s.t[a:b + 1].copy()
    t[:k + 1], t[-k - 1:] = 0, size
    return s.c[a:b - k], t, k


def sheet(G, cells=(1, 1), repeat=(1, 1), flip=False, closed=False):
    """Faces of a smooth sheet through the grid G[j][i] (room metres), u along i and v along j, front side = du x dv.

    cells: patches along u and v. repeat: how often a picture (material with fit=False, repeat 1) goes along u and v.
    closed: the last column is the first one. The first or the last row may be one point. Hand the faces to `part`."""
    G = _cad(np.asarray(G, float))
    points = [j for j in (0, -1) if np.ptp(G[j], axis=0).max() < 1e-6]
    Cv, tv, kv = _spline(G, float(repeat[1]), False)
    C, tu, ku = _spline(np.swapaxes(Cv, 0, 1), float(repeat[0]), closed)
    for j in points:
        C[:, j] = G[j, 0]
    poles = Array2_gp_Pnt(1, C.shape[0], 1, C.shape[1])
    for i, column in enumerate(C, 1):
        for j, p in enumerate(column, 1):
            poles.SetValue(i, j, gp_Pnt(*map(float, p)))
    s = Geom_BSplineSurface(poles, *(x for pair in zip(_knots(tu), _knots(tv)) for x in pair), ku, kv)
    U, V = (np.linspace(0, float(r), n + 1) for r, n in zip(repeat, cells))
    faces = [bd.Face(BRepBuilderAPI_MakeFace(s, u0, u1, v0, v1, 1e-6).Face()) for v0, v1 in zip(V, V[1:]) for u0, u1 in zip(U, U[1:])]
    return [-f for f in faces] if flip else faces


def tube_solid(rings, repeat=(1, 1)):
    """Solid through plane rings of points (rings[j][i], first point = last point); the picture as in `sheet`."""
    side = sheet(rings, repeat=repeat, closed=True)[0]
    return _outward(bd.Solid(bd.Shell([side, *(bd.Face(bd.Wire([e])) for e in side.edges() if e.is_closed)])))


def part(label, shapes, material):
    """One labelled part of faces or solids; the picture keeps the faces' own u, v."""
    p = bd.Compound(list(shapes))
    p.label, p.material = label, material
    return p
