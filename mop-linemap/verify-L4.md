# L4 verify raw notes (worktree 1620302afdb37e3f9581472eee6c0fd4271d420a, read only)
Container: docker run --rm --name verify-l4-scratch --network none mop/room-cad:078, /wt ro, /out = this folder. Stopped.
Probes: floor_probe.py -> probe.glb (shell + 2 oak boxes); all_probe.py -> all.glb (one box per office material); glbprobe.py, nodes.py, door.py, dump_all.py, tex_all.py, extras.py.
Key outputs:
- floor material: bcf linear -> #908f8c, rough 1, KHR scale [0.40984,0.43860] on base/mr/normal, normal scale 0.9
- floor normal G (glb) vs 255-G (src): mean abs 0.92 -> green flipped; rows not flipped
- floor top UV = (room x, room z) metres, e.g. CAD (2877.3, 2918.4) -> room (2.8773,-2.9184) uv (2.8773,-2.9184)
- door front (CAD normal -Y): uv (x, -height); back (+Y): uv (-x, -height)
- three r186: GLTFLoader.js:3306 flipY=false; :3695-3701 normalScale (s,s); Texture.js:281 flipY=true default; getTangentFrame B = dP/dv, no flipY term
- GLB extras: nodes carry extras.mop.ref; no bakeId anywhere
- rug: base 2045 px (=409x5), normal 2046 (=341x6), scale 0.2
- every office material colour/roughness/metal/emissive/repeat equals upstream lines (dump_all output)

## Render check by the conductor, same day: one claim of this report is wrong
Claim "relief z-sign reversed on every normal-mapped GLB face": refuted. three 0.186 GLTFLoader.js:3564 turns normalScale.y when the mesh has no tangents, and the GLB has none.
Render of the floor material (upstream against probe.glb, light mirrored with the picture, mean of 0..255): difference 0.425. With the relief turned on purpose: 3.622. Light moved to the other side: 3.575.
What stays: the floor picture is mirrored front to back. No effect on color, grain size or grain direction.
