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
| glass | 0 | 0.0-0.1 | transmission 0.8-1, ior 1.5 |
| mirror | 1 | 0.0-0.05 | see section 9 |
| light shade, emissive panel | 0 | 0.9 | emissive set, see section 8 |

Metalness is nearly always 0 or 1. Mixed values read as a mistake.

## 2. Color values from the scan

- Scan colors are darker than the real surface because the capture lighting is baked in. Sample the color from the scan, brighten by about 1.3 to 1.4, then nudge toward the photo.
- Judge color in the comparison image, with the lights on. A color that looks right as a flat swatch can look wrong lit.
- Give each distinct surface its own material. Reuse one material object for every part that shares a finish, so repeat and color stay consistent.

## 3. Texture maps on a material

With this wheel the GLB export draws the color, normal and roughness maps; the cad skill's note that texture maps are not drawn in GLB does not apply to it. The exporter writes a material's maps into the GLB: images are embedded, texture coordinates are written, and repeat and rotation go into `KHR_texture_transform`. Slots:

| Map on `pbr.maps` | GLB slot | Use |
|---|---|---|
| `color` | baseColorTexture | albedo, multiplied by the material color (`pbr` color; a color set on the part after the material replaces it). Tint a neutral map with `pbr` color, and use `"#ffffff"` for a map that carries its own color |
| `normal` | normalTexture | surface relief |
| `roughness` | metallicRoughnessTexture | roughness variation |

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
pbr.texture_repeat = (3, 3)      # tiles across the face
pbr.texture_rotation = 0         # degrees
pbr.normalize_uvs = True         # True: the image spans each face once, then repeat applies
```

Attach data URIs only: a file path as a map value crashes the export. A map not attached is not exported. A material with no maps exports exactly as a plain color material. Embedded images grow the GLB: keep each map 512 to 1024 px, and share one map between parts.

## 4. Drawing PNGs with Pillow

Use Pillow and numpy. Also save each PNG to `source/`, so the run can be inspected. Make tiling images seamless: draw with wrap-around (modulo the image size), or draw on a larger canvas and keep the center tile.

- **Unit pattern** (bricks, boards, planks, stone blocks, tiles): fill the joint color, then draw each unit with a small per-unit brightness jitter (seeded random, +-3 to 6 percent). Gaps 1 to 3 percent of the unit size.
- **Weave, stripes, plaid, checks**: draw lines or bands in two or three colors from the reference photo, plus a faint noise layer so it does not look vector-flat.
- **Speckle, grain, plaster**: low-amplitude gaussian noise, blurred a little, over the base color.
- **Neutralized fabric, carpet, leather map**: draw a mid-gray pattern (around 128) and let `pbr.color` tint it. Use it wherever one pattern appears in several colors.
- **Wood and stone**: keep the color in the map. Stretch noise along one axis for grain.
- **Normal map**: build a height field `h` (float 0..1) from the same pattern (joints lower than units, seams lower than fabric), then `dx = np.gradient(h, axis=1) * s`, `dy = np.gradient(h, axis=0) * s`, `n = (-dx, dy, 1) / norm`, and encode `(n * 0.5 + 0.5) * 255` as RGB. Flat is (128, 128, 255). Choose `s` so the relief reads in the photo without harsh edges.
- **Roughness map**: gray image where brighter is rougher. Keep it near the scalar roughness, with joints, seams, worn and wet spots varying it.
- Save as RGB PNG. Power-of-two sizes are safest.

## 5. Images cropped from photos

For pictures, labels, signs, screens and other printed or drawn surfaces whose content a pattern cannot draw:

1. Pick the photo where the surface is most frontal and least occluded. Use the prepared upright photos, not raw sensor images.
2. Find the surface corners in the photo. If it is seen at an angle, rectify it with a perspective transform (`Image.transform(size, Image.PERSPECTIVE, coeffs, Image.BICUBIC)`) to a flat rectangle at the surface's real aspect ratio.
3. Crop, resize to at most 1024 px on the long side, save as PNG in `source/`.
4. Apply it as `maps.color` on a thin slab or face of the real size, with `normalize_uvs = True` and repeat (1, 1) so the image spans the face once.
5. Photo content carries baked lighting. Do not brighten it twice.

Use only the bundle's photos as image sources. Do not fetch images from the network.

## 6. Texture scale and orientation

- With `normalize_uvs = True` each face spans the image once, and repeat is the tile count across that face: repeat = face size / real unit size. Check the largest faces.
- With `normalize_uvs = False` UVs are meters across a planar face, multiplied by repeat. Repeat 1 means one image per meter. Use this where one pattern must run continuously over several faces at one scale.
- On a vertical face the image top is up. On a horizontal face the image top is the far side (+Y in cad). Rotate by 90 degrees where the pattern must run the other way.
- A cylinder wraps once around, with a closed seam.
- Pick repeat so one pattern unit is as large as in the photo. Count units along a visible edge in the comparison image.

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

- Put lights where the real fixtures are. Read positions from the photos and the shell dimensions, in room meters.
- Recessed ceiling fixtures: a SpotLight at the fixture pointing straight down, about 25 cd, angle about 55 degrees (0.96 rad), penumbra 0.9, decay 2.
- Lamps, sconces, pendant shades: a PointLight inside the shade, warm color. Make the shade geometry emissive (`pbr = pbr.override(emissive="#ffd9a0", emissive_intensity=...)`) so it reads as lit.
- Windows and daylight: a RectAreaLight at the opening facing in, or a DirectionalLight with a far target, cool color. Window glass is a transmissive material.
- Add one low HemisphereLight as fill, sky and ground colors near the wall and floor colors, so no surface is black.
- Use at most two shadowed spots plus one shadowed point light. More costs time and gains little.
- Match the light color to the photo: a warm fixture is a warm light.

## 9. Rendering settings

Set in `renderer`, `environment` and `postprocessing`:

- Tone mapping `AgX`, exposure near 1, then adjust exposure until overall brightness matches the photo. Output color space `srgb`.
- Shadows on, `PCFShadowMap`, rendered once because nothing moves (`autoUpdate: false`, `renderOnce: true`).
- Environment: use the room itself (`recipe: cube-capture-pmrem`, `center` at the room center, `intensity` about 1). It gives warm bounce light from the room's own surfaces and works far better than a generic studio environment.
- Ambient occlusion in `postprocessing` with radius about 0.35 m.
- Mirrors: the optional `mirrors` list holds items of two kinds. `plane`: `part`, `shape` (`circle` or `rect`), `position`, `quaternion`, `color`, `textureSize` [w, h], and `radius` or `width` and `height`. `environment`: `meshes` (part names), `at` [x, y, z], `size` (integer). The mirror surface is metalness 1, roughness near 0.
- The comparison viewer reads only `lights`, `cameras`, `environment.center` and `intensity`, and `renderer.toneMappingExposure`. The other render keys are for the product viewer and show no change in the comparison images.
- Never judge brightness from one photo. Compare at least three photo cameras.

## 10. Shape details that carry the look

Material and light do not fix wrong shapes. In CAD:

- **Walls and openings.** A doorway reaching the floor is a notch in the wall, not a hole inside it. An opening above the floor is a hole. An arched head is a semicircle of radius half the width. Casings are separate parts. The baseboard stops at the doorway.
- **Corners.** Extend each wall past its end so adjacent walls overlap. At an outside corner (L-shaped rooms) extending pokes into the room: do not extend there, or cap the end with the wall material.
- **Mouldings.** Build crown, baseboard, panel moulding and casings by sweeping a 2D profile along a path. Repeat a profile point to make a hard edge. A hollow cove curves with its center away from the corner, otherwise it bulges.
- **Ceiling steps.** A soffit is a box along the walls that report the lower height. Take its depth from photos and step it with the wall jogs.
- **Wall-attached objects.** Build in a local frame (+X along the wall, +Z up, +Y into the room), then place on the wall. Name them after the wall so they can be hidden with it.
- **Doorways between rooms.** Put a threshold slab inside the wall thickness so no black strip shows.
- **Upholstery.** Filleted boxes, seat cushions with about 6 mm gaps, back cushions tilted about 0.12 rad. Pillows are filleted slabs leaned against backs by about 0.3 rad, facing the likely view, because an edge-on pillow reads as a sheet.
- **Turned shapes** (bowls, shades, stools, pedestals): revolve a profile. **Bent shapes** (arms, chair frames): sweep a circle along a path.
- **Throws and blankets:** a thin sheet draped over the cushion surfaces with a few low folds.
- **Clutter** (piles, books): seeded random scatter of simple solids in a region, denser toward a corner. Never hand-place dozens.
- **Free-standing pieces:** place by footprint from the top view, rotated about the vertical axis so the front faces where the piece faces.

## 11. Pitfalls

- A material without maps exports as plain color. If the comparison looks flat, check the maps are attached, not only built.
- Oversized texture images slow export and the viewer. Share one map between parts.
- Fuse results lose label, color and material. Set them after the last operation.
- A file path as a map value crashes the export. Attach data URIs.
- Do not hide a wrong shape with a texture. Fix geometry first, then material, then light.
- Brightness errors usually come from exposure, environment intensity or hemisphere fill, not from every material color.
- A settings file that breaks a rule of section 8 is rejected whole. Reread the fields of each light and mirror before finishing.
