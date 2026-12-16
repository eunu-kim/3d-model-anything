import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { PLYLoader } from 'three/addons/loaders/PLYLoader.js';
import { appURL } from '../../apps/room-viewer/src/asset-base';
import { RectAreaLightUniformsLib } from 'three/addons/lights/RectAreaLightUniformsLib.js';
import type { BuiltRoom, PhotoPose, RoomModule, V3 } from '../../packages/room-runtime/types';
import type { WallDef } from '../../packages/room-runtime/walls';
import { batchStatic } from '../../packages/room-runtime/batch';
import { box, place } from '../../packages/room-runtime/helpers';

// Experiment (078): a room that scan-to-cad built as a GLB plus scene-settings.json, served from
// /cad-glb/. The GLB root node already carries the cad frame (-90 deg X, 0.001 scale): used as-is.
// Settings are metres, +Y up (CONTRACT/ref/scene_settings.py). Every BuiltRoom field is filled from them.
// Names as scan-to-cad SKILL.md "Viewer files" defines them (labels survive in node.userData.name; `/` is stripped from node.name):
//   files in /cad-glb/: room.glb, scene-settings.json, photos/NNNN.jpg, reference.glb or reference.ply (scan), room.json (layout)
//   reference {offset, rotY}: scan frame -> room frame (modeling.md §1 SCAN_OFFSET); no scan file: RoomPlan boxes from room.json;
//   reference false: no reference on purpose
//   settings: walls[{part,...}] + ceiling[labels] + wallTop (a wall part is the wall compound, mounted things inside it),
//   shadows {part label: [cast, receive]}, physics {part label: tag} -> userData.physics, mirrors, postprocessing.ao/bloom,
//   environment.size/bounces/neutral, renderer.shadowMap, walk.floor, cameras.walk/walkLook.
// Fallback when `walls` is absent (label convention): leaf label `wall-<N>` (or `wall_<N>`) is a wall slab, parts with a
// `wall-<N>` token hang on it; leaf `floor` gives the walk footprint; leaf starting `ceiling` hides above wallTop.
type Light = Record<string, any> & { type: string };

function makeLight(l: Light): THREE.Light {
  const color = l.color ?? '#ffffff', i = l.intensity ?? 1;
  let o: THREE.Light;
  switch (l.type) {
    case 'HemisphereLight': o = new THREE.HemisphereLight(color, l.groundColor ?? '#444444', i); break;
    case 'RectAreaLight': o = new THREE.RectAreaLight(color, i, l.width ?? 1, l.height ?? 1); break;
    case 'SpotLight': o = new THREE.SpotLight(color, i, l.distance ?? 0, l.angle ?? Math.PI / 3, l.penumbra ?? 0, l.decay ?? 2); break;
    case 'PointLight': o = new THREE.PointLight(color, i, l.distance ?? 0, l.decay ?? 2); break;
    case 'DirectionalLight': o = new THREE.DirectionalLight(color, i); break;
    case 'AmbientLight': o = new THREE.AmbientLight(color, i); break;
    default: throw new Error(`cad-glb: unknown light type ${l.type}`);
  }
  if (l.name) o.name = l.name;
  if (l.position) o.position.fromArray(l.position);
  if (l.quaternion) o.quaternion.fromArray(l.quaternion);
  if (l.castShadow && 'shadow' in o) {
    o.castShadow = true;
    const sh = (o as THREE.SpotLight).shadow;
    if (l.shadow?.mapSize) sh.mapSize.fromArray(l.shadow.mapSize);
    for (const k of ['bias', 'normalBias', 'radius', 'blurSamples', 'intensity'] as const) if (l.shadow?.[k] !== undefined) (sh as any)[k] = l.shadow[k];
    if (l.type === 'SpotLight' && l.shadow?.focus !== undefined) sh.focus = l.shadow.focus;
    for (const k of ['near', 'far'] as const) if (l.shadow?.[k] !== undefined) sh.camera[k] = l.shadow[k];
    if (l.type === 'DirectionalLight') for (const k of ['left', 'right', 'top', 'bottom'] as const) if (l.shadow?.[k] !== undefined) (sh.camera as unknown as THREE.OrthographicCamera)[k] = l.shadow[k];
  }
  return o;
}

const TONE: Record<string, THREE.ToneMapping> = { AgX: THREE.AgXToneMapping, Neutral: THREE.NeutralToneMapping, ACESFilmic: THREE.ACESFilmicToneMapping,
  Linear: THREE.LinearToneMapping, Reinhard: THREE.ReinhardToneMapping, Cineon: THREE.CineonToneMapping, None: THREE.NoToneMapping };
const SHADOW: Record<string, THREE.ShadowMapType> = { PCFShadowMap: THREE.PCFShadowMap, PCFSoftShadowMap: THREE.PCFShadowMap, VSMShadowMap: THREE.VSMShadowMap, BasicShadowMap: THREE.BasicShadowMap };
const UP = new THREE.Vector3(0, 1, 0);

/** RoomPlan boxes (walls and objects of the room JSON) as the schematic reference, referenceKind 'layout' */
function layoutBoxes(l: any, wallTop: number): THREE.Group {
  const g = new THREE.Group(), mat = new THREE.MeshBasicMaterial({ color: '#8fb3c9', transparent: true, opacity: 0.4, depthWrite: false });
  for (const w of l.walls ?? []) {
    const h = w.height ?? wallTop, mid: V3 = [(w.a[0] + w.b[0]) / 2, h / 2, (w.a[1] + w.b[1]) / 2];
    g.add(place(box([w.length, h, 0.02], mid, mat), mid, Math.atan2(-w.u[2], w.u[0]))); // box X along u
  }
  for (const o of l.objects ?? []) g.add(place(box(o.size, o.center, mat), o.center, o.rotY));
  return g;
}

/** v2 bundle mesh/room-N.ply (house-capture.md): colored by `class` when present, else by its own vertex colors */
function plyReference(geo: THREE.BufferGeometry): THREE.Object3D {
  const cls = geo.getAttribute('class');
  if (cls) {
    const c = new THREE.Color(), col = new Float32Array(cls.count * 3);
    for (let i = 0; i < cls.count; i++) c.setHSL((cls.getX(i) * 0.618) % 1, 0.55, 0.55).toArray(col, i * 3);
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  }
  return new THREE.Mesh(geo, new THREE.MeshBasicMaterial());
}

const labelOf = (o: THREE.Object3D): string => (o.userData.name ?? o.name) as string;
const leafOf = (label: string) => label.slice(label.lastIndexOf('/') + 1);
const isPart = (label: string, part: string) => label === part || leafOf(label) === part || label.endsWith('/' + part);

/** `walk.floor` grid (CONTRACT/ref/walk_floor.py): cells[j] = run lengths of row j, starting blocked */
function floorWalkable(f: any, x: number, z: number): boolean {
  const [ox, , oz] = f.origin as V3, du = f.du as V3, dv = f.dv as V3;
  const a = ((x - ox) * du[0] + (z - oz) * du[2]) / (du[0] ** 2 + du[2] ** 2);
  const b = ((x - ox) * dv[0] + (z - oz) * dv[2]) / (dv[0] ** 2 + dv[2] ** 2);
  const i = Math.floor(+a.toFixed(9)), j = Math.floor(+b.toFixed(9));
  if (i < 0 || j < 0 || i >= f.cols || j >= f.rows) return false;
  let col = 0, open = false;
  for (const n of f.cells[j] as number[]) { if (i < col + n) return open; col += n; open = !open; }
  return false;
}

export const cadGlb: RoomModule = {
  id: 'cad-glb', label: 'CAD room (GLB)',
  async build(): Promise<BuiltRoom> {
    const settings = await (await fetch(appURL('/cad-glb/scene-settings.json'))).json();
    const gltf = await new GLTFLoader().loadAsync(appURL('/cad-glb/room.glb'));
    const group = new THREE.Group();
    group.name = 'cad-glb';
    group.add(gltf.scene);
    // models[]: GLB files made elsewhere, with their own textures (a CAD document cannot hold a mesh); metres, +Y up, floor at y = 0
    for (const m of settings.models ?? []) {
      const o = (await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(appURL(m.url))).scene;
      o.traverse((x) => { x.castShadow = x.receiveShadow = m.shadows !== false; });
      o.name = m.name;
      o.position.fromArray(m.position); o.rotation.y = m.rotY ?? 0; o.scale.setScalar(m.scale ?? 1);
      group.add(o);
    }
    group.updateMatrixWorld(true);
    const nodes: THREE.Object3D[] = [];
    gltf.scene.traverse((o) => { if (labelOf(o)) nodes.push(o); });
    const find = (part: string) => nodes.filter((o) => isPart(labelOf(o), part));

    // shadows / material / render-order tables, keyed by extras.bakeId; no table entry = casts and receives
    const shadowsOn = settings.renderer?.shadowMap?.enabled !== false;
    gltf.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      // sharp at a low angle (floors, rugs, table tops), as the runtime's own textures are
      for (const mat of Array.isArray(m.material) ? m.material : [m.material])
        for (const v of Object.values(mat)) if (v instanceof THREE.Texture) v.anisotropy = 16; // three lowers it to the maximum of the renderer
      // GLB cannot hold additive blending: settings.additive names the materials that add light (glows, neon)
      for (const mat of Array.isArray(m.material) ? m.material : [m.material])
        if (settings.additive?.includes(mat.name)) Object.assign(mat, { blending: THREE.AdditiveBlending, transparent: true, depthWrite: false });
      const id = m.userData.bakeId as string | undefined;
      const [cast, receive] = (id && settings.shadows?.[id]) || [true, true];
      m.castShadow = shadowsOn && cast; m.receiveShadow = shadowsOn && receive;
      if (!id) return;
      const slots = settings.materialOverrides?.[id] as Record<string, boolean>[] | undefined;
      (Array.isArray(m.material) ? m.material : [m.material]).forEach((mat, k) => Object.assign(mat, slots?.[k] ?? {}));
      if (settings.objectOverrides?.[id]?.renderOrder !== undefined) m.renderOrder = settings.objectOverrides[id].renderOrder;
    });

    // shadows keyed by part label (skill) overrides the default for every mesh under that part; physics tag per part label
    for (const [label, [cast, receive]] of Object.entries<[boolean, boolean]>(settings.shadows ?? {}))
      find(label).forEach((o) => o.traverse((x) => { const m = x as THREE.Mesh; if (m.isMesh) { m.castShadow = shadowsOn && cast; m.receiveShadow = shadowsOn && receive; } }));
    for (const [label, tag] of Object.entries(settings.physics ?? {})) find(label).forEach((o) => { o.userData.physics = tag; });

    RectAreaLightUniformsLib.init();
    const lights = new THREE.Group();
    for (const l of settings.lights ?? []) {
      const o = makeLight(l);
      if (!shadowsOn) o.castShadow = false;
      lights.add(o);
      if (l.target && 'target' in o) { (o as THREE.SpotLight).target.position.fromArray(l.target); lights.add((o as THREE.SpotLight).target); }
    }

    // shell: floor, walls (+ what hangs on them), ceiling
    const box = new THREE.Box3().setFromObject(group), c = box.getCenter(new THREE.Vector3());
    const floorBox = find('floor').reduce((b, o) => b.expandByObject(o), new THREE.Box3());
    const centre = floorBox.isEmpty() ? c : floorBox.getCenter(new THREE.Vector3());
    const defs: { part: string; def: WallDef }[] = [];
    for (const w of settings.walls ?? []) {
      defs.push({ part: w.part, def: { name: w.part, origin: new THREE.Vector3(...w.origin), u: new THREE.Vector3(...w.u), n: new THREE.Vector3(...w.n),
        length: w.length, thickness: 0, openings: [], panels: [] } });
    }
    if (!settings.walls) {
      // shortcut: axis-aligned slabs only (thin horizontal extent along x or z); upgrade by writing `walls` in the settings
      for (const o of nodes.filter((n) => /^wall[-_]?\d+$/.test(leafOf(labelOf(n))))) {
        const b = new THREE.Box3().setFromObject(o), s = b.getSize(new THREE.Vector3()), m = b.getCenter(new THREE.Vector3());
        const alongX = s.x >= s.z, t = alongX ? s.z : s.x;
        const n = alongX ? new THREE.Vector3(0, 0, Math.sign(centre.z - m.z) || 1) : new THREE.Vector3(Math.sign(centre.x - m.x) || 1, 0, 0);
        const u = new THREE.Vector3().crossVectors(UP, n), length = alongX ? s.x : s.z;
        const origin = m.clone().addScaledVector(n, t / 2).addScaledVector(u, -length / 2).setY(0);
        defs.push({ part: labelOf(o), def: { name: leafOf(labelOf(o)), origin, u, n, length, thickness: t, openings: [], panels: [] } });
      }
    }
    const ceilingNodes = settings.ceiling ? (settings.ceiling as string[]).flatMap(find) : nodes.filter((o) => leafOf(labelOf(o)).startsWith('ceiling'));
    const walls = defs.map(({ part, def }) => {
      const wg = new THREE.Group();
      wg.name = `wall-${def.name}`;
      const key = /wall[-_]?(\d+)$/.exec(leafOf(part))?.[1];
      const tag = key === undefined ? undefined : new RegExp(`(^|[-_])wall[-_]?${key}([-_]|$)`);
      const mine = nodes.filter((o) => isPart(labelOf(o), part) || tag?.test(leafOf(labelOf(o))));
      // attach() keeps world transforms; skip children of a node that moves anyway, and ceiling parts
      for (const o of mine) if (!ceilingNodes.includes(o) && !mine.includes(o.parent as THREE.Object3D)) wg.attach(o);
      group.add(wg);
      return { def, group: wg as THREE.Object3D };
    });
    // Ceiling parts, then every named part under the CAD root, become children of the room group: a room object each,
    // as in a Three.js room (one file each in a bake; a ceiling nested in another object cannot be named by the cutaway).
    for (const o of ceilingNodes) group.attach(o);
    const asm = gltf.scene.children.length === 1 ? gltf.scene.children[0] : gltf.scene;
    for (const o of [...asm.children]) {
      if (!o.name) continue;
      if ((o as THREE.Mesh).isMesh) { // a part that is one mesh: a room object is a group that holds its meshes
        const holder = new THREE.Group();
        holder.name = o.name;
        group.add(holder);
        holder.attach(o);
      } else group.attach(o);
    }
    let left = false;
    gltf.scene.traverse((o) => { left ||= (o as THREE.Mesh).isMesh; });
    if (!left) group.remove(gltf.scene); // an empty object would be a room object with nothing to draw
    const ceilBox = ceilingNodes.reduce((b, o) => b.expandByObject(o), new THREE.Box3());
    const wallTop: number = settings.wallTop ?? (ceilBox.isEmpty() ? box.max.y : ceilBox.min.y);

    // mirrors[]: kind "plane" = a flat Reflector on the glass (as the Three.js rooms build it); kind "environment" = the one
    // cube-capture material at `at`. shortcut: the runtime has one cube mirror, so only the first environment item counts.
    let mirror: THREE.MeshStandardMaterial | undefined, mirrorAt: V3 | undefined;
    for (const m of settings.mirrors ?? []) {
      if (m.kind === 'plane') {
        const geo = m.shape === 'circle' ? new THREE.CircleGeometry(m.radius, 48) : new THREE.PlaneGeometry(m.width, m.height);
        const [tw, th] = m.textureSize;
        const r = new Reflector(geo, { color: new THREE.Color(m.color ?? '#ffffff'), textureWidth: tw, textureHeight: th, clipBias: 0.003 });
        r.position.fromArray(m.position); r.quaternion.fromArray(m.quaternion);
        r.userData.noMerge = true;
        group.add(r); group.updateMatrixWorld(true);
        const glass = find(m.part);
        if (!glass.length) console.warn(`cad-glb: mirror part "${m.part}" matches no node; the Reflector stays on the room root and the cutaway does not hide it`);
        glass.forEach((o) => { o.visible = false; }); // the GLB glass would z-fight the Reflector
        glass[0]?.parent?.attach(r); // hangs on the wall that carries the glass, world pose kept
      } else if (!mirror) {
        mirror = new THREE.MeshStandardMaterial({ color: m.color ?? '#ffffff', roughness: 0.02, metalness: 1 });
        mirror.name = 'mirror';
        for (const o of (m.meshes as string[]).flatMap(find)) o.traverse((x) => { if ((x as THREE.Mesh).isMesh) (x as THREE.Mesh).material = mirror!; });
        mirrorAt = m.at;
      }
    }

    const pp = settings.postprocessing ?? {}, env = settings.environment ?? {}, ren = settings.renderer ?? {};
    const render: BuiltRoom['render'] = {
      toneMapping: TONE[ren.toneMapping], shadowType: SHADOW[ren.shadowMap?.type],
      // no AO section (or no ao.intensity) uses DEFAULT_AO (intensity 0.85); enabled: false turns AO off
      ao: pp.ao?.enabled === false ? { intensity: 0 } : pp.ao,
      envSize: env.size, envBounces: env.bounces, envNeutral: env.neutral,
    };

    // reference.glb (scan, room coordinates) and room.json (layout) sit beside room.glb; absent = not available.
    // A missing file can answer 200 with the SPA page, so test the content type.
    const exists = async (u: string) => { const r = await fetch(appURL(u), { method: 'HEAD' }).catch(() => null); return !!r?.ok && !(r.headers.get('content-type') ?? '').includes('text/html'); };
    const refUrl = (await exists('/cad-glb/reference.glb')) ? '/cad-glb/reference.glb' : (await exists('/cad-glb/reference.ply')) ? '/cad-glb/reference.ply' : undefined;
    const layout = (await exists('/cad-glb/room.json')) ? await (await fetch(appURL('/cad-glb/room.json'))).json() : undefined;
    const cam = settings.cameras ?? {};
    const photos: PhotoPose[] = (cam.photos ?? []).map((p: PhotoPose) => ({ ...p, url: appURL(p.url) }));
    const floor = settings.walk?.floor;
    const q = new URLSearchParams(globalThis.location?.search ?? '');
    let optimized: ReturnType<typeof batchStatic> | undefined;
    return {
      group, lights, walls, ceiling: ceilingNodes, wallTop,
      optimize(opts) {
        if (!optimized && !q.has('nobatch')) optimized = batchStatic(group, [...walls.map((w) => w.group), ...ceilingNodes], { mergeDynamic: !!opts?.static });
        return optimized;
      },
      exposure: ren.toneMappingExposure,
      bloom: pp.bloom ? { strength: pp.bloom.strength ?? 0, radius: pp.bloom.radius ?? 0, threshold: pp.bloom.threshold ?? 0 } : undefined,
      render,
      // without `walk.floor`: the floor part's footprint (axis-aligned), else anywhere
      walkable: floor ? (x, z) => floorWalkable(floor, x, z)
        : (x, z) => floorBox.isEmpty() || (x >= floorBox.min.x && x <= floorBox.max.x && z >= floorBox.min.z && z <= floorBox.max.z),
      camera: { orbit: cam.orbit ?? [c.x + 3, c.y + 2, c.z + 3] as V3, target: cam.target ?? c.toArray() as V3,
        walk: cam.walk ?? [centre.x, 1.6, centre.z], walkLook: cam.walkLook ?? [centre.x, 1.6, centre.z - 1] },
      environment: { center: env.center ?? c.toArray() as V3, intensity: env.intensity ?? 1, mirror, mirrorAt },
      layout: layout && { rooms: layout.rooms, polygon: layout.polygon, walls: layout.walls, objects: layout.objects, note: layout.note },
      loadReference: async (onProgress) => {
        if (!refUrl) return layout ? layoutBoxes(layout, wallTop) : new THREE.Group();
        const progress = (e: ProgressEvent) => e.total && onProgress?.(e.loaded / e.total);
        const ply = new PLYLoader();
        ply.setCustomPropertyNameMapping({ coverage: ['coverage'], inroom: ['inroom'], class: ['class'] });
        const ref = refUrl.endsWith('.ply') ? plyReference(await ply.loadAsync(appURL(refUrl), progress))
          : (await new GLTFLoader().loadAsync(appURL(refUrl), progress)).scene;
        // scan frame -> room frame: rotate about +Y by rotY (= measured azimuth, so walls end at 0), then move by offset (modeling-cad.md §1)
        ref.rotation.y = settings.reference?.rotY ?? 0;
        if (settings.reference?.offset) ref.position.fromArray(settings.reference.offset);
        // scan materials are baked: unlit, as the Three.js path does
        ref.traverse((o) => {
          const m = o as THREE.Mesh;
          if (!m.isMesh) return;
          const old = m.material as THREE.MeshStandardMaterial;
          m.material = new THREE.MeshBasicMaterial({ map: old.map, color: old.map ? 0xffffff : old.color, vertexColors: !!m.geometry.getAttribute('color'), side: THREE.DoubleSide, toneMapped: false });
        });
        return ref;
      },
      referenceKind: refUrl ? 'scan' : 'layout', referenceAvailable: settings.reference !== false && (!!refUrl || !!layout), // false: intentionally absent
      photos,
    };
  },
};
