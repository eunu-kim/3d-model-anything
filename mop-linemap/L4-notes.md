# L4 Notes: Line Map of `demos/office-v2/{materials,shell,index}.ts`

## 1. Final Check Output

Command:
```
python mop-linemap/linemap.py check demos/office-v2/materials.ts demos/office-v2/shell.ts demos/office-v2/index.ts
```

Exit code: `0`

```
demos/office-v2/materials.ts: 0 faults, lines per kind {'CAD': 103, 'GAP': 9, 'NONE': 29, 'SAME': 151, 'VIEWER': 1}
demos/office-v2/shell.ts: 0 faults, lines per kind {'CAD': 265, 'GAP': 9, 'NONE': 67, 'SAME': 103, 'VIEWER': 0}
demos/office-v2/index.ts: 0 faults, lines per kind {'CAD': 50, 'GAP': 23, 'NONE': 39, 'SAME': 55, 'VIEWER': 10}
```

## 2. Attack Table (15 Attacked `SAME` / `CAD` Rows)

Each row below was evaluated by hand on a concrete input (cross-checked with Node.js and Python) across both upstream TypeScript and the CAD Python + `cad-glb` path.

| # | Upstream lines | CAD lines | Concrete input | Upstream result | CAD result | Same? |
|---|---|---|---|---|---|---|
| 1 | `demos/office-v2/materials.ts:21-34` | `demos/office_v2_cad/materials.py:18-30` | `mulberry32(9)` first 5 draws; `flower(100, 200, 10, '#7c3b35')`, petal `k = 1` | Draws `[0.19872892, 0.8512108, 0.14176611, 0.82167172, 0.7238044]`; petal `a = 2π/5`, ellipse at `(103.0902, 209.5106)`, `rx = 5.5, ry = 3.0, rot = 2π/5`, full `0..2π` | Draws `[0.19872892, 0.8512108, 0.14176611, 0.82167172, 0.7238044]`; petal `a = 2π/5`, ellipse at `(103.0902, 209.5106)`, `rx = 5.5, ry = 3.0, rot = 2π/5`, default `0..2π` | Same |
| 2 | `demos/office-v2/materials.ts:161-174` | `demos/office_v2_cad/materials.py:151-162` | `screenTexture('code')`, `s = 256`, first line `y = 8`, `mulberry32(5)` | `x = 26`, `rand() = 0.772743 > 0.15`, `w = 12.59289`, `color = '#61afef'`, `fillRect(26, 8, 12.59289, 3)`, next `x = 42.59289` | `x = 26`, `rand() = 0.772743 > 0.15`, `w = 12.59289`, `color = '#61afef'`, `fill_rect(26, 8, 12.59289, 3)`, next `x = 42.59289` | Same |
| 3 | `demos/office-v2/materials.ts:239-246` | `demos/office_v2_cad/materials.py:194-195` | `floor` normal texel `(128, 200, 255)`, `normalScale = (0.9, -0.9)`, repeat `(1/2.44, 1/2.28)` | `ny = (200/255 * 2 - 1) * (-0.9) = -0.511765`; repeat `(0.409836, 0.438596)` per m | `pbr` (`packages/room_runtime_cad/materials.py:191-194,204`) flips green `255 - 200 = 55` and sets `normal_scale = (0.9, 0.9)` -> `ny = (55/255 * 2 - 1) * 0.9 = -0.511765`; repeat `(0.409836, 0.438596)` per m | Same |
| 4 | `demos/office-v2/materials.ts:249-254` | `demos/office_v2_cad/materials.py:198-203` | `potLens`: `#fff3df` scaled by `9` | Unlit linear RGB `(9.0, 8.066424, 6.641194)`, `toneMapped = true` | `basic("lens", "#fff3df", 9)` (`packages/room_runtime_cad/materials.py:227`): `color = #000000`, `specular_intensity = 0`, `emissive = #fff3df`, `emissive_intensity = 9` -> linear RGB `(9.0, 8.066424, 6.641194)`, `toneMapped = true` | Same |
| 5 | `demos/office-v2/shell.ts:38-45` | `demos/office_v2_cad/shell.py:44-49` | `insideRoom(-1.0, 0.0)` and `insideRoom(-1.5, 0.0)` against `scan.json` polygon | `insideRoom(-1.0, 0.0) = true` (1 edge crossing at east wall `x = 2.8773`), `insideRoom(-1.5, 0.0) = false` (2 crossings: `x = -1.0768` and `x = 2.8773`) | `inside_room(-1.0, 0.0) = True`, `inside_room(-1.5, 0.0) = False` | Same |
| 6 | `demos/office-v2/shell.ts:51-73` | `demos/office_v2_cad/shell.py:60-77` | Wall 6 (`origin = [-1.0768, 0, -0.3203]`, `u = [-1, 0, 0]`, `n = [0, 0, -1]`, `length = 1.8005`, door `v1 = 2.103`) | Start probe `(-0.9968, -0.3003)` inside -> `ext[0] = 0`; end probe `(-2.9573, -0.3003)` outside -> `ext[1] = 0.15`; `v1 = min(2.103, 2.18) = 2.103` | Start probe `(-0.9968, -0.3003)` inside -> `ext[0] = 0.0`; end probe `(-2.9573, -0.3003)` outside -> `ext[1] = 0.15`; `v1 = min(2.103, 2.18) = 2.103` | Same |
| 7 | `demos/office-v2/shell.ts:75-79` | `demos/office_v2_cad/shell.py:80-82` | `onWall` local point `(0.5, 1.0, 0.1)` on Wall 3 (`origin = [-2.8773, 0, -0.3203]`, `u = [0, 0, -1]`, `n = [1, 0, 0]`) at `(u = 0.7445, v = 0, out = -0.06)` | World room `(-2.8773 - 0.06 + 0.1, 1.0, -0.3203 - 0.7445 - 0.5) = (-2.8373, 1.0, -1.5648)` m | `wall_location` (`packages/room_runtime_cad/walls.py:52-54`) -> CAD `(-2837.3, 1564.8, 1000.0)` mm = room `(-2.8373, 1.0, -1.5648)` m | Same |
| 8 | `demos/office-v2/shell.ts:106-116` | `demos/office_v2_cad/shell.py:106-116` | `trim` baseboard runs on Wall 1 (`i = 1`, `length = 3.7057`, door `u0 = 2.854, u1 = 3.573`) | Gap `[2.786, 3.641]`; runs `[[0, 1.157, 0.057], [1.157, 2.786, 0], [3.641, 3.7057, 0]]` | Gap `(2.786, 3.641)`; runs `[(0, 1.157, 0.057), (1.157, 2.786, 0), (3.641, 3.7057, 0)]` | Same |
| 9 | `demos/office-v2/shell.ts:168-187` | `demos/office_v2_cad/shell.py:147-157` | Lever door on Wall 1 (`width = 0.719, height = 1.927, lever = true`), panel 0 | `w = 0.713, h = 1.919, pw = 0.463`, panel 0 `y = [0.15, 0.71]`, sticking groove min `z = 0.0175 - 0.011 = 0.0065`, flat field `z = 0.0133` for `|x| <= 0.1915`, symmetric back at `-z` | Solid leaf `0.713 x 1.919 x 0.035` cut by `STICKING` (`s = 0..0.04`) + field box (`i = 0.0385` overlapping flat `0.037..0.04` band at `z = 0.0133`) and `rot_y = pi` copy -> identical front/back surface | Same |
| 10 | `demos/office-v2/shell.ts:220-224` | `demos/office_v2_cad/shell.py:181-186` | Back-side lever handle (`s = -1`, `width = 0.719`, `hx = -0.2885, hy = 0.97, t = 0.035`) | Local arm `(0.052, 0, 0.055)` -> `scale.x = -1` -> `(-0.052, 0, 0.055)` -> `rotY = pi` -> `(+0.052, 0, -0.055)` -> `+ (hx, hy, -0.0175)` = `(-0.2365, 0.97, -0.0725)` (points toward `+x` hinge) | Local lever `(s * 0.052, 0, 0.055) = (-0.052, 0, 0.055)` -> `location((hx, hy, -0.0175), (0, pi, 0))` -> `(+0.052, 0, -0.055) + (hx, hy, -0.0175)` = `(-0.2365, 0.97, -0.0725)` (points toward `+x` hinge) | Same |
| 11 | `demos/office-v2/shell.ts:285-289` | `demos/office_v2_cad/shell.py:231-233` | Slider window 0 (`width = 1.192, height = 0.799, wellDepth = 0.3`) | `fw = 1.154, fh = 0.761, fz = -0.265`; `sw = 0.552, sh = 0.661`; fixed sash `(-0.251, -0.281)`, sliding sash `(+0.251, -0.249)` | `fw = 1.154, fh = 0.761, fz = -0.265`; `sw = 0.552, sh = 0.661`; fixed sash `(-0.251, -0.281)`, sliding sash `(+0.251, -0.249)` | Same |
| 12 | `demos/office-v2/shell.ts:300-307` | `demos/office_v2_cad/shell.py:238-243` | Slider window 0 view (`W = 1.188, H = 0.795, wellDepth = 0.3`) | `vw = 1.33056, vh = 0.8904`; quad `x in [-1.26528, 1.26528]`, `y in [-1.0452, 1.0452]`, `z = -0.58`; UV at `(0,0)` is `(0.5, 0.5)` (image center), at `(-vw/2, +vh/2)` is `(0, 1)` (image top-left, `flipY=true`) | `vw = 1.33056, vh = 0.8904`; front face `x in [-1.26528, 1.26528]`, `y in [-1.0452, 1.0452]`, `z = -0.58`; origin at `(-vw/2, +vh/2)` gives UV `(0, 0)` (image top-left, `flipY=false`) and `(0.5, 0.5)` at `(0,0)` | Same |
| 13 | `demos/office-v2/shell.ts:394-401` | `demos/office_v2_cad/shell.py:274-281` | Pot light `i = 0` (`[-1.96, -1.01]`, lit) and `i = 10` (`[0.3, 1.8]`, off) | Both outside `SOFFITS` -> `y = 2.2`; lens disc at `y = 2.1976`; `i = 0` gets `lenses` + halo at `y = 2.199`; `i = 10` gets `offLenses`, no halo | Both outside `SOFFITS` -> `y = 2.2`; cylinder center `2.1987`, height `0.0022` -> visible bottom face at `2.1987 - 0.0011 = 2.1976`; `i = 0` gets `lenses` + halo at `y = 2.199`; `i = 10` gets `off_lenses`, no halo | Same |
| 14 | `demos/office-v2/index.ts:62-68` | `demos/office_v2_cad/index.py:44-48` | Wall 0 opening 0 (`u0 = 2.001, u1 = 3.193, v0 = 1.352, v1 = 2.151`, `origin = [2.8773, 0, -2.9184]`) | `RectAreaLight('#e6efff', 3.5, 1.192, 0.799)` at `(2.8573, 1.7515, -0.3214)`; `lookAt(x-1, y-0.25, z)` emits along local `-Z = (-0.97014, -0.24254, 0)` | `light("RectAreaLight", ..., "#e6efff", 3.5, (2.8573, 1.7515, -0.3214), look=(x-1, y-0.25, z), width=1.192, height=0.799)` (`parts/types.py:15-18`) sets quaternion with local `-Z = (-0.97014, -0.24254, 0)` | Same |
| 15 | `demos/office-v2/index.ts:157-166` | `demos/office_v2_cad/index.py:78-82` | Default URL (no debug query overrides) -> `BuiltRoom` render settings | `exposure = 1.0`, `bloom = {strength: 0.25, radius: 0.3, threshold: 4.5}`, `toneMapping = NeutralToneMapping`, `shadowType = VSMShadowMap`, `ao = {radius: 0.45, distanceExponent: 1.6, thickness: 1.2, scale: 1.15, samples: 16, intensity: 0.9, halfRes: true}`, `envSize = 512, envBounces = 2, envNeutral = true` | `scene_settings` loaded by `demos/cad-glb/index.ts:53-55,225-231,249-250` produces the exact same `exposure`, `bloom`, `toneMapping`, `shadowType`, `ao`, `envSize`, `envBounces`, `envNeutral` | Same |

Note on `demos/office-v2/index.ts:167` (`walkable`): initially checked during mapping, attacking `(2.70, 0.0)` near the east wall (`x = 2.8773`) showed upstream returns `false` (`2.70 + 0.2 = 2.90 > 2.8773`) while CAD `walk_floor(step=0.1)` (`demos/office_v2_cad/index.py:52-68`) maps `x = 2.70` to cell `i = 55` (center `2.6727`, free) and returns `true`; this row is marked `GAP` (`limit:`).

## 3. All `GAP` Rows with `fix: ` (Visual Impact First)

1. **`demos/office-v2/index.ts:132-142`** — *Brushed-metal anisotropy shading lost*
   - `fix: upstream computes tangents so anisotropy>0 works on indexed UV meshes; demos/office_v2_cad/items/_hd_gear_util.py:42 strips anisotropy unconditionally and demos/cad-glb/index.ts never calls computeTangents()`
2. **`demos/office-v2/materials.ts:282`** — *Fallback window view tiling if used*
   - `fix: demos/office_v2_cad/materials.py:228 omits fit=True on outside_fallback so it tiles per metre instead of fitting 0..1 face UVs like upstream outsideTexture()`
3. **`demos/office-v2/shell.ts:290-291`** — *Window glass pane thickness (+1.5 mm front shift + back face)*
   - `fix: upstream uses a zero-thickness PlaneGeometry at z=cz (shell.ts:290-291); demos/office_v2_cad/shell.py:234 uses a 3 mm solid box, shifting the front face +1.5 mm and adding an outward back face`
4. **`demos/office-v2/index.ts:147`** — *2D Layout view disabled in room viewer*
   - `fix: upstream returns layout: scan for 2D layout mode; demos/office_v2_cad/index.py:124-130 never writes build/room.json that demos/cad-glb/index.ts:237,258 loads`
5. **`demos/office-v2/shell.ts:232`, `293`, `308`, `366`, `410`** — *Physics tags missing from `scene-settings.json` (affects play mode physics and knolling inventory)*
   - `shell.ts:232`: `fix: demos/office_v2_cad/index.py:71-91 does not write a physics table to scene-settings.json (demos/cad-glb/index.ts:140 reads settings.physics); door meshes lack physics:{type:'static'}`
   - `shell.ts:293`: `fix: demos/office_v2_cad/index.py:71-91 does not write a physics table to scene-settings.json (demos/cad-glb/index.ts:140 reads settings.physics); window glass lacks physics:{type:'none'}`
   - `shell.ts:308`: `fix: demos/office_v2_cad/index.py:71-91 does not write a physics table to scene-settings.json (demos/cad-glb/index.ts:140 reads settings.physics); window view lacks physics:{type:'none'}`
   - `shell.ts:366`: `fix: demos/office_v2_cad/index.py:71-91 does not write a physics table to scene-settings.json (demos/cad-glb/index.ts:140 reads settings.physics); potlight halos lack physics:{type:'none'}`
   - `shell.ts:410`: `fix: demos/office_v2_cad/index.py:71-91 does not write a physics table to scene-settings.json (demos/cad-glb/index.ts:140 reads settings.physics); pot-lenses lacks physics:{type:'none'}`
6. **`demos/office-v2/index.ts:105`, `113`** — *Missing item exclude filter (`?hideItems`)*
   - `index.ts:105`: `fix: demos/office_v2_cad/index.py:96-101 supports OFFICE_PARTS and OFFICE_ITEMS include filters, but has no exclude filter matching ?hideItems`
   - `index.ts:113`: `fix: demos/office_v2_cad/index.py:100 filters items by OFFICE_ITEMS include list only and has no hideItems exclude check`
7. **`demos/office-v2/index.ts:170`, `172`** — *Reference API mismatch (unused while `referenceAvailable: false`)*
   - `index.ts:170`: `fix: upstream loadReference throws when no reference scan is distributed; demos/cad-glb/index.ts:259-260 returns an empty Group when /cad-glb/reference.* is absent`
   - `index.ts:172`: `fix: demos/cad-glb/index.ts:278 sets referenceKind to 'layout' when no reference file exists, whereas upstream returns 'scan'`

## 4. Summary of `limit: ` GAP Rows (for completeness)

- `demos/office-v2/materials.ts:197`: glTF 2.0 sampler has no `anisotropy` field (`16` upstream vs `8` in `demos/cad-glb/index.ts:124`).
- `demos/office-v2/materials.ts:255`: single `texture_repeat` per material in `threejs_materials` causes `_same_repeat` (`packages/room_runtime_cad/materials.py:120-147`) to downsample the 2048x2048 procedural rug map to 409x409 tiled 5x5 to match carpet normal repeat 1.2.
- `demos/office-v2/materials.ts:265`: glTF 2.0 has no `depthWrite` field (`GLTFLoader` forces `depthWrite: false` on `alphaMode: BLEND` for `clearBin`, upstream defaults `true`).
- `demos/office-v2/materials.ts:268-269, 271`: same RGB colors (`#000000` at `demos/office_v2_cad/materials.py:181,217-218`, `#111111` at `:220`), recorded as `limit:` because `PbrProperties` uses 6-digit hex and `linemap.py` compares hex strings literally (`#000` vs `#000000`, `#111` vs `#111111`).
- `demos/office-v2/materials.ts:278-279`: glTF 2.0 has no `toneMapped` or additive-blending field (`toneMapped: false` omitted on `neon` and `ledBlue`; `cad-glb:127` sets `depthWrite: false` with `AdditiveBlending`).
- `demos/office-v2/shell.ts:292, 365`: glTF 2.0 has no `renderOrder` field and `demos/cad-glb/index.ts:134` only applies `objectOverrides` by `bakeId`, not part label (`glass.renderOrder = 3`, halo `renderOrder = 2`).
- `demos/office-v2/index.ts:21-22, 27, 36, 99`: static GLB + `scene-settings.json` has no runtime URL query overrides (`dbg`/`num`, `?alllights`, `?allpots`, `?nopartlights`).
- `demos/office-v2/index.ts:50`: `scene-settings.json` and `demos/cad-glb/index.ts:46` have no `shadow.focus` field (`0.72` upstream vs Three.js default `1`).
- `demos/office-v2/index.ts:167`: `scene-settings.json` `walk.floor` only stores a rasterized grid (`demos/office_v2_cad/index.py:52-68` quantizes `walkable` to 0.1 m cells).
