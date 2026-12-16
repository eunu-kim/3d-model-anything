"""Copy the upstream scan-to-threejs texts into scan-to-cad and apply the listed replacements only.
Every replacement must match exactly once, so nothing else changes."""
import shutil
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / ".agents/skills"
UP, CAD = ROOT / "scan-to-threejs", ROOT / "scan-to-cad"

EDITS = {}

EDITS["SKILL.md"] = [
    ("name: scan-to-threejs\ndescription: Rebuild editable Three.js rooms from",
     "name: scan-to-cad\ndescription: Rebuild editable CAD rooms (build123d + cad) from"),
    ("Use for scan-based reconstruction and photo-guided refinement of modeled spaces.\n---",
     "Use for scan-based reconstruction and photo-guided refinement of modeled spaces. Output is a GLB plus scene-settings.json.\n---"),
    ("# Scan to Three.js", "# Scan to CAD"),
    ("Conversion produces a measured baseline; detailed reconstruction requires modeling and visual review.\n",
     "Conversion produces a measured baseline; detailed reconstruction requires modeling and visual review.\n\n"
     "Geometry is written in Python with build123d and the `cad` tool. The CAD grammar is `/opt/text-to-cad/skills/cad/SKILL.md`. "
     "The scripts and the capture format are those of [scan-to-threejs](../scan-to-threejs/SKILL.md), used from their place.\n"),
    ("Read [house-capture.md](references/house-capture.md)", "Read [house-capture.md](../scan-to-threejs/references/house-capture.md)"),
    ("use `scripts/house_to_rooms.py`", "use `../scan-to-threejs/scripts/house_to_rooms.py`"),
    ("use `scripts/bundle_to_room.py`", "use `../scan-to-threejs/scripts/bundle_to_room.py`"),
    ("use `scripts/measure_scan.mjs`", "use `../scan-to-threejs/scripts/measure_scan.mjs`"),
    ("Never infer session alignment from matching room names.\n",
     "Never infer session alignment from matching room names.\n\n"
     "Toolbox arguments are in that frame. Raw build123d is millimeters, +Z up: see modeling.md §1.\n"),
    ("Set `S` to this skill's actual `scripts` directory", "Set `S` to the scan-to-threejs skill's actual `scripts` directory"),
    ("CAP_URL=http://localhost:5188 \"$S/cmp.sh\" plan 'room=my-room&view=top&ppm=110'\nCAP_URL=http://localhost:5188 \"$S/cmp_photo.sh\" my-room 0 13 26",
     "CAP_URL=http://localhost:5188 \"$S/cmp.sh\" plan 'room=cad-glb&view=top&ppm=110'\n"
     "PHOTO_DIR=data/web-assets/cad-glb/photos CAP_URL=http://localhost:5188 \"$S/cmp_photo.sh\" cad-glb 0 13 26"),
    ("favor batching, instancing and idle rendering", "favor one part per material, reused shapes and idle rendering"),
    ("Implement `RoomModule` and register it in `demos/index.ts`. Use `referenceAvailable: false` when reference assets are intentionally absent.",
     "Write `room.glb`, `scene-settings.json` and `source/` (every script and texture you wrote) into the run folder; "
     "[scene-settings.md](references/scene-settings.md) lists the files and fields. Use `\"reference\": false` when reference assets are intentionally absent."),
    ("Check the production build, relevant viewer modes", "Check the build (`cad run` of `index.py`), relevant viewer modes"),
]

EDITS["references/project-layout.md"] = [
    ("- `packages/room-runtime/`: geometry helpers, wall builders, materials, lighting, rendering and types.",
     "- `packages/room_runtime_cad/`: the CAD toolbox: geometry helpers, wall builders, materials and drawn textures. Same names as `packages/room-runtime/` in snake_case, same argument order. Its README lists every function.\n"
     "- `packages/room-runtime/`: the viewer's lighting, rendering and types."),
    ("- `demos/<id>/`: modeled room implementations; register in `demos/index.ts`.",
     "- `demos/<id>/`: modeled room implementations in Python: `index.py` (assembly, lights, scene-settings.json), `shell.py`, `parts/`, `items/`. Examples: `demos/office_v2_cad/`, `demos/office_latest_cad/`, `demos/office_v4_cad/`.\n"
     "- `demos/cad-glb/`: the viewer room that shows a built `room.glb`; it reads `data/web-assets/cad-glb/`."),
    ("Run `npm ci`, then `npm run dev` from the project root. `npm run build` checks TypeScript and creates the viewer build; `npm run preview` serves it.",
     "Build a room with `cad run demos/<id>/index.py` (`PYTHONPATH` = project root); `cad` is on the path and needs no display server. "
     "The first `cad run` in a fresh container loads the CAD kernel (about 30 s, sometimes minutes on a slow disk): give that command a time limit of several minutes. "
     "Run `npm ci`, then `npm run dev` from the project root for the viewer."),
    ("Add your own assets and room module to use Scan/Overlay and photo comparisons.",
     "Add your own assets and room files to use Scan/Overlay and photo comparisons ([scene-settings.md](scene-settings.md))."),
    ("Use `assets/BRIEF.example.md` as a fictional modeling-brief outline. The old room-specific source templates are not distributed: use the maintained runtime types and example implementations instead.",
     "Use `../../scan-to-threejs/assets/BRIEF.example.md` as a fictional modeling-brief outline. Use the toolbox and the example implementations; `demos/office_v2_cad/LIMITS.md` lists what a CAD GLB cannot hold."),
]

EDITS["references/modeling.md"] = [
    ("How the shared runtime and room modules are organized,", "How the CAD toolbox (`packages/room_runtime_cad`) and room modules are organized,"),
    ("4. Wall-mounted things (`onWall`)", "4. Wall-mounted things (`on_wall`)"),
    ("The scan is moved into this frame with `SCAN_OFFSET` in `dimensions.ts` (negated center and\nfloor height from `measure_scan.mjs`). If the wall azimuth isn't ~0°, rotate the scan by the\nnegative angle (`rotY`) so walls run along the X and Z axes; everything downstream assumes that.",
     "The scan is moved into this frame with `reference` `{offset, rotY}` in `scene-settings.json` (negated center and\nfloor height from `measure_scan.mjs`). If the wall azimuth isn't ~0°, rotate the scan by that\nangle (`rotY`, as printed) so walls run along the X and Z axes; everything downstream assumes that.\n\n"
     "Every toolbox function takes this frame and returns a shape in the CAD frame (millimeters, +Z up):\nroom (x, y, z) m = CAD (1000x, −1000z, 1000y) mm. `cad_pt` and `cad_dir` are the only crossing.\n"
     "Make free shapes with the toolbox too (`outline` + `extrude`, `lathe`, `sweep`, `tube`), so no axis is turned by hand.\nA shape drawn in raw build123d is in the CAD frame: place it with `location(...)` or `place(...)`, and check its bounds in the built room."),
    ("`shell.ts` holds one `WallDef` per wall", "`shell.py` holds one `WallDef` per wall"),
    ("`length`, `thickness`, `openings`, `panels`, `baseboardGaps`.", "`length`, `thickness`, `openings`, `panels`, `baseboard_gaps`."),
    ("Parts are named from it (`casing-<id>`, `window-<id>`). When the\n  room opens, sibling names are checked once and every clash is listed in one error, with the\n  wall, kind and u/v range of each opening; rename the ids it lists.",
     "Parts are named from it (`casing-<id>`, `window-<id>`), and\n  scene-settings.json finds parts by name."),
    ("break triangulation.", "break the face."),
    ("The slab is an `ExtrudeGeometry` with material array `[wall, trim]`. Group 1 (sides) covers the\njambs/reveals, so openings get trim-colored returns for free.",
     "The slab is an `extrude` of the wall outline (`wall_parts`, `build_wall`). Its opening faces are painted\nwith the trim material, so openings get trim-colored returns for free."),
    ("`sweep(profile, path, planeNormal, { closed, caps })` extrudes a 2D profile along a polyline\nwith mitered corners.",
     "`sweep(profile, path, plane_normal, closed=False)` extrudes a 2D profile along a polyline\nwith mitered corners. It returns a solid: pass it to `mesh(shape, material, name)`."),
    ("(`planeNormal × direction`), **t** = offset along `planeNormal`.", "(`plane_normal × direction`), **t** = offset along `plane_normal`."),
    ("- Repeat a profile point to make a hard edge (split normals). Use a DoubleSide trim material:\n  sweep winding isn't guaranteed and DoubleSide shades back faces correctly.",
     "- Repeat a profile point to make a hard edge. The sweep is a closed solid, so it needs no\n  DoubleSide material."),
    ("`onWall(obj, wall, u, v, out)` orients an object so local +x runs along the wall, +y is up and\n+z points into the room.",
     "`obj.moved(wall_location(wall, u, v, out))` orients an object so local +x runs along the wall, +y is up and\n+z points into the room (`ctx.on_wall` in `demos/office_v2_cad/parts/types.py`)."),
    ("`frame(width, height, profile)` sweeps a picture/mirror frame around a rectangle.",
     "A closed `sweep` of a profile around a rectangle makes a picture/mirror frame."),
    ("`cushion(size, center, radius)` (RoundedBoxGeometry + box UVs in meters).", "`cushion(size, center, radius, material)` (rounded box, texture in meters)."),
    ("`pillow([w, h, thickness])`, an ellipsoid", "`pillow([w, h, thickness], material)`, an ellipsoid"),
    ("rotation.x ≈ −0.3,", "`location(pos, (−0.3, 0, 0))`,"),
    ("a PlaneGeometry laid along a CatmullRom curve that follows the cushion\n  surfaces (seat → cushion front → top → behind), plus a few low-frequency sine folds.",
     "a thin band laid along a curve that follows the cushion\n  surfaces (seat → cushion front → top → behind), plus a few low-frequency sine folds\n  (`make_drape` in `demos/office_v2_cad/items/lounge.py`; the cad skill's `techniques/draped_cloth.py`)."),
    ("`lathe([[r, y], …])`.", "`lathe([[r, y], …], material)`."),
    ("`tube(points, radius)`.", "`tube(points, radius, material)`."),
    ("CylinderGeometry with radius wobble from summed sines.", "`extrude(outline(points, soft=…), …)` with radius wobble from summed sines."),
    ("`place(group, [x, 0, z], rotY)`,\n  where rotY turns", "`place(shape, [x, 0, z], rot_y)`,\n  where rot_y turns"),
    ("(`fetch_textures.py get … :neutral`), tinted by `material.color`. Wood/stone keep their\n  color maps. Patterns (plaid, stripes, paintings, rugs) are canvas textures drawn in code.",
     "(`fetch_textures.py get … :neutral`), tinted by the material color. Wood/stone keep their\n  color maps. Patterns (plaid, stripes, paintings, rugs) are canvas textures drawn in code (`canvas_tex`).\n  The sets in `data/web-assets/textures/` are used with `textured(color, set, repeat)`."),
    ("- UVs: `boxUV(geometry)` projects in meters, so a `repeat` of 3 means 3 tiles per meter on\n  every object regardless of size.",
     "- UVs: `mesh()` projects in meters, so a `repeat` of 3 means 3 tiles per meter on\n  every object regardless of size. `fit=True` on `pbr` covers each face once (label, screen, print)."),
    ("- **Preload** every texture before creating materials (`loadTextures()`). Cloning textures whose\n  image hasn't loaded spams \"Texture marked for update but no image data found\".",
     "- Make a material once and share it. Two materials with one name are two finishes in the file,\n  and each stores its maps again."),
    ("- Put lights where the real fixtures are:", "- Lights are entries of scene-settings.json `lights` (`light()` in `demos/office_v2_cad/parts/types.py`).\n  Put lights where the real fixtures are:"),
    ("- `bakeEnvironment()`: after the room is built, capture a CubeCamera at room center → PMREM →\n  `scene.environment` (warm bounce light from the room itself), plus a second capture at the\n  mirror for its envMap.",
     "- `environment` `{\"recipe\": \"cube-capture-pmrem\", \"center\": …}`: the viewer captures a CubeCamera at room center → PMREM →\n  `scene.environment` (warm bounce light from the room itself), plus a second capture at the\n  mirror for its envMap (`mirrors`)."),
    ("- Nothing moves, so render shadows once: `shadowMap.autoUpdate = false; needsUpdate = true`.",
     "- Nothing moves, so render shadows once: `renderer.shadowMap` `{\"autoUpdate\": false, \"renderOnce\": true}`."),
    ("- `render.ts`: EffectComposer → RenderPass → GTAOPass (radius ~0.35) → OutputPass, with AgX tone mapping.",
     "- The viewer renders EffectComposer → RenderPass → GTAOPass (`postprocessing.ao`, radius ~0.35) → OutputPass, with the tone mapping of `renderer.toneMapping` (AgX)."),
    ("- Scan materials: `MeshBasicMaterial({ map, toneMapped: false })`. The texture already is the\n  final photographed color, and Polycam GLBs have no normals.",
     "- Scan materials: the viewer draws the scan unlit. The texture already is the\n  final photographed color, and Polycam GLBs have no normals."),
    ("- **Dollhouse cutaway**: every frame, hide a wall group when",
     "The viewer does all three from scene-settings.json ([scene-settings.md](scene-settings.md)): `walls`, `ceiling`, `wallTop`; `cameras.walk`, `walk.floor`; the reference files.\n\n- **Dollhouse cutaway**: every frame, hide a wall group when"),
    ("Neighboring rooms use single-sided inward planes, so they cut\n  away on their own.",
     "A neighboring room's wall is its own wall group listed in `walls` with `n` into that room, so it cuts\n  away the same way."),
    ("per-end `ext` (0 where the probe point just past the end is inside the floor polygon), and paint\n  slab end caps with the wall material (`paintSlabEnds`), or they show as white trim columns.",
     "per-end `ext` (0 where the probe point just past the end is inside the floor polygon). `wall_parts` keeps\n  slab end caps in the wall material, so they do not show as white trim columns."),
    ("- Don't create materials at module import time (e.g. inside a top-level `WALLS = ...map()`): the\n  texture preload hasn't happened yet and `tex()` throws. Assign materials inside `build()`.",
     "- A boolean or fuse returns a shape with no label or material. Set both after the last operation (`mesh(shape, material, name)`)."),
    ("- Furniture attached to a wall (built-ins, shelving with a back panel) must go in that wall's group,",
     "- Furniture attached to a wall (built-ins, shelving with a back panel) must go in that wall's group (`ctx.attach_to_wall`),"),
]

EDITS["references/advanced-modeling.md"] = [
    ("each worker one file `demos/<room>/parts/<area>.ts` exporting `build(ctx: PartContext)`\n(example brief: `../assets/BRIEF.example.md`). The room\nmodule loads `parts/*.ts` with `import.meta.glob`, wraps each build in try/catch, and honors\n`?parts=a,b` so workers can render just their own area.",
     "each worker one file `demos/<room>/parts/<area>.py` with `build(ctx)` (`PartContext`)\n(example brief: `../../scan-to-threejs/assets/BRIEF.example.md`). The room\nmodule loads `parts/*.py` (`build_modules` in `demos/office_v2_cad/index.py`), wraps each build in try/except, and honors\nan environment variable (`OFFICE_PARTS=a,b`) so workers can render just their own area."),
    ("positions) before modeling. Put each room in its own module (`demos/<name>/`) implementing\n`RoomModule` (build → group, lights, walls for cutaway, walkable(), camera defaults, reference\nlayer, photos), register it in `demos/index.ts`, and the viewer/capture page pick it up\n(`?room=<id>`).",
     "positions) before modeling. Put each room in its own module (`demos/<name>/`) that returns\nits compound and its settings (lights, walls for cutaway, walk floor, camera defaults, reference\nlayer, photos), join them in one `index.py`, and the viewer/capture page show the result\n(`?room=cad-glb`)."),
    ("object group, each owning `demos/<room>/items/<item>.ts` (auto-loaded by `import.meta.glob`, files\nstarting with `_` are shared helpers; `?items=a`, `?hideItems=a` for isolated/AB renders),",
     "object group, each owning `demos/<room>/items/<item>.py` (auto-loaded by `build_modules`, files\nstarting with `_` are shared helpers; `OFFICE_ITEMS=a` for isolated/AB renders),"),
    ("custom geometry (lathe/extrude-with-bevel/tube along photo-\ntraced curves),", "custom geometry (lathe/extrude-with-bevel/tube along photo-\ntraced curves, and build123d lofts, fillets and booleans),"),
    ("CC0 PBR maps (fetch_textures.py), photo comparisons until the significant discrepancies are resolved. Example brief:\n`../assets/BRIEF.example.md`.",
     "CC0 PBR maps (fetch_textures.py), photo comparisons until the significant discrepancies are resolved. Example brief:\n`../../scan-to-threejs/assets/BRIEF.example.md`."),
    ("tag the top-level Object3D of\nevery separable thing `userData.physics = {type:'dynamic', mass, shape?, surface?} | {type:'static'} |\n{type:'none'}`",
     "tag the top-level part of\nevery separable thing in scene-settings.json `physics`: part label → `{type:'dynamic', mass, shape?, surface?} | {type:'static'} |\n{type:'none'}`"),
    ("must be its own object (never merged into a static batch).", "must be its own labeled part (never merged into another part)."),
    ("Optimize runtime without lowering the visual acceptance standard. Prefer batching, instancing,",
     "Optimize runtime without lowering the visual acceptance standard. Prefer one part per material (`Parts`), reused shapes,"),
    ("Budget ≈ 8–9 lights per room: the shadowed key lights + a few `userData.keep` item lights; drop\n  small \"glow\" point lights (emissive + bloom carry them). Tag `userData.keep` *before* `addLight`\n  (the budget decides at that call; a tag set afterwards silently drops the light). A/B the removed lights against photos —\n  they rarely matter. Keep `?alllights` for the full rig.",
     "Budget ≈ 8–9 lights per room: the shadowed key lights + a few `keep=True` item lights (`ctx.add_light`); drop\n  small \"glow\" point lights (emissive + bloom carry them). A/B the removed lights against photos —\n  they rarely matter."),
    ("(`transparent`, low opacity, `depthWrite:false`)", "(low `opacity`, no transmission)"),
    ("- Merge static meshes by material (`packages/room-runtime/batch.ts`, `room.optimize()`), also in play mode (without\n  `static:true`, so dynamic bodies stay separate). Viewer may merge bodies too (`static:true`).",
     "- The viewer merges static meshes by material (`packages/room-runtime/batch.ts`), per wall group, so wall-mounted parts\n  must be inside their wall group. Every part carries a full copy of its textures through a build: put the solids of one\n  material into one part (`Parts`, or `mesh(bd.Compound([solids]), material, name)`)."),
    ("anisotropy\n  without tangents → NaNs. Floor/guard both globally (render.ts NaN-safe `opaque_fragment`).",
     "anisotropy\n  without tangents → NaNs. The viewer guards both globally (render.ts NaN-safe `opaque_fragment`)."),
]



def main():
    for old in ("references/modeling-cad.md", "references/materials-lights.md", "references/refine-loop.md"):
        (CAD / old).unlink(missing_ok=True)
    for rel, edits in EDITS.items():
        text = (UP / rel).read_text(encoding="utf-8")
        for a, b in edits:
            if text.count(a) != 1:
                sys.exit(f"{rel}: expected exactly one match, found {text.count(a)}: {a[:70]!r}")
            text = text.replace(a, b)
        (CAD / rel).write_text(text, encoding="utf-8", newline="\n")
    print("ok", {k: len(v) for k, v in EDITS.items()})


if __name__ == "__main__":
    main()
