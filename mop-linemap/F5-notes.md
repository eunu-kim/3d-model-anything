# Ticket F5 Notes: Turned Pictures as Three.js Draws Them; Cones That Narrow Upward

## Formula and sign convention
Three.js `Matrix3.setUvTransform` (`three/src/math/Matrix3.js:400-401`) turns first and scales after:
- `u' = sx * (cos r * u + sin r * v)`
- `v' = sy * (-sin r * u + cos r * v)`
where `(sx, sy) = scale` and `r = rotation` from `KHR_texture_transform`.

Three.js counts `v` upward (`flipY=true`) while glTF/GLB counts `v` downward (`flipY=false`), so a picture stands the same way when our signed `u` rate has the **same** sign as Three.js and our signed `v` rate has the **opposite** sign.

---

## Item 1: Tube (all branches: two points, smooth sweep, faceted fallback)

### Changed lines
- `packages/room_runtime_cad/helpers.py`:
  - L543–L545 (`tube`, 2-point branch): removed repeat swap (`material.pbr.texture_repeat[::-1]` -> `_fitted(material, rotation=270)`) and changed rotation from `90` to `270` degrees.
  - L577–L580 (`tube`, faceted fallback): kept per-face shares with unswapped repeat `(_sig3(ru * shares[i]), _sig3(rv / sides))` and changed `rotation=90` to `rotation=270`.
  - L583–L591 (`tube`, smooth sweep): kept per-face shares with unswapped repeat `(ru, rv)` (single side face) or `(_sig3(ru * f.area / A), _sig3(rv))` (multi-face) and changed `rotation=90` to `rotation=270`.

### Upstream lines matched
- `upstream/main:packages/room-runtime/helpers.ts` L157–L160 (`tube`), which builds `new THREE.TubeGeometry(curve, tubular, radius, 8, false)` (`three/src/geometries/TubeGeometry.js:196`: `u` along curve length with `ru`, `v` around circumference with `rv`; `three/src/math/Matrix3.js:400-401` turn-then-scale).

### Red output (test first, before fix)
```text
tube-2: along=u sign -6.00 vs want +4.00
tube-2: around sign +6.38 vs want -9.55
tube-3: along=u sign -5.41 vs want +1.84
tube-3: around sign +5.33 vs want -15.92
tube-3-fit: along=u sign -5.41 vs want +1.84
tube-3-fit: around sign +5.33 vs want -15.92
tube-5: along=u sign -7.44 vs want +1.23
tube-5: around sign +3.82 vs want -23.87
tube-8: along=u sign -11.77 vs want +1.15
tube-8: around sign +3.11 vs want -31.83
tube-faceted: along=u sign -3.75 vs want +1.23
tube-faceted: around sign +7.89 vs want -23.87
```

### Mutation red output (putting the repeat swap back in `tube`, keeping `rotation=270`)
```text
AssertionError: tube-2: along=u +6.00 vs want +4.00 (50.0% off)
tube-2: around -6.38 vs want -9.55 (33.2% off)
tube-2-tilted: along=u +4.69 vs want +3.12 (50.0% off)
tube-2-tilted: around -15.95 vs want -23.87 (33.2% off)
tube-3: along=u +5.41 vs want +1.84 (193.8% off)
tube-3: around -5.33 vs want -15.92 (66.5% off)
tube-3-fit: along=u +5.41 vs want +1.84 (193.8% off)
tube-3-fit: around -5.33 vs want -15.92 (66.5% off)
tube-5: along=u +7.44 vs want +1.23 (503.5% off)
tube-5: around -3.82 vs want -23.87 (84.0% off)
tube-8: along=u +11.77 vs want +1.15 (921.7% off)
tube-8: around -3.11 vs want -31.83 (90.2% off)
tube-faceted: along=u +3.75 vs want +1.23 (203.9% off)
tube-faceted: around -7.89 vs want -23.87 (66.9% off)
```

### Green output
```text
ok test_round_parts_uv
```

---

## Item 2: Cone and lathe faces whose kernel `v` runs against caller profile order (including top-to-bottom lathes)

### Changed lines
- `packages/room_runtime_cad/helpers.py`:
  - L13: imported `TopoDS` from `OCP.TopoDS`.
  - L140–L154 (`_paint_fitted`): allowed per-group `(rep, rot)` keys alongside `rep` keys (falling back to the `rotation` argument) so faces on one body can carry different rotations (`0` vs `180`).
  - L157–L172 (`_revolved_uv`): evaluates `BRepAdaptor_Surface.D1` on the directed face `cad.engine.document.direct(face.wrapped)` (the exact surface pass used by the GLB exporter, without deciding by shape name), projects `dv` into the meridian `(r_hat, z_hat)` plane against the caller's profile tangent `(dr, dz)` to turn by `180` when `dv_r * dr + dv_z * dz < 0`, and checks `du` (after any 180 turn) against CCW `+around` so top-to-bottom analytical cylinder/cone faces also match `LatheGeometry`'s `u` direction.
  - L461–L499 (`lathe`): tracks caller profile direction per edge (`sign = +1` for caller profile edges, `-1` for reversed `wall` inner edges), computes `(u_sign, rot) = _revolved_uv(f, sign * t.X, sign * t.Y)` on non-planar revolved faces, skips painting only when `k == n - 1 and u_sign == 1 and rot == 0`, and groups by `((_sig3(u_sign * ru), _sig3(rv * k / (n - 1))), rot)`.
  - L635–L649 (`cylinder`): for smooth (`segments > 8`) non-planar side faces, checks `_revolved_uv(f, r1 - r0, h)` against bottom-to-top `(r1 - r0, h)` and paints faces needing `rot != 0` or `u_sign != 1` while leaving caps untouched on `_fitted(material)`.

### Upstream lines matched
- `upstream/main:packages/room-runtime/helpers.ts` L152–L155 (`lathe`, `THREE.LatheGeometry` with `u` CCW around `+Y` and `v` following caller `points` order) and L162–L164 (`cylinder`, `THREE.CylinderGeometry` with `u` CCW around `+Y` and `v` running bottom to top).

### Red output (test first, before fix)
```text
lathe-2: along=v sign +9.95 vs want -9.95
lathe-2: around sign -2.36 vs want +2.36
lathe-narrow-top: along=v sign +9.49 vs want -9.49
lathe-narrow-top: around sign -1.99 vs want +2.04
lathe-top-down-narrow: around sign -1.99 vs want +2.04
lathe-top-down-wide: along=v sign -9.49 vs want +9.49
lathe-top-down-straight: around sign -3.19 vs want +3.19
lathe-3-sharp: along=v sign +7.21 vs want -7.27
lathe-3-sharp: around sign -1.59 vs want +1.89
lathe-wall-2: along=v sign +11.30 vs want -11.43
lathe-wall-2: around sign -1.93 vs want +1.93
cone-narrow-top: along=v sign +5.88 vs want -5.88
cone-narrow-top: around sign -2.01 vs want +2.01
cone-narrow-top: expected 2 primitive(s), got 1
```

### Mutation red output (removing the 180 turn: `rot = 0` in `_revolved_uv`)
```text
AssertionError: lathe-2: along=v sign +9.95 vs want -9.95
lathe-narrow-top: along=v sign +9.49 vs want -9.49
lathe-top-down-wide: along=v sign -9.49 vs want +9.49
lathe-top-down-wide: expected 2 primitive(s), got 1
lathe-3-sharp: along=v sign +7.21 vs want -7.27
lathe-wall-2: along=v sign +11.30 vs want -11.43
lathe-wall-3: expected 3 primitive(s), got 2
cone-narrow-top: along=v sign +5.88 vs want -5.88
```

### Green output
```text
ok test_round_parts_uv
```

---

## Item 3: `_lounge_geo.py` turned face size

### Changed lines
- `demos/office_v2_cad/items/_lounge_geo.py`:
  - L108 (`_fitted`): changed `size = (w * rv, h * ru) if turn else (w * ru, h * rv)` to `size = (h * ru, w * rv) if turn else (w * ru, h * rv)`.

### Upstream lines matched
- `upstream/main:packages/room-runtime/helpers.ts` L46–L61 (`boxUV` on `RoundedBoxGeometry` / extruded parts: `ru` repeats per metre horizontally along the picture's `x`, `rv` repeats per metre vertically along the picture's `y`; `three/src/math/Matrix3.js:400-401` turn-then-scale).

### Red output (test first, before fix)
```text
AssertionError: turned face x rate 2.65 vs ru 2.00
```

### Mutation red output (putting `(w * rv, h * ru)` swap back in `_lounge_geo.py:108`)
```text
AssertionError: turned face x rate 2.65 vs ru 2.00
```

### Green output
```text
ok test_lounge_geo_turned_uv
```

---

## Item 4: Tests (`packages/room_runtime_cad/test_helpers.py`)

### Changed lines
- `packages/room_runtime_cad/test_helpers.py`:
  - L149–L180 (`_uv_rates`): removed `np.abs(...)` so rates are signed `(along_u, along_v, around_u, around_v)`.
  - L204–L209 (`_glb_uv_rates`): replaced scale-then-rotate with Three.js `Matrix3.setUvTransform` (`u' = sx * (c * u + s * v)`, `v' = sy * (-s * u + c * v)`).
  - L243–L247 (`_three_lathe_rates`): oriented open top-to-bottom profile triangles outward so `along = cross(n, around)` measures along the same 3D tangent direction as CAD's outward solid.
  - L280–L395 (`test_round_parts_uv`): updated `check()` to assert signs (`u` equal to Three.js, `v` opposite to Three.js) as well as <= 10 % error; added `lathe-narrow-top`, `lathe-wide-top`, `lathe-top-down-narrow`, `lathe-top-down-wide`, `lathe-top-down-straight`, `lathe-top-down-soft`, `tube-2-tilted`, `cone-narrow-top`, `cone-wide-top`, and `cone-8-narrow-top`.
  - L485–L531 (`test_lounge_geo_turned_uv`): builds a rounded box with `Batch` + `rbox` (`ru=2, rv=5`) and checks with the Three.js `Matrix3` formula that turned faces have `ru` repeats per metre along picture `x` and `rv` along picture `y`.

### Upstream lines matched
- `three/src/math/Matrix3.js:400-401`, `upstream/main:packages/room-runtime/helpers.ts` L46–L61, L152–L164.

---

## Final stop-gate run
Command:
```text
docker run --rm --name mop-f5-test --network none -v "F:/Github/MoP/_wt/078-line-port:/w:ro" -w /w -e PYTHONPATH=/w -e PYTHONDONTWRITEBYTECODE=1 --entrypoint python3 mop/room-cad:078 packages/room_runtime_cad/test_helpers.py
```
Exit code: `0`
Output:
```text
ok test_frame
ok test_rotation
ok test_mulberry32
ok test_solids
ok test_wall
ok test_round_parts_uv
ok test_kilim_uv
ok test_window_glass_shadows
ok test_lounge_geo_turned_uv
```

---

## What was not done, and why
- Did not touch `rod()` directly: `rod()` is a general cylinder/cone helper whose `u` and `v` are kept as-is unless called by `tube()` with a 2-point rotated `_fitted` material.
- Did not touch any file outside `touch` (`mop-linemap/uv/*` and other `mop-linemap/` records remain untouched and read-only).
- Did not run `git commit`, `git push`, `git stash`, or `git reset` (forbidden by ticket and standing rules).
