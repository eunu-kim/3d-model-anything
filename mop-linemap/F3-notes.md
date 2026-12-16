# F3 Notes: Skill Text — Remove Own Advice, Restore True Upstream Advice

## 1. Summary

- Edited `mop-linemap/port_skill.py` (`EDITS`: 65 -> 63; deleted old #57 and old #64, updated #11, #12, #17, #22, #36, #41, and #61 -> #60).
- Regenerated the 4 shared skill files via `python mop-linemap/port_skill.py .`:
  - `.agents/skills/scan-to-cad/SKILL.md`
  - `.agents/skills/scan-to-cad/references/project-layout.md`
  - `.agents/skills/scan-to-cad/references/modeling.md`
  - `.agents/skills/scan-to-cad/references/advanced-modeling.md`
- Updated `mop-linemap/maps/skill-edits.tsv` for the new numbering (`1..63`).
- Left `.agents/skills/scan-to-cad/references/scene-settings.md` and all other edits/files untouched.

## 2. Per-Item Changes and Upstream Alignment

Numbers are pre-edit numbers from `python mop-linemap/skilledits.py mop-linemap/port_skill.py show` (with new numbers where shifted).

### Item 1 — Take out our own advice; Item 2 — Put back true upstream advice

| Old # -> New # | File | Changed lines (`.agents/skills/scan-to-cad/...`) | Upstream lines they equal (`.agents/skills/scan-to-threejs/...`) | Viewer/code verification |
|---|---|---|---|---|
| 11 -> 11 | `SKILL.md` | L41: removed `PHOTO_DIR=data/web-assets/cad-glb/photos ` so line reads `CAP_URL=http://localhost:5188 "$S/cmp_photo.sh" cad-glb 0 13 26` | `SKILL.md:37` (`CAP_URL=http://localhost:5188 "$S/cmp_photo.sh" my-room 0 13 26`, differing only in room id `cad-glb`) | `.agents/skills/scan-to-threejs/scripts/capture_env.sh:14` sets `PHOTO_ROOT="$SCAN_PROJECT_ROOT/data/web-assets"`, and `cmp_photo.sh:9` defaults `PHOTOS=${PHOTO_DIR:-$PHOTO_ROOT/$ROOM/photos}`, which equals `data/web-assets/cad-glb/photos`. |
| 12 -> 12 | `SKILL.md` | L46: `favor one part per material, reused shapes and idle rendering` -> `favor batching, reused shapes and idle rendering` | `SKILL.md:42` (`favor batching, instancing and idle rendering`; `batching` and `idle rendering` match upstream) | `demos/cad-glb/index.ts:246-249` implements `optimize(opts)` using `batchStatic(...)`; called in `apps/room-viewer/src/main.ts:201`, `apps/room-viewer/tools/capture.ts:121`, and `apps/room-viewer/src/play/main.ts:58`. |
| 17 -> 17 | `references/project-layout.md` | L16: restored `` `npm run build` checks TypeScript and creates the viewer build; `npm run preview` serves it. `` after `for the viewer.` | `references/project-layout.md:14` (`` `npm run build` checks TypeScript and creates the viewer build; `npm run preview` serves it. ``) | `package.json:8-9` defines `build` (`tsc && vite build --config apps/room-viewer/vite.config.ts`) and `preview` (`vite preview --config apps/room-viewer/vite.config.ts`); `apps/room-viewer/vite.config.ts:11` sets `publicDir: resolve(repository, 'data/web-assets')`; `demos/index.ts:3` registers `cad-glb`. |
| 22 -> 22 | `references/modeling.md` | L27: removed `, and check its bounds in the built room` so line ends `place it with \`location(...)\` or \`place(...)\`.` | `references/modeling.md:20-22` (CAD frame conversion note remains; removed extra bounds-check advice that upstream does not have) | Own advice removed per Item 1. |
| 36 -> 36 | `references/modeling.md` | L93-94: removed `\n  (\`make_drape\` in \`demos/office_v2_cad/items/lounge.py\`; the cad skill's \`techniques/draped_cloth.py\`)`; shortened `port_skill.py` replacement to `"a PlaneGeometry laid along a CatmullRom curve"` -> `"a thin band laid along a curve"` | `references/modeling.md:89-90` (`that follows the cushion\n  surfaces (seat → cushion front → top → behind), plus a few low-frequency sine folds.` now equals upstream verbatim) | Own advice removed per Item 1. |
| 41 -> 41 | `references/modeling.md` | L109: removed `\n  The sets in \`data/web-assets/textures/\` are used with \`textured(color, set, repeat)\`.` | `references/modeling.md:103-105` (no extra `textured(...)` sentence; only `material.color` -> `the material color` and `(\`canvas_tex\`)` remain) | Own advice removed per Item 1. |
| 57 -> deleted | `references/advanced-modeling.md` | L53: removed `, and build123d lofts, fillets and booleans` (deleted edit #57 from `port_skill.py`) | `references/advanced-modeling.md:52-53` (`custom geometry (lathe/extrude-with-bevel/tube along photo-\ntraced curves),` matches upstream verbatim) | Own advice removed per Item 1; nothing left so edit deleted. |
| 61 -> 60 | `references/advanced-modeling.md` | L62: `Prefer one part per material (\`Parts\`), reused shapes,` -> `Prefer batching, reused shapes,` | `references/advanced-modeling.md:62` (`Optimize runtime without lowering the visual acceptance standard. Prefer batching, instancing,`; `batching` matches upstream) | Same viewer verification as #12 (`demos/cad-glb/index.ts:246-249`, `main.ts:201`, `capture.ts:121`, `play/main.ts:58`). |
| 64 -> deleted | `references/advanced-modeling.md` | L77-78: deleted edit #64 from `port_skill.py`, removing our per-wall/one-part-per-material wording and restoring upstream bullet verbatim: `- Merge static meshes by material (\`packages/room-runtime/batch.ts\`, \`room.optimize()\`), also in play mode (without\n  \`static:true\`, so dynamic bodies stay separate). Viewer may merge bodies too (\`static:true\`).` | `references/advanced-modeling.md:78-79` (exact verbatim match with upstream) | Verified true in viewer code: `demos/cad-glb/index.ts:141` applies `settings.physics` to `o.userData.physics`; `demos/cad-glb/index.ts:246-249` implements `optimize(opts)` calling `batchStatic(..., { mergeDynamic: !!opts?.static })` (identical to `demos/office-v2/index.ts:150-153`); `apps/room-viewer/src/play/main.ts:58` calls `if (!q.has('nobatch')) room.optimize?.()` (without `static:true`, keeping dynamic bodies separate per `packages/room-runtime/batch.ts:28-34`); `apps/room-viewer/src/main.ts:201` and `apps/room-viewer/tools/capture.ts:121` call `room.optimize?.({ static: true })`. |

## 3. Red and Green Outputs

### Red (before editing `port_skill.py`)

Assertion check against `.agents/skills/scan-to-cad/` before edits (exit code `1`):

```text
FAIL: 11 no PHOTO_DIR=
FAIL: 12 batching, no one part per material
FAIL: 17 npm run preview restored
FAIL: 22 no check its bounds
FAIL: 36 no make_drape/draped_cloth
FAIL: 41 no textured sentence
FAIL: 57 no lofts/fillets/booleans
FAIL: 61 batching, no one part per material
FAIL: 64 room.optimize() play mode restored, no put solids
AssertionError: 9 failed: ['11 no PHOTO_DIR=', '12 batching, no one part per material', '17 npm run preview restored', '22 no check its bounds', '36 no make_drape/draped_cloth', '41 no textured sentence', '57 no lofts/fillets/booleans', '61 batching, no one part per material', '64 room.optimize() play mode restored, no put solids']
```

### Red (after editing `port_skill.py`, before updating `mop-linemap/maps/skill-edits.tsv`)

Command: `python mop-linemap/skilledits.py mop-linemap/port_skill.py check` (exit code `1`):

```text
65 rows, 1 faults
rows must be 1..63 in order
```

### Mutation check (temporarily re-introducing `PHOTO_DIR=` in edit #11, regenerating, asserting)

Exit code `1`:

```text
ok {'SKILL.md': 14, 'references/project-layout.md': 5, 'references/modeling.md': 34, 'references/advanced-modeling.md': 10}
AssertionError: mutation caught: PHOTO_DIR= reappeared in SKILL.md
```

### Green (after restoring edit #11, regenerating, and updating `mop-linemap/maps/skill-edits.tsv`)

1. `python mop-linemap/port_skill.py .` — exit code `0`:
   ```text
   ok {'SKILL.md': 14, 'references/project-layout.md': 5, 'references/modeling.md': 34, 'references/advanced-modeling.md': 10}
   ```
2. 9-item content assertion check — exit code `0`:
   ```text
   PASS: 11 no PHOTO_DIR=
   PASS: 12 batching, no one part per material
   PASS: 17 npm run preview restored
   PASS: 22 no check its bounds
   PASS: 36 no make_drape/draped_cloth
   PASS: 41 no textured sentence
   PASS: 57 no lofts/fillets/booleans
   PASS: 61 batching, no one part per material
   PASS: 64 room.optimize() play mode restored, no put solids
   ```
3. Stop gate `python mop-linemap/skilledits.py mop-linemap/port_skill.py check` — exit code `0`:
   ```text
   63 rows, 0 faults
   ```

## 4. What I Did Not Do, and Why

1. **Edit 25 (`references/modeling.md`, sibling-name clash sentence) — NOT put back:**
   - Upstream text (`scan-to-threejs/references/modeling.md:40-42`):
     > `When the room opens, sibling names are checked once and every clash is listed in one error, with the wall, kind and u/v range of each opening; rename the ids it lists.`
   - Viewer code check:
     - `apps/room-viewer/src/main.ts:155`, `apps/room-viewer/src/play/main.ts:47`, and `apps/room-viewer/tools/capture.ts:25` do call `checkSiblingNames(r.group)` when `cad-glb` opens.
     - However, in `packages/room-runtime/names.ts:35-43, 64-98`, reporting the **wall, kind, and u/v range of each opening** (as well as validating `OPENING_ID` format and catching clashes on `casing: false` openings) relies exclusively on `parent.userData.openings` and `child.userData.opening`.
     - Only Three.js `packages/room-runtime/walls.ts:173, 200, 206, 218` populates `userData.openings` and `userData.opening`. Neither `packages/room_runtime_cad/walls.py` nor `demos/cad-glb/index.ts` populates them (`demos/cad-glb/index.ts:159, 169` sets `openings: []`).
     - Therefore, for a CAD room, `checkSiblingNames` never lists the wall, kind, and u/v range of each opening and never catches bad or uncased opening ids (at most it can emit `duplicate sibling '<name>' x<count> under '<parent>'` for duplicate `child.name`). Putting back the upstream sentence would state something false about CAD rooms, so per Item 2 ("If it is not true for the CAD room, do not put it back and say so"), Edit 25 was left untouched.
2. **All other edits in `port_skill.py` and `.agents/skills/scan-to-cad/references/scene-settings.md` — NOT touched:**
   - Per Item 3 and Section 3, only the named edits were changed; concurrent changes in `scene-settings.md` and other worktree files by sibling tickets were left alone.
