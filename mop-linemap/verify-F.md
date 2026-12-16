# Verify F1, F2, F3 (adversarial, read-only) — 2026-12-16

Purpose: try to refute the uncommitted F1/F2/F3 changes in `F:/Github/MoP/_wt/078-line-port` by measurement.
Description: no edit in the worktree, no commit. 7 docker runs (image `mop/room-cad:078`, `--network none`), node with three 0.186.
Scripts and logs: `F:/Github/MoP/_runs/078-room-cad/reports/linemap/evidence/vf-*`.

## Q1. F1 round parts — FAILS for 3 of 5 functions (cylinder ≤8 segments, lathe with >2 points, tube along)

Method: `vf-script-an.py` builds each case with the toolbox (after = worktree, before = `git archive HEAD packages/room_runtime_cad`),
exports the GLB (`export_glb` = copy of `_export_glb` in test_helpers.py), multiplies TEXCOORD_0 by `KHR_texture_transform.scale`,
and measures per triangle the UV change per metre along the body and around it (area-weighted median, [p10..p90]).
Upstream: `vf-script-three.mjs` builds the same input with LatheGeometry(32) / TubeGeometry(32, r, 8) / CylinderGeometry / SphereGeometry(24, 16), uv × repeat (2, 3).
Inputs: `vf-script-cases.json`. Raw output: `evidence/vf-uv-all.log`. Table: `evidence/vf-uv-table.log`.
"along=v" = the v coordinate changes along the body. Texture repeat (2, 3) in all cases.

| input | upstream along / around | before (HEAD) | after (worktree) | nearer |
|---|---|---|---|---|
| cylinder r.2 h.5 24 seg, side | v 5.99 / u 1.59 | v 3 / u 1.99 | v 6 / u 1.59 | after (exact) |
| cylinder caps | 0..1 over disc: u≈5, v≈7.5 | u 1.82 / v 2.73 | u 4.56 / v 6.84 | after |
| cone r.1/.2, side | v 5.88 / u 1.6 | v 3 / u 1.91 | v 5.88 / u 2.01 | after |
| cylinder 8 seg, side | v 5.94 / u 1.62 | v 2.97 / u 1.98 | v 5.94 / **u 12.94** | **before** (around 8× too dense after) |
| sphere r.2 | v 4.79 / u 1.92 | v 3.03 / u 2.24 | v 4.78 / u 1.79 | after |
| sphere scale (1,1.5,.8) | v 3.39 / u 2.01 | v 2.86 / u 2.19 | v 3.37 / u 2 | after |
| lathe 3 pts, corner >35° | v 7.27 / u 1.59 | v 3 / u 2 | **v 14.43** / u 1.89 | equal error (0.41× vs 1.98×) |
| lathe 3 pts, soft | v 7.49 / u 2.13 | v 2.99 / u 2.02 | **v 14.9** / u 2.23 | equal error (0.40× vs 1.99×) |
| lathe 8 pts (vase) | v 4.2 / u 2.45 | v 3.04 / u 1.99 | **v 31.86** [28..48] / u 2.45 | **before** (0.72× vs 7.6×) |
| lathe 2 pts wall=.005 | v 11.43 / u 1.59 | v 3 / u 1.93 | v 11.43 / u 1.93 | after (exact) |
| lathe caps (we close the open profile) | none upstream | v 2.3 | v 8.48 | no reference |
| tube 3 pts r.03 | **u** 1.84 / **v** 16.33 | v 2.88 / u 2.01 | v 5.4 / u 10.65 | after, axes swapped in both |
| tube 5 pts r.02 | **u** 1.23 / **v** 24.5 | v 7.28 / u 100.6 | v 7.41 / u 16.08 | after (around), along 6× in both |
| tube 8 pts r.015 | **u** 1.15 / **v** 32.69 | v 11.74 / u 135.2 | v 11.74 / u 21.51 | after (around), along 10× in both |
| tube faceted fallback (5 pts, sweep forced to fail) | **u** 1.23 / **v** 24.5 | v 44.8 / u 2000.6 | v 44.8 / u 193.2 | after, still 36× / 8× off |
| cylinder 24 seg, material fit=True | v 5.99 / u 1.59 | v 6 / u 1.59 | v 6 / u 1.59 | unchanged (`_fitted` returns it as is) |

Literal lines of the table (evidence/vf-uv-table.log):
```
cyl8 side
  three : along=v 5.94 [5.94..5.94] around=u 1.62 [1.62..1.62] cross:0/0
  before: along=v 2.97 [2.97..2.97] around=u 1.98 [1.98..1.98] cross:0/0 prims=1 faceted=false
  after : along=v 5.94 [5.94..5.94] around=u 12.94 [12.94..12.94] cross:0/0 prims=1 faceted=false
lathe-vase8 side
  three : along=v 4.2 [4.1..6.78] around=u 2.45 [2.12..4.55] cross:0.05/0.04
  before: along=v 3.04 [2.96..3.4] around=u 1.99 [1.73..2.3] cross:0.02/0.02 prims=8 faceted=false
  after : along=v 31.86 [28.15..47.78] around=u 2.45 [2.13..4.7] cross:0.03/0.17 prims=1 faceted=false
tube3 side
  three : along=u 1.84 [1.77..1.91] around=v 16.33 [16.33..16.34] cross:0.03/0.01
  after : along=v 5.4 [5.28..5.92] around=u 10.65 [10.6..10.74] cross:0.02/0.01 prims=1 faceted=false
```

Verdict per function:
- `cylinder` (>8 segments, also cone): better. Matches upstream.
- `cylinder` (≤8 segments, `helpers.py:501 if segments <= 8:`): worse. Each of the 8 flat sides gets 0..1, so 8× the turns.
- `sphere` (with and without scale): better. Matches upstream.
- `lathe`: better only with one profile interval. Two intervals: same error size as before, opposite sign. Many points: much worse. Cause: one GLB face per profile interval, each 0..1. Upstream LatheGeometry has `uv.y = j / ( points.length - 1 );` (three/src/geometries/LatheGeometry.js:157).
- `tube`: around is better, along stays wrong (n faces × 0..1), u/v swapped in before and after. Upstream TubeGeometry has `uv.x = i / tubularSegments;` (TubeGeometry.js:196): u runs along.
- fit=True: unchanged, correct.
- Not measured: 2-point tube (`rod`, helpers.py:459).

Smallest fix the GLB can hold (proved, `evidence/vf-script-fix.py`, `vf-script-fix2.py`): keep `normalize_uvs=True` but give each side face its own variant with `texture_repeat` = repeat × the share of the body that face covers, and on tubes `texture_rotation` 90 (degrees) with the two repeats exchanged.
```
FIX cyl8 {"side": {... "along_v": [5.94, 5.94, 5.94], "around_u": [1.62, 1.62, 1.62] ...}, "_kh": [{"scale": [0.25, 3]}, ...]}     (upstream v 5.94 / u 1.62)
FIX lathe-vase8 {"side": {... "along_v": [4.02, 4.55, 6.83], "around_u": [2.13, 2.45, 4.7] ...}}                                  (upstream v 4.2 [4.1..6.78] / u 2.45)
FIX tube3 {"side": {"along_u": [1.76, 1.8, 1.97], ... "around_v": [15.9, 15.98, 16.1]}, "_kh": [{"scale": [3, 1.0...], "rotation": 1.5707963267948966} ...]}  (upstream u 1.84 / v 16.33)
```
Logs: `evidence/vf-uv-fixproof.log` (cyl8, vase8; its tube3 line used rotation π/2 by mistake and shows `"rotation": 0.027415567780803778`, which proves `texture_rotation` is in degrees), `evidence/vf-uv-fixproof-tube.log` (tube3 with 90).
Shares used: cylinder ≤8 = 1/segments per side face; lathe = (point intervals in the face)/(n−1), as LatheGeometry; tube = face area / side area (TubeGeometry places rings by arc length).
Limit: the GLB has no per-face offset here, so faces of a cyl8 show the same 1/8 strip of the picture. Density and direction match. The continuous pattern does not.

## Q2. F1 window glass — HOLDS as a label, FAILS as an effect (nobody calls `wall_shadows()`)

Trace: GLB node name → three `GLTFLoader.js:4428 node.userData.name = nodeDef.name;` →
`demos/cad-glb/index.ts:81 const labelOf = (o: THREE.Object3D): string => (o.userData.name ?? o.name) as string;` →
`index.ts:83 const isPart = (label: string, part: string) => label === part || leafOf(label) === part || label.endsWith('/' + part);` →
`index.ts:139 for (const [label, [cast, receive]] of Object.entries<[boolean, boolean]>(settings.shadows ?? {}))` /
`index.ts:140 find(label).forEach((o) => o.traverse((x) => { ... m.castShadow = shadowsOn && cast; ...`.
The leaf `window-<wall>-<id>-glass` (walls.py:192 `glass_label = f"window-{w.name}-{o.id}-glass"`) matches by leaf, so the label reaches the viewer when `settings.shadows` holds it.
Callers (Grep over demos, packages, .agents, pattern `wall_shadows|additive_names`): only `packages/room_runtime_cad/test_helpers.py:13,192` and `README.md:83`. No room calls it.
No demo room builds an arched window: only `walls.py:141 if o.kind == "arch":` builds `_build_window`; office_v2 uses `demos/office_v2_cad/shell.py:72 openings = [Opening(k, "rect", ...`.
The skill does not name `wall_shadows()` or `additive_names()`: `.agents/skills/scan-to-cad/references/scene-settings.md:28 | \`shadows\` {part label: [cast, receive]} | per-mesh shadow flags | below, modeling.md §7 |`. Only README.md:50 and :83 name the helpers.
Old label "glass": no lookup breaks. Hits for `"glass"` are material keys only (e.g. `materials.py:381 "glass": plain("#0b1016", 0.05, 0.3, opacity=0.85),`). `packages/room-physics/tagging.ts:63 if (/glass|bottle|jar|mug|cup/.test(s)) return 'glass';` still matches the new label.
Effect today: none. One line must go into the scene settings of a room that builds arched windows, after the walls are built, as `demos/office_v2_cad/index.py:87` does for its own list: `"shadows": {**wall_shadows(), ...}`. For the room author, the skill row at scene-settings.md:28 must name `wall_shadows()`.
Side note: `_WINDOW_GLASS` (walls.py:155) is module-global. It grows across builds in one process, and `wall_shadows()` is empty before the walls are built.

## Q3. F1 kilim — HOLDS
All places (Grep `kilim` over demos, packages, .agents): `packages/room_runtime_cad/materials.py:330 def kilim_texture(repeat=1):`, `materials.py:388 "kilim": lambda: pbr("kilim", map=kilim_texture(), roughness=1),`, test_helpers.py:159-165, and the Three.js copy `packages/room-runtime/materials.ts:283 kilim: new THREE.MeshStandardMaterial({ map: kilimTexture(), roughness: 1 }),`.
Upstream: `git grep kilim upstream/main` gives only `materials.ts:283` (and the function). No room uses the kilim material on either side. The change matches upstream and affects no current room.

## Q4. F2 — HOLDS for AO and focus. One difference stays: anisotropy
- AO: `index.ts:230 ao: pp.ao?.enabled === false ? { intensity: 0 } : pp.ao,` → `packages/room-runtime/render.ts:136 const o = { ...DEFAULT_AO, ...s };` and `:140 scenePass.aoEnabled = o.intensity > 0;` with `render.ts:11 ... intensity: 0.85 ...`. No `ao`, `{}`, `null`, or no `intensity` → 0.85 as upstream. `enabled:false` → off. office_v2 ao values equal upstream `demos/office-v2/index.ts:162` (radius .45 … intensity .9, halfRes).
- Focus: `index.ts:47 if (l.type === 'SpotLight' && l.shadow?.focus !== undefined) sh.focus = l.shadow.focus;`. v2 `focus: 0.72` = upstream `office-v2/index.ts:50 spot.shadow.focus = 0.72;`. v4 `office_v4_cad/index.py:59 one["shadow"]["focus"] = 1` = upstream `office-v4/index.ts:82 o.shadow.focus = 1;`. office-latest builds on office-v2 upstream (`office-latest/index.ts:4 import { buildDetailedOffice } from '../office-v2';`) and ours on `build_detailed_office`, so 0.72 carries. `shadow=dict(shadow)` (office_v2_cad/index.py) stops v4's focus=1 from writing into one shared dict.
- Anisotropy, still different: ours `index.ts:125 ... v.anisotropy = 16; // three lowers it to the maximum of the renderer` (three `WebGLTextures.js:702 Math.min( texture.anisotropy, capabilities.getMaxAnisotropy() )`). Upstream toolbox textures = renderer max (equal), shell textures `office-v2/materials.ts:197 t.anisotropy = 16;` (equal), but most office item textures are 8, e.g. `office-v2/materials.ts:10 t.anisotropy = 8;`, `office-v2/items/rug.ts:22 map.anisotropy = nor.anisotropy = 8;` (30+ places). On a GPU with max 16 those textures are sharper at low angles in ours. Not rendered: visual size of the difference not measured.

## Q5. F3 skill text — HOLDS for the restored sentences, FAILS on one removed sentence (it has a CAD reason)
Restored, checked against code:
- "batching": `demos/cad-glb/index.ts:247 if (!optimized && !q.has('nobatch')) optimized = batchStatic(group, [...walls.map((w) => w.group), ...ceilingNodes], { mergeDynamic: !!opts?.static });` — true.
- "also in play mode (without `static:true` …)": `apps/room-viewer/src/play/main.ts:58 if (!q.has('nobatch')) room.optimize?.();` and viewer `apps/room-viewer/src/main.ts:201 room.optimize?.({ static: true });` — true.
- `npm run preview`: `package.json:9 "preview": "vite preview --config apps/room-viewer/vite.config.ts",` — true.
- Sibling-name sentence not restored: author is right, and the cause is stronger than the notes say. GLTFLoader renames every node to a file-unique name: `GLTFLoader.js:4357 const nodeName = nodeDef.name ? parser.createUniqueName( nodeDef.name ) : '';`, `:3763 return sanitizedName + '_' + ( ++ this.nodeNamesUsed[ sanitizedName ] );`. `checkSiblingNames` reads `child.name`, so in a CAD room it can never see a clash, and CAD walls set no `userData.openings`.
Removed, measured (`evidence/vf-script-parts-distinct.py`, log `evidence/vf-parts-glb-distinct.log`), 20 boxes of distinct size, one 2048² noise texture:
```
{"mode": "parts", "glb_bytes~": 12638401, "bin": 12615220, "images": 1, "image_bytes": 12598419, "textures": 1, "materials": 1, "meshes": 20, "seconds": 7.71, "maxrss_MB": 971}
{"mode": "one", "glb_bytes~": 12617163, "bin": 12615220, "images": 1, "image_bytes": 12598419, "textures": 1, "materials": 1, "meshes": 1, "seconds": 2.07, "maxrss_MB": 678}
```
The GLB shares the image (1 image, same bin size). The build does not: 20 parts cost 3.7× time and +293 MB peak (≈ one raw 12.6 MB image per extra part).
So "Every part carries a full copy of its textures through a build: put the solids of one material into one part" is true for CAD and has no upstream counterpart (Three.js has no build). Its removal drops a CAD-only cost fact. The runtime half ("merges … per wall group, so wall-mounted parts must be inside their wall group") matches index.ts:247, but upstream batches the same way, so its removal is neutral.
Same image, identical boxes (`evidence/vf-parts-glb.log`): one mesh instanced, images 1, 437 vs 438 MB.
