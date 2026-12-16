# Companion project layout

The 3d-model-anything repository provides a runnable viewer and iPhone app:

- `apps/house-capture/`: iPhone app source (display name: 3D Model Anything).
- `apps/room-viewer/`: viewer and matched-camera capture page.
- `packages/room_runtime_cad/`: the CAD toolbox: geometry helpers, wall builders, materials and drawn textures. Same names as `packages/room-runtime/` in snake_case, same argument order. Its README lists every function.
- `packages/room-runtime/`: the viewer's lighting, rendering and types.
- `packages/room-physics/`: optional interactive physics.
- `demos/<id>/`: modeled room implementations in Python: `index.py` (assembly, lights, scene-settings.json), `shell.py`, `parts/`, `items/`. Examples: `demos/office_v2_cad/`, `demos/office_latest_cad/`, `demos/office_v4_cad/`.
- `demos/cad-glb/`: the viewer room that shows a built `room.glb`; it reads `data/web-assets/cad-glb/`.
- `data/demos/<id>/`: converted room measurements.
- `data/web-assets/`: browser assets, served at the URL root.
- `data/captures-in/`, `data/scans/`, `data/captures/`: ignored personal inputs and output evidence.

Build a room with `cad run demos/<id>/index.py` (`PYTHONPATH` = project root); `cad` is on the path and needs no display server. The first `cad run` in a fresh container loads the CAD kernel (about 30 s, sometimes minutes on a slow disk): give that command a time limit of several minutes. Run `npm ci`, then `npm run dev` from the project root for the viewer. `npm run build` checks TypeScript and creates the viewer build; `npm run preview` serves it. The public demo contains only the detailed office. It intentionally excludes raw reference scans and photo collections. Add your own assets and room files to use Scan/Overlay and photo comparisons ([scene-settings.md](scene-settings.md)).

Capture is available at `/tools/capture.html`. `cap.sh`, `cmp.sh`, and `cmp_photo.sh` detect this repository layout from the working directory. Set `CAP_URL=http://localhost:5188` for the default viewer server. Override `CAP_OUT`, `PHOTO_DIR`, `CAP_SESSION`, or `CAP_QUERY` as needed. Outside this layout helpers default to `captures/` and `public/<room-id>/photos/`; they do not create a viewer application.

Use `../../scan-to-threejs/assets/BRIEF.example.md` as a fictional modeling-brief outline. Use the toolbox and the example implementations; `demos/office_v2_cad/LIMITS.md` lists what a CAD GLB cannot hold.

Python conversion and house-import helpers use the standard library. Image preparation and comparisons need Pillow; mesh reconstruction needs NumPy/Open3D/Pillow; light analysis needs NumPy/Pillow. Measurement helpers resolve Node dependencies from the target project's installation. Install dependencies in a project environment rather than changing system Python.

The app export contract is documented in `apps/house-capture/README.md`; the Codable models are `HouseProject.swift` and `ScanBundle.swift`. Do not rename serialized keys or format IDs merely because the app's public name changed.
