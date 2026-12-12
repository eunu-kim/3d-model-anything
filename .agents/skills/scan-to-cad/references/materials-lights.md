# Materials, textures and lights

CAD vocabulary only. Read after `/opt/text-to-cad/skills/cad/SKILL.md` (the section on colour and materials). Frames: build in mm with +Z up; light positions go in the settings file in meters with +Y up (cad (x, y, z) mm is (x/1000, z/1000, -y/1000) m).

## Contents
1. Material basics
2. Color values from the scan
3. Texture maps on a material
4. Drawing PNGs with Pillow
5. Images cropped from photos
6. Texture scale and orientation
7. Per-face materials
8. Lights and scene-settings.json
9. Rendering settings
10. Shape details that carry the look
11. Pitfalls

## 1. Material basics

A part's look is a `FinishedMaterial`: physics in `.material`, appearance in `.pbr`. Build one from a family factory (`metals.aluminum()`, `wood.oak()`, `textile.woven()`, `glass.soda_lime()`, and the others the cad skill lists) and override the look, or start from `PbrProperties.create(name, color=..., metalness=..., roughness=...)`.

```python
from bd_materials import FinishedMaterial, metals
from threejs_materials import PbrProperties

pbr = PbrProperties.create("paint", color="#d8d2c4", metalness=0.0, roughness=0.85)
part.material = FinishedMaterial(metals.aluminum().material, pbr=pbr)   # physics from any family
```

Appearance fields are keyword arguments of `PbrProperties.create` and `pbr.override`: color, metalness, roughness, opacity, alpha_test, emissive and emissive_intensity, transmission and thickness, ior, clearcoat, clearcoat_roughness, sheen, sheen_color, sheen_roughness, specular_intensity, specular_color, anisotropy, anisotropy_rotation, iridescence fields, attenuation fields, normal_scale. Scalars are read at `pbr.values.<name>`, and they are not attributes of `pbr`. Use `pbr = pbr.override(roughness=0.4)` to change some fields of an existing one. Probe a field name with a one-line `cad run -c` before relying on it.

Typical starting values (adjust against the photo):

| Surface | metalness | roughness | notes |
|---|---|---|---|
| matte paint, plaster | 0 | 0.85-0.95 | |
| satin paint, glazed ceramic | 0 | 0.3-0.5 | joints are rougher than the face |
| wood, finished | 0 | 0.45-0.7 | color map carries the grain |
| fabric, carpet, leather | 0 | 0.8-0.95 | tint a gray map by color |
| stone, concrete | 0 | 0.6-0.9 | |
| brushed or polished metal | 1 | 0.2-0.5 | |
| glass | 0 | 0.0-0.1 | alpha by default: tinted color, `opacity` low, no transmission; transmission only where a matched comparison shows alpha visibly worse (section 11) |
| mirror | 1 | 0.0-0.05 | see section 9 |
| diffusing shade (fabric, paper, frosted or opal glass), emissive panel | 0 | 0.9 | emissive set, see section 8 |
| clear or fluted glass shade | 0 | 0.0-0.1 | the glass row (alpha), emissive set, see section 8 |

Metalness is nearly always 0 or 1. Mixed values read as a mistake.

## 2. Color values from the scan

- Scan colors are darker than the real surface because the capture lighting is baked in. Sample the color from the scan (`ortho.py sample` on an orthographic capture, [ortho.py](../../scan-to-threejs/scripts/ortho.py)), brighten by about 1.3 to 1.4, then nudge toward the photo.
- Judge color in the comparison image, with the lights on. A color that looks right as a flat swatch can look wrong lit.
- Give each distinct surface its own material. Reuse one material object for every part that shares a finish, so repeat and color stay consistent.

## 3. Texture maps on a material

The exporter writes a material's maps into the GLB: images are embedded, texture coordinates are written, and repeat and rotation go into `KHR_texture_transform`. Slots:

| Map on `pbr.maps` | GLB slot | Use |
|---|---|---|
| `color` | baseColorTexture | albedo, multiplied by the material color (`pbr` color; a color set on the part after the material replaces it). Tint a neutral map with `pbr` color, and use `"#ffffff"` for a map that carries its own color |
| `normal` | normalTexture | surface relief |
| `roughness`, `metalness` | metallicRoughnessTexture | roughness variation; metal letters or inlays on a non-metal part |
| `emissive` | emissiveTexture | a lit picture: screen, sign, shade. Needs `emissive="#ffffff"` |
| `ao` | occlusionTexture | soft dark in folds and tufts |
| `clearcoat_normal`, `transmission` | the material extensions | a smooth coat over grain; clear and opaque areas on one part |

The values for sheen, clearcoat, specular, iridescence and anisotropy reach the GLB as well. Set `sheen_roughness` with every sheen: GLB reads a missing one as 0, which gives white sparks at the edges (Three.js reads 1). GLB has no sheen strength: darken `sheen_color` instead. An RGBA color map cuts a shape out: `alpha_test=0.5` gives a hard edge, `opacity=0.999` a soft one. There is no displacement in glTF: model the relief or use the normal map.

```python
import base64, io
from PIL import Image

def data_uri(image: Image.Image) -> str:
    buf = io.BytesIO(); image.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

pbr = PbrProperties.create("surface", color="#ffffff", metalness=0.0, roughness=0.6)
pbr.maps.color = data_uri(color_img)
pbr.maps.normal = data_uri(normal_img)
pbr.maps.roughness = data_uri(rough_img)
pbr.texture_repeat = (3, 3)      # tiles per meter
pbr.texture_rotation = 0         # degrees
pbr.normalize_uvs = False        # False: UVs in meters, so repeat 3 = 3 tiles per meter on every object (modeling.md §6)
```

Maps come from three sources. Take the first one that fits the surface:

1. **The repository's own photographed maps**, in `data/web-assets/textures/` (no network needed). Use them for wood, floorboards, carpet, cloth, leather and painted plaster: a drawn grain or weave looks flat beside them.
2. **Drawn with Pillow** (section 4): plaid, stripes, tiles, rugs with a figure, stipple, and any other pattern the maps do not hold.
3. **Downloaded** CC0 maps with [fetch_textures.py](../../scan-to-threejs/scripts/fetch_textures.py) (`search`, `sheet` to look before choosing, `get <dir> name=site:asset[:neutral]`), only when the network is reachable.

| Set (`_diff`, `_nor`, `_rough` `.jpg`) | Surface | Repeat per meter | Normal strength |
|---|---|---|---|
| `woodfloor` | floorboards | 0.5 | 1 |
| `oak`, `laminate` | furniture wood; laminate boards | 1.5 | 1 |
| `carpet` | carpet, plain rugs | 1.2 | 1.2 |
| `linen`, `wool` | woven cloth; thick or fuzzy cloth | 3 | 1.5 |
| `leather` | leather | 1.5 | 0.8 |
| `plaster` (`_nor` only) | painted walls and ceilings | 0.5 | 0.15 |

More sets are in the subfolder `office-v2/`; write the folder in the name, for example `office-v2/lounge-veneer`:

| Set in `office-v2/` | Surface | Repeat per meter |
|---|---|---|
| `builtins-cabinetry-cherry`, `builtins-cabinetry-sapele`, `lounge-veneer` | pale smooth wood; red-brown wood; dark figured veneer | 1.1, 1.4, 1.3 |
| `printer-bench-butcher`, `shelf-props-oldwood`, `shell-floor` | butcher block; worn planks; pale narrow floorboards | 2, 2.2, 0.4 |
| `decor-softfab`, `walls-wool`, `lounge-wool`, `wingfloor-muslin`, `decor-herringbone` | plain weaves; loose weave; herringbone cloth | count the threads |
| `decor-felt`, `walls-felt`, `lounge-knit` (`_nor` only) | felt; knitted cloth | count the threads |
| `wingfloor-nylon`, `desk-gear-nylon` (`_nor` only) | thin smooth synthetic; quilted cloth | 2, count the squares |
| `lounge-leather`, `lounge-leatherw` (`_nor`, `_rough`) | fine leather grain | 7, 3 |
| `wingfloor-cardboard`, `shelf-props-cardboard`, `desk-gear-cardboard` (`_nor` only) | clean cardboard; worn cardboard; ribs alone | 2, 3, 2 |
| `wingfloor-steel`, `desk-gear-brushed` (`_nor`, `_rough`), `shelf-props-metal` | brushed steel; fine brushed metal; worn metal (`metalness=1`) | 1, 4, 6 |
| `desk-gear-rubber` (`_nor`), `shelf-props-grip` | rubber; rough black grip | 6, 1 |
| `shell-paint` (`_nor`, `_rough`) | roller-painted wall or door | 1.7 |

The grain of a set runs along one image axis. Look at the map, then turn it with `pbr.texture_rotation` so it follows the part.

The repeats are starting values. Open the map, count its boards or threads, and set the repeat so one unit is as large as in the photo. The function below scales the map so that its average is the color you ask for; give it the color from the photo. Reuse one material per finish.

```python
import base64, functools, io
from pathlib import Path
import numpy as np
from PIL import Image

TEXTURES = next(p for d in Path(__file__).resolve().parents if (p := d / "data/web-assets/textures").is_dir())

def _uri(array):
    buf = io.BytesIO()
    Image.fromarray(np.clip(array, 0, 255).astype(np.uint8)).save(buf, "JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

def _read(name):
    return np.asarray(Image.open(TEXTURES / name).convert("RGB")).astype(float)

@functools.cache
def stock(name, set_name, color, repeat, strength=1.0, roughness=1.0, metalness=0.0):
    """PbrProperties with a ready set; color "#rrggbb" is the average color of the finished surface."""
    has = lambda slot: (TEXTURES / f"{set_name}_{slot}.jpg").exists()
    pbr = PbrProperties.create(name, color="#ffffff" if has("diff") else color, metalness=metalness, roughness=roughness)
    if has("diff"):
        target = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
        lin = (_read(f"{set_name}_diff.jpg") / 255) ** 2.2
        if (target ** 2.2 / lin.mean((0, 1))).max() > 3:       # far from the map's own color: keep its figure, drop its hue
            lin = np.repeat(lin.mean(2, keepdims=True), 3, 2)
        lin *= target ** 2.2 / lin.mean((0, 1))
        pbr.maps.color = _uri(np.clip(lin, 0, 1) ** (1 / 2.2) * 255)
    if has("rough"):
        pbr.maps.roughness = _uri(_read(f"{set_name}_rough.jpg"))
    n = _read(f"{set_name}_nor.jpg") / 127.5 - 1
    n[..., :2] *= strength
    pbr.maps.normal = _uri((n / np.linalg.norm(n, axis=2, keepdims=True) + 1) * 127.5)
    pbr.normalize_uvs = False
    pbr.texture_repeat = (repeat, repeat)
    return pbr
```

Attach data URIs only: a file path as a map value crashes the export. A map not attached is not exported. A material with no maps exports exactly as a plain color material. Embedded images grow the GLB and its load time. Share one map between parts, and size each map by the texel scale at the viewing distance (section 6), as the Three.js path does.

## 4. Drawing PNGs with Pillow

Use Pillow and numpy. Also save each PNG to `source/`, so the run can be inspected. Make tiling images seamless: draw with wrap-around (modulo the image size), or draw on a larger canvas and keep the center tile.

- **Unit pattern** (bricks, boards, planks, stone blocks, tiles): fill the joint color, then draw each unit with a small per-unit brightness jitter (seeded random, +-3 to 6 percent). Gaps 1 to 3 percent of the unit size.
- **Weave, stripes, plaid, checks**: draw lines or bands in two or three colors from the reference photo, plus a faint noise layer so it does not look vector-flat.
- **Speckle, grain, plaster**: low-amplitude gaussian noise, blurred a little, over the base color.
- **Neutralized fabric, carpet, leather map**: draw a mid-gray pattern (around 128) and let `pbr.color` tint it. Use it wherever one pattern appears in several colors.
- **Wood and stone**: keep the color in the map. Stretch noise along one axis for grain.
- Patterns (plaid, stripes, paintings, rugs) are Pillow textures drawn in code. Pictures with a clean photo crop use it instead (section 5).
- **Normal map**: build a height field `h` (float 0..1) from the same pattern (joints lower than units, seams lower than fabric), then `dx = np.gradient(h, axis=1) * s`, `dy = np.gradient(h, axis=0) * s`, `n = (-dx, dy, 1) / norm`, and encode `(n * 0.5 + 0.5) * 255` as RGB. Flat is (128, 128, 255). Choose `s` so the relief reads in the photo without harsh edges.
- **Roughness map**: gray image where brighter is rougher. Keep it near the scalar roughness, with joints, seams, worn and wet spots varying it.
- Save as RGB PNG. Power-of-two sizes are safest.

## 5. Images cropped from photos

For pictures, labels, signs, screens and other printed or drawn surfaces whose content a pattern cannot draw:

1. Pick the photo where the surface is most frontal and least occluded. Use the prepared upright photos, not raw sensor images.
2. Find the surface corners in the photo. If it is seen at an angle, rectify it with a perspective transform (`Image.transform(size, Image.PERSPECTIVE, coeffs, Image.BICUBIC)`) to a flat rectangle at the surface's real aspect ratio.
3. Crop, keep the pixels the texel scale at the viewing distance needs (section 6), and save as PNG in `source/`.
4. Apply it as `maps.color` on a thin slab or face of the real size, with `normalize_uvs = True` and repeat (1, 1) so the image spans the face once.
5. Photo content carries baked lighting. Do not brighten it twice.

Picture content (pictures, labels, screens) comes from rectified photo crops. Paintings and graphic patterns may also be drawn in code (section 4). Remove baked shadows and seam bands from repeating fabric crops; do not stretch a whole-object photograph across unrelated geometry.

## 6. Texture scale and orientation

- UVs: `normalize_uvs = False` projects planar faces in meters, so a `repeat` of 3 means 3 tiles per meter on every planar face regardless of object size. With it, UVs are meters across a planar face, multiplied by repeat. Repeat 1 means one image per meter. This is the default for every pattern and finish.
- With `normalize_uvs = True` each face spans the image once. Use it only for an image that covers one face once (section 5).
- Check the largest faces.
- On a vertical face the image top is up. On a horizontal face the image top is the far side (+Y in cad). Rotate by 90 degrees where the pattern must run the other way.
- A cylinder wraps once around, with a closed seam, so its tile size follows its radius. Set its repeat from its circumference.
- Pick repeat so one pattern unit is as large as in the photo. Count units along a visible edge in the comparison image.
- Check texel scale and alternate views. See advanced-modeling.md "HD pass". Inspect roughness and lighting against photos so metal, plastic, cloth, and wood remain visibly distinct.

## 7. Per-face materials

Use `paint(part, faces, material_or_color)` from `cad.build123d` to give some faces another material (a floor with border faces, a wall with a different finished side). Select faces by axis or position. Each painted face keeps its own texture and repeat. The part still needs a base material for its other faces.

Trim, casings, baseboards and mouldings are separate labeled parts with a trim material, so the photo comparison can move or recolor them one by one.

## 8. Lights and scene-settings.json

The settings file is plain JSON, version 1, meters, +Y up, right-handed. The rules below are the contract's field table, light rules, shadow rules and mirror rules; the check itself is not in the container, so follow them as written. Required top-level keys: `version` (1), `units` ("metre"), `up` ("+Y"), `handedness` ("right"), `lights`. Optional: `renderer`, `environment`, `cameras` (orbit, target, viewerFov, near, `photos`, see step 7 of the skill), `postprocessing`, `shadows`, `materialOverrides`, `objectOverrides`.

A light needs `type`, `name`, `color` ("#rrggbb"), `intensity` (>= 0), `castShadow`, `position` [x, y, z] meters, `quaternion` [x, y, z, w]. More by type:

| Type | Extra required fields |
|---|---|
| HemisphereLight | `groundColor` |
| SpotLight | `distance`, `decay`, `angle` (radians), `penumbra`, `target` [x, y, z] |
| PointLight | `distance`, `decay` |
| DirectionalLight | `target` |
| RectAreaLight | `width`, `height` (meters) |
| AmbientLight | none |

When `castShadow` is true, a `shadow` object is required: `mapSize` [w, h], `bias`, `normalBias`, `radius`, `blurSamples`, `near`, `far`, `intensity`. A DirectionalLight may add `left`, `right`, `top`, `bottom` to `shadow`.

Placement rules:

- Put lights where the real fixtures are: SpotLights under pot lights (~25 cd, 55°, penumbra 0.9), PointLights inside lamp shades and sconces, low HemisphereLight fill. Read positions from the photos and the shell dimensions, in room meters. [lights_from_photos.py](../../scan-to-threejs/scripts/lights_from_photos.py) finds ceiling fixtures seen from two or more photos.
- The script's output is the default position of each ceiling fixture part it finds and of that fixture's lights. Run it before placing them. A different position needs a measured reason (a scan or matched-photo measurement that disagrees with the script); write the reason and the measurement in `source/notes.md`. A position from judgement alone keeps the script value.
- Recessed ceiling fixtures: a SpotLight at the fixture pointing straight down, about 25 cd, angle about 55 degrees (0.96 rad), penumbra 0.9, decay 2.
- Lamps, sconces, pendant and ceiling shades: a PointLight inside the shade, warm color. Then choose by the shade in the photo:
  - Make shades emissive. Use HDR emissive values against the bloom threshold of section 9 (advanced-modeling.md "Parallel build": neon x6, softbox faces about 5).
  - Diffusing shade (fabric, paper, frosted or opal glass; the bulb does not show through it): make the shade geometry emissive (`pbr = pbr.override(emissive="#ffd9a0", emissive_intensity=...)`) so it reads as lit.
  - Clear or fluted glass shade (the bulb, the inner wall or the far side shows through it): alpha tinted glass, the glass row of section 1: tinted color, low roughness, low `opacity`, no transmission. Make it emissive, low enough that the bulb and ribs still show through it. The bulb glows inside: a small emissive bulb part that sits fully inside the shade, clear of its inner wall, plus the PointLight. `cad model interference` must show no overlap between bulb and shade; do not hide one with a fit. Transmission only as section 11 allows.
  - Ribs, flutes and facets that show at room distance are geometry: a revolve profile that carries them, or ribs patterned around the axis. A normal map barely reads through glass, and emissive light ignores it.
  - Build a shade as a hollow revolved shell (modeling-cad.md "Turned things"), not as a scaled sphere.
- Windows and daylight: a RectAreaLight at the opening facing in, or a DirectionalLight with a far target, cool color. Window glass is alpha glass by default; transmission only where a matched comparison shows alpha visibly worse (section 11).
- Add one low HemisphereLight as fill, so no surface is black. Keep its ground color neutral: a warm one tints the ceiling.
- Two shadowed spots plus one shadowed point light is plenty. See modeling.md §7. Light count dominates frame time (modeling-cad.md §14).
- Match the light color to the photo: a warm fixture is a warm light.

## 9. Rendering settings

Field names are the ones in SKILL.md "Viewer files". Lengths are meters.

- `renderer`: `toneMapping` "AgX", `toneMappingExposure` near 1, then adjust it per room until overall brightness matches the photos. `outputColorSpace` "srgb".
- Shadows: `renderer.shadowMap` `{"enabled": true, "type": "PCFShadowMap", "autoUpdate": false, "renderOnce": true}` (nothing moves; the runtime draws them once, `packages/room-runtime/lighting.ts`). `shadows` maps a part label to `[cast, receive]`; a part not listed casts and receives.
- `environment`: the room itself, `{"recipe": "cube-capture-pmrem", "center": [x, y, z], "intensity": 1}` at the room center. It gives warm bounce light from the room's own surfaces and works far better than a generic studio environment. Optional: `size` (cube size, default 256), `bounces` (each recapture adds one bounce of indirect light), `neutral` with `neutralSaturationAbove` (leave saturated colored lights out of the capture).
- Ambient occlusion: `postprocessing.ao` `{"radius": 0.35, "intensity": 1}`. AO is off unless `intensity` is above 0. Optional: `distanceExponent`, `thickness`, `scale`, `samples`, `halfRes`, `denoise`.
- Bloom: `postprocessing.bloom` `{"strength", "radius", "threshold"}` with a high threshold (about 4.5, scene-linear), so only HDR emissive surfaces glow (neon x6, softbox faces about 5). Lit walls stay under it. `postprocessing.bloomResolutionScale` lowers its cost.
- Mirrors: `mirrors` is a list. Each item has `kind`:
  - `"plane"`: `part` (the mirror part label), `shape` ("circle" or "rect"), `position`, `quaternion`, `color`, `textureSize` [w, h], and `radius` (circle) or `width` and `height` (rect).
  - `"environment"`: `meshes` (part labels that reflect a cube captured at one point), `at` [x, y, z], `size` (integer).

  The mirror surface is metalness 1, roughness near 0.
- Cameras: `cameras.orbit` and `cameras.target` for the default view, `viewerFov`, `near`, and `photos` (SKILL.md "Viewer files").
- The reference scan is drawn unlit with its own photographed colors. Do not light or brighten it.
- Never judge brightness from one photo. Compare at least three photo cameras.

## 10. Shape details that carry the look

Material and light do not fix wrong shapes. Fix geometry first, then material, then light. The shapes are in [modeling-cad.md](modeling-cad.md): walls and openings §2, mouldings §3, wall-attached objects §4, furniture §5, pitfalls §9.

## 11. Pitfalls

- A material without maps exports as plain color. If the comparison looks flat, check the maps are attached, not only built.
- Oversized texture images slow export and the viewer. Share one map between parts.
- Fuse results lose label, color and material. Set them after the last operation.
- A file path as a map value crashes the export. Attach data URIs.
- A colored glow (neon, LED strip) needs three parts, because the viewer tone maps the whole frame and turns a strong color pale: a thin core with a black base color and emissive strength about 7, half-clear glass around it at about 1, and the light on the wall as an emissive map that stays darker than the tube. One body with one value looks like painted plastic. Set `postprocessing.bloom` (section 9) so the core glows. Example: the cad skill's `techniques/variable_tube.py`.
- Do not hide a wrong shape with a texture. Fix geometry first, then material, then light.
- **`transmission` is expensive**: it re-renders the whole scene every frame. Prefer alpha (low `opacity`, no transmission) for bottles, bins, lids when comparisons show equivalent appearance. In CAD the same alpha default holds for glass and window glass (section 1). Keep transmission only where a matched comparison shows alpha visibly worse. If refraction is necessary for fidelity, retain it in the quality path and optimize its runtime cost rather than silently replacing it with visibly inferior glass. In CAD, pay that cost elsewhere: fewer lights, smaller maps.
- Brightness errors usually come from exposure, environment intensity or hemisphere fill, not from every material color.
- A settings file that breaks a rule of section 8 is rejected whole. Reread the fields of each light and mirror before finishing.
