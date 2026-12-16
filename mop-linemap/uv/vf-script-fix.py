"""Proof of the smallest fix: per-face texture_repeat (= the share of the body the face covers), rotation 90 deg on tubes."""
import sys, math, json
src = open('/out/an.py').read().split('results = {}')[0]
sys.argv = ['x', 'none']; exec(src)
import threejs_materials  # noqa
import build123d as bd
import packages.room_runtime_cad.helpers as H
from packages.room_runtime_cad.materials import image_tex, pbr
from bd_materials import FinishedMaterial
from cad.build123d import paint
cases = {c['id']: c for c in json.load(open('/out/cases.json'))}

def variant(mat, repeat, rot=0.0):
    q = mat.pbr.override(); q.normalize_uvs = True; q.texture_repeat = repeat
    if rot: q.texture_rotation = rot
    q.name = q.id = f"{mat.pbr.name}-{repeat[0]:.3g}x{repeat[1]:.3g}r{rot:.2f}"
    return FinishedMaterial(mat.material, pbr=q)

def measure(s, case):
    g, blob = export_glb(s, 'x'); Ps, Ts, Is, off, kinds = [], [], [], 0, []
    for nm, mi, W in world_mats(g):
        for pr in g['meshes'][mi]['primitives']:
            P = acc(g, blob, pr['attributes']['POSITION']).astype(float); P = (np.c_[P, np.ones(len(P))] @ W.T)[:, :3]
            tx = g['materials'][pr['material']].get('pbrMetallicRoughness', {}).get('baseColorTexture', {}).get('extensions', {}).get('KHR_texture_transform', {})
            kinds.append(tx)
            T = acc(g, blob, pr['attributes']['TEXCOORD_0']).astype(float) * np.array(tx.get('scale', [1, 1]))
            r = tx.get('rotation', 0.0); T = T @ np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])  # KHR: [[c, s], [-s, c]] @ uv
            Ps.append(P); Ts.append(T); Is.append(acc(g, blob, pr['indices']).astype(int) + off); off += len(P)
    P = np.vstack(Ps); T = np.vstack(Ts); I = np.concatenate(Is)
    if (P.max(0) - P.min(0)).max() > 50: P = P / 1000
    case['_center'] = np.array([(P.max(0)[0] + P.min(0)[0]) / 2, 0, (P.max(0)[2] + P.min(0)[2]) / 2])
    if case['fn'] == 'tube': case['_centerline'] = centerline(case)
    out = rates(P, T, I, case); out['_kh'] = kinds; return out

tex = image_tex(np.full((16, 16, 3), 128, dtype=np.uint8), repeat=(2, 3), jpeg=False)
print('texture_rotation attr:', hasattr(pbr('t', map=tex).pbr, 'texture_rotation'))
# cyl8: side faces each 1/8 of a turn
c = cases['cyl8']; mat = pbr('c8', map=tex)
s = H.cylinder(c['radius'], c['height'], (0, 0, 0), mat, segments=8, name='x')
side = [f for f in s.faces() if abs(f.normal_at().Z) < 0.5]
paint(s, side, variant(mat, (2 / 8, 3)))
print('FIX cyl8', json.dumps(measure(s, c)))
# lathe-vase8: share = point intervals of the face / (n - 1), as LatheGeometry's v = j / (n - 1)
c = cases['lathe-vase8']; mat = pbr('v8', map=tex)
s = H.lathe(c['points'], mat, 'x'); ys = [1000 * p[1] for p in c['points']]; n = len(ys)
by = {}
for f in s.faces():
    if f.geom_type == bd.GeomType.PLANE: continue
    bb = f.bounding_box(); k = sum(1 for a, b in zip(ys, ys[1:]) if a >= bb.min.Z - 1e-3 and b <= bb.max.Z + 1e-3)
    by.setdefault(k, []).append(f)
print('faces per interval count', {k: len(v) for k, v in by.items()})
for k, fs in by.items(): paint(s, fs, variant(mat, (2, 3 * k / (n - 1))))
print('FIX lathe-vase8', json.dumps(measure(s, c)))
# tube3: rotate 90 deg, repeat (rv around, ru * share along); share = face area / side area
c = cases['tube3']; mat = pbr('t3', map=tex)
s = H.tube(c['points'], c['radius'], mat, 'x'); fs = [f for f in s.faces() if f.geom_type != bd.GeomType.PLANE]; A = sum(f.area for f in fs)
for f in fs: paint(s, [f], variant(mat, (3, 2 * f.area / A), 90.0))
print('FIX tube3', json.dumps(measure(s, c)))
