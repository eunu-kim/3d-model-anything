---
name: scan-to-cad
description: Rebuild a room from a 3D Model Anything iPhone export (bundle, RoomPlan JSON, posed photos) as CAD geometry with textured PBR materials and lights. Output is a GLB plus scene-settings.json, compared to the photos with the matched-camera tools.
---

# Scan to CAD

Use captured geometry as measurement evidence and posed photos as visual evidence. Build the room in build123d with the `cad` tool, give every surface a material (color, roughness, textures), place lights, then compare against the photos and fix the largest difference. The finished room is judged by how it looks next to the photos at the photo camera, not by a passing build.

Read the CAD grammar first: `/opt/text-to-cad/skills/cad/SKILL.md` (build123d, `@model`, `cad run`, `cad model export`, labels, materials). This skill adds only the room-specific order of work. Vocabulary-neutral helpers live in the sibling skill and are used by path, never copied:

| Need | File |
|---|---|
| Bundle and photo format | [house-capture.md](../scan-to-threejs/references/house-capture.md) |
| Bundle to room measurements | [bundle_to_room.py](../scan-to-threejs/scripts/bundle_to_room.py), [bundle_plan.py](../scan-to-threejs/scripts/bundle_plan.py) |
| Photos in room array order | [prepare_photos.py](../scan-to-threejs/scripts/prepare_photos.py) |
| Scan GLB measurements | [measure_scan.mjs](../scan-to-threejs/scripts/measure_scan.mjs) |
| Matched-camera captures | [cap.sh](../scan-to-threejs/scripts/cap.sh), [cmp.sh](../scan-to-threejs/scripts/cmp.sh), [cmp_photo.sh](../scan-to-threejs/scripts/cmp_photo.sh), [capture_env.sh](../scan-to-threejs/scripts/capture_env.sh) |
| Materials, textures, lights | [materials-lights.md](references/materials-lights.md) |

Do not read the Three.js modeling references of the sibling skill. They describe another vocabulary.

## Frames and units

- Meters, +Y up, floor at zero in every file this skill writes for the viewer.
- The `cad` tool works in millimeters with +Z up. Build in cad units. The exported GLB root already carries the rotation to +Y up and the scale to meters, so `room.glb` arrives in room coordinates. A cad point (x, y, z) mm appears in the GLB as (x/1000, z/1000, -y/1000) m.
- Write scene-settings.json in GLB coordinates (meters, +Y up). Do not convert again.
- Keep one transform from scan frame to room frame. Apply it to geometry, photo poses and lights alike. Never infer alignment between sessions from room names.

## Runtime

- The `cad` tool is on the path. No display server is needed: `cad run` works without Xvfb.
- The first `cad run` in a fresh container loads the CAD kernel and takes about 28 s. Later runs of the same file take under a second when nothing changed. Plan for one cold start, not one per script.
- Start the server once with `cad server start` in the background, and stop it when done. Stopping the server does not stop the container.
- Keep each script small. A long single script is slow to fix. Split the shell and each object into separate `@model` functions or files and join them in one top-level assembly.
- Memory is capped. Build repeated parts once and place copies. Avoid very fine fillets and booleans on many small parts.

## Order of work

1. **Read the bundle.** Use the helpers in the table. Record room count, photo count, scan units and what each photo shows. Keep original room indices.
2. **Dimensions.** Establish the floor, wall planes, openings, ceiling levels and steps, and object footprints before any detail. Use scan measurements and several photos. Write uncertain values down as uncertain instead of inventing them. Put the numbers in one module-level table in the source, in millimeters.
3. **Shell in CAD.** Build floor, walls, ceiling, openings, casings, baseboards, mouldings and level changes as labeled parts. Cut openings through walls with booleans, not paint. Overlap wall ends at corners so no gap shows. Give every part a stable label: the label is the part's identity in the GLB. Label each wall opening and its casing `opening-<id>` and `casing-<id>`, with a short word `<id>` unique within its wall.
4. **Objects in CAD.** Build fixed and loose objects as separate labeled parts at their measured footprints and heights. Scan boxes are bounds, not finished shapes: model the real silhouette from photos. Give thin things real thickness.
5. **Texture PNGs.** Draw pattern, normal and roughness images with Pillow and numpy, and crop picture images from bundle photos. Attach each to its material as described in [materials-lights.md](references/materials-lights.md). Write the PNG files into `source/` next to the scripts, and attach them to the material as data URIs.
6. **Lights.** Write `scene-settings.json` with renderer, environment and lights at the real fixture positions. Format and rules are in [materials-lights.md](references/materials-lights.md).
7. **Photo comparison.** Photo poses come from the converted room JSON's `photos` array (`bundle_to_room.py`), already in room coordinates: apply the same scan-to-room transform as for geometry. The viewer serves `cad-glb` from the project in `/work/source` (layout: [project-layout.md](../scan-to-threejs/references/project-layout.md)). Its room module reads everything from `/work/source/data/web-assets/cad-glb/`:
   - `room.glb` and `scene-settings.json`: copy both there from `/work` after every export.
   - `photos/NNNN.jpg`: write the upright JPEGs there directly, `prepare_photos.py <bundle> <room JSON> /work/source/data/web-assets/cad-glb/photos` (the folder must not exist yet). Photo N is the Nth entry of the room JSON `photos`.
   - `cameras.photos` in `scene-settings.json`: one entry per photo, in that order, `{"url": "/cad-glb/photos/NNNN.jpg", "position", "forward", "up", "fovY", "aspect"}`, the fields copied from the room JSON (the `PhotoPose` type in `packages/room-runtime/types.ts`).

   Start the viewer once from `/work/source` in the background: `npm run dev` (port 5188), and stop it when done. The room id is `cad-glb`. Then run the matched-camera tools from `/work/source`, with `PHOTO_DIR` set to the photos folder above:

```sh
PHOTO_DIR=/work/source/data/web-assets/cad-glb/photos CAP_URL=http://localhost:5188 "$S/cmp_photo.sh" cad-glb 0 3 7
```

   `S` is the sibling skill's `scripts` directory. Results are written to `data/captures/` of the project (`ph-cad-glb-N-cmp.jpg`). These tools capture and stitch images; they do not judge similarity. Look at each result. Do not crop by black pixels: empty regions are evidence and cropping changes framing.
8. **Fix.** List concrete differences: position, size, color, texture scale, brightness, shadows. Fix the largest one, rebuild, compare again. Repeat until the largest remaining difference is small or the budget is spent. Say which details are measured, modeled or approximate.
9. **Outputs.** Write into the run folder:
   - `room.glb` (`cad model export "$ID" room.glb`, textures embedded)
   - `scene-settings.json` (version 1, follows the field rules in section 8 of [materials-lights.md](references/materials-lights.md); a file that breaks one is rejected whole)
   - `source/` (every build123d script and every texture PNG you wrote)

   Check the exported GLB: part count, bounds against the measured room size, floor at zero, and that textured materials carry images.

## Pitfalls

- A boolean or fuse returns a shape with no label or material. Set label and material after the last operation.
- The exported color factor is the material's own `pbr` color. A color set on the part after the material wins over it.
- Texture UV scale follows the face, so set repeat per material and check it on the largest face first.
- A material without textures is exported as plain color. Do not expect a texture the script did not attach.
- Do not trust a build that ran. Open the comparison images before saying a surface is right.
