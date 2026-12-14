---
name: scan-to-cad
description: Rebuild editable CAD rooms (build123d + cad) from 3D Model Anything iPhone exports, RoomPlan JSON, or GLB/glTF scans. Use for scan-based reconstruction and photo-guided refinement of modeled spaces. Output is a GLB plus scene-settings.json.
---

# Scan to CAD

Use captured geometry as measurement evidence and posed photos as visual evidence. Build editable geometry, then compare it against those inputs. Conversion produces a measured baseline; detailed reconstruction requires modeling and visual review.

Geometry is written in Python with build123d and the `cad` tool. The CAD grammar is `/opt/text-to-cad/skills/cad/SKILL.md`. The scripts and the capture format are those of [scan-to-threejs](../scan-to-threejs/SKILL.md), used from their place.

## Inputs and coordinates

Read [house-capture.md](../scan-to-threejs/references/house-capture.md) for iPhone exports. The app's display name is 3D Model Anything; existing `house-capture/*` format identifiers and file layouts remain unchanged.

- For `house.json`, use `../scan-to-threejs/scripts/house_to_rooms.py` to select active scans and resolve placement. Separate sessions do not necessarily share a world frame.
- For a session or shared-room bundle containing `manifest.json`, use `../scan-to-threejs/scripts/bundle_to_room.py`. Preserve original room indices; a single-room export need not use index zero.
- For GLB/glTF, use `../scan-to-threejs/scripts/measure_scan.mjs`. Preserve original files and texture coordinates.
- Raw RoomPlan JSON supplies walls/openings and object bounds; it does not imply that photos or depth are present.

Use meters, +Y up and floor zero. Retain session-to-room and room-to-house transforms. Apply the same transformations to geometry, photo poses, lights and reference layers. Never infer session alignment from matching room names.

Toolbox arguments are in that frame. Raw build123d is millimeters, +Z up: see modeling.md §1.

## Project setup

Read [project-layout.md](references/project-layout.md) for the companion viewer and commands. Its public office is an optional worked example, not the dimensions or quality requirement for another person's room. In an existing project, adapt to its conventions rather than copying over its application.

Keep new personal captures and generated comparisons ignored by Git. The public demo explicitly includes selected office model assets; that is not permission to publish other captures. Set `S` to the scan-to-threejs skill's actual `scripts` directory and run helper commands from the target project.

## Measure, model, compare

Establish the floor, wall planes, openings, ceiling steps and object dimensions before adding detail. Use orthographic scan renders and multiple photos to resolve ambiguous shapes. Record uncertainty rather than inventing measurements. Every wall opening needs an `id` (short word, unique within its wall); see modeling.md.

Read [modeling.md](references/modeling.md) for geometry, materials and wall cutaways; read [advanced-modeling.md](references/advanced-modeling.md) for detailed modeling and performance. Match the user's requested fidelity. For a detailed reconstruction, compare silhouettes, construction, material scale, surface graphics and lighting at the intended viewing distance. RoomPlan boxes are bounds, not finished furniture. When the host gives you `adopt_scene`, read [refine-loop.md](references/refine-loop.md) after the first complete build.

Prepare photos in the converted room's array order with `prepare_photos.py`. Preserve the camera pose and intrinsics; see the format reference for sensor orientation. Use the matched-camera tools:

```sh
CAP_URL=http://localhost:5188 "$S/cmp.sh" plan 'room=cad-glb&view=top&ppm=110'
PHOTO_DIR=data/web-assets/cad-glb/photos CAP_URL=http://localhost:5188 "$S/cmp_photo.sh" cad-glb 0 13 26
```

These tools capture and stitch comparisons; they do not evaluate similarity. Inspect the results, identify concrete discrepancies, fix the largest, and repeat. Do not crop by non-black pixels: empty scan regions are evidence and cropping changes framing. Set `CAP_PYTHON` if Pillow is installed in another Python environment.

Preserve visual quality while optimizing: favor one part per material, reused shapes and idle rendering. Compare before/after full-quality images. Independently verify functionality and appearance; a build passing does not establish visual accuracy.

## Delivery

Write `room.glb`, `scene-settings.json` and `source/` (every script and texture you wrote) into the run folder; [scene-settings.md](references/scene-settings.md) lists the files and fields. Use `"reference": false` when reference assets are intentionally absent. Preserve optional photo poses for comparison tooling. Check the build (`cad run` of `index.py`), relevant viewer modes and browser errors. Include matched-camera evidence and explain which details are measured, modeled or approximate. House assembly uses validated placements, not a hard-coded example floor plan.
