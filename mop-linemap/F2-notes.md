# Ticket F2 Notes: Viewer Room and Example Office Fixes

## Baseline Type Check

Command:
```
docker run --rm --name mop-f2-tsc --network none -v "F:/Github/MoP/_wt/078-line-port/demos:/opt/3dma/demos:ro" -v "F:/Github/MoP/_wt/078-line-port/packages:/opt/3dma/packages:ro" -v "F:/Github/MoP/_wt/078-line-port/apps:/opt/3dma/apps:ro" -w /opt/3dma --entrypoint npx mop/room-cad:078 --no-install tsc --noEmit
```
Exit code: `0` (clean baseline, no output).

---

## Item 1: Ambient Occlusion Default

### Changed lines
- `demos/cad-glb/index.ts:232-233`:
  ```ts
        // no AO section (or no ao.intensity) uses DEFAULT_AO (intensity 0.85); enabled: false turns AO off
        ao: pp.ao?.enabled === false ? { intensity: 0 } : (pp.ao ?? undefined),
  ```
- `.agents/skills/scan-to-cad/references/scene-settings.md:26`:
  ```markdown
  | `postprocessing.ao` {`radius`, `distanceExponent`, `thickness`, `scale`, `samples`, `intensity`, `halfRes`, `denoise`, `enabled`} | `render.ao` | omitted or no `intensity` uses the default (0.85); `enabled: false` turns AO off; modeling.md §7 |
  ```

### Upstream lines they equal
- `upstream/main:packages/room-runtime/render.ts:11`:
  `const DEFAULT_AO: Required<AOSettings> = { radius: 0.35, distanceExponent: 1.5, thickness: 1, scale: 1.1, samples: 16, intensity: 0.85, halfRes: false };`
- `upstream/main:packages/room-runtime/render.ts:135-140`:
  `const setAO = (s: AOSettings = {}) => { const o = { ...DEFAULT_AO, ...s }; ... ao.blendIntensity = o.intensity; scenePass.aoEnabled = o.intensity > 0; ... }`
- `upstream/main:packages/room-runtime/render.ts:220`:
  `pipeline?.setAO(r.ao);`

### Input and value reaching Three.js
| Input | Upstream (`render.ts`) | Ours before (`cad-glb`) | Ours after (`cad-glb`) |
|---|---|---|---|
| Omitted AO (`{}` / `render.ao = undefined`) | `ao.blendIntensity = 0.85`, `scenePass.aoEnabled = true` | `render.ao = { intensity: 0 }` -> `ao.blendIntensity = 0`, `scenePass.aoEnabled = false` | `render.ao = undefined` -> `ao.blendIntensity = 0.85`, `scenePass.aoEnabled = true` |
| Partial AO (`postprocessing.ao = { radius: 0.45 }`) | `ao.blendIntensity = 0.85`, `scenePass.aoEnabled = true`, `radius = 0.45` | `render.ao = { intensity: 0, radius: 0.45 }` -> `ao.blendIntensity = 0`, `scenePass.aoEnabled = false` | `render.ao = { radius: 0.45 }` -> `ao.blendIntensity = 0.85`, `scenePass.aoEnabled = true`, `radius = 0.45` |
| Disabled AO (`postprocessing.ao = { enabled: false }`) | `render.ao = { intensity: 0 }` -> `ao.blendIntensity = 0`, `scenePass.aoEnabled = false` | `render.ao = { intensity: 0 }` -> `ao.blendIntensity = 0`, `scenePass.aoEnabled = false` | `render.ao = { intensity: 0 }` -> `ao.blendIntensity = 0`, `scenePass.aoEnabled = false` |

### Red output (before edit)
```text
  [item1-omit] room.render.ao={"intensity":0} -> blendIntensity=0, aoEnabled=false
FAIL item1: omitted postprocessing.ao -> DEFAULT_AO intensity 0.85, aoEnabled true: Expected values to be strictly equal:
+ actual - expected
+ { intensity: 0 }
- undefined
  [item1-partial] room.render.ao={"intensity":0,"radius":0.45} -> blendIntensity=0, aoEnabled=false, radius=0.45
FAIL item1: postprocessing.ao without intensity -> DEFAULT_AO intensity 0.85, radius preserved: Expected values to be strictly equal:
0 !== 0.85
```

### Green output (after edit)
```text
  [item1-omit] room.render.ao=undefined -> blendIntensity=0.85, aoEnabled=true
PASS item1: omitted postprocessing.ao -> DEFAULT_AO intensity 0.85, aoEnabled true
  [item1-partial] room.render.ao={"radius":0.45} -> blendIntensity=0.85, aoEnabled=true, radius=0.45
PASS item1: postprocessing.ao without intensity -> DEFAULT_AO intensity 0.85, radius preserved
  [item1-disabled] room.render.ao={"intensity":0} -> blendIntensity=0, aoEnabled=false
PASS item1: postprocessing.ao { enabled: false } -> off (intensity 0, aoEnabled false)
ITEM1_EXIT=0
TSC_EXIT=0
```

Mutation check (removed `pp.ao?.enabled === false ? { intensity: 0 } :` guard): `FAIL item1: postprocessing.ao { enabled: false }` (`0.85 !== 0`, exit `1`), then restored.

---

## Item 2: Anisotropy

### Changed lines
- `demos/cad-glb/index.ts:12`:
  ```ts
  import { stripeTexture } from '../../packages/room-runtime/materials';
  ```
- `demos/cad-glb/index.ts:121-129`:
  ```ts
      const probe = stripeTexture(), anisotropy = probe.anisotropy;
      probe.dispose();
      gltf.scene.traverse((o) => {
        const m = o as THREE.Mesh;
        if (!m.isMesh) return;
        // sharp at a low angle (floors, rugs, table tops), as the runtime's own textures are
        for (const mat of Array.isArray(m.material) ? m.material : [m.material])
          for (const v of Object.values(mat)) if (v instanceof THREE.Texture) v.anisotropy = anisotropy;
  ```

### Upstream lines they equal
- `upstream/main:packages/room-runtime/materials.ts:20-24,49,107`:
  `let anisotropy = 8; export function setMaxAnisotropy(value: number) { anisotropy = value; }`
  `t.anisotropy = anisotropy;` (lines 49 and 107).
- Called by `apps/room-viewer/src/main.ts:42` and `apps/room-viewer/src/play/main.ts:40`:
  `setMaxAnisotropy(renderer.capabilities.getMaxAnisotropy());`

### Input and value reaching Three.js
| Input | Upstream (`materials.ts`) | Ours before (`cad-glb`) | Ours after (`cad-glb`) |
|---|---|---|---|
| Viewer with `setMaxAnisotropy(16)` (`renderer.capabilities.getMaxAnisotropy() === 16`), GLB mesh with `MeshStandardMaterial({ map: tex })` | `tex.anisotropy = 16` | `tex.anisotropy = 8` | `tex.anisotropy = 16` |
| Viewer with `setMaxAnisotropy(4)`, GLB mesh with `MeshStandardMaterial({ map: tex })` | `tex.anisotropy = 4` | `tex.anisotropy = 8` | `tex.anisotropy = 4` |

### Comparison against upstream office shell textures (`16`)
Upstream `demos/office-v2/materials.ts:197` hardcodes `t.anisotropy = 16` on office shell textures. With the single rule from `materials.ts`:
- In the interactive viewer (`apps/room-viewer/src/main.ts:42`) and playground (`apps/room-viewer/src/play/main.ts:40`): GLB textures receive `renderer.capabilities.getMaxAnisotropy()`. On standard desktop GPUs reporting `16`, the value equals `16`; on GPUs reporting `< 16` (e.g. `4` or `8`), the JS property equals that hardware cap (which Three.js clamps to at upload anyway).
- In the capture tool (`apps/room-viewer/tools/capture.ts:23`): `room.build()` runs before `new THREE.WebGLRenderer(...)` and `capture.ts` never calls `setMaxAnisotropy(...)`, so `materials.ts` stays at its default `8`. In `capture.ts`, GLB textures therefore receive `8` (matching upstream toolbox textures in `packages/room-runtime/materials.ts`, but differing from upstream `demos/office-v2/materials.ts:197`'s hardcoded `16`). No second rule was added.

### Red output (before edit)
```text
  [item2-16] setMaxAnisotropy(16) -> tex.anisotropy=8
FAIL item2: GLB texture anisotropy follows setMaxAnisotropy(16) and setMaxAnisotropy(4): Expected values to be strictly equal:
8 !== 16
```

### Green output (after edit)
```text
  [item2-16] setMaxAnisotropy(16) -> tex.anisotropy=16
  [item2-4] setMaxAnisotropy(4) -> tex.anisotropy=4
PASS item2: GLB texture anisotropy follows setMaxAnisotropy(16) and setMaxAnisotropy(4)
ITEM2_EXIT=0
TSC_EXIT=0
```

Mutation check (hardcoded `v.anisotropy = 16`): `FAIL item2` on `setMaxAnisotropy(4)` (`16 !== 4`, exit `1`), then restored.

---

## Item 3: Shadow Focus

### Changed lines
- `demos/cad-glb/index.ts:48` (`makeLight`):
  ```ts
      if (l.type === 'SpotLight' && l.shadow?.focus !== undefined) sh.focus = l.shadow.focus;
  ```
- `demos/office_v2_cad/index.py:37,41` (`base_lights`):
  ```python
      shadow = {"mapSize": [1024, 1024], "focus": 0.72, "near": 0.05, "far": 6, "bias": -0.0006, "normalBias": 0.015, "radius": 10, "blurSamples": 16, "intensity": 1}
      for i in SHADOWED:
          x, z, role = POT_LIGHTS[i]
          # 4" LED wafer: a wide cone with full penumbra is close to its Lambertian (cos) beam
          lights.append(light("SpotLight", f"pot-{role}", "#fff0de", 16, (x, pot_height(x, z) - 0.015, z), look=(x, 0, z), shadow=dict(shadow),
  ```
- `demos/office_v4_cad/index.py:59` (`build_office`):
  ```python
              if "shadow" in one:
                  one["shadow"]["focus"] = 1
                  one["shadow"]["radius"] = 3
  ```
- `.agents/skills/scan-to-cad/references/scene-settings.md:53`:
  ```markdown
  When `castShadow` is true, a `shadow` object is required: `mapSize` [w, h], `bias`, `normalBias`, `radius`, `blurSamples`, `near`, `far`, `intensity`. A DirectionalLight may add `left`, `right`, `top`, `bottom` to `shadow`; a SpotLight may add `focus`.
  ```

### Upstream lines they equal
- `upstream/main:demos/office-v2/index.ts:50`:
  `spot.shadow.focus = 0.72;`
- `upstream/main:demos/office-v4/index.ts:78-83`:
  `else if (o instanceof THREE.SpotLight && o.position.y > 1.9) { o.intensity = 12; o.shadow.focus = 1; o.shadow.radius = 3; }`

### Input and value reaching Three.js
| Input | Upstream | Ours before | Ours after |
|---|---|---|---|
| `office-v2` pot light `pot-wing-floor` (`SHADOWED[0]`, `y = 2.185`) | `spot.shadow.focus = 0.72` | No `focus` in JSON & `makeLight` ignored `focus` -> Three.js default `spot.shadow.focus = 1` | `shadow.focus = 0.72` in JSON -> `makeLight` sets `spot.shadow.focus = 0.72` |
| `office-latest` pot light `pot-wing-floor` | `spot.shadow.focus = 0.72` (inherited from `office-v2`) | `spot.shadow.focus = 1` | `shadow.focus = 0.72` (inherited from `office_v2_cad`) -> `spot.shadow.focus = 0.72` |
| `office-v4` ceiling pot light `pot-wing-floor` (`y = 2.185 > 1.9`) | `spot.shadow.focus = 1` (`office-v4/index.ts:82`) | No `focus` in JSON -> accidental default `1` | `shadow.focus = 1` in JSON -> `makeLight` sets `spot.shadow.focus = 1` |

### Red output (before edit)
```text
  [item3-ts] pot-wing-floor.shadow.focus=1, pot-v4.shadow.focus=1
FAIL item3: makeLight copies SpotLight shadow.focus (0.72 and 1): Expected values to be strictly equal:
1 !== 0.72
  [item3-v2] spots=[('pot-wing-floor', None), ('pot-softbox-aisle', None), ('pot-desk-monitors', None), ('pot-desk-mic', None), ('pot-desk-east-end', None)]
FAIL item3-py: office_v2_cad base_lights sets shadow.focus = 0.72: pot-wing-floor: expected shadow.focus == 0.72, got None
  [item3-latest] spots=[('pot-wing-floor', None), ('pot-softbox-aisle', None), ('pot-desk-monitors', None), ('pot-desk-mic', None), ('pot-desk-east-end', None)]
FAIL item3-py: office_latest_cad inherits shadow.focus = 0.72: pot-wing-floor: expected inherited shadow.focus == 0.72, got None
  [item3-v4] spots=[('pot-wing-floor', None, 3), ('pot-softbox-aisle', None, 3), ('pot-desk-monitors', None, 3), ('pot-desk-mic', None, 3), ('pot-desk-east-end', None, 3)]
FAIL item3-py: office_v4_cad sets ceiling SpotLight shadow.focus = 1: pot-wing-floor: expected shadow.focus == 1 in office_v4_cad, got None
```

### Green output (after edit)
```text
  [item3-ts] pot-wing-floor.shadow.focus=0.72, pot-v4.shadow.focus=1
PASS item3: makeLight copies SpotLight shadow.focus (0.72 and 1)
TS_EXIT=0
  [item3-v2] spots=[('pot-wing-floor', 0.72), ('pot-softbox-aisle', 0.72), ('pot-desk-monitors', 0.72), ('pot-desk-mic', 0.72), ('pot-desk-east-end', 0.72)]
PASS item3-py: office_v2_cad base_lights sets shadow.focus = 0.72
  [item3-latest] spots=[('pot-wing-floor', 0.72), ('pot-softbox-aisle', 0.72), ('pot-desk-monitors', 0.72), ('pot-desk-mic', 0.72), ('pot-desk-east-end', 0.72)]
PASS item3-py: office_latest_cad inherits shadow.focus = 0.72
  [item3-v4] spots=[('pot-wing-floor', 1, 3), ('pot-softbox-aisle', 1, 3), ('pot-desk-monitors', 1, 3), ('pot-desk-mic', 1, 3), ('pot-desk-east-end', 1, 3)]
PASS item3-py: office_v4_cad sets ceiling SpotLight shadow.focus = 1
PY_EXIT=0
TSC_EXIT=0
```

Mutation check (set `sh.focus = 1` in `makeLight` and removed `one["shadow"]["focus"] = 1` in `office_v4_cad`): `FAIL item3` (`1 !== 0.72`, `MUT3_TS=1`) and `FAIL item3-py: office_v4_cad` (`got 0.72`, `MUT3_PY=1`), then restored.

---

## Final Verification

1. Stop-gate TypeScript type check:
   - Command:
     ```
     docker run --rm --name mop-f2-tsc --network none -v "F:/Github/MoP/_wt/078-line-port/demos:/opt/3dma/demos:ro" -v "F:/Github/MoP/_wt/078-line-port/packages:/opt/3dma/packages:ro" -v "F:/Github/MoP/_wt/078-line-port/apps:/opt/3dma/apps:ro" -w /opt/3dma --entrypoint npx mop/room-cad:078 --no-install tsc --noEmit
     ```
   - Exit code: `0` (0 errors, no output).
2. TypeScript behavioral check (`test_f2_ts.mjs`): exit code `0`, all 5 checks PASS (last 4 lines):
   ```text
     [item2-4] setMaxAnisotropy(4) -> tex.anisotropy=4
   PASS item2: GLB texture anisotropy follows setMaxAnisotropy(16) and setMaxAnisotropy(4)
     [item3-ts] pot-wing-floor.shadow.focus=0.72, pot-v4.shadow.focus=1
   PASS item3: makeLight copies SpotLight shadow.focus (0.72 and 1)
   ```
3. Python behavioral check (`test_f2_py.py`): exit code `0`, all 3 checks PASS (last 4 lines):
   ```text
     [item3-latest] spots=[('pot-wing-floor', 0.72), ('pot-softbox-aisle', 0.72), ('pot-desk-monitors', 0.72), ('pot-desk-mic', 0.72), ('pot-desk-east-end', 0.72)]
   PASS item3-py: office_latest_cad inherits shadow.focus = 0.72
     [item3-v4] spots=[('pot-wing-floor', 1, 3), ('pot-softbox-aisle', 1, 3), ('pot-desk-monitors', 1, 3), ('pot-desk-mic', 1, 3), ('pot-desk-east-end', 1, 3)]
   PASS item3-py: office_v4_cad sets ceiling SpotLight shadow.focus = 1
   ```

---

## What Was Not Done, and Why

- **`demos/office_latest_cad/index.py` was not edited:** upstream `demos/office-latest/index.ts` does not set `shadow.focus`; it inherits `0.72` from `buildDetailedOffice` (`office-v2`), which `demos/office_latest_cad/index.py` now inherits automatically from `demos/office_v2_cad/index.py`.
- **`packages/room-runtime/materials.ts` was not edited:** it is upstream code outside `touch`. Instead of adding a `getMaxAnisotropy` export there, `demos/cad-glb/index.ts` reads the single-source `anisotropy` value via `stripeTexture()` (immediately disposed) from `packages/room-runtime/materials.ts`.
- **No second anisotropy rule for office shell textures (`16`) or `capture.ts`:** per Item 2 ("report if the result differs from that, do not add a second rule"), `demos/cad-glb/index.ts` applies the single `materials.ts` anisotropy value to all GLB textures and does not touch `apps/room-viewer/tools/capture.ts` (outside `touch`).
- **`scene-settings.md` was not expanded for anisotropy:** anisotropy is not a `scene-settings.json` field, so only the `postprocessing.ao` and `shadow.focus` wording was updated.
- **`demos/office_v2_cad/LIMITS.md` and `demos/office_v4_cad/LIMITS.md` were not edited:** neither file is in `touch`.
- **No changes to concurrent ticket files (e.g. `packages/room_runtime_cad/test_helpers.py`):** left untouched per Section 1.
