"""Build each case with the CAD toolbox (before or after), export GLB, measure repeats per metre along/around; same for three.json."""
import sys, json, math, struct, tempfile
import numpy as np
mode = sys.argv[1]
cases = json.load(open('/out/cases.json'))

def rates(P, T, idx, case):
    """Area-weighted stats of |du|,|dv| per metre along and around, side and cap triangles."""
    tri = idx.reshape(-1, 3)
    p0, p1, p2 = P[tri[:, 0]], P[tri[:, 1]], P[tri[:, 2]]
    E1, E2 = p1 - p0, p2 - p0
    n = np.cross(E1, E2); area = np.linalg.norm(n, axis=1) / 2
    ok = area > 1e-12
    n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-30)[:, None]
    c = (p0 + p1 + p2) / 3
    dT1, dT2 = T[tri[:, 1]] - T[tri[:, 0]], T[tri[:, 2]] - T[tri[:, 0]]
    if case['fn'] == 'tube':
        cl = case['_centerline']
        j = np.argmin(((c[:, None, :] - cl[None, :, :]) ** 2).sum(-1), axis=1)
        t = cl[np.minimum(j + 1, len(cl) - 1)] - cl[np.maximum(j - 1, 0)]
        along = t / np.linalg.norm(t, axis=1)[:, None]
        around = np.cross(n, along)
        cap = np.zeros(len(c), bool)
    else:
        ctr = case['_center']
        r = c - ctr; r[:, 1] = 0
        around = np.cross([0, 1, 0], r); around /= np.maximum(np.linalg.norm(around, axis=1), 1e-30)[:, None]
        along = np.cross(n, around)
        cap = np.abs(n[:, 1]) > 0.98 if case['fn'] != 'sphere' else np.zeros(len(c), bool)
    def rate(d):
        out = np.zeros((len(d), 2))
        for i in np.nonzero(ok)[0]:
            A = np.stack([E1[i], E2[i]], 1)
            ab = np.linalg.lstsq(A, d[i], rcond=None)[0]
            out[i] = ab[0] * dT1[i] + ab[1] * dT2[i]
        return out
    ra, rr = rate(along), rate(around)
    def wq(x, w, q):
        o = np.argsort(x); cw = np.cumsum(w[o]); return x[o][np.searchsorted(cw, q * cw[-1])]
    res = {}
    for name, m in (('side', ~cap & ok), ('cap', cap & ok)):
        if not m.any(): continue
        w = area[m]
        res[name] = {k + '_' + 'uv'[a]: [round(float(wq(v[m][:, a], w, q)), 2) for q in (0.1, 0.5, 0.9)] for k, v in (('along', ra), ('around', rr)) for a in (0, 1) }
    return res

def world_mats(g):
    import numpy as np
    def local(nd):
        if 'matrix' in nd: return np.array(nd['matrix']).reshape(4, 4).T
        M = np.eye(4)
        t, r, s = nd.get('translation', [0, 0, 0]), nd.get('rotation', [0, 0, 0, 1]), nd.get('scale', [1, 1, 1])
        x, y, z, w = r
        R = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
        M[:3, :3] = R * np.array(s); M[:3, 3] = t; return M
    out = []
    def walk(i, M):
        nd = g['nodes'][i]; W = M @ local(nd)
        if 'mesh' in nd: out.append((nd.get('name'), nd['mesh'], W))
        for ch in nd.get('children', []): walk(ch, W)
    for root in g['scenes'][g.get('scene', 0)]['nodes']: walk(root, np.eye(4))
    return out

def export_glb(shape, name):
    from cad.engine import document, export
    tree = document.collect(shape, name)
    for part in tree.parts:
        part.shape = document.direct(part.shape); part.key = document.geometry_key(part.shape)
    document.merge(tree)
    doc = document.to_xcaf(tree)
    src = export.Source.built(doc, tree, None)
    with tempfile.NamedTemporaryFile(suffix='.glb') as f:
        export.translate(src, 'glb', f.name); data = open(f.name, 'rb').read()
    jlen, _ = struct.unpack_from('<II', data, 12)
    g = json.loads(data[20:20 + jlen]); blen, _ = struct.unpack_from('<II', data, 20 + jlen)
    return g, data[28 + jlen:28 + jlen + blen]

def acc(g, blob, i):
    a = g['accessors'][i]; bv = g['bufferViews'][a['bufferView']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    dt = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a['componentType']]
    w = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
    return np.frombuffer(blob, dtype=dt, count=a['count'] * w, offset=off).reshape(a['count'], w) if w > 1 else np.frombuffer(blob, dtype=dt, count=a['count'], offset=off)

def centerline(case):
    from packages.room_runtime_cad.helpers import catmull_rom
    pts = []
    for a, b, c2, d in catmull_rom(case['points']):
        for t in np.linspace(0, 1, 40):
            pts.append((1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t*t*c2 + t**3*d)
    return np.array(pts)

results = {}
if mode == 'three':
    data = json.load(open('/out/three.json'))
    for case in cases:
        prim = data[case['id']][0]
        P = np.array(prim['pos']).reshape(-1, 3); T = np.array(prim['uv']).reshape(-1, 2); I = np.array(prim['idx'])
        case['_center'] = np.zeros(3)
        if case['fn'] == 'tube': case['_centerline'] = centerline(case)
        results[case['id']] = rates(P, T, I, case)
else:
    import threejs_materials  # noqa
    import packages.room_runtime_cad.helpers as H
    from packages.room_runtime_cad.materials import image_tex, pbr
    faceted = []
    orig = H._faceted_tube
    H._faceted_tube = lambda *a, **k: (faceted.append(1), orig(*a, **k))[1]
    for case in cases:
        tex = image_tex(np.full((16, 16, 3), 128, dtype=np.uint8), repeat=(2, 3), jpeg=False)
        mat = pbr('m' + case['id'], map=tex, fit=bool(case.get('fit')))
        fn = case['fn']; n0 = len(faceted)
        if fn == 'lathe': s = H.lathe(case['points'], mat, 'x', wall=case.get('wall'))
        if fn == 'tube':
            sw = H.bd.Solid.sweep
            if case.get('force_faceted'): H.bd.Solid.sweep = lambda *a, **k: (_ for _ in ()).throw(ValueError('forced'))
            try: s = H.tube(case['points'], case['radius'], mat, 'x')
            finally: H.bd.Solid.sweep = sw
        if fn == 'cylinder': s = H.cylinder(case['radius'], case['height'], (0, 0, 0), mat, segments=case['segments'], radius_bottom=case.get('radius_bottom'), name='x')
        if fn == 'sphere': s = H.sphere(case['radius'], (0, 0, 0), mat, scale=case['scale'], name='x')
        g, blob = export_glb(s, 'x')
        Ps, Ts, Is, kinds, off = [], [], [], [], 0
        for nm, mi, W in world_mats(g):
            for pr in g['meshes'][mi]['primitives']:
                P = acc(g, blob, pr['attributes']['POSITION']).astype(float)
                P = (np.c_[P, np.ones(len(P))] @ W.T)[:, :3]
                tx = g['materials'][pr['material']].get('pbrMetallicRoughness', {}).get('baseColorTexture', {}).get('extensions', {}).get('KHR_texture_transform', {})
                kinds.append({k: tx.get(k) for k in ('scale', 'rotation', 'offset') if k in tx})
                rt = tx.get('rotation', 0.0); sx, sy = tx.get('scale', [1, 1]); co, si = math.cos(rt), math.sin(rt)
                uv0 = acc(g, blob, pr['attributes']['TEXCOORD_0']).astype(float)  # three Matrix3.setUvTransform: turn first, then repeat
                Ts.append(np.c_[sx * (co * uv0[:, 0] + si * uv0[:, 1]), sy * (-si * uv0[:, 0] + co * uv0[:, 1])])
                Is.append(acc(g, blob, pr['indices']).astype(int) + off); Ps.append(P); off += len(P)
        P = np.vstack(Ps); T = np.vstack(Ts); I = np.concatenate(Is)
        ext = P.max(0) - P.min(0)
        if ext.max() > 50: P = P / 1000
        case['_center'] = (P.max(0) + P.min(0)) / 2 if fn != 'lathe' else np.array([0, 0, 0.0])
        if fn == 'lathe': case['_center'] = np.array([(P.max(0)[0] + P.min(0)[0]) / 2, 0, (P.max(0)[2] + P.min(0)[2]) / 2])
        if fn == 'tube':
            cl = centerline(case)  # room frame; if GLB is CAD frame, compare
            alt = np.array([[1000 * x, -1000 * z, 1000 * y] for x, y, z in cl]) / 1000
            d = lambda L: np.mean(np.min(((P[::7, None] - L[None]) ** 2).sum(-1), 1))
            case['_centerline'] = cl if d(cl) <= d(alt) else alt
        r = rates(P, T, I, case)
        r['_glb'] = {'prims': len(Is), 'transforms': kinds, 'faceted': len(faceted) > n0, 'extent_m': [round(float(e), 3) for e in (P.max(0) - P.min(0))]}
        results[case['id']] = r
json.dump(results, open(f'/out/res-{mode}.json', 'w'), indent=1)
for k, v in results.items(): print(mode, k, json.dumps(v))
