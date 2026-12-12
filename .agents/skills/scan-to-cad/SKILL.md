---
name: scan-to-cad
description: Rebuild editable rooms as CAD (build123d + cad) from 3D Model Anything iPhone exports, RoomPlan JSON, or GLB/glTF scans. Same scope as scan-to-threejs: scan-based reconstruction and photo-guided refinement of modeled spaces. Output is a GLB with PBR materials plus scene-settings.json.
---

# Scan to CAD

Use captured geometry as measurement evidence and posed photos as visual evidence. Build editable geometry, then compare it against those inputs. Conversion produces a measured baseline; detailed reconstruction requires modeling and visual review.

This skill is [scan-to-threejs](../scan-to-threejs/SKILL.md) with one change: geometry is written in build123d with the `cad` tool instead of Three.js. Every input, helper, check and quality bar of that skill holds here. Its vocabulary-neutral files are used from their place, by the links below. The CAD form of each Three.js call is in [modeling-cad.md](references/modeling-cad.md). Materials, textures, lights and render settings are in [materials-lights.md](references/materials-lights.md).

Read the CAD grammar first: `/opt/text-to-cad/skills/cad/SKILL.md` (build123d, `@model`, `cad run`, `cad model export`, labels, materials) and its `references/build123d-modeling.md`. Its `references/techniques/README.md` is a table of working examples: cushions, pillows, hanging cloth, rugs, wood grain, window joinery, mesh, screens, shades, lettering, plants, figures. Before you model such an object, read the one file of its row and reuse its functions with your own measured sizes and colors.

## Inputs and coordinates

Read [house-capture.md](../scan-to-threejs/references/house-capture.md) for iPhone exports. The app's display name is 3D Model Anything; existing `house-capture/*` format identifiers and file layouts remain unchanged.

- For `house.json`, use [house_to_rooms.py](../scan-to-threejs/scripts/house_to_rooms.py) to select active scans and resolve placement (its tests: [test_house_import.py](../scan-to-threejs/scripts/test_house_import.py)). Separate sessions do not necessarily share a world frame.
- For a session or shared-room bundle containing `manifest.json`, use [bundle_to_room.py](../scan-to-threejs/scripts/bundle_to_room.py) and [bundle_plan.py](../scan-to-threejs/scripts/bundle_plan.py). Preserve original room indices; a single-room export need not use index zero.
- For GLB/glTF, use [measure_scan.mjs](../scan-to-threejs/scripts/measure_scan.mjs). Preserve original files and texture coordinates.
- Raw RoomPlan JSON supplies walls/openings and object bounds; it does not imply that photos or depth are present.
- Depth-enabled bundles and saved LiDAR meshes: [reconstruct_bundle.py](../scan-to-threejs/scripts/reconstruct_bundle.py) builds the colored reference scan. [mesh_probe.py](../scan-to-threejs/scripts/mesh_probe.py) measures it inside a box. [photos_for.py](../scan-to-threejs/scripts/photos_for.py) lists the best photos of a point. [lights_from_photos.py](../scan-to-threejs/scripts/lights_from_photos.py) finds ceiling fixtures.

Record room count, photo count, scan units and what each photo shows. Use meters, +Y up and floor zero. This holds for every file the viewer reads. Retain session-to-room and room-to-house transforms. Apply the same transformations to geometry, photo poses, lights and reference layers. Never infer session alignment from matching room names.

The `cad` tool works in millimeters with +Z up. Build in cad units. The exported GLB root carries the rotation to +Y up and the scale to meters, so `room.glb` arrives in room coordinates. A cad point (x, y, z) mm is (x/1000, z/1000, -y/1000) m in the GLB. Write `scene-settings.json` in GLB coordinates; do not convert again. modeling-cad.md §1 has the conversion.

## Project setup

Read [project-layout.md](../scan-to-threejs/references/project-layout.md) for the companion viewer and commands. Its public office is an optional worked example, not the dimensions or quality requirement for another person's room. The CAD side has the same three layers in Python:

| Folder | Content |
|---|---|
| `packages/room_runtime_cad/` | the toolbox: `helpers.py` (box, cushion, lathe, sweep, tube, pillow, place, group), `walls.py`, `materials.py` (texture sets, `pbr`, `canvas_tex`), `canvas.py`. Same names and argument order as `packages/room-runtime`, in snake_case. Its README lists every function. Import it instead of writing these again |
| `demos/office_v4_cad/`, on `demos/office_latest_cad/` and `demos/office_v2_cad/` | the same public office built with that toolbox: `index.py` (assembly, lights, scene-settings.json), `shell.py`, `parts/`, `items/`. Use it for structure and technique: how a chair, a plant, a cable or a drawn label is made |
| `demos/office_v2_cad/LIMITS.md` | what a CAD GLB cannot hold, and what to do instead |

Run with `PYTHONPATH` set to the project root. Arguments of the toolbox are meters, +Y up; the shapes it returns are in the `cad` frame.

In an existing project, adapt to its conventions rather than copying over its application.

Keep new personal captures and generated comparisons ignored by Git. The public demo explicitly includes selected office model assets; that is not permission to publish other captures. Set `S` to the sibling skill's actual `scripts` directory (`../scan-to-threejs/scripts`) and run helper commands from the target project.

CAD runtime:

- `cad` is on the path. `cad run` needs no display server.
- The first `cad run` in a fresh container loads the CAD kernel (about 28 s). Later runs of an unchanged file take under a second. Start the server once with `cad server start` in the background, and stop it when done.
- Split the room into small files: shell, each area, each item, joined by one top-level assembly. modeling-cad.md §10 and §12 give the layout. A long single script is slow to fix.
- Put the measured numbers in one module-level table in millimeters.
- Build repeated parts once and place copies.

## Measure, model, compare

Establish the floor, wall planes, openings, ceiling steps and object dimensions before adding detail. Use orthographic scan renders ([cap.sh](../scan-to-threejs/scripts/cap.sh), [ortho.py](../scan-to-threejs/scripts/ortho.py)) and multiple photos to resolve ambiguous shapes. Record uncertainty rather than inventing measurements. Every wall opening needs an `id` (short word, unique within its wall); see modeling-cad.md §2.

Read [modeling.md](../scan-to-threejs/references/modeling.md) for geometry, materials and wall cutaways; read [advanced-modeling.md](../scan-to-threejs/references/advanced-modeling.md) for detailed modeling and performance. They are the method. Write their geometry with [modeling-cad.md](references/modeling-cad.md), and their materials, textures and lights with [materials-lights.md](references/materials-lights.md). Match the user's requested fidelity. For a detailed reconstruction, compare silhouettes, construction, material scale, surface graphics and lighting at the intended viewing distance. RoomPlan boxes are bounds, not finished furniture. Use the full build123d vocabulary the shape needs: sweeps, revolves, lofts, fillets, chamfers, offsets and booleans.

Ceiling fixtures: when [lights_from_photos.py](../scan-to-threejs/scripts/lights_from_photos.py) reports a fixture, its position is the default position of that fixture part and of its lights. Put them elsewhere only for a measured reason (a scan or matched-photo measurement that disagrees), and write that reason with the measurement in `source/notes.md`. materials-lights.md §8 has the rule.

Prepare photos in the converted room's array order with [prepare_photos.py](../scan-to-threejs/scripts/prepare_photos.py). Preserve the camera pose and intrinsics; see the format reference for sensor orientation. Use the matched-camera tools ([cmp.sh](../scan-to-threejs/scripts/cmp.sh), [cmp_photo.sh](../scan-to-threejs/scripts/cmp_photo.sh), [capture_env.sh](../scan-to-threejs/scripts/capture_env.sh)) on the viewer room `cad-glb` (see "Viewer files"):

```sh
CAP_URL=http://localhost:5188 "$S/cmp.sh" plan 'room=cad-glb&view=top&ppm=110'
PHOTO_DIR=data/web-assets/cad-glb/photos CAP_URL=http://localhost:5188 "$S/cmp_photo.sh" cad-glb 0 13 26
```

These tools capture and stitch comparisons; they do not evaluate similarity. Inspect the results, identify concrete discrepancies, fix the largest, and repeat. Concrete discrepancies include shape, position, size, color, texture scale, brightness and shadows. Do not crop by non-black pixels: empty scan regions are evidence and cropping changes framing. Set `CAP_PYTHON` if Pillow is installed in another Python environment.

Preserve visual quality while optimizing: favor reused parts, merged static meshes and idle rendering. Compare before/after full-quality images. Independently verify functionality and appearance; a build passing does not establish visual accuracy.

## Viewer files

The viewer room `cad-glb` reads one folder: `data/web-assets/cad-glb/` of the project (served at `/cad-glb/`). Start the viewer once from the project root in the background (`npm run dev`, port 5188) and stop it when done. After every export, copy there:

| File | Content |
|---|---|
| `room.glb` | `cad model export "$ID" room.glb`, textures embedded |
| `scene-settings.json` | the fields below |
| `photos/NNNN.jpg` | `prepare_photos.py <bundle> <room JSON> data/web-assets/cad-glb/photos` (new folder). Photo N is the Nth entry of the room JSON `photos` |
| `reference.glb` | the reference scan for Scan and Overlay: `reconstruct_bundle.py` output (room coordinates) or the GLB/glTF scan (its own frame, moved by `reference` below, modeling-cad.md §1) |
| `reference.ply` | instead of `reference.glb`: a v2 bundle's `mesh/room-N.ply` (house-capture.md "Legacy mesh + depth"), drawn colored by `class` |
| `room.json` | the converted room JSON, for the overhead plan layout (with `rooms` for a house). Without a scan file it is also the reference: the viewer draws its RoomPlan wall and object boxes (`referenceKind` "layout") |

`scene-settings.json` is version 1, meters, +Y up, right-handed. The rules are `CONTRACT/ref/scene_settings.py`; a file that breaks one is rejected whole. The field names, with the `BuiltRoom` field (`packages/room-runtime/types.ts`) each replaces:

| Field | Replaces | Section |
|---|---|---|
| `version` (1), `units` ("metre"), `up` ("+Y"), `handedness` ("right") | | required |
| `lights` | `lights` | materials-lights.md §8 |
| `renderer` {`toneMapping`, `toneMappingExposure`, `outputColorSpace`, `background`, `shadowMap` {`enabled`, `type`, `autoUpdate`, `renderOnce`}} | `render.toneMapping`, `exposure`, `render.shadowType` | materials-lights.md §9 |
| `environment` {`recipe`, `center`, `intensity`, `size`, `bounces`, `neutral`, `neutralSaturationAbove`} | `environment.center`, `environment.intensity`, `render.envSize`, `render.envBounces`, `render.envNeutral` | materials-lights.md §9 |
| `mirrors` [{`kind`: "plane" or "environment", ...}] | `environment.mirror`, `environment.mirrorAt` | materials-lights.md §9 |
| `postprocessing.ao` {`radius`, `distanceExponent`, `thickness`, `scale`, `samples`, `intensity`, `halfRes`, `denoise`} | `render.ao` | materials-lights.md §9 |
| `postprocessing.bloom` {`strength`, `radius`, `threshold`}, `postprocessing.bloomResolutionScale` | `bloom` | materials-lights.md §9 |
| `shadows` {part label: [cast, receive]} | per-mesh shadow flags | materials-lights.md §9 |
| `cameras` {`orbit`, `target`, `viewerFov`, `near`, `walk`, `walkLook`, `photos`} | `camera`, `photos` | below, modeling-cad.md §8 |
| `walls` [{`part`, `origin`, `u`, `n`, `length`}], `ceiling` [labels], `wallTop` | `walls`, `ceiling`, `wallTop` (cutaway) | modeling-cad.md §8 |
| `walk.floor` {`origin`, `du`, `dv`, `cols`, `rows`, `cells`} | `walkable()` | modeling-cad.md §8 |
| `physics` {part label: tag} | `userData.physics` | modeling-cad.md §13 |
| `reference` {`offset` [x, y, z], `rotY`}, or `false` | the scan placement (`SCAN_OFFSET`, azimuth rotation); `false` = no reference on purpose | modeling-cad.md §1 |
| `models` [{`name`, `url`, `position`, `rotY`, `scale`, `shadows`}] | a loaded GLB model | a GLB made elsewhere, with its own textures. A CAD document cannot hold a mesh, so the viewer places it: put the file beside `room.glb`, `url` `/cad-glb/<file>`, meters, `rotY` radians about +Y. `shadows` false: it neither casts nor receives. Only for a file you were given; build everything else |
| `additive` [material names] | `AdditiveBlending` | GLB cannot hold it: name the materials that only add light, such as the glow around neon |
| `materialOverrides`, `objectOverrides` | | optional |

`cameras.photos`: one entry per photo, in room JSON order, `{"url": "/cad-glb/photos/NNNN.jpg", "position", "forward", "up", "fovY", "aspect"}`, the fields copied from the room JSON (`PhotoPose`).

## Delivery

Write into the run folder: `room.glb`, `scene-settings.json`, and `source/` (every build123d script and every texture PNG you wrote). Use `"reference": false` when reference assets are intentionally absent. Then leave out the scan file; Scan and Overlay are off. Preserve optional photo poses for comparison tooling. Check the exported GLB (part count, bounds against the measured room size, floor at zero, textured materials carrying images), the settings fields against the rules, the relevant viewer modes (Rebuilt, Scan, Overlay, Layout, cutaway, walk) and browser errors. Include matched-camera evidence and explain which details are measured, modeled or approximate. House assembly uses validated placements, not a hard-coded example floor plan.

Before delivering, verify in this order:

1. Run `cad model interference "$ID" --json --min-volume 1000` with a `--fit` for each part pair meant to overlap ([modeling-cad.md §16](references/modeling-cad.md)). It finds overlaps; it does not decide which shape is wrong. A fit names two different parts by the exact label paths the result prints and needs one of the physical reasons of modeling-cad.md §16. Never name an assembly against itself, a wall group or the room root. Do not move a measured object merely to clear an overlap. Resolve the overlap with the photos and the scan (Overlay, orthographic renders), and fix the shape or place they show wrong; a new place follows modeling-cad.md §5. RoomPlan boxes are bounds, not finished furniture. Record uncertainty rather than inventing measurements.
2. Render the photo cameras with `cmp_photo.sh` after the last export. For each object you report as built, open a render of a photo that shows it. Compare it with the photo at the viewing distance: position, size, facing, silhouette, construction, material scale, surface graphics and lighting. Fix the largest discrepancy and render again.
3. Write the delivery claim from those renders, not from the code. An object that the code places but the render does not show is not built. Report it as hidden, with the part that hides it.

## Pitfalls

- A boolean or fuse returns a shape with no label or material. Set label and material after the last operation.
- The exported color factor is the material's own `pbr` color. A color set on the part after the material wins over it.
- Two children of one parent with the same label stop the build. Opening ids keep sibling labels apart.
- UVs are meters on planar faces with `normalize_uvs = False` (modeling.md §6): one repeat gives the same tiles per meter on every planar face. A cylinder wraps once around, so set its repeat from its circumference. Check it on the largest face first.
- A material without textures is exported as plain color. Do not expect a texture the script did not attach.
- Do not trust a build that ran. Open the comparison images before saying a surface is right.
- A part pushed into a wall or across a neighbor builds without error and can hide other parts. The overlap check of "Delivery" finds it, also inside a moved wall assembly (probed on a real scan-room build, modeling-cad.md §15). A finding is not a reason to move a measured object (modeling-cad.md §16).
