# Ticket F1 Notes: Three Differences in the CAD Toolbox

## Item 1: Round parts (`lathe`, `tube`, `cylinder`, `sphere`)

### GLB UV investigation before choosing the fix
Exporting each shape with `metric=False` and `normalize_uvs=False` (`repeat=(2, 3)`) showed what `cad.engine.uv` writes per face type:
- `cylinder` (`GeomType.CYLINDER`, `r=0.2 m`, `h=0.5 m`): side `U=[0, 1]`, `V=[-0.5, 0]` (metres, not `0..1`); flat caps (`GeomType.PLANE`): `U, V=[-0.2, 0.2]` (metres, not `0..1` over the disc).
- `cone` (`GeomType.CONE`): side `U=[0, 1]`, `V=[-slant_m, 0]`; caps `U, V=[-r, r]`.
- `sphere` unscaled (`GeomType.SPHERE`): `U=[0, 1]`, `V=[-1, 0]`; scaled ellipsoid (`bd.scale` produces `GeomType.BSPLINE`): `U=[0, 6.283]` (`0..2*pi`), `V=[-1.571, 1.571]`.
- `lathe`: straight/slanted segments (`CYLINDER`/`CONE`) have `V` in metres; soft-corner segments (`GeomType.REVOLUTION`) have `U=[0, 6.283]` (`0..2*pi`), `V=[-1, 0]`; caps (`PLANE`) are in metres.
- `tube`: curved sweep (`GeomType.BSPLINE`) has `U=[0, 6.283]` (`0..2*pi`), `V=[-1, 0]`; 2-point `tube` delegates to `rod` (`CYLINDER` with `V` in metres).

Because `metric=False` leaves `CYLINDER`/`CONE` `V` in metres, `PLANE` caps in metres, and `BSPLINE`/`REVOLUTION` `U` in `0..2*pi`, and mutating `material.pbr.normalize_uvs = True` would corrupt shared materials on boxes/walls, the fix uses a cached `normalize_uvs=True` variant (`_fitted(material)` in `_variants`). At GLB export, `cad.engine.export.glb` runs `cad.engine.uv.normalized()` per face so `TEXCOORD_0` spans `[0, 1] x [0, 1]` on every face (including cylinder side and both flat disc caps, scaled spheres, soft lathes, and tubes) while `KHR_texture_transform.scale` stays `[ru, rv]`. Keeping `pbr.name` unchanged preserves `group()` labels, `additive_names()`, and `tree.base_name()`. Plain materials and already-`fit=True` materials return unchanged. `_metric` stays intact for `cushion` fillets, `pillow`, and shapes outside the toolbox.

### Changed lines
- `packages/room_runtime_cad/helpers.py`:
  - L108–L118: added `_fitted(material)` returning a cached `FinishedMaterial` variant with `q.normalize_uvs = True` (preserving `texture_repeat` and `name`, leaving `material` unmutated).
  - L415 (`lathe`): `return mesh(bd.Rot(0, 0, -90) * s, _fitted(material), name)`
  - L459, L467 (`tube`): `rod(..., _fitted(material), name)` for 2-point tubes and `mesh(s, _fitted(material), name)` for swept/faceted tubes.
  - L506 (`cylinder`): `return mesh(bd.Pos(0, 0, -h / 2) * bd.Rot(0, 0, -90) * s, _fitted(material), name).moved(location(center))`
  - L513 (`sphere`): `return mesh(s, _fitted(material), name).moved(location(center))`

### Upstream lines matched
- `upstream/main:packages/room-runtime/helpers.ts` L152–L170 (`lathe`, `tube`, `cylinder`, `sphere`), which pass Three.js `LatheGeometry`, `TubeGeometry`, `CylinderGeometry` (including 0..1 disc caps), and `SphereGeometry` directly to `mesh()` without `boxUV`.

### Red output (test first & mutation)
```text
File "/w/packages/room_runtime_cad/test_helpers.py", line 125, in test_round_parts_uv
  assert len(prims) == 1, f"{name}: expected 1 primitive (no _metric face variants), got {len(prims)}"
AssertionError: cyl: expected 1 primitive (no _metric face variants), got 2
```

### Green output
```text
ok test_round_parts_uv
```

---

## Item 2: Kilim repeat per metre

### Changed lines
- `packages/room_runtime_cad/materials.py`:
  - L388: changed `"kilim": lambda: pbr("kilim", map=kilim_texture(), roughness=1, fit=True),` to `"kilim": lambda: pbr("kilim", map=kilim_texture(), roughness=1),`.

### Upstream lines matched
- `upstream/main:packages/room-runtime/materials.ts` L283: `kilim: new THREE.MeshStandardMaterial({ map: kilimTexture(), roughness: 1 }),` (default repeat `(1, 1)` over metric `boxUV` coordinates = 1 repeat per metre).

### Red output (test first & mutation)
```text
File "/w/packages/room_runtime_cad/test_helpers.py", line 174, in test_kilim_uv
  near(uv_span, (0.8, 0.6), 1e-3)
AssertionError: (np.float32(1.0), np.float32(1.0)) != (0.8, 0.6)
```

### Green output
```text
ok test_kilim_uv
```

---

## Item 3: Window glass shadows

### Exact GLB node label (proven by export)
In `_build_window(w, o, m)`, each arched window glass part is labelled `f"window-{w.name}-{o.id}-glass"` (unique across walls and openings; does not collide with unrelated `"glass"` parts).
Proven by GLB export in `test_window_glass_shadows`:
- Inside `group("room", [build_wall(w1), build_wall(w2), ...])`:
  - `wall-north/window-left/window-north-left-glass`
  - `wall-north/window-right/window-north-right-glass`
  - `wall-east/window-left/window-east-left-glass`
- Exporting a single `build_wall(w1)` directly (root `wall-north`):
  - `window-left/window-north-left-glass`
  - `window-right/window-north-right-glass`

In both exports, the leaf of the GLB node name is `window-<w.name>-<o.id>-glass`, which matches `demos/cad-glb/index.ts` `isPart(label, part)` (`leafOf(label) === part`) and matches only that window's glass node. `wall_shadows()` returns `{label: [False, True]}` for every arched window glass built, matching the `additive_names()` pattern.

### Changed lines
- `packages/room_runtime_cad/walls.py`:
  - L155–L160: added `_WINDOW_GLASS = []` and `wall_shadows()` returning `{label: [False, True] for label in sorted(set(_WINDOW_GLASS))}`.
  - L192–L195 (`_build_window`): set `glass_label = f"window-{w.name}-{o.id}-glass"`, appended it to `_WINDOW_GLASS`, and passed `glass_label` to `extrude(glass, 0.003, m.glass, glass_label)`.
- `packages/room_runtime_cad/README.md`:
  - L83: added `| \`wall_shadows()\` | merge this dict into scene-settings.json \`shadows\`; the viewer turns off \`castShadow\` on window glass |`.

### Upstream lines matched
- `upstream/main:packages/room-runtime/walls.ts` L235–L236: `const glass = mesh(new THREE.ShapeGeometry(glassShape, 24), m.glass); glass.castShadow = false;` (`receiveShadow` remains `true` from `helpers.ts` L9).

### Red output (test first & mutation)
Initial test-first red:
```text
File "/w/packages/room_runtime_cad/test_helpers.py", line 187, in test_window_glass_shadows
  assert hasattr(walls_mod, "wall_shadows"), "walls.wall_shadows() is missing"
AssertionError: walls.wall_shadows() is missing
```
Mutation red (restoring `"glass"` label without recording in `_WINDOW_GLASS`):
```text
File "/w/packages/room_runtime_cad/test_helpers.py", line 199, in test_window_glass_shadows
  assert shadows.get(k) == v, f"wall_shadows() missing {k}: {v}; got {shadows}"
AssertionError: wall_shadows() missing window-north-left-glass: [False, True]; got {}
```

### Green output
```text
ok test_window_glass_shadows
```

---

## Final stop-gate run
Command:
```bash
docker run --rm --name mop-f1-test --network none -v "F:/Github/MoP/_wt/078-line-port:/w:ro" -w /w -e PYTHONPATH=/w -e PYTHONDONTWRITEBYTECODE=1 --entrypoint python3 mop/room-cad:078 packages/room_runtime_cad/test_helpers.py
```
Exit code: `0`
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

## What was not done, and why
- Did not edit any demo scripts under `demos/` (excluded by ticket; callers of `additive_names` and rooms do not change in F1).
- Did not change `rod()` directly (only the 2-point `tube()` branch delegates with `_fitted(material)`): `rod` is a CAD-only helper not in upstream `helpers.ts` L152–L170.
- Did not change `cushion()`, `pillow()`, `box()`, `box_span()`, `extrude()`, or `mesh(..., metric=True)` default: upstream applies `boxUV` / metric UVs there, so `_metric` must remain.
- Did not change `painting` (`fit=True`) in `materials.py`: only `kilim` was wrongly `fit=True`.
- Did not attempt cross-face UV stitching on multi-segment `lathe` or `tube` solids: `cad.engine.export.glb` only supports `normalize_uvs` per face and `KHR_texture_transform` scale/rotation (no offset or custom per-vertex UVs).
- Did not commit, push, stash, or touch any files outside `touch`.
