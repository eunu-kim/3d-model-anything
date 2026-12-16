# Ticket F4 Notes: Picture Size on Lathes, Tubes, and Small Cylinders; Glass Shadow List; One Skill Sentence

## Shared helper changes (`packages/room_runtime_cad/helpers.py`)
- L108–L153: generalized `_fitted(material, repeat=None, rotation=0)` (using `_sig3` for 3 significant digits) and added `_paint_fitted(shape, material, groups, rotation=0)`:
  - Handles both `fit=False` and `fit=True` materials identically when a custom repeat or rotation is required (only returns `material` directly when `p.normalize_uvs` is already True and repeat and rotation are unchanged).
  - Caches variants in `_variants` keyed by `(id(material), "fit", None if same_rep else rep, 0 if same_rot else rot)`, so faces with the same repeat share one variant.
  - Skips painting when the face's variant is already `shape.material`, and sets `shape.material` directly when one group covers all faces of `shape` (so single-side-face bodies make no extra variant).
- `packages/room_runtime_cad/README.md` L91: added one-line known limit:
  > `- On multi-face round parts (lathes, tubes, cylinders with 8 segments or fewer), repeats match Three.js per face, but the GLB has no offset for a face, so the picture starts again at each face.`

---

## Item 1: Lathe

### Changed lines
- `packages/room_runtime_cad/helpers.py`:
  - L248–L318: extracted `_edge_spans(points, closed=False, soft=SOFT)` returning `(edge, k)` pairs where `k = j - i` for a merged `ThreePointArc` and `k = 1` for a `Bezier` or `Line`; `_edges(...)` delegates to it.
  - L436–L475 (`lathe`): records `n = len(points)` (caller points only; closing caps and the inner offset of `wall` do not count in `n`), collects `profile_spans` for caller edges (and `inner_spans` for `wall`, or closed ring edges when `math.dist(pts[0], pts[-1]) < 1e-4`), maps each edge's revolved midpoint to its face, groups faces by `(_sig3(ru), _sig3(rv * k / (n - 1)))` skipping `k == n - 1`, and calls `_paint_fitted(s, material, by)`.
- `packages/room_runtime_cad/test_helpers.py`:
  - L224–L242, L294–L314: added `_three_lathe_rates` and tested lathe with 2, 3 (sharp & soft), 8 points (`fit=False` and `fit=True`), `wall` (2 and 3 points), and closed rings (box ring and curved 12-step arc ring).

### Upstream lines matched
- `upstream/main:packages/room-runtime/helpers.ts` L152–L155 (`lathe`), which builds `new THREE.LatheGeometry(points.map(([r, y]) => new THREE.Vector2(r, y)), segments)` (`three/src/geometries/LatheGeometry.js:157`: `uv.y = j / (points.length - 1)`, `u = turn`).

### Red output (test first)
```text
AssertionError: lathe-3-sharp: along=v 14.43 vs three 7.27 (98.3% off)
lathe-3-sharp: expected 2 primitive(s), got 1
lathe-3-soft: along=v 14.90 vs three 7.49 (99.0% off)
lathe-3-soft: expected 2 primitive(s), got 1
lathe-8: along=v 31.86 vs three 4.20 (658.3% off)
lathe-8: expected 2 primitive(s), got 1
lathe-8-fit: along=v 31.86 vs three 4.20 (658.3% off)
lathe-8-fit: expected 2 primitive(s), got 1
lathe-wall-3: along=v 19.77 vs three 9.91 (99.5% off)
lathe-wall-3: expected 2 primitive(s), got 1
lathe-ring-box: along=v 15.00 vs three 3.75 (300.1% off)
lathe-ring-arc: along=v 12.77 vs three 9.68 (32.0% off)
lathe-ring-arc: expected 2 primitive(s), got 1
```

### Mutation red output (commenting out `_paint_fitted(s, material, by)` in `lathe`)
```text
AssertionError: lathe-3-sharp: along=v 14.43 vs three 7.27 (98.3% off)
lathe-3-sharp: expected 2 primitive(s), got 1
lathe-3-soft: along=v 14.90 vs three 7.49 (99.0% off)
lathe-3-soft: expected 2 primitive(s), got 1
lathe-8: along=v 31.86 vs three 4.20 (658.3% off)
lathe-8: expected 2 primitive(s), got 1
lathe-8-fit: along=v 31.86 vs three 4.20 (658.3% off)
lathe-8-fit: expected 2 primitive(s), got 1
lathe-wall-3: along=v 19.77 vs three 9.91 (99.5% off)
lathe-wall-3: expected 2 primitive(s), got 1
lathe-ring-box: along=v 15.00 vs three 3.75 (300.1% off)
lathe-ring-arc: along=v 12.77 vs three 9.68 (32.0% off)
lathe-ring-arc: expected 2 primitive(s), got 1
```

### Green output
```text
ok test_round_parts_uv
```

---

## Item 2: Tube (2-point, smooth sweep, and `_faceted_tube`)

### Changed lines
- `packages/room_runtime_cad/helpers.py`:
  - L517–L590 (`tube`, `_faceted_rings`, `_faceted_tube`):
    - 2-point tube (`len(points) == 2`): passes `_fitted(material, material.pbr.texture_repeat[::-1], 90)` to `rod(...)` (1 primitive, no extra variant).
    - Smooth swept tube: rotates 90 degrees with repeat `(_sig3(rv), _sig3(ru * f.area / A))` per side face (if 1 side face, uses `_fitted(material, (rv, ru), 90)` directly on the shape).
    - Faceted fallback (`_faceted_tube`): extracted `_faceted_rings` so `tube` computes centerline step-length shares `lens / lens.sum()`, matches each 4-edge quad face to its ring interval `i`, and paints with repeat `(_sig3(rv / sides), _sig3(ru * shares[i]))` and `rotation=90`.
- `packages/room_runtime_cad/test_helpers.py`:
  - L316–L345: tested tube through 2, 3 (`fit=False` and `fit=True`), 5, 8 points, and forced `_faceted_tube` fallback; checked `along=u`, `around=v`, repeats per metre within 10 % of Three.js formula, 1 primitive for 2-point tube, 2 primitives for symmetric 3-point tube, and shared variants on faceted tube.

### Upstream lines matched
- `upstream/main:packages/room-runtime/helpers.ts` L157–L160 (`tube`), which builds `new THREE.TubeGeometry(curve, tubular, radius, 8, false)` (`three/src/geometries/TubeGeometry.js:196`: `u = i / tubularSegments` even in `getPointAt` arc length, `v = j / radialSegments` around the circumference).

### Red output (test first)
```text
tube-2: expected along=u, got au=0.00 av=6.00
tube-3: expected along=u, got au=0.02 av=5.41
tube-3-fit: expected along=u, got au=0.02 av=5.41
tube-5: expected along=u, got au=0.05 av=7.44
tube-8: expected along=u, got au=0.12 av=11.77
tube-faceted: expected along=u, got au=2.00 av=44.95
```

### Mutation red output (removing rotation and per-face repeats in `tube`)
```text
AssertionError: tube-2: expected along=u, got au=0.00 av=6.00
tube-3: expected along=u, got au=0.02 av=5.41
tube-3: expected 2 primitive(s), got 1
tube-3-fit: expected along=u, got au=0.02 av=5.41
tube-3-fit: expected 2 primitive(s), got 1
tube-5: expected along=u, got au=0.05 av=7.44
tube-8: expected along=u, got au=0.12 av=11.77
tube-faceted: expected along=u, got au=2.00 av=44.95
```

### Green output
```text
ok test_round_parts_uv
```

---

## Item 3: Cylinder with 8 segments or fewer

### Changed lines
- `packages/room_runtime_cad/helpers.py`:
  - L608–L614 (`cylinder`): when `segments <= 8` and `material` has `texture_repeat`, selects side faces (`abs(f.normal_at().Z) < 0.999`) and calls `_paint_fitted(s, material, {(_sig3(ru / segments), _sig3(rv)): side})`; caps stay on base `_fitted(material)` (0..1 with full `(ru, rv)`).
- `packages/room_runtime_cad/test_helpers.py`:
  - L347–L377: tested cylinder with 6, 8 (`fit=False` and `fit=True`), and 24 (`fit=False` and `fit=True`) segments, checking side rates against Three.js formula, primitive counts (2 for <=8, 1 for 24), and both caps staying 0..1 with `[ru, rv]`.

### Upstream lines matched
- `upstream/main:packages/room-runtime/helpers.ts` L162–L164 (`cylinder`), which builds `new THREE.CylinderGeometry(radius, radiusBottom, height, segments)` (`u = turn` across all `segments` sides, `v` along height, caps 0..1).

### Red output (test first)
```text
cyl-6: around 9.82 vs three 1.67 (489.2% off)
cyl-6: expected 2 primitive(s), got 1
cyl-8: around 12.94 vs three 1.63 (692.5% off)
cyl-8: expected 2 primitive(s), got 1
cyl-8-fit: around 12.94 vs three 1.63 (692.5% off)
cyl-8-fit: expected 2 primitive(s), got 1
```

### Mutation red output (commenting out `_paint_fitted` in `cylinder`)
```text
AssertionError: cyl-6: around 9.82 vs three 1.67 (489.2% off)
cyl-6: expected 2 primitive(s), got 1
cyl-8: around 12.94 vs three 1.63 (692.5% off)
cyl-8: expected 2 primitive(s), got 1
cyl-8-fit: around 12.94 vs three 1.63 (692.5% off)
cyl-8-fit: expected 2 primitive(s), got 1
```

### Green output
```text
ok test_round_parts_uv
```

---

## Item 4: Skill text (`advanced-modeling.md`, `scene-settings.md`, `skill-edits.tsv`)

### Changed lines
- `mop-linemap/port_skill.py` L133–L134 -> `.agents/skills/scan-to-cad/references/advanced-modeling.md` L77–L78 (generated via `python mop-linemap/port_skill.py .`): kept the upstream batching sentence intact and restored the CAD build-memory sentence right after it:
  `Every part carries a full copy of its textures through a build: put the solids of one material into one part (\`Parts\`, or \`mesh(bd.Compound([solids]), material, name)\`).`
- `.agents/skills/scan-to-cad/references/scene-settings.md`:
  - L28 (`shadows` row): named `wall_shadows()` as giving the entries for arched window glass.
  - L35 (`additive` row): named `additive_names()` as giving the entries for additive-blending materials.
- `mop-linemap/maps/skill-edits.tsv`:
  - L63–L64: added row 63 (`EXTRA`) for the restored CAD texture-copy sentence and renumbered old row 63 to 64.

### Upstream lines matched
- `.agents/skills/scan-to-threejs/references/advanced-modeling.md` L78–L79 (upstream batching bullet preserved verbatim; CAD build-time texture-copy fact appended as an `EXTRA` edit documented in `skill-edits.tsv` row 63).
- `scene-settings.md` is CAD-only (no upstream equivalent); rows `shadows` and `additive` now name the toolbox functions `wall_shadows()` (`packages/room_runtime_cad/walls.py:158`) and `additive_names()` (`packages/room_runtime_cad/materials.py:216`).

### Green output
- `python mop-linemap/port_skill.py .` (exit code `0`):
  ```text
  ok {'SKILL.md': 14, 'references/project-layout.md': 5, 'references/modeling.md': 34, 'references/advanced-modeling.md': 11}
  ```
- `python mop-linemap/skilledits.py mop-linemap/port_skill.py check` (exit code `0`):
  ```text
  64 rows, 0 faults
  ```

---

## Final stop-gate runs
1. `docker run --rm --name mop-f4-test --network none -v "F:/Github/MoP/_wt/078-line-port:/w:ro" -w /w -e PYTHONPATH=/w -e PYTHONDONTWRITEBYTECODE=1 --entrypoint python3 mop/room-cad:078 packages/room_runtime_cad/test_helpers.py` — exit code `0`:
   ```text
   ok test_frame
   ok test_rotation
   ok test_mulberry32
   ok test_solids
   ok test_wall
   ok test_round_parts_uv
   ok test_kilim_uv
   ok test_window_glass_shadows
   ```
2. `python mop-linemap/skilledits.py mop-linemap/port_skill.py check` — exit code `0`:
   ```text
   64 rows, 0 faults
   ```

---

## What was not done, and why
- Did not work around per-face UV offsets on multi-face round parts: the GLB export supports `normalize_uvs` and `KHR_texture_transform` scale/rotation but no per-face UV offset; per Item 3, this known limit is documented in one line of `packages/room_runtime_cad/README.md`.
- Did not touch `rod()` directly (only `tube()` with 2 points passes the rotated/swapped `_fitted` material to `rod()`): `rod()` is a general cylinder/cone helper whose UVs stay `u = turn, v = length`.
- Did not touch `demos/office_v2_cad/items/_lounge_geo.py` or any other file outside `touch` (excluded by ticket).
- Did not run `git commit`, `git push`, `git stash`, or `git reset` (forbidden by ticket and standing rules).
