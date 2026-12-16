# Viewer files and scene-settings.json

What the CAD path writes in place of a `RoomModule`. Worked example: `scene_settings` in `demos/office_v2_cad/index.py`.


The viewer room `cad-glb` reads one folder: `data/web-assets/cad-glb/` of the project (served at `/cad-glb/`). Start the viewer once from the project root in the background (`npm run dev`, port 5188) and stop it when done. After every export, copy there:

| File | Content |
|---|---|
| `room.glb` | `cad model export "$ID" room.glb`, textures embedded |
| `scene-settings.json` | the fields below |
| `photos/NNNN.jpg` | `prepare_photos.py <bundle> <room JSON> data/web-assets/cad-glb/photos` (new folder). Photo N is the Nth entry of the room JSON `photos` |
| `reference.glb` | the reference scan for Scan and Overlay: `reconstruct_bundle.py` output (room coordinates) or the GLB/glTF scan (its own frame, moved by `reference` below, modeling.md §1) |
| `reference.ply` | instead of `reference.glb`: a v2 bundle's `mesh/room-N.ply` (house-capture.md "Legacy mesh + depth"), drawn colored by `class` |
| `room.json` | the converted room JSON, for the overhead plan layout (with `rooms` for a house). Without a scan file it is also the reference: the viewer draws its RoomPlan wall and object boxes (`referenceKind` "layout") |

`scene-settings.json` is version 1, meters, +Y up, right-handed. A file that breaks a rule below is rejected whole. The field names, with the `BuiltRoom` field (`packages/room-runtime/types.ts`) each replaces:

| Field | Replaces | Section |
|---|---|---|
| `version` (1), `units` ("metre"), `up` ("+Y"), `handedness` ("right") | | required |
| `lights` | `lights` | below, modeling.md §7 |
| `renderer` {`toneMapping`, `toneMappingExposure`, `outputColorSpace`, `background`, `shadowMap` {`enabled`, `type`, `autoUpdate`, `renderOnce`}} | `render.toneMapping`, `exposure`, `render.shadowType` | below, modeling.md §7 |
| `environment` {`recipe`, `center`, `intensity`, `size`, `bounces`, `neutral`, `neutralSaturationAbove`} | `environment.center`, `environment.intensity`, `render.envSize`, `render.envBounces`, `render.envNeutral` | below, modeling.md §7 |
| `mirrors` [{`kind`: "plane" or "environment", ...}] | `environment.mirror`, `environment.mirrorAt` | below, modeling.md §7 |
| `postprocessing.ao` {`radius`, `distanceExponent`, `thickness`, `scale`, `samples`, `intensity`, `halfRes`, `denoise`, `enabled`} | `render.ao` | omitted or no `intensity` uses the default (0.85); `enabled: false` turns AO off; modeling.md §7 |
| `postprocessing.bloom` {`strength`, `radius`, `threshold`}, `postprocessing.bloomResolutionScale` | `bloom` | below, modeling.md §7 |
| `shadows` {part label: [cast, receive]} | per-mesh shadow flags | `wall_shadows()` gives the entries for arched window glass; below, modeling.md §7 |
| `cameras` {`orbit`, `target`, `viewerFov`, `near`, `walk`, `walkLook`, `photos`} | `camera`, `photos` | below, modeling.md §8 |
| `walls` [{`part`, `origin`, `u`, `n`, `length`}], `ceiling` [labels], `wallTop` | `walls`, `ceiling`, `wallTop` (cutaway) | modeling.md §8 |
| `walk.floor` {`origin`, `du`, `dv`, `cols`, `rows`, `cells`} | `walkable()` | modeling.md §8 |
| `physics` {part label: tag} | `userData.physics` | advanced-modeling.md |
| `reference` {`offset` [x, y, z], `rotY`}, or `false` | the scan placement (`SCAN_OFFSET`, azimuth rotation); `false` = no reference on purpose | modeling.md §1 |
| `models` [{`name`, `url`, `position`, `rotY`, `scale`, `shadows`}] | a loaded GLB model | a GLB made elsewhere, with its own textures. A CAD document cannot hold a mesh, so the viewer places it: put the file beside `room.glb`, `url` `/cad-glb/<file>`, meters, `rotY` radians about +Y. `shadows` false: it neither casts nor receives. Only for a file you were given; build everything else |
| `additive` [material names] | `AdditiveBlending` | GLB cannot hold it: `additive_names()` gives the entries for materials that only add light, such as the glow around neon |
| `materialOverrides`, `objectOverrides` | | optional |

`cameras.photos`: one entry per photo, in room JSON order, `{"url": "/cad-glb/photos/NNNN.jpg", "position", "forward", "up", "fovY", "aspect"}`, the fields copied from the room JSON (`PhotoPose`).

## Lights

A light needs `type`, `name`, `color` ("#rrggbb"), `intensity` (>= 0), `castShadow`, `position` [x, y, z] meters, `quaternion` [x, y, z, w]. More by type:

| Type | Extra required fields |
|---|---|
| HemisphereLight | `groundColor` |
| SpotLight | `distance`, `decay`, `angle` (radians), `penumbra`, `target` [x, y, z] |
| PointLight | `distance`, `decay` |
| DirectionalLight | `target` |
| RectAreaLight | `width`, `height` (meters) |
| AmbientLight | none |

When `castShadow` is true, a `shadow` object is required: `mapSize` [w, h], `bias`, `normalBias`, `radius`, `blurSamples`, `near`, `far`, `intensity`. A DirectionalLight may add `left`, `right`, `top`, `bottom` to `shadow`; a SpotLight may add `focus`.

## Mirrors

- Mirrors: `mirrors` is a list. Each item has `kind`:
  - `"plane"`: `part` (the mirror part label), `shape` ("circle" or "rect"), `position`, `quaternion`, `color`, `textureSize` [w, h], and `radius` (circle) or `width` and `height` (rect).
  - `"environment"`: `meshes` (part labels that reflect a cube captured at one point), `at` [x, y, z], `size` (integer).

  The mirror surface is metalness 1, roughness near 0.
