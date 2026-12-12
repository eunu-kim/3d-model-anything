# Helper libs of the office items

Ports of `demos/office-v2/items/_*.ts`: same function names in snake_case, same argument order, same constants.

## Rules

- Arguments are metres and radians in the room frame (+Y up). Shapes come back in the CAD frame (mm, +Z up). Matrices are 4x4 room matrices. A `bd.Location` works too.
- Place a shape with `m=` of `add`. Do not move a shape between `planar` (or `slab`, `planar_xy`, `planar_xz`, `planar_uv`) and `add`: the picture would stay behind. `bd.scale` drops the notes of `box_uv`, `planar` and the `edge` faces: give the scale in `m`.
- `seg`, `radial`, `nt` and `nr` are accepted as upstream. They matter only where the text says so: the solids are truly round.
- Give one material object per finish. Every distinct object, and every fitted copy that the collector makes, stores its maps again in the GLB.
- Two kinds of material:
  - `fit=True` (the default of `physical`, `standard`, `gear_materials`, `label_mat`): a picture fills each face once, times its repeat. After `box_uv(shape, scale)` one unit of the pattern is a metre (divided by `scale`).
  - metric (the default of `packages.room_runtime_cad.materials.pbr`, so of `kit_materials` and the `pbr` of `_shelf_kit` too): the pattern is in metres already. It needs no `box_uv`. `planar` has no effect on it.
- A wrong size raises `ValueError`. The text names the cause: a sheet thicker than its bend, a tube thicker than its bend, a bevel over half the depth, a section or profile that crosses itself, a point that is not finite.
- The kernel's `volume` can be 10 % off on cushions, lofts and var_tubes. The shape is right.

## `_lounge_geo.py`

Collector. It replaces upstream's `Batch` and `Prop`:

- `Batch(name="item")`: collects shapes, gives a labelled Compound with one part per material or per named piece.
- `.push(m)`, `.pop()`: transform stack. `.empty`: True when nothing was added.
- `.add(shape, material, m=None, paint=None, name=None)`: `paint={side: material}` with side `edge` (the layers of a sheet) or `top bottom left right front back` of the shape before `m`. `name` makes a part of its own. A mirror or an uneven scale in `m` is baked into the shape.
- `.box(material, size, center, rot_y=0, rot_x=0, rot_z=0, paint=None)`, `.span(material, lo, hi)`, `.cyl(material, r, h, center, axis="y", seg=16, r_bottom=None, open=False)`, `.rounded(material, size, radius, center, rot_y=0, rot_x=0, rot_z=0, paint=None)`, `.tube(material, points, radius, closed=False)`: the wing-floor forms, material first.
- `.build(name=None)`: the Compound at its own origin. It empties the collector.
- `.done(pos=(0,0,0), rot_y=0, rot=None)`: `build()` placed in the room. `rot=(x,y,z)` in YXZ order replaces `rot_y`.

Placement and curves:

- `vec(x=0, y=0, z=0)`: room point.
- `mat4(pos=(0,0,0), rot=(0,0,0), scale=(1,1,1), order="XYZ")`: room matrix.
- `apply(m, p)`: point through a matrix.
- `CatmullRom(points, closed=False, kind="centripetal", tension=0.5)`: `.length`, `.point_at(t)`, `.tangent_at(t)`, `.frames(ts)`; `t` is the fraction of the length.
- `curve(pts, tension=0.5)`: open `catmullrom` curve.

Primitives, centred as three's geometries:

- `rbox(w, h, d, r, seg=3)`: box with all edges rounded.
- `cyl(rt, rb, h, seg=24, open=False)`: cylinder or cone along Y. `open` gives a surface without caps.
- `lathe(pts, seg=32, phi_start=0, phi_length=2*pi)`: `pts` = (radius, y). A profile that does not close on the axis gives a surface.
- `tube_along(c, r, step=None)`: solid tube along a `CatmullRom`. It is made of short straight pieces: `step` = degrees of turn per piece, by default 3 for a thick tube to 5 for a thin one. A higher value saves triangles.
- `tube(pts, r, seg=0, radial=5, closed=False, step=None)`: the same through points.
- `rod(a, b, r0, r1=None, seg=12)`: straight rod or cone between two points.
- `rrect(w, h, r)`: rounded rectangle face in XY, for `extruded`.
- `extruded(shape, depth, bevel=0)`: from z=0 to z=`depth`. The bevel stays inside the depth and the outline.

Pictures:

- `box_uv(shape, scale=1)`: pattern in metres on every face, for a `fit=True` material.
- `planar(shape, uv)`: `uv` maps an N x 3 array of shape points (room frame) to N x 2 picture coordinates.

Surfaces:

- `grid_geo(nu, nv, f, uv="param", flip=False, uv_scale=1)`: sheet through `f(u, v)`. `uv="param"` with a `fit=True` material shows the picture once. Any other `uv` gives a pattern in metres.
- `grid_from_points(nu, nv, pts, uv="param", flip=False, uv_scale=1)`: the same through `(nu+1)*(nv+1)` points.
- `loop_strip(A, B, flip=False, uv_across=1)`: strip between two closed loops with equal point counts.
- `tufted_cushion(a, b, r, t, seam=None, roll=None, n=48, buttons=(), button_depth=None, creases=(), wrinkle=0.0012, seed=7, bulge=0, deform=None, piping_radius=0)`: `Cushion(body, piping, buttons, seam_loop)`. `a`, `b` are half sizes. Add body, piping and buttons each with its own material.
- `plywood_plate(a, b, r, thick, n=32, deform=None, z=0)`: one solid. Paint the layers with `paint={"edge": ply}`.
- `thick_surface(nu, nv, f, thick, flip=False)`: solid sheet. `paint={"edge": ply}` works here too.
- `bend_around_y(R)`, `bend_around_x(R)`: `deform` functions for the two above.
- `loft(c, section, nt=24, nr=16, up_hint=(0,1,0), caps=True)`: `section(t, a)` gives the outline point at angle `a`. `nt` and `nr` set how finely the form is sampled.
- `var_tube(c, radius, nt=40, nr=16, closed_ends=True)`: `radius(t)`. `nt` as in `loft`.
- `sd_round_rect(x, y, a, b, r)`, `sd_round_rect_n(x, y, a, b, r)`, `square_to_round_rect(sx, sy, a, b, r, warp=...)`, `square_loop(n)`: the plane arithmetic under the cushions.

## `_hd_gear_util.py`

Shapes are centred. It re-exports `Batch, box_uv, cyl, extruded, lathe, mat4, planar, rbox, rod, rrect, tube, canvas_tex`.

- `M(x=0, y=0, z=0, ry=0, rx=0, rz=0, s=1)`: room matrix, order YXZ. Note `ry` before `rx`.
- `slab(w, d, t, r, bevel=0.002, curve=6)`: flat rounded slab, y from 0 to `t`. The top shows a picture once.
- `planar_uv(g, w, d, x0=0, z0=0)`: picture from above.
- `tex(name, srgb=True, repeat=0)`: `textures/office-v2/<name>`, with the extension.
- `item(name, x, y, z, ry=0, children=())`: labelled group. Pass `children=batch.build().children`.
- `physical(name, **p)`, `standard(name, **p)`: material by values, snake_case keys of `materials.pbr`.
- `Palette({label: maker})`: lazy materials. `mats.alu_dark` is `aluDark`.
- `gear_materials()`: the shared set.

## `_shelf_kit.py`

`rbox`, `box`, `cyl` STAND on y=0 here. Do not mix them up with the centred ones of the other libs.

- `Prop(name)`: a `Batch` that draws plain finishes as upstream's `Prop` does (darker color, stepped roughness). There is no mass argument.
- `M(pos=(0,0,0), rot=(0,0,0), s=1)`: room matrix.
- `rbox(w, h, d, r, seg=2)`, `box(w, h, d)`, `cyl(rt, rb, h, seg=24, open=False)`: standing shapes.
- `face(w, h, u0=0, v0=0, u1=1, v1=1)`: label plane towards +Z with a part of a picture.
- `tube(pts, r, radial=6, seg=0, closed=False)`: note `radial` before `seg`.
- `planar_xy(g, w, h, cx=0, cy=0, flip_u=False)`, `planar_xz(g, w, d, cx=0, cz=0)`: picture from the front, from above.
- `tex(name, srgb=True, repeat=0, aniso=8)`, `pbr(set, repeat, diff=True, n_scale=1, name=None, **o)`, `label_mat(file, **o)`: texture, mapped finish, printed label.
- `kit_materials()`: the shared set, for example `.old_brass`, `.clear_bin`.
- `tint(m, color, **o)`: recolored copy, one object per color.
- `tangle(rand, cx, cy, cz, w, h, d, n=6, r=0.0035)`: cable heap in a box; `rand = mulberry32(seed)`. A path point that bends tighter than the cable is dropped.

## `_wingfloor_lib.py`

- `Batch`: from `_lounge_geo`. Use its material-first forms.
- `tex(url, color=True, repeat=(1,1))`: by web path, `/textures/...`.
- `pbr(name, repeat=(1,1))`: dict of maps for `materials.pbr(label, **pbr(...), roughness=...)`.
- `canvas_tex`: from `packages.room_runtime_cad.materials`.

## `_lounge_tex.py`

Drawn pictures, each a `Texture` for `map=`:

- `ply_edge_texture()`, `rib_stripe_texture(stripes, base)`, `chrome_pillow_texture()`, `cap_logo_texture()`, `cap_patch_texture()`, `roomba_top_texture()`, `box_label_texture()`.
