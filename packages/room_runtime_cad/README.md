# room_runtime_cad

The functions of `packages/room-runtime`, for rooms made in CAD (build123d + cad). Same names in snake_case, same argument order.

## Frames
- Arguments of every function here are in the ROOM frame: metres, +Y up, angles in radians, as in the scan and in scene-settings.json.
- Returned shapes and raw build123d are in the CAD frame: millimetres, +Z up.
- Room (x, y, z) m = CAD (1000x, -1000z, 1000y) mm. `cad_pt` and `cad_dir` are the only crossing. A turn about room +Y is the same turn about CAD +Z.
- Returned shapes are new objects with `.label` and `.material`. `place(shape, pos)` and `shape.moved(location(...))` keep both.

## helpers.py
| Function | Use |
|---|---|
| `cad_pt(x, y, z)` or `cad_pt(p)` | room point to `bd.Vector` in mm |
| `cad_dir(x, y, z)` or `cad_dir(d)` | room direction to `bd.Vector` |
| `location(pos=(0,0,0), rot=(0,0,0), order="XYZ")` | `bd.Location` of `position.set` + `rotation.set` (with its order letters) |
| `basis(pos, x, y, z)` | `bd.Location` of `makeBasis(x, y, z)` + position |
| `look_at(pos, target, up=(0,1,0))` | `bd.Location` of `Object3D.lookAt` (local +z to the target) |
| `mesh(shape, material, name=None, metric=True)` | set material and label; textures get their size per metre on curved faces |
| `place(shape, pos, rot_y=0)` | move a shape that was built at the origin |
| `group(name, children, at=None)` | labelled compound; gives unlabelled and equal children unique labels. `at`: a Location |
| `Parts()` `.push(at) .pop() .add(shape, material=None, at=None, name=None) .children() .build(name, at=None)` | the port of Batch: plain solids of one material become one part |
| `box(size, center, material, name=None)` | box |
| `box_span(min, max, material, name=None)` | box between corners |
| `cushion(size, center, radius, material, name=None)` | box with all edges rounded (RoundedBoxGeometry) |
| `cylinder(radius, height, center, material, segments=24, radius_bottom=None, name=None)` | cylinder, cone; up to 8 segments a prism |
| `rod(a, b, radius, material, name=None, radius_b=None)` | cylinder between two points |
| `sphere(radius, center, material, scale=(1,1,1), name=None)` | sphere, ellipsoid |
| `tube(points, radius, material, name=None, closed=False)` | round rod on the same Catmull-Rom curve as three |
| `lathe(points, material, name=None, wall=None, angle=2*pi)` | revolve `[radius, y]` points. Open ends are closed to the axis; `wall=` makes a thin open body; last point = first point makes a ring |
| `sweep(profile, path, plane_normal, closed=False)` | moulding with mitered corners; returns a solid, pass it to `mesh()` |
| `arc(cx, cy, r, a0, a1, steps=6)` | circle points; sweep, lathe and outline make a true arc of them |
| `outline(points, holes=(), soft=0)` | flat face from `[x, y]` points, for `extrude` |
| `rrect(w, h, r, center=(0,0))` | rounded rectangle face, for `extrude` |
| `extrude(face, depth, material, name=None, bevel=0)` | ExtrudeGeometry: face in room xy, from z = 0 to z = depth |
| `pillow(size, material, name=None)` | throw pillow, stands in room xy |
| `mesh(bd.Compound([solids]), material, name)` | several solids as one part; pass `material=None` to the functions that make them |
| `catmull_rom(points, closed=False)` | Bezier control points of the curve, for other sweeps |

## materials.py
| Function | Use |
|---|---|
| `tex(path, repeat=1, rotation=0)` | texture file `'oak_diff.jpg'`, `'office-v2/x.jpg'` or `'/textures/...'`. repeat: number or `(x, y)` |
| `canvas_tex(w, h, draw, repeat=1)` | texture drawn by `draw(c, w, h)`; `c` is a `Canvas` |
| `image_tex(image, repeat=1, jpeg=None)` | texture from a PIL image or an array 0..255 |
| `height_tex(height, strength=1, repeat=1, wrap=True)` | normal map from a height array |
| `Texture.repeated(repeat)`, `Texture.image()` | same picture with another repeat; the PIL image |
| `pbr(name, color=, roughness=1, metalness=0, map=, normal_map=, normal_scale=1, roughness_map=, metalness_map=, emissive=, emissive_intensity=, emissive_map=, ao_map=, alpha_map=, side=, fit=False, **values)` | MeshStandardMaterial and MeshPhysicalMaterial (clearcoat, sheen, sheen_color, transmission, ior, opacity ...) |
| `basic(name, color="#ffffff", intensity=1, map=None, alpha=None, additive=False, **values)` | MeshBasicMaterial; intensity above 1 is an HDR color; `alpha`: RGBA texture for a soft glow; `additive=True`: AdditiveBlending |
| `additive_names()` | write this list to scene-settings.json `additive`; the viewer blends these materials by name |
| `textured(color, set, repeat=1, diffuse=True, normal_scale=1, roughness=1, side=None, name=None, **values)` | the texture set `<set>_diff/_nor/_rough.jpg` |
| `tint(material, name, repeat=None, **changes)` | copy with another name, repeat or values |
| `plaster(color, name)` | wall paint with plaster relief |
| `materials()` | the shared palette: `.oak`, `.brass`, `.wood_floor` ... (`.names()`) |
| `LazyPalette({name: function})` | a palette whose materials are made on first use |
| `COLORS`, `DOUBLE`, `mulberry32(seed)` | scan colors, `side=DOUBLE`, the same random sequence as upstream |

- `fit=True`: the picture covers each face once (label, screen, print). Put it on the front face only: `cad.build123d.paint(shape, [face], material)`.
- `fit=False`: repeats are per metre. Where upstream uses the raw 0..1 UV of a geometry with a repeat, divide the repeat by the size in metres.
- A cut-out picture (`alphaTest` without `transparent`): `alpha_test=0.5`. It stays a hard cut-out in the GLB; `opacity` below 1 blends.
- `sheen` needs `sheen_color`. GLB has no field for the strength, so `pbr` multiplies the color by it.
- Make a material once and share it. Two materials with one name are two finishes in the file.

## Canvas (canvas.py)
CanvasRenderingContext2D in snake_case: `fill_style`, `stroke_style`, `line_width`, `line_cap`, `global_alpha`, `font` (`"bold 30px Arial"`), `text_align`,
`text_baseline`, `shadow_*`, `global_composite_operation`, `filter_blur` (pixels); `save restore translate rotate scale transform`, `begin_path move_to line_to
quadratic_curve_to bezier_curve_to arc ellipse rect round_rect close_path`, `fill stroke clip`, `fill_rect stroke_rect clear_rect`, `fill_text stroke_text
measure_text`, `create_linear_gradient create_radial_gradient` (`add_color_stop`), `draw_image`, `get_image_data put_image_data` (arrays).

## Test
`python3 packages/room_runtime_cad/test_helpers.py` with PYTHONPATH = repository root, in an environment that has `cad` and `build123d`.

## Walls (`walls.py`)

| Function | What |
|---|---|
| `Opening(id, kind, u0, u1, v0, v1=0, casing=False, spring=0)` | kind "rect" (v1, casing) or "arch" (spring) |
| `WallDef(name, origin, u, n, length, thickness, openings, panels, baseboard_gaps, height, crown, ext, material, trim_material)` | a wall, seen from the room |
| `wall_point(w, u, v, out=0)` | room point on the wall |
| `wall_location(w, u=0, v=0, out=0)` | location of a thing on the wall: local x along the wall, y up, z into the room |
| `wall_parts(w, m=None, ext=.3)` | list of parts: slab, panels, crown, baseboards, casings, arched windows |
| `build_wall(w, m=None, ext=.3)` | the same as a compound `wall-<name>` |
| `wall_shadows()` | merge this dict into scene-settings.json `shadows`; the viewer turns off `castShadow` on window glass |

## Texture origin and memory

- A metre texture starts at the part's own origin, before its location. `box` and `box_span` are built around their centre, so there it starts at the
  centre. To start a picture at a corner, use `extrude(outline(points), ...)` with the corner at (0, 0) and then `place`.
- Every part and every painted face carries a full copy of its textures through a build (about 1 MB each). Put the solids of one material into one
  part: `mesh(bd.Compound([solids]), material, name)`, or `Parts`.
- On multi-face round parts (lathes, tubes, cylinders with 8 segments or fewer), repeats match Three.js per face, but the GLB has no offset for a face, so the picture starts again at each face.
