# Modeling in CAD

The method is in the sibling skill: [modeling.md](../../scan-to-threejs/references/modeling.md) and
[advanced-modeling.md](../../scan-to-threejs/references/advanced-modeling.md). Read them for what to build,
in which order and how to check it. They name Three.js calls. This file gives the build123d and `cad`
call for each one, in the same section order. Grammar: `/opt/text-to-cad/skills/cad/SKILL.md` and its
`references/build123d-modeling.md`. Materials and lights: [materials-lights.md](materials-lights.md).

Every API name below was run against the `cad` wheel this skill ships with. The table at the end lists them.

## Contents
0. Vocabulary map
1. Room coordinates
2. Walls as data
3. Profile sweeps
4. Wall-mounted things
5. Furniture recipes
8. Viewer: cutaway, walk, overlay (data for the viewer)
9. Pitfalls
10. Parallel build of big rooms
11. Multiple rooms and whole house
12. HD pass (per-item detail)
13. Physics tags
14. Performance
15. API names
16. Overlap check

## 0. Vocabulary map

| Three.js name in modeling.md / advanced-modeling.md | CAD equivalent |
|---|---|
| `THREE.Group`, wall group, part file | `bd.Compound(children=[...], label=...)`, one `@model` or helper per area |
| `ExtrudeGeometry` of an outline | `bd.extrude(face, amount)` of a `bd.make_face(...)` |
| hole / notch in a slab | boolean cut `slab - cutter` |
| `sweep(profile, path, ...)` | `bd.sweep(face, path=path, transition=bd.Transition.RIGHT)` |
| `lathe([[r, y], ...])` | `bd.revolve(face, axis=bd.Axis.Z)` |
| `tube(points, radius)` | `bd.sweep(circle, path=bd.Spline(...))` |
| `cushion` (RoundedBoxGeometry) | `bd.fillet(box.edges(), radius)` |
| `pillow` (pinched ellipsoid) | a `bd.loft` of rectangles, smaller at each face, then `bd.fillet` |
| throw on a CatmullRom curve | a band `bd.offset(bd.Wire([spline]), amount)` extruded across; cloth over corners: `techniques/draped_cloth.py` |
| `CylinderGeometry` with radius wobble | `bd.Spline(*points, periodic=True)` outline, extruded |
| `mulberry32` scatter | `random.Random(seed)` scatter |
| `place(group, [x, 0, z], rotY)` | `bd.Pos(...) * bd.Rot(0, 0, deg) * part` |
| `onWall(obj, wall, u, v)` | `part.moved(wall_plane.location * bd.Location((u, v, 0)))` |
| `frame(width, height, profile)` | closed-path `bd.sweep` |
| `InstancedMesh`, reused geometry | build once, place copies with `part.moved(loc)` (copies share geometry) |
| material, texture, light, environment, AO, bloom, shadows | [materials-lights.md](materials-lights.md) and `scene-settings.json` |
| `BuiltRoom` fields (walls, ceiling, walkable, camera, reference) | `scene-settings.json` and files beside `room.glb`, SKILL.md "Viewer files" |

## 1. Room coordinates

Room frame as in modeling.md §1: meters, floor at zero, walls along the axes. The converted room JSON
(`bundle_to_room.py`) is already in that frame. CAD builds in millimeters with +Z up. One rule converts
every room JSON point and direction:

```python
def cad_pt(p):            # room JSON (x, y, z) m, +Y up  ->  cad (x, y, z) mm, +Z up
    x, y, z = p
    return (x * 1000, -z * 1000, y * 1000)
```

The exported GLB root carries the inverse, so the GLB is back in room meters. Put the measured numbers
in one module-level table in millimeters.

A GLB/glTF scan is in its own frame. Move it into the room frame as modeling.md §1 does with
`SCAN_OFFSET`. Run `measure_scan.mjs` on it. If the wall azimuth is not about 0, `rotY` is that
angle in radians as it prints (plus, not minus), so the walls run along the axes: the viewer's
`rotation.y = rotY` turns a wall at azimuth a to a - rotY. Take the scan center (cx, cz) as the midpoint of
the printed X and Z wall planes, and `floorY` as printed, all in the scan's own axes. With r = `rotY`:

```text
offset = (-(cx*cos r + cz*sin r), -floorY, -(-cx*sin r + cz*cos r))     # (-cx, -floorY, -cz) when r = 0
```

Write `"reference": {"offset": [...], "rotY": r}` in `scene-settings.json` (SKILL.md "Viewer files").
The viewer turns the scan about +Y by `rotY`, then moves it by `offset`. Read every number you take from
the scan in that room frame. A reference already in room coordinates (`reconstruct_bundle.py` output)
needs no `reference` entry. A session-world reference with a column-major 4x4 `worldToRoom` m:
`rotY = atan2(-m[2], m[0])`, `offset = [m[12], m[13], m[14]]`.

## 2. Walls as data

The wall table holds one record per wall: `origin` (interior face, left end, at the floor), `u` (along the wall, left → right *as seen from inside the room*), `n` (normal into the room), `length`, `thickness`, `openings`, `panels`, `baseboardGaps`. `origin`, `u`, `n`, `length` and `height` come from the room JSON `walls` entry; you add
`thickness`, `openings`, `panels` and `baseboardGaps`. The rule `u x up = n` of modeling.md
holds in CAD as `u x Z = n`. For a room centered on the origin (W along X, D along Y, in mm):

| wall at | origin (mm) | u | n | u coordinate |
|---|---|---|---|---|
| +Y side | (-W/2, +D/2, 0) | +X | -Y | x + W/2 |
| +X side | (+W/2, +D/2, 0) | -Y | -X | D/2 - y |
| -Y side | (+W/2, -D/2, 0) | -X | +Y | W/2 - x |
| -X side | (-W/2, -D/2, 0) | +Y | +X | y + D/2 |

Measure in cad coordinates from the elevations, then convert to u with this table.

The wall plane `bd.Plane(origin=o, x_dir=u, z_dir=n)` has local X along the wall, local Y up and local Z
into the room. This is the frame of `onWall`. Build the slab in it:

```python
wp = bd.Plane(origin=cad_pt(w["origin"]), x_dir=u, z_dir=n)
slab = bd.Pos(L / 2, H / 2, -T / 2) * bd.Box(L + 2 * ext, H, T)      # ext = 300 where the corner allows
for o in openings:                                                     # u0, u1, v0, v1 in mm
    v0 = o.v0 - 10 if o.v0 == 0 else o.v0                              # notch: start below the floor
    cut = bd.Pos((o.u0 + o.u1) / 2, (v0 + o.v1) / 2, -T / 2) * bd.Box(o.u1 - o.u0, o.v1 - v0, 3 * T)
    slab = slab - cut
wall = slab.moved(wp.location)
wall.label = f"wall-{i}"          # set label and material after the last boolean
```

- Every opening needs an `id` (`[a-z0-9-]+`, unique within its wall). Its parts are `casing-<id>`,
  `window-<id>` and other `<kind>-<id>`. The cad build refuses two children of one parent with one
  label, but it stops at the first clash. Check every wall before the build and list every clash in
  one error, with the wall, kind and u/v range of each opening, as modeling.md §2 does. Rename the
  ids it lists:

  ```python
  from collections import Counter
  bad = [f'wall-{i}: {o["kind"]} {o["id"]} u {o["u0"]}-{o["u1"]} v {o["v0"]}-{o["v1"]}'
         for i, w in enumerate(walls) for o in w["openings"]
         if Counter(x["id"] for x in w["openings"])[o["id"]] > 1]
  if bad:
      raise ValueError("duplicate opening ids:\n" + "\n".join(bad))
  ```
- `v0 = 0` (doorways, fireboxes): start the cutter 10 mm below the floor so the slab gets a notch and
  no coplanar face is left.
- An opening above the floor is a hole. An `arch`: cut `bd.Rectangle` plus `bd.Circle` (radius half
  the width, center at `spring`) as one sketch, `bd.extrude(sketch, amount=3 * T, both=True)`.
- `casing: true`: add the casing sweep (§3) and a baseboard gap across the opening.
- Jambs and reveals: give the cut faces the trim material with `paint(wall, faces, trim)`
  (`from cad.build123d import paint`, materials-lights.md §7). Select them as the faces whose normal is
  along u or up inside the opening span.
- Extend the slab 300 mm past both ends so corners overlap. Crown and baseboard are straight runs per
  wall that overlap in the corners. Each wall's runs go in that wall's compound (§4), so the cutaway
  hides them with the wall.

## 3. Profile sweeps

Profile points are `[s, t]` as in modeling.md §3. Place the profile on the plane normal to the path at
its start, then sweep with mitered corners:

```python
path = bd.Polyline(*pts)                                   # close=True for a closed loop
plane = bd.Plane(origin=path @ 0, z_dir=path % 0)          # @ = point at, % = tangent at
profile = plane * bd.make_face(bd.Polyline(*prof, close=True))
trim = bd.sweep(profile, path=path, transition=bd.Transition.RIGHT)
```

- Panel moulding: closed rectangle path in the wall plane. **Casing**: path up the left jamb, across the head, down the right jamb; the left side is away from the opening. **Crown / baseboard**: path along the wall toward −u with plane normal = up, so the left side is into the room. **Tray ceiling**: closed rectangle at the perimeter-ceiling height, ordered so the left side points to the tray center, with the profile rising to the tray height. Orient `s` and `t` as in modeling.md §3, checked by one capture.
- Curved profile parts: `bd.Line`, `bd.ThreePointArc`, `bd.RadiusArc` joined in `bd.Wire([...])`.
  A **cove** (hollow curve) has its arc center *away* from the corner, at (r, −r) for a crown profile. With the center at the corner you get a quarter-round bulge instead.
- A hard edge needs no repeated point: a polyline corner stays sharp. Solids need no DoubleSide.

## 4. Wall-mounted things

Build the fixture in the wall frame of §2 (X along the wall, Y up, Z into the room, back at Z = 0),
then place it at wall coordinates (u, v):

```python
fixture = fixture.moved(wp.location * bd.Location((u, v, 0)))
```

Put it in the wall's compound (`bd.Compound(children=[slab, *mounted], label=f"wall-{i}")`), so the
cutaway hides it with the wall (§8). A closed-path `bd.sweep` sweeps a picture/mirror frame around a rectangle.

## 5. Furniture recipes

For an object seen close, the examples in `/opt/text-to-cad/skills/cad/references/techniques/README.md` come first; the short recipes below are for small or distant ones.

Use the RoomPlan box as bounds. The box gives position, footprint, height and facing (room JSON frame: local +z is usually the front; confirm with a photo). The shape comes from the photos. Build each piece with its
front toward local -Y. Place free-standing pieces by footprint from the top view: `bd.Pos(*cad_pt(obj["center"])) * bd.Rot(0, 0, math.degrees(obj["rotY"])) * piece`, where rotY turns local -Y (the front) to face where the piece faces (`atan2(dx, dz)` of the facing direction in the room JSON frame). Two frames meet here. The room JSON frame is meters, +Y up, front at local +z, and rotY turns about +Y. The CAD frame is millimeters, +Z up, front at local -Y. `cad_pt` is a proper rotation, so the same rotY turns about cad +Z with the same sign: `bd.Rot(0, 0, +math.degrees(rotY))`, plus, not minus, as for the scan `rotY` of §1 (rot_check.mjs).

(`center` is the box center: offset the piece by half its height if you built it from the floor.)

Check the footprint in the top-view plan capture (`cmp.sh plan`) and the alignment in Overlay (§8). RoomPlan boxes are bounds, not finished furniture: the photos and the scan (Overlay, orthographic renders) decide the
final place and size. A different place than the box needs that measured reason (a scan or matched-photo
measurement that disagrees); write the reason and the measurement in `source/notes.md`. Record uncertainty rather than inventing measurements.

- **Upholstery:** `bd.fillet(bd.Box(...).edges(), radius)`. Pick edges with `.edges().filter_by(bd.Axis.Z)`
  or `.edges().group_by(bd.Axis.Z)[-1]` for different radii.
  Sectionals = base + arms + seat cushions with 6 mm gaps + back cushions tilted ~0.12 rad. Tilt with `bd.Rot`.
- **Panelled doors, drawer fronts and wainscot:** a line in the normal map or a step of 1 mm does not read as a panel. Model the frame, the recess and the raised field with the depths seen in the photo (usually 6 to 12 mm). One function covers a flat recessed panel and a raised one:

```python
def frustum(near, far):
    """Solid between two rectangles (y, half width, z low, z high), from flat faces. A loft or a tapered extrude makes free-form
    slopes instead of planes, and a texture on those loses its size in meters."""
    corners = lambda y, hw, lo, hi: [(-hw, y, lo), (hw, y, lo), (hw, y, hi), (-hw, y, hi)]
    n, f = corners(*near), corners(*far)
    sides = [[n[i], n[(i + 1) % 4], f[(i + 1) % 4], f[i]] for i in range(4)]
    return bd.Solid(bd.Shell([bd.Face(bd.Wire.make_polygon(q)) for q in [n, f, *sides]]))

def panelled(w, h, t, frame, recess=8.0, bevel=0.0):
    """Door w x h x t (X, Z, Y), front at y=0 toward -Y. frame = width of the border; bevel > 0 raises the centre field."""
    rect = lambda y, inset: (y, w / 2 - frame - inset, frame + inset, h - frame - inset)
    slope = min(recess, 10.0)                                  # sloped inner edge of the frame: it catches the light
    door = bd.Pos(0, t / 2, h / 2) * bd.Box(w, t, h)
    door -= frustum(rect(0, 0), rect(recess, slope))
    if bevel:                                                  # steep near the frame, flat toward the field
        foot, knee, field = rect(recess, slope + 6), rect(recess * 0.45, slope + 6 + bevel * 0.35), rect(recess * 0.1, slope + 6 + bevel)
        door += [frustum(foot, knee), frustum(knee, field)]
    return door
```

  Several panels on one door: cut each field from the same box. Leave a 2 to 4 mm gap between doors.
- **Pillows**: a `bd.loft` of rectangles on `bd.Plane.XY.offset(z)`, the full face size at mid-thickness and smaller at each face, with a fillet, an ellipsoid mapped onto a square with pinched sides. A plain `bd.scale(bd.Sphere(r), by=(sx, sy, sz))` has no pinch. Lean against backs: `bd.Rot(math.degrees(-0.3), 0, 0)` or close to it (about local X, top toward the back), and face the camera's likely view, since an edge-on pillow reads as a sheet.
- **Throws/blankets**: a band (`bd.offset(bd.Wire([spline]), amount=3)` extruded across, not `bd.thicken` of a fitted surface, which can give an empty or inside-out solid) laid along a `bd.Spline` that follows the cushion surfaces (seat → cushion front → top → behind), plus a few low-frequency sine folds. Draw the drape as a `bd.Spline` over those surfaces, make a band with `bd.offset(bd.Wire([curve]), amount=3)`, then `bd.make_face`
  if needed and `bd.extrude(band, amount=w / 2, both=True)`. Add a few low folds with control points.
  Cloth that hangs over edges and corners: `techniques/draped_cloth.py`.
  A thin rectangle swept along a spline gave an invalid solid in the probe: do not use it.
- **Turned things** (bowls, lamp shades, stools, pedestals): a profile of `bd.Polyline` or `bd.Spline` on `bd.Plane.XZ`, `bd.revolve(face, axis=bd.Axis.Z)`. Hollow it with
  `bd.offset(solid, amount=-wall, openings=top_face)`.
- **Bent things** (sconce arms, chair frames): `bd.sweep(plane * bd.Circle(r), path=bd.Spline(...))`.
- **Organic tops** (live-edge tables): `bd.extrude` of a `bd.make_face(bd.Spline(*pts, periodic=True))` outline with radius wobble from summed sines.
- **Edges and bevels:** `bd.fillet` and `bd.chamfer` give the rounded and bevelled edges the photos
  show. Use them wherever the object has them.
- **Symmetric pieces:** build half, `bd.mirror(half, about=bd.Plane.YZ)`.
- **Clutter** (toy piles, books): seeded `random.Random(seed)` scatter of primitives in a region, denser toward the corner. Recognizable toys and clutter follow §12. A seeded generator keeps the body
  reproducible. Do not hand-place dozens.

## 8. Viewer: cutaway, walk, overlay (data for the viewer)

The viewer does the cutaway, walking and overlay. The model writes the data, in `scene-settings.json`
(meters, +Y up, file frame = room JSON frame) and next to `room.glb`. Field names: SKILL.md "Viewer files".

- **Dollhouse cutaway:** `walls` lists one item per wall `{part, origin, u, n, length}`: `part` is the
  wall compound's label, the other values are the room JSON wall's own (already meters, +Y up).
  `ceiling` lists the ceiling part labels. `wallTop` is the wall height in meters. All three or none.
  Everything mounted on a wall is inside that wall's compound (§4, §9).
- **Walk:** `cameras.walk` and `cameras.walkLook` (both or neither), and `walk.floor`: a level grid
  `{origin, du, dv, cols, rows, cells}` with `du`, `dv` perpendicular cell edge vectors. Each `cells`
  row is run lengths that start blocked (the first may be 0), then walkable, blocked, and so on, summing
  to `cols`. Block cells under furniture footprints and outside the floor polygon. Eye height 1.6 m.
- **Rebuilt / Scan / Overlay:** put the reference scan beside `room.glb` (SKILL.md "Viewer files").
  Without a scan file the viewer shows the RoomPlan boxes of `room.json` as the reference. Overlay is the quickest honest check of alignment.
- **Neighbor rooms:** modeling.md uses single-sided inward planes that cut away on their own. A solid
  has no single side. Build each neighbor wall as its own wall compound and list it in `walls` with
  `n` into the neighbor room. The cutaway then hides it whenever the camera is behind it.
- Walk returns to the dollhouse on pointer unlock or `pointerlockerror`. The viewer does this.

## 9. Pitfalls

modeling.md §9 holds. The CAD form of its items:

- Neighbor rooms need a saddle/threshold inside the wall thickness, or you see a black strip in every doorway.
- Outside corners (L-shaped rooms). Use per-end `ext` (0 where the probe point just past the end is inside the floor polygon), and paint slab end caps with the wall material (`paint`), or they show as white trim columns.
- Build shapes and materials inside `@model` functions or helpers they call, not at module import. A
  module-level `bd` call loads the kernel in the script.
- Furniture attached to a wall (built-ins, shelving with a back panel) must go in that wall's compound, or its back shows as a phantom wall when the cutaway hides the real one.
- Soffits and bulkheads: walls under a soffit report the lower height. Model the soffit as boxes following those walls (depth from photos, about 450 mm typical), stepping with wall jogs.
- A boolean result has no label, color or material. Set them after the last operation. A cut that
  removes everything returns an empty compound: test `result.solids()` before labeling.

## 10. Parallel build of big rooms

advanced-modeling.md "Parallel build" holds. In CAD, each area is one file `source/parts/<area>.py`
with one function `build(ctx) -> bd.Compound` (or a `@model`), and one top-level assembly calls every
area inside try/except and joins them. Write the shared BRIEF.md first
([BRIEF.example.md](../../scan-to-threejs/assets/BRIEF.example.md)): coordinates, the wall table of §2,
soffits, reference files, capture commands, rules (own file only, performance budget, photo comparisons,
stopping criterion, final report). Include the approved visual benchmark and the quality-first requirement in every worker brief. Split broad assignments further when needed to give individual items proper attention; do not cap a worker at a quick pass. Review the worker's actual renders and request further refinement when its objects remain schematic. Give each worker its own `CAP_SESSION` (agent-browser session) and `CAP_OUT`. A worker renders
its own area by exporting an assembly that calls only its area. Workers report shared-file problems (door handles, wall jogs) back instead of editing the shell; you fix those and integrate. After integrating: look for duplicate objects between parts (grep labels across part files), then tune lighting on the whole room: neutral hemisphere ground color (a warm one tints the ceiling), per-room exposure, and bloom with a high threshold (~4.5, scene-linear) so only HDR emissives (neon ×6, softbox faces ≈5) glow; lit walls must stay under it. The CAD fields are in materials-lights.md §8 and §9.

## 11. Multiple rooms and whole house

advanced-modeling.md "Multiple rooms" and [house-capture.md](../../scan-to-threejs/references/house-capture.md)
"Whole-house import" hold. Use `house_to_rooms.py` placements. Build each room in its own room frame and
its own folder. For one house model, place each room compound with its `roomToHouse` matrix. That
matrix is meters, +Y up, column-major. Cad is millimeters, +Z up, and `bd.Location` does not take a 4x4.
Convert it with `cad_pt` of §1:

```python
def house_loc(m):        # roomToHouse, 16 numbers -> cad Location (rigid matrix)
    col = lambda c: (m[4 * c], m[4 * c + 1], m[4 * c + 2])
    unit = lambda v: tuple(a / 1000 for a in cad_pt(v))        # room direction -> cad direction
    # cad +X is room +X (column 0), cad +Z is room +Y (column 1)
    return bd.Plane(origin=cad_pt(col(3)), x_dir=unit(col(0)), z_dir=unit(col(1))).location

room_in_house = room.moved(house_loc(m))
```

Apply `roomToHouse` when assembling modeled rooms, their lights, reference layers and camera positions/directions. In the settings, apply the matrix itself (meters, +Y up) to the room's lights, cameras, walls and reference. With separate GLBs, align each room to its neighbor through the shared doorway (same opening, matching jamb positions) before modeling. Several scans of the same room from one session start usually land in nearly the same frame: compare their desk/table centers, and borrow furniture boxes RoomPlan found in one scan but not another.

## 12. HD pass (per-item detail)

advanced-modeling.md "HD pass" holds as written. Once layout is right, "looks like a 90s video game" is fixed per object, not globally: one worker per object group, each owning `source/items/<item>.py` (files starting with `_` are shared helpers; export an assembly that calls only that item, or leaves it out, for isolated/AB renders), removing the object's old block from its part file with a one-line pointer comment. In CAD one item file returns a labeled compound. What moved the needle: real product dimensions (look them up), custom geometry (revolve, extrude with fillet or chamfer, sweep along photo-traced splines), rectified photo crops for every label/graphic/screen (PIL perspective transform), CC0 PBR maps (fetch_textures.py), photo comparisons until the significant discrepancies are resolved. Photo crops follow materials-lights.md §5. Use primitives as construction components, not as substitutes for the final shape. Match recognizable toys and clutter individually when references permit; repeated generic toy cars or colored blocks are not equivalent to the photographed objects.

## 13. Physics tags

advanced-modeling.md "Physics tagging" holds. CAD parts carry no `userData`. Write the tags in
`scene-settings.json` as `physics`: a map from part label to `{type: "dynamic", mass, shape?, surface?}`,
`{type: "static"}` or `{type: "none"}`. Keep every throwable a separate labeled part.

## 14. Performance

advanced-modeling.md "performance budget" and "Interactive viewer performance" hold. The model's share:

- Build repeated parts once and place copies (`part.moved(loc)`).
- **Forward-light count dominates.** Every light is evaluated on every lit pixel and HD physical materials make each one expensive, superlinearly (1 light ≈ 7 ms, 5 ≈ 15, 10 ≈ 40, 21 ≈ 84 ms). Budget ≈ 8–9 lights per room: the shadowed key lights + a few item lights; drop small "glow" point lights (emissive + bloom carry them). A/B the removed lights against photos — they rarely matter. Keep the full rig in the source so it can be restored.
- Transmission and alpha: the CAD form of advanced-modeling.md "transmission is expensive" is in
  materials-lights.md §11.
- Clearcoat roughness < 0.05 under strong lights overflows half floats → black frames; anisotropy without tangents → NaNs. Check the comparison image for black or NaN pixels before keeping it.
- The viewer merges static meshes by material: `optimize()` in `demos/cad-glb/index.ts` calls the
  runtime's `batchStatic`, kept apart per wall compound and ceiling part so the cutaway still works.
  `?nobatch` turns it off for an A/B comparison. The viewer also redraws only on change and scales
  resolution. Keep wall-mounted parts inside their wall compound so the merge keeps them with the wall.

## 15. API names

Probed against `cad-0.11.22` (`wheels/cad/mop-v0.11.22-6`) with build123d from the SANDBOX venv,
2026-12-10. Each name built a valid solid or returned the stated value.

| Name | Status |
|---|---|
| `bd.Box`, `bd.Cylinder`, `bd.Sphere`, `bd.Cone` | probed-true |
| `bd.Pos`, `bd.Rot`, `bd.Location((x, y, z), (rx, ry, rz))` | probed-true |
| `bd.Plane(origin, x_dir=u, z_dir=n)` (local Y = up), `.location`, `shape.moved(loc)` | probed-true |
| `shape.moved(loc)` copies share geometry | probed-true |
| boolean `-`, `bd.Plane.XZ * sketch`, `bd.Rectangle + bd.Circle`, `bd.extrude(..., both=True)` | probed-true |
| `bd.Polyline(..., close=True)`, `bd.make_face`, `path @ t`, `path % t` | probed-true |
| `bd.sweep(face, path=..., transition=bd.Transition.RIGHT)`, open and closed path | probed-true |
| `bd.Line`, `bd.RadiusArc`, `bd.ThreePointArc`, `bd.Wire([...])` | probed-true |
| `bd.revolve(face, axis=bd.Axis.Z)`, `bd.Spline` profile | probed-true |
| `bd.offset(solid, amount, openings=face)` | probed-true |
| `bd.offset(bd.Wire([spline]), amount)` band extruded | probed-true |
| `bd.Face.make_surface_from_curves`, `bd.thicken(face, amount)` | probed-true |
| thin `bd.Rectangle` swept along `bd.Spline` | probed: invalid solid, not used |
| `bd.fillet(edges, radius)`, `bd.chamfer(edges, length)` | probed-true |
| `.edges().filter_by(bd.Axis.Z)`, `.edges().group_by(bd.Axis.Z)[-1]` | probed-true |
| `bd.scale(shape, by=(sx, sy, sz))` | probed-true |
| `bd.loft([...])`, `bd.Plane.XY.offset(z)` | probed-true |
| `bd.Spline(*pts, periodic=True)` | probed-true |
| `bd.Polygon`, `bd.mirror(shape, about=bd.Plane.YZ)` | probed-true |
| `bd.Compound(children=[...], label=...)` | probed-true |
| `from cad.build123d import paint`, `from cad.build123d import memo`, `from cad import model` | probed-true |
| GLB node per labeled compound child (cutaway hides a wall compound) | not-probed |
| `bd.Location` from a 4x4 house matrix | probed: TypeError, not used |
| `house_loc(m)` of §11 (`bd.Plane(origin, x_dir, z_dir).location`) | probed-true: 4 points, 2 matrices, error < 1e-6 mm |
| `cad model interference "$ID" --json --fit A B --min-volume V` (§16) | probed-true 2026-12-11 in the run image on a real scan-room build with moved sub-assemblies: a box planted 30 mm into a wall slab inside its wall assembly found, a box touching the slab not found, a wall-hung part pushed into its slab found, `--fit A A` on one object's assembly accepts every join inside it (so it hides buried parts and is not used), a fit on a wall group hides the planted box. A few seconds |

## 16. Overlap check

Two labelled parts that share volume hide each other: a part pushed into a wall slab, or turned across a
neighbor, can block what a photo shows behind it. A build that runs does not find this. Before delivery,
run the cad interference check on the built document (cad skill `references/inspection-and-validation.md`,
"Interference"). It places every part where the document places it, so parts inside moved sub-assemblies
are compared in room coordinates. It skips pairs whose boxes are apart and measures the rest on the solids.

```sh
cad model interference "$ID" --json --min-volume 1000 \
  --fit "<root>/<wall-a>/<slab-a>" "<root>/<wall-b>/<slab-b>" \
  --fit "<root>/<object>/<part-a>" "<root>/<object>/<part-b>"
```

`--min-volume 1000` treats a shared volume of 1 cm³ or less as none. Contact is no overlap. The JSON lists
each overlap in `measurements.overlaps` (`between`: the two label paths, `volume_mm3`) and each named fit
apart in `measurements.fits`. The exit code is 1 while any overlap remains.

The check is a finding tool. It shows where shapes share volume. It does not say which shape is wrong.

Pairs meant to overlap are named as fits, never inferred. A fit is one pair of two different parts:

- Copy each path from `between`. Name the two parts, not an assembly that holds them.
- Never name one assembly against itself (`--fit A A`), a wall group, the room root, or any group that holds
  several parts. Such a fit hides every buried part inside it.
- Do not use `*` in a fit. A glob can match more parts than you meant.

A fit needs one of these physical reasons, and no other:

1. Wall slabs that run past each other at a corner (§2).
2. Baseboard, crown and other trim runs that meet in a corner.
3. A recessed fixture in its ceiling or wall cut.
4. A mounted join inside one object: one part seated in a part of the same object that it is fixed to
   (a base, flange, socket, hinge or bracket). A part pushed into a wall slab or into another object is
   never reason 4. A join deeper than its fixing needs is a fault, so `volume_mm3` is checked.

In `source/notes.md`, list each fit with its reason number and its `volume_mm3`. A pair with none of these
reasons is not a fit.

An overlap that is not a fit is a finding. Do not move a measured object merely to clear an overlap.
Resolve it with the photos and the scan (Overlay, orthographic renders), and fix the shape or place they
show wrong; a new place follows §5. RoomPlan boxes are bounds, not finished furniture. Record uncertainty rather than inventing measurements. When the photos and the
scan do not decide, keep the overlap and report it in `source/notes.md` and in the delivery claim.

Then look at each listed part in the matched-camera render of the photos that show it (SKILL.md
"Delivery").
