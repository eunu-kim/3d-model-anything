# L5 Notes: Verdict on Every Skill Text Edit

## 1. Final Check Output

Command:
```sh
python mop-linemap/skilledits.py F:/Github/MoP/_runs/078-room-cad/reports/port_skill.py check
```

Exit code: `0`

Output:
```text
65 rows, 0 faults
```

Counts in `mop-linemap/maps/skill-edits.tsv`:
- `THREE`: 30
- `EXTRA`: 14
- `LOSS`: 3
- `BOTH`: 18
- Total: 65

## 2. Folder Comparison (Rule 4)

### Text differences not in `port_skill.py` `EDITS`
- **Against `HEAD:.agents/skills/scan-to-threejs`:** Applying the 65 replacements in `port_skill.py` to the 4 shared files in `HEAD:.agents/skills/scan-to-threejs` (`SKILL.md`, `references/project-layout.md`, `references/modeling.md`, `references/advanced-modeling.md`) reproduces `HEAD:.agents/skills/scan-to-cad` with **0 unlisted differences**.
- **Against `upstream/main:.agents/skills/scan-to-threejs` (`31b2dc9`):** Two additions were made on this branch directly to `.agents/skills/scan-to-threejs` (and carried into `.agents/skills/scan-to-cad` outside `port_skill.py`'s `EDITS` list):
  1. `SKILL.md` (line 29 in `scan-to-threejs`, line 33 in `scan-to-cad`): appended `"Every wall opening needs an \`id\` (short word, unique within its wall); see modeling.md."`
  2. `references/modeling.md` (lines 39–42 in `scan-to-threejs`, lines 44–46 in `scan-to-cad`): inserted the bullet `"- Every opening needs an \`id\`: required, a short word (\`[a-z0-9-]+\`, e.g. \`door\`, \`bay\`, \`left\`), unique within one wall. Parts are named from it (\`casing-<id>\`, \`window-<id>\`). ..."` (its second sentence was then altered by edit #25 in `port_skill.py`).
- **Untouched broken relative link in `scan-to-cad`:** `references/advanced-modeling.md:25` still says `see [house-capture.md](house-capture.md)`, which is identical to `scan-to-threejs` so not a text diff, but `house-capture.md` does not exist in `scan-to-cad/references/`.

### Files existing on one side only
- **Only in `.agents/skills/scan-to-cad` (1 file):**
  - `references/scene-settings.md` (61 lines — documents the `data/web-assets/cad-glb/` files, `scene-settings.json` v1 schema, lights, mirrors, `models`, `additive`, `materialOverrides`, and `objectOverrides`).
- **Only in `.agents/skills/scan-to-threejs` (18 files):**
  - `assets/BRIEF.example.md`
  - `references/house-capture.md`
  - `scripts/bundle_plan.py`
  - `scripts/bundle_to_room.py`
  - `scripts/cap.sh`
  - `scripts/capture_env.sh`
  - `scripts/cmp.sh`
  - `scripts/cmp_photo.sh`
  - `scripts/fetch_textures.py`
  - `scripts/house_to_rooms.py`
  - `scripts/lights_from_photos.py`
  - `scripts/measure_scan.mjs`
  - `scripts/mesh_probe.py`
  - `scripts/ortho.py`
  - `scripts/photos_for.py`
  - `scripts/prepare_photos.py`
  - `scripts/reconstruct_bundle.py`
  - `scripts/test_house_import.py`

## 3. `EXTRA`, `LOSS`, and `BOTH` Rows (35 total, build-impacting first)

### A. Changes what a model builds (geometry, alignment, materials, lighting, scene hierarchy)

| # | File | Kind | Exact extra / lost words & what a model does differently |
|---|---|---|---|
| 22 | `references/modeling.md` | `BOTH` | Lost: `"by the negative angle"`; Extra: `"by that angle (\`rotY\`, as printed)"` and `"Make free shapes with the toolbox too (\`outline\` + \`extrude\`, \`lathe\`, \`sweep\`, \`tube\`), so no axis is turned by hand. A shape drawn in raw build123d is in the CAD frame: place it with \`location(...)\` or \`place(...)\`, and check its bounds in the built room."` A model will put the printed wall azimuth directly into `reference.rotY` without negating it, prefer toolbox primitives over raw build123d for free shapes, and check built-room bounds after placing any raw build123d shape. |
| 50 | `references/modeling.md` | `BOTH` | Lost: `"Neighboring rooms use single-sided inward planes, so they cut away on their own."`; Extra: `"A neighboring room's wall is its own wall group listed in \`walls\` with \`n\` into that room, so it cuts away the same way."` A model building neighboring rooms will model each neighbor wall as its own wall group and register it in `scene-settings.json` `walls` with an inward normal `n`, instead of building single-sided inward planes that rely on backface culling. |
| 64 | `references/advanced-modeling.md` | `BOTH` | Lost: `"\`room.optimize()\`"` and `"also in play mode (without \`static:true\`, so dynamic bodies stay separate). Viewer may merge bodies too (\`static:true\`)."`; Extra: `"per wall group, so wall-mounted parts must be inside their wall group. Every part carries a full copy of its textures through a build: put the solids of one material into one part (\`Parts\`, or \`mesh(bd.Compound([solids]), material, name)\`)."` A model will nest wall-mounted parts inside their wall group for per-wall batching and combine all solids sharing a material into one `Compound` part to avoid duplicating embedded textures, while losing the guidance on play-mode merging and `static:true`. |
| 12 | `SKILL.md` | `BOTH` | Lost: `"batching, instancing"`; Extra: `"one part per material, reused shapes"`. A model optimizing a room will group solids by material into one CAD part and reuse Python shape objects instead of relying on runtime GPU mesh batching and instancing. |
| 61 | `references/advanced-modeling.md` | `BOTH` | Lost: `"batching, instancing"`; Extra: `"one part per material (\`Parts\`), reused shapes"`. A model optimizing runtime will collect solids of each material into `Parts` and reuse Python shape objects instead of using runtime GPU batching and instancing. |
| 57 | `references/advanced-modeling.md` | `EXTRA` | Extra: `", and build123d lofts, fillets and booleans"`. A model performing an HD detail pass will use build123d lofts, fillets, and booleans in addition to lathes, beveled extrusions, and tubes. |
| 52 | `references/modeling.md` | `BOTH` | Lost: `"Don't create materials at module import time (e.g. inside a top-level \`WALLS = ...map()\`): the texture preload hasn't happened yet and \`tex()\` throws. Assign materials inside \`build()\`."`; Extra: `"A boolean or fuse returns a shape with no label or material. Set both after the last operation (\`mesh(shape, material, name)\`)."` A model will feel free to create materials at module import time and will defer calling `mesh(shape, material, name)` until after the final boolean or fuse operation so labels and materials are not stripped. |
| 43 | `references/modeling.md` | `BOTH` | Lost: `"**Preload** every texture before creating materials (\`loadTextures()\`). Cloning textures whose image hasn't loaded spams \"Texture marked for update but no image data found\"."`; Extra: `"Make a material once and share it. Two materials with one name are two finishes in the file, and each stores its maps again."` A model will skip any texture preloading step and instead deduplicate and reuse material instances across parts so textures are not stored twice in the exported GLB. |
| 30 | `references/modeling.md` | `BOTH` | Lost: `"(split normals). Use a DoubleSide trim material: sweep winding isn't guaranteed and DoubleSide shades back faces correctly."`; Extra: `"The sweep is a closed solid, so it needs no DoubleSide material."` A model will not assign a DoubleSide trim material to swept moldings because it relies on the CAD sweep being a closed solid with valid outward faces. |
| 28 | `references/modeling.md` | `BOTH` | Lost: `"caps"` (from `{ closed, caps }`); Extra: `"It returns a solid: pass it to \`mesh(shape, material, name)\`."` A model cannot disable end caps via a `caps` flag on `sweep`, and will explicitly wrap the solid returned by `sweep` in `mesh(shape, material, name)`. |
| 32 | `references/modeling.md` | `LOSS` | Lost: `"\`frame(width, height, profile)\`"`. A model has no `frame(...)` helper to call for picture or mirror frames and must instead construct the rectangle path and invoke a closed `sweep` manually. |
| 63 | `references/advanced-modeling.md` | `BOTH` | Lost: `"\`transparent\`"`, `"\`depthWrite:false\`"`; Extra: `"no transmission"`. A model authoring transparent bottles, bins, or lids will only set low `opacity` without transmission and will not disable `depthWrite`, risking depth-sorting occlusion behind transparent surfaces. |
| 42 | `references/modeling.md` | `EXTRA` | Extra: `"\`fit=True\` on \`pbr\` covers each face once (label, screen, print)."` A model applying labels, screens, or prints will pass `fit=True` to `pbr(...)` to map the texture once per face instead of computing custom UVs or tiling repeats. |
| 41 | `references/modeling.md` | `EXTRA` | Extra: `"The sets in \`data/web-assets/textures/\` are used with \`textured(color, set, repeat)\`."` A model will look in `data/web-assets/textures/` for texture sets and apply them through `textured(color, set, repeat)` rather than only fetching and tinting CC0 maps manually. |
| 36 | `references/modeling.md` | `EXTRA` | Extra: `"(\`make_drape\` in \`demos/office_v2_cad/items/lounge.py\`; the cad skill's \`techniques/draped_cloth.py\`)"`. A model building a throw or blanket will read and follow `demos/office_v2_cad/items/lounge.py` (`make_drape`) and the cad skill's `techniques/draped_cloth.py` instead of writing a draped surface from scratch. |
| 51 | `references/modeling.md` | `BOTH` | Lost: `"and paint slab end caps with the wall material (\`paintSlabEnds\`), or they show as white trim columns."`; Extra: `"\`wall_parts\` keeps slab end caps in the wall material, so they do not show as white trim columns."` A model building outside corners will rely on `wall_parts` to color slab end caps automatically instead of explicitly calling a helper to repaint end caps. |
| 62 | `references/advanced-modeling.md` | `LOSS` | Lost: `"Tag \`userData.keep\` *before* \`addLight\` (the budget decides at that call; a tag set afterwards silently drops the light)."` and `"Keep \`?alllights\` for the full rig."` A model budgeting room lights will omit an `?alllights` full-rig override (and no longer worries about tag-before-add ordering since `keep=True` is passed directly to `ctx.add_light`). |
| 65 | `references/advanced-modeling.md` | `BOTH` | Lost: `"Floor/guard"`; Extra: `"The viewer guards"`. A model will rely on the viewer's global shader guard instead of actively flooring clearcoat roughness (>= 0.05) or adding its own NaN guard. |
| 55 | `references/advanced-modeling.md` | `BOTH` | Lost: `"register it in \`demos/index.ts\`, and the viewer/capture page pick it up (\`?room=<id>\`)"`; Extra: `"join them in one \`index.py\`, and the viewer/capture page show the result (\`?room=cad-glb\`)"`. A model building multiple rooms will merge every room's compound and settings into a single `index.py` viewed through `?room=cad-glb`, instead of registering separate rooms selectable via `?room=<id>`. |
| 31 | `references/modeling.md` | `EXTRA` | Extra: `"(\`ctx.on_wall\` in \`demos/office_v2_cad/parts/types.py\`)"`. A model will inspect or copy the demo-specific `ctx.on_wall` wrapper from `demos/office_v2_cad/parts/types.py` rather than only using `wall_location` from the shared toolbox. |
| 44 | `references/modeling.md` | `EXTRA` | Extra: `"Lights are entries of scene-settings.json \`lights\` (\`light()\` in \`demos/office_v2_cad/parts/types.py\`)."` A model will emit lights as entries in `scene-settings.json` and look up or copy `light()` from `demos/office_v2_cad/parts/types.py` instead of constructing Three.js lights directly. |
| 53 | `references/modeling.md` | `EXTRA` | Extra: `"(\`ctx.attach_to_wall\`)"`. A model attaching built-ins or shelving to a wall will use or implement a `ctx.attach_to_wall` helper method on its build context rather than simply inserting geometry into the wall's group. |
| 25 | `references/modeling.md` | `BOTH` | Lost: `"When the room opens, sibling names are checked once and every clash is listed in one error, with the wall, kind and u/v range of each opening; rename the ids it lists."`; Extra: `", and scene-settings.json finds parts by name."` A model will not expect an opening-time error listing clashing sibling opening ids with wall/kind/u/v ranges, and will treat opening part names as lookup keys for `scene-settings.json`. |

### B. Changes workflow, tooling, references, delivery packaging, or viewer/capture commands

| # | File | Kind | Exact extra / lost words & what a model does differently |
|---|---|---|---|
| 56 | `references/advanced-modeling.md` | `BOTH` | Lost: `"\`?items=a\`, \`?hideItems=a\`"`; Extra: `"\`OFFICE_ITEMS=a\`"` (and `build_modules`). A model doing per-item detail passes loses the `?hideItems=a` exclude toggle for whole-room A/B renders and must rebuild with `OFFICE_ITEMS=a` instead of switching items via URL queries. |
| 54 | `references/advanced-modeling.md` | `BOTH` | Lost: `"\`import.meta.glob\`"` and `"\`?parts=a,b\`"`; Extra: `"(\`build_modules\` in \`demos/office_v2_cad/index.py\`)"` and `"an environment variable (\`OFFICE_PARTS=a,b\`)"`. A model setting up parallel part builds will copy `build_modules` from `demos/office_v2_cad/index.py` and re-run builds with an environment variable (`OFFICE_PARTS=a,b`) instead of filtering parts live via the `?parts=a,b` viewer URL query. |
| 19 | `references/project-layout.md` | `BOTH` | Lost: `"The old room-specific source templates are not distributed: use the maintained runtime types"`; Extra: `"\`demos/office_v2_cad/LIMITS.md\` lists what a CAD GLB cannot hold."` A model will read `demos/office_v2_cad/LIMITS.md` and work around the GLB limitations documented there, instead of relying on maintained runtime type definitions or knowing old templates are omitted. |
| 13 | `SKILL.md` | `EXTRA` | Extra: `"and \`source/\` (every script and texture you wrote) into the run folder; [scene-settings.md](references/scene-settings.md) lists the files and fields."` A model delivering a room will create a `source/` subdirectory inside a run folder and copy every script and texture it wrote there in addition to exporting the room. |
| 16 | `references/project-layout.md` | `EXTRA` | Extra: `"\`index.py\` (assembly, lights, scene-settings.json), \`shell.py\`, \`parts/\`, \`items/\`. Examples: \`demos/office_v2_cad/\`, \`demos/office_latest_cad/\`, \`demos/office_v4_cad/\`."` and `"\`demos/cad-glb/\`: the viewer room that shows a built \`room.glb\`; it reads \`data/web-assets/cad-glb/\`."` A model will structure its Python room into those exact files/folders, inspect those three office CAD demos as templates, and copy outputs into `data/web-assets/cad-glb/` for the `cad-glb` viewer room. |
| 15 | `references/project-layout.md` | `EXTRA` | Extra: `"and drawn textures. Same names as \`packages/room-runtime/\` in snake_case, same argument order. Its README lists every function."` A model will read `packages/room_runtime_cad/README.md` for the function list, look there for drawn-texture helpers, and assume every helper mirrors `packages/room-runtime/` in snake_case with the same argument order. |
| 4 | `SKILL.md` | `EXTRA` | Extra: `"Geometry is written in Python with build123d and the \`cad\` tool. The CAD grammar is \`/opt/text-to-cad/skills/cad/SKILL.md\`. The scripts and the capture format are those of [scan-to-threejs](../scan-to-threejs/SKILL.md), used from their place."` A model reading this will try to open `/opt/text-to-cad/skills/cad/SKILL.md` for CAD grammar rules and invoke scripts directly from `../scan-to-threejs/` rather than looking for local scripts. |
| 17 | `references/project-layout.md` | `BOTH` | Lost: `"\`npm run build\` checks TypeScript and creates the viewer build; \`npm run preview\` serves it."`; Extra: `"(\`PYTHONPATH\` = project root); \`cad\` is on the path and needs no display server. The first \`cad run\` in a fresh container loads the CAD kernel (about 30 s, sometimes minutes on a slow disk): give that command a time limit of several minutes."` A model will set `PYTHONPATH` and a multi-minute timeout for its first `cad run` without starting a display server, and will not run `npm run build` or `npm run preview` to check or serve the viewer build. |
| 49 | `references/modeling.md` | `EXTRA` | Extra: `"The viewer does all three from scene-settings.json ([scene-settings.md](scene-settings.md)): \`walls\`, \`ceiling\`, \`wallTop\`; \`cameras.walk\`, \`walk.floor\`; the reference files."` A model reading section 8 will populate those specific `scene-settings.json` keys and consult `scene-settings.md` instead of implementing cutaway, walk, or overlay behavior in room code. |
| 2 | `SKILL.md` | `EXTRA` | Extra: `"Output is a GLB plus scene-settings.json."` A model reading the frontmatter learns up front that its deliverable must be a GLB file paired with `scene-settings.json` instead of an in-repo room module. |
| 11 | `SKILL.md` | `EXTRA` | Extra: `"PHOTO_DIR=data/web-assets/cad-glb/photos"`. A model running `cmp_photo.sh` will explicitly pass `PHOTO_DIR=data/web-assets/cad-glb/photos` on the command line instead of letting `capture_env.sh` resolve the photo directory automatically. |
| 48 | `references/modeling.md` | `LOSS` | Lost: `"toneMapped: false"` (from `MeshBasicMaterial({ map, toneMapped: false })`, replaced by `"the viewer draws the scan unlit"`). A model troubleshooting or configuring scan appearance loses the explicit requirement that photographed scan textures bypass tone mapping as well as lighting. |
