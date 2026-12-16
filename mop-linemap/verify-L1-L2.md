# L1 + L2 verify (worktree F:/Github/MoP/_wt/078-line-port, HEAD 1620302afdb37e3f9581472eee6c0fd4271d420a)

report_check.py: not run, there is no <ticket>.impl.md (inputs are L1.md/L2.md + notes).

## Commands and outputs
- linemap check (L1 files): helpers 0 faults, materials 0 faults, walls 0 faults. (L2 files): render/lighting/types 0 faults.
- probe.py / probe2.py / probe3.py (scratch, container mop/room-cad:078, worktree mounted ro, own cad server, stopped): exported GLBs of boxes with every palette material.
- cmp_mats.py out/probe2.glb: every palette material equals upstream materials.ts:225-283 in linear baseColorFactor (diff < 1e-4), roughness, metalness, opacity, doubleSided, emissive x strength, normal scale, KHR_texture_transform repeat.
- probe.glb: wood_floor base [1,1,1] rough 0.8 scale 0.5; oak [0.57758,0.323143,0.138432] = lin(#c89a68); dark_wood [0.147027,0.068478,0.031896] = lin(#6b4a32). Samplers 9729/9987/10497/10497.
- GLB images vs data/web-assets/textures/*: woodfloor diff/rough/nor, oak diff/rough/nor, plaster_nor: max|d| = 0 (identical pixels).
- Drawn textures, upstream code run in chrome-headless-shell vs Python Canvas: plaid mean|d| 1.74, stripe 0.03, painting 1.02, kilim 1.68 (0..255), differences on anti-aliased edges only.
- mulberry32 JS vs Python, seeds 3, 7, -5, 2^31-1, 4000 draws: identical.
- probe3.glb face UV fit: top face u = x, v_gltf = z (image top toward -z); upstream boxUV top face (x, z) with flipY -> image top toward +z. Mirror on top, +x and -z faces; bottom turned 180; front, -x faces equal. Phase equal (local origin). Negative repeat (0.5,-0.5) reaches KHR_texture_transform.
- three 0.186 GLTFLoader.js:3564 flips normalScale.y for derivative tangents: normal-map relief matches upstream.
- grey_chair GLB normal image 2046x2046 = 3 x 682 tiles of the 1024 px wool_nor.

## CONFIRMED
1. materials.ts 243-247 kind CAD is wrong: wool_nor is resized 1024 -> 682 px per tile (materials.py:141). GAP, small.
2. helpers.ts 46-62 'limit' is only partly true: on plane faces cad.engine.uv.planar already gives metre UVs; the remaining difference is a mirror on 3 of 6 faces, fixable with a per-face variant with a negative repeat (same mechanism as helpers.py:_metric + paint). Visible: none (mirror only).
3. materials.ts 280 'limit' is wrong: KHR_materials_unlit exists in glTF and three GLTFLoader reads it; only the cad exporter does not write it. Visible: none.
4. walls.ts 236 glass casts shadow (index.ts:129-130 default [true,true]); upstream walls.ts:236 castShadow=false. Visible: large where a shadow-casting light shines through an arched window.
5. render.ts 11/220 AO default: confirmed (index.ts:229 vs render.ts:11,136-140). Visible: medium (no contact darkening). Makes CAD lighter, not darker.
6. anisotropy rows (materials.ts 22-24, 49, 107): confirmed (main.ts:42 vs index.ts:124). Visible: small, grazing-angle floor sharpness.

## REFUTED
- Wall slab jamb selection skips horizontal heads/sills: no, size.Y is the extrusion depth after Plane.XZ (helpers.py:308-315).
- Color space / linear factor error in GLB: no (numbers above).
- Normal map green flip in GLB: no (GLTFLoader.js:3564).
- pillow shape: CAD Z = cos a_i cos a_j equals upstream sqrt((1-x^2)(1-y^2)) after the disc-to-square map; same surface.
- catmull_rom: same formulas as three initNonuniformCatmullRom, same end extrapolation.
- env intensity default 1 (index.ts:257): upstream types.ts:36 makes intensity required, so there is no upstream default to differ from.
