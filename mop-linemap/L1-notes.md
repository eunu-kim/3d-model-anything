# L1 Line Map Notes

Mapped upstream files (from `upstream/main`):
- `packages/room-runtime/helpers.ts` -> `mop-linemap/maps/packages__room-runtime__helpers.ts.tsv`
- `packages/room-runtime/materials.ts` -> `mop-linemap/maps/packages__room-runtime__materials.ts.tsv`
- `packages/room-runtime/walls.ts` -> `mop-linemap/maps/packages__room-runtime__walls.ts.tsv`

## 1. Final check output

Command: `python mop-linemap/linemap.py check packages/room-runtime/helpers.ts packages/room-runtime/materials.ts packages/room-runtime/walls.ts`
Exit code: `0`

```text
packages/room-runtime/helpers.ts: 0 faults, lines per kind {'CAD': 59, 'GAP': 90, 'NONE': 45, 'SAME': 11, 'VIEWER': 2}
packages/room-runtime/materials.ts: 0 faults, lines per kind {'CAD': 100, 'GAP': 24, 'NONE': 45, 'SAME': 117, 'VIEWER': 1}
packages/room-runtime/walls.ts: 0 faults, lines per kind {'CAD': 94, 'GAP': 45, 'NONE': 59, 'SAME': 43, 'VIEWER': 0}
```

## 2. Adversarial attack on 15 logic-heavy SAME / CAD rows

Rows 6 and 15 differed under concrete inputs and were converted to `GAP` in the map files before the final check above.

| # | Upstream lines | CAD lines | Concrete input | Upstream result | CAD result | Same? |
|---|---|---|---|---|---|---|
| 1 | `helpers.ts:28-32` (`boxSpan`) | `helpers.py:294-296` (`box_span`) | `min=[0.5, 0.0, -2.0]`, `max=[1.5, 0.8, -1.2]`, `brass` | `size=[1.0, 0.8, 0.8]`, `center=[1.0, 0.4, -1.6]`; room bounds `[0.5, 0.0, -2.0]..[1.5, 0.8, -1.2]` | `_block` 1000×800×800 mm moved to `(1000, 1600, 400)` -> CAD `(500, 1200, 0)..(1500, 2000, 800)` = room `[0.5, 0.0, -2.0]..[1.5, 0.8, -1.2]` | Yes |
| 2 | `helpers.ts:35-37` (`cushion` clamp & fillet) | `helpers.py:299-304` (`cushion`) | `size=[0.6, 0.12, 0.5]`, `radius=0.08` | `r = min(0.08, 0.299, 0.059, 0.249) = 0.059`; `RoundedBoxGeometry(0.6, 0.12, 0.5, 4, 0.059)` | `r = min(0.08, 0.299, 0.059, 0.249) = 0.059`; `_block([0.6, 0.12, 0.5]).fillet(59.0, edges)` | Yes |
| 3 | `helpers.ts:76-80` (`sweep` frame) | `helpers.py:325-332` (`sweep` `n`, `across`) | `planeNormal=(0,0,1)`, `path=[(0,0,0),(1,0,0)]`, profile `(s,t)=(0.04, 0.02)` | `n=(0,0,1)`, `d=(1,0,0)`, `perp=(0,1,0)`; point `0.04*(0,1,0)+0.02*(0,0,1) = (0, 0.04, 0.02)` m | `n=(0,-1,0)`, `d=(1,0,0)`, `x_dir=(0,0,1)`, `y_dir=(0,-1,0)`; `(40,20,0)` -> `(0, -20, 40)` mm = room `(0, 0.04, 0.02)` m | Yes |
| 4 | `helpers.ts:157-158` (`CatmullRomCurve3`) | `helpers.py:425-448` (`catmull_rom`) | `points=[(0,0,0),(1,0,0),(1,1,0)]`, segment 0 midpoint `u=0.5` | Centripetal cubic poly at `u=0.5`: `[0.5625, -0.0625, 0.0]` m | Cubic Bezier `(p1, p1+m1/3, p2-m2/3, p2)` at `u=0.5`: `[0.5625, -0.0625, 0.0]` m (diff `0.0`) | Yes |
| 5 | `helpers.ts:198-204` (`pillow` shape) | `helpers.py:513-519` (`pillow`) | `size=[0.4, 0.4, 0.14]`, `(x, y)=(0.5, 0.5)` (`a_i=a_j=asin(0.5)`) | `z=0.75`, `k=0.90622577...`, `(px, py, pz) = (0.096408125, 0.096408125, 0.0475764336)` m | `Z=cos²(a)=0.75`, `K=cos(a)*0.7+0.3`, `(px, -pz, py) = (96.408125, -47.5764336, 96.408125)` mm = room `(0.096408125, 0.096408125, 0.0475764336)` m | Yes |
| 6 | `materials.ts:85-96` (`textured`) | `materials.py:233-239` (`textured`) | `{ color: '#ffffff', set: 'plaster' }` (only `plaster_nor.jpg` exists) and `normalScale: -0.5` | Throws `texture plaster_diff.jpg not preloaded`; for `oak` with `normalScale: -0.5` sets `Vector2(-0.5, -0.5)` | Silently succeeds with `normal_map=plaster_nor.jpg` only (`materials.py:235-238`); drops `-0.5` sign to `(0.5, 0.5)` (`materials.py:191,204`) | **No -> GAP** |
| 7 | `materials.ts:164-183` (`paintingTexture`) | `materials.py:310-327` (`painting_texture`) | `paintingTexture()` ellipse `i=0` (`mulberry32(7)`) | `alpha=0.2558523766`, `color='#d9b45a'`, `x=500.176708`, `y=357.902697`, `rx=9.300234`, `ry=3.027608`, `rot=1.464713` | `alpha=0.2558523766`, `color='#d9b45a'`, `x=500.176708`, `y=357.902697`, `rx=9.300234`, `ry=3.027608`, `rot=1.464713` | Yes |
| 8 | `materials.ts:186-204` (`kilimTexture`) | `materials.py:330-345` (`kilim_texture`) | `kilimTexture()` first diamond on staggered row `y=16` (`mulberry32(3)`) | `x=8`, `y=16`, diamond `(16,16)-(24,24)-(16,32)-(8,24)`, `color='#d8c7a8'` | `x=8`, `y=16`, diamond `(16,16)-(24,24)-(16,32)-(8,24)`, `color='#d8c7a8'` | Yes |
| 9 | `materials.ts:206-214` (`mulberry32`) | `materials.py:28-40` (`mulberry32`) | `seed = -1`, first two calls | `0.8964226141106337`, `0.189478256739676` | `0.8964226141106337`, `0.189478256739676` | Yes |
| 10 | `materials.ts:243-247` (`greyChair`) | `materials.py:368` (`grey_chair`, `_same_repeat` 120-147) | `materials().greyChair` / `materials().grey_chair` | `stripeTexture` repeat `(5, 1)`, `wool_nor.jpg` repeat `(3, 3)`, `roughness=1` | `_same_repeat`: `gcd(5,3)=1`, `gcd(1,3)=1`, `max(5,3)=5 <= 6`; tiles color 5×1 and normal 3×3 at common repeat `(1.0, 1.0)` -> effective `(5, 1)` & `(3, 3)`, `roughness=1` | Yes |
| 11 | `walls.ts:34-36` (`wallPoint`) | `walls.py:47-49` (`wall_point`) | `origin=(2,0,1)`, `u=(0,0,1)`, `n=(-1,0,0)`, `u=1, v=2, out=0.5` | `(1.5, 2.0, 2.0)` m | `(1.5, 2.0, 2.0)` m | Yes |
| 12 | `walls.ts:39-41` (`wallMatrix`) | `walls.py:52-54` (`wall_location`) | Same wall `w`, local `(1.2, 0.5, -0.1)` | World `(2.1, 0.5, 2.2)` m | CAD `(2100, -2200, 500)` mm = room `(2.1, 0.5, 2.2)` m | Yes |
| 13 | `walls.ts:79-99` (`wallShape` holes) | `walls.py:77-86` (`wall_shape` holes) | Arch opening `u0=1.0, u1=2.0, v0=0.8, spring=2.4` | Hole `(1.0,0.8)->(1.0,2.4)->arc(center=(1.5,2.4), r=0.5, PI->0 CW, apex (1.5,2.9))->(2.0,0.8)` | `[(1.0,0.8), *arc(1.5, 2.4, 0.5, pi, 0, 24), (2.0,0.8)]` -> `outline` fits exact `ThreePointArc` `(1000,2400)-(1500,2900)-(2000,2400)` | Yes |
| 14 | `walls.ts:134-139` (`buildWall` slab) | `walls.py:114-121` (`wall_parts` slab) | `origin=(2,0,1)`, `u=(0,0,1)`, `n=(-1,0,0)`, `length=3`, `thickness=0.15`, `height=2.5`, `ext=(0,0)` | Room bounds `x:[2.0, 2.15], y:[0.0, 2.5], z:[1.0, 4.0]` | CAD bounds `X:[2000, 2150], Y:[-4000, -1000], Z:[0, 2500]` = room `x:[2.0, 2.15], y:[0.0, 2.5], z:[1.0, 4.0]` | Yes |
| 15 | `walls.ts:155-162` (`baseboard` gaps) | `walls.py:133-138` (`wall_parts` baseboards) | `length=4.0`, `openings=[]`, `baseboardGaps=[[1.0, 2.5], [1.0, 2.0]]` | Stable JS `sort((a,b)=>a[0]-b[0])` keeps `[[1.0,2.5],[1.0,2.0]]` -> runs `[0..1.0]` and `[2.0..4.0]` | Python `sorted(gaps)` tie-breaks by `g1` -> `[(1.0,2.0),(1.0,2.5)]` -> runs `[0..1.0]` and `[2.5..4.0]` | **No -> GAP** |

## 3. All `GAP` rows with `fix: ` (ordered by visual impact on a room)

### Visual impact on lighting, shadows, textures, or visible geometry

1. **`packages/room-runtime/walls.ts:236-236`** (`demos/cad-glb/index.ts:129-130`)
   `fix: upstream sets glass.castShadow = false (walls.ts:236); CAD walls.py:185 records no shadow override and demos/cad-glb/index.ts:129-130 defaults every GLB mesh to castShadow=true`
2. **`packages/room-runtime/materials.ts:283-283`** (`packages/room_runtime_cad/materials.py:388-388`)
   `fix: upstream kilim has metre repeat (1, 1) on boxUV cushions/pillows (materials.ts:283); CAD materials.py:388 sets fit=True (normalize_uvs=True), stretching the full 256x256 pattern onto every face regardless of size`
3. **`packages/room-runtime/helpers.ts:152-155`** (`packages/room_runtime_cad/helpers.py:379-402`)
   `fix: upstream lathe(points, mat, segments=32) makes an open uncapped shell with 0..1 UVs and polygonal revolution for low segments; CAD helpers.py:379-402 has no segments arg (3rd arg is name), closes open profiles to the axis unless wall= is given, and applies metre _metric UVs`
4. **`packages/room-runtime/helpers.ts:159-160`** (`packages/room_runtime_cad/helpers.py:443-454`)
   `fix: upstream TubeGeometry makes an open uncapped tube with 0..1 UVs and 8 radial segments; CAD helpers.py:443-454 builds a capped solid with metre _metric UVs and falls back to 12-sided _faceted_tube on tight bends`
5. **`packages/room-runtime/helpers.ts:162-164`** (`packages/room_runtime_cad/helpers.py:484-493`)
   `fix: upstream CylinderGeometry has 0..1 UVs (repeats per cylinder) and supports pointed pyramids (radius=0 with segments<=8); CAD helpers.py:484-493 applies metre _metric UVs via mesh() and make_polygon fails if r0 or r1 is 0 with segments<=8`
6. **`packages/room-runtime/helpers.ts:166-167`** (`packages/room_runtime_cad/helpers.py:496-500`)
   `fix: upstream SphereGeometry has 0..1 UVs (repeats per sphere); CAD helpers.py:496-500 builds the same sphere and seam at -x, but mesh() (helpers.py:115-116) applies metre _metric UVs changing texture scale`
7. **`packages/room-runtime/helpers.ts:21-21`** (`packages/room_runtime_cad/helpers.py:289-289`)
   `fix: upstream box accepts uvScale=1 as 4th argument (helpers.ts:21,23); CAD helpers.py:289 has no uv_scale parameter and uses 4th positional argument for name`
8. **`packages/room-runtime/helpers.ts:23-23`** (`packages/room_runtime_cad/helpers.py:289-291`)
   `fix: upstream calls boxUV(g, uvScale) to scale box-projected metre UVs; CAD helpers.py:289-291 ignores uvScale and only gets 1:1 planar metre UVs from cad`
9. **`packages/room-runtime/materials.ts:22-24`** (`demos/cad-glb/index.ts:123-124`)
   `fix: main.ts:42 calls setMaxAnisotropy(renderer.capabilities.getMaxAnisotropy()), updating materials.ts anisotropy (e.g. 16); CAD viewer demos/cad-glb/index.ts:124 ignores it and hardcodes v.anisotropy = 8`
10. **`packages/room-runtime/materials.ts:49-49`** (`demos/cad-glb/index.ts:123-124`)
    `fix: upstream applies dynamic anisotropy from setMaxAnisotropy() to loaded textures (materials.ts:49); CAD viewer demos/cad-glb/index.ts:124 hardcodes v.anisotropy = 8`
11. **`packages/room-runtime/materials.ts:107-107`** (`demos/cad-glb/index.ts:123-124`)
    `fix: upstream sets CanvasTexture.anisotropy to dynamic anisotropy from setMaxAnisotropy() (materials.ts:107); CAD viewer demos/cad-glb/index.ts:124 hardcodes v.anisotropy = 8`
12. **`packages/room-runtime/materials.ts:248-252`** (`packages/room_runtime_cad/materials.py:369-369`)
    `fix: upstream ottoman uses plaid repeat (3.3, 3.3) and linen_nor repeat (3, 3); CAD materials.py:369 hits _same_repeat cutoff >6 at materials.py:131 (11x10 tiles) and falls back to repeat (3.3, 3.3) on both maps`
13. **`packages/room-runtime/walls.ts:235-235`** (`packages/room_runtime_cad/walls.py:185-185`)
    `fix: upstream glass is a 0-thickness one-sided ShapeGeometry (walls.ts:235); CAD walls.py:185 extrudes a 3 mm solid (0.003 m) visible from both sides`
14. **`packages/room-runtime/walls.ts:237-241`** (`packages/room_runtime_cad/walls.py:185-186`)
    `fix: upstream places flat glass at out = depth - 0.005 (walls.ts:238); CAD walls.py:185 places the back of its 3 mm extrusion at out = depth - 0.0065 so the front face sits at depth - 0.0035 (+1.5 mm toward room)`
15. **`packages/room-runtime/walls.ts:224-226`** (`packages/room_runtime_cad/walls.py:181-182`)
    `fix: upstream archProfile (walls.ts:225) omits the 4th closing edge at s=-bar/2 leaving the inner underside open; CAD walls.py:182 + helpers.py:369 closes the profile into a 4-sided solid`
16. **`packages/room-runtime/walls.ts:153-154`** (`packages/room_runtime_cad/walls.py:131-132`)
    `fix: upstream sweeps crown with { caps: false } (open ends); CAD walls.py:132 sweeps a capped solid because helpers.py:318 has no caps option`
17. **`packages/room-runtime/helpers.ts:70-75`** (`packages/room_runtime_cad/helpers.py:318-318`)
    `fix: upstream sweep accepts { closed=false, caps=true }; CAD helpers.py:318 takes closed=False only, lacks a caps option, and always builds a capped solid`
18. **`packages/room-runtime/helpers.ts:133-141`** (`packages/room_runtime_cad/helpers.py:318-364`)
    `fix: upstream omits end caps when caps=false (used by crown in walls.ts:153); CAD helpers.py:318,331-364 always builds a capped solid and has no caps option`
19. **`packages/room-runtime/helpers.ts:83-95`** (`packages/room_runtime_cad/helpers.py:330-359`)
    `fix: upstream miters every polyline corner and clamps miter dot at 0.2 (max 5x reach); CAD helpers.py:330 rounds path turns <=35 deg via _edges(soft=SOFT) and helpers.py:353 has no 0.2 miter clamp in _mitered`
20. **`packages/room-runtime/helpers.ts:14-18`** (`packages/room_runtime_cad/helpers.py:120-122`)
    `fix: upstream place overwrites obj.position and obj.rotation.y (preserving rotX/rotZ); CAD helpers.py:120-122 composes obj.moved(location(pos, (0, rot_y, 0))), shifting and orbiting shapes not at the origin`

### Conditional, limit-case, or API signature differences

21. **`packages/room-runtime/walls.ts:106-126`** (`packages/room_runtime_cad/walls.py:116-120`)
    `fix: upstream paintSlabEnds hardcodes w.ext ?? [0.3, 0.3] (ignoring buildWall ext when w.ext is unset, leaving ends trim for ext!=0.3); CAD walls.py:116-120 checks slab.bounding_box() min/max X so ends stay paint for any ext, and skips jambs if thickness<=0.001 m`
22. **`packages/room-runtime/walls.ts:155-162`** (`packages/room_runtime_cad/walls.py:133-138`)
    `fix: upstream sorts baseboard gaps stably by g0 only (walls.ts:157), so tied g0 gaps [[1.0,2.5],[1.0,2.0]] yield runs [0..1.0] and [2.0..4.0]; CAD walls.py:135 uses sorted(gaps) which tie-breaks by g1, yielding runs [0..1.0] and [2.5..4.0]`
23. **`packages/room-runtime/walls.ts:174-174`** (`packages/room_runtime_cad/walls.py:141-142`)
    `fix: upstream calls buildWindow(w, o) without forwarding buildWall's m parameter (so arched windows always use default materials()); CAD walls.py:142 forwards m to _build_window(w, o, m)`
24. **`packages/room-runtime/materials.ts:85-96`** (`packages/room_runtime_cad/materials.py:233-239`)
    `fix: upstream textured requires all three _diff/_nor/_rough maps (throwing if any is missing) and applies signed Vector2(normalScale, normalScale); CAD materials.py:235-238 silently skips missing slots when at least one exists (e.g. set='plaster'), fails on numeric hex color (line 239 lstrip), and drops negative normal_scale signs in materials.py:191,204`
25. **`packages/room-runtime/walls.ts:7-9`** (`packages/room_runtime_cad/walls.py:14-25`)
    `fix: upstream Opening union (walls.ts:7-9) has no id field; CAD walls.py:14-25 Opening dataclass requires id: str as first positional field for part naming`
