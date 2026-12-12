# What CAD or GLB cannot hold

| Upstream | Limit | Done instead |
|---|---|---|
| demos/office-v2/index.ts:65 `spot.shadow.focus` | scene-settings.json has no field for it | left out: the shadow map covers the whole cone |
| every `MeshBasicMaterial` | the exporter writes no unlit material | black without reflection, with the color as emission |
| `toneMapped: false` (demos/office-v2/materials.ts:278-279, parts/desk.ts:245) | none in the room viewer: it tone-maps the whole frame, so the flag has no effect there | left out |
| demos/office-v2/items/_shelf-kit.ts:326-343 `envMapIntensity` | GLB has no reflection strength per material | left out: the metals and the glass reflect the room at strength 1, a little duller than upstream |
| demos/office-v2/items/_shelf-kit.ts:341-343 `depthWrite: false` | GLB has no field for it | left out: the viewer decides it from the blend mode |
| demos/office-v2/items/_hd-gear-util.ts `planarUV`, _shelf-kit.ts `planarXY`, `planarXZ` | a face has one fixed UV layout | the picture is redrawn per face; a curved face on which it does not spread evenly (the side wall of a cylinder seen from above) takes the picture's mean color |
| demos/office-v2/items/softboxes.ts `g.userData.physics`, `?blueI=&blueA=` query | no physics tags or URL query in a GLB | left out |
| demos/office-v2/items/wing-floor.ts per-vertex random jitter of bags, rags, bottles (`navy bag`, `rag`) | a B-rep solid has no per-vertex noise | smooth ellipsoids and a rumple surface built from the same noise formula |
| demos/office-v2/items/wing-floor.ts shrink-wrap ripple (flats), tinted bag membranes | thin film is one two-sided face | rippled top face only; sides stay flat |
| demos/office-v2/items/floor-pile.ts:172-186 `blob` superellipsoid, backpack | no superellipsoid solid | rounded boxes (rbox) of the same half extents, no taper at the top |
| demos/office-v2/items/floor-pile.ts `alphaTest: 0.3` (logos, with `transparent: true`) | none: alpha_test reaches the GLB as MASK | `alpha_test=0.3` and opacity 0.999, so the logo cuts out and blends as upstream |
| demos/office-v2/items/aeron-chair.ts:158-196 `clampHighlights`, `pellicleShader` (onBeforeCompile) | GLB holds no shader code | left out: no highlight cap on the metals, no fade of the weave at a distance |
| demos/office-v2/items/aeron-chair.ts:488-552 `envMapIntensity` 0.2 to 1.2 | GLB has no reflection strength per material | left out: every finish reflects the room at strength 1 |
| demos/office-v2/items/aeron-chair.ts:493 `alphaToCoverage` (seat weave) | GLB has no field for it | the seat weave is opaque, its gaps dark; the back weave is blended, and both cast a solid shadow |
| demos/office-v2/items/lounge.ts:75 leather `roughness: 1.3` | a roughness factor over 1 is not valid in GLB | multiplied into the roughness map |
| demos/office-v2/items/lounge.ts:98 `bumpMap` (chenille patch) | GLB has normal maps only | the same picture turned into a normal map |
| demos/office-v2/items/lounge.ts:98,105,106 `polygonOffset` (patch, cap pictures) | GLB has no field for it | the pictures lie a little above the cloth |
| demos/office-v2/items/green-screen.ts:14-77 `cloth.bin` | a baked mesh, which a CAD document cannot hold | build/green-screen-cloth.glb, written by the item and named in `models`: copy it beside room.glb |
| demos/office-v2/items/desk-gear.ts:365-380 `drill.glb` | a baked mesh, which a CAD document cannot hold | named in `models`; its scaled roughness and `envMapIntensity` 1.1 are lost |
| demos/office-v2/items/desk-gear.ts:257,541,631, desk.ts:562,571 `depthWrite: false` | GLB has no field for it | left out: the viewer decides it from the blend mode |
| demos/office-v2/items/pheasant.ts:275,288,296 `bumpMap` | GLB has normal maps only | the same pictures turned into normal maps |
| demos/office-v2/items/pheasant.ts:95-164 feather strips and cards | a feather is a picture on a sheet | two-sided faces without thickness; a strip is two faces, one per vane |
| demos/office-v2/items/builtins-cabinetry.ts valance `ExtrudeGeometry` bevel | the arch meets the sides in a zero-width sliver: no fillet or chamfer of it survives | plain extrusion, 3 mm chamfer on the long straight rim edges only |
| demos/office-v2/items/builtins-cabinetry.ts shelf-pin holes | a drilled cylinder per hole costs 100k triangles | 8-sided two-sided faces on the wall, 0.4 mm off it |
| demos/office-v2/items/builtins-cabinetry.ts `paintMold` DoubleSide variant | a solid needs no second side | merged into `cabinet-paint` |
| demos/office-v2/items/builtins-floor-clutter.ts:35-40 bin walls | upstream walls are one-sided quads | 2.5 mm thick tapered solids |
| demos/office-v2/items/builtins-floor-clutter.ts:74-80 foil blobs `flatShading` | GLB has no flat shading flag | loose triangles with two sides, each corner moved on its own, so the faces stay flat |
| demos/office-v2/items/builtins-floor-clutter.ts:33 bin lid `RoundedBoxGeometry` | a 5 mm fillet on a 12 mm lid costs triangles | plain box |
| demos/office-v2/items/plant.ts planter ribs | CAD normals follow the true surface; averaged vertex normals hide the 5 mm ribs upstream, except in the outline | the same ribs, which also show in the shading |
| demos/office-v2/items/plant.ts:184 `envMapIntensity` 0.35, `bumpMap` (leaves) | GLB has no reflection strength per material and normal maps only | reflects the room at strength 1; the same picture turned into a normal map |
| demos/office-v2/items/plant.ts leaf outline | the leaf is one smooth face, not a coarse grid | rounded ends where upstream shows polygon corners |
| demos/office-v2/items/door-corner.ts:387 `envMapIntensity` 2.2, `depthWrite: false` (print glass) | GLB has no field for either | reflects the room at strength 1; the viewer decides the depth write from the blend mode |
| demos/office-v2/items/door-corner.ts jacket cloth and sleeves | CAD normals follow the true surface, so creases shade harder than with averaged vertex normals | a B-spline softened to the averaged slopes: the outline bumps are a little lower |
| demos/office-v2/items/shelf-props.ts bin cables (`tangle`) | a CAD sweep fails at the sharpest turns of the random path | the same paths without those points: fewer bends and loops |
| demos/office-v2/items/shelf-props.ts card-catalog cup pulls | the pull lies in the plane of the drawer front and flickers | the same half disc 0.2 mm in front of it |
| demos/office-v2/items/shelf-props.ts small lathes (loving cup, bucket hat, bottle lid, cup lid, bowl, headphones) | CAD normals follow the true surface; upstream averages them across profile corners | corners rounded a little, so hat crown, cup knop and cup lid look softer and the bottle thread shows more |
| demos/office-v2/items/shelf-props.ts LED panel and blue LED `toneMapped: false` | GLB has no tone mapping flag | emissive colour matched by eye; the blue strip is a little paler |
| demos/office-v2/items/shelf-props.ts mini-keyboard keycaps `RoundedBoxGeometry` | the triangle limit | the edge that stands on the board is sharp |
| demos/office-v2/items/shelf-props.ts GH and JS badges | the two badges overlap in one plane and flicker | GH is 0.3 mm in front |
| demos/office-v2/items/skateboards.ts:87 deck rail | upstream rail triangles face inward, so the far inner side shows | closed solid that faces outward: the pale ply band looks fuller |

Small differences left on purpose after the side-by-side pictures of 2026-12-12: the ribs of the white planter show more than upstream, and the green lamps of the rack under the desk are brighter.
