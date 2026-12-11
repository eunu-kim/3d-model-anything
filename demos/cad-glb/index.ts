import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { appURL } from '../../apps/room-viewer/src/asset-base';
import type { BuiltRoom, PhotoPose, RoomModule, V3 } from '../../packages/room-runtime/types';

// Experiment (078): a room that scan-to-cad built as a GLB plus scene-settings.json, served from
// /cad-glb/. The GLB root node already carries the cad frame (-90 deg X, 0.001 scale): used as-is.
// Settings are metres, +Y up (CONTRACT/ref/scene_settings.py); this module only reads the fields below.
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
    for (const k of ['bias', 'normalBias', 'radius'] as const) if (l.shadow?.[k] !== undefined) sh[k] = l.shadow[k];
  }
  return o;
}

export const cadGlb: RoomModule = {
  id: 'cad-glb', label: 'CAD room (GLB)',
  async build(): Promise<BuiltRoom> {
    const settings = await (await fetch(appURL('/cad-glb/scene-settings.json'))).json();
    const gltf = await new GLTFLoader().loadAsync(appURL('/cad-glb/room.glb'));
    const group = new THREE.Group();
    group.name = 'cad-glb';
    group.add(gltf.scene);
    const lights = new THREE.Group();
    for (const l of settings.lights ?? []) {
      const o = makeLight(l);
      lights.add(o);
      if (l.target && 'target' in o) { (o as THREE.SpotLight).target.position.fromArray(l.target); lights.add((o as THREE.SpotLight).target); }
    }
    const box = new THREE.Box3().setFromObject(group), c = box.getCenter(new THREE.Vector3());
    const cam = settings.cameras ?? {};
    const env = settings.environment ?? {};
    const photos: PhotoPose[] = (cam.photos ?? []).map((p: PhotoPose) => ({ ...p, url: appURL(p.url) }));
    return {
      group, lights, walls: [], ceiling: [], wallTop: box.max.y,
      exposure: settings.renderer?.toneMappingExposure,
      walkable: () => true,
      camera: { orbit: cam.orbit ?? [c.x + 3, c.y + 2, c.z + 3] as V3, target: cam.target ?? c.toArray() as V3,
        walk: [c.x, 1.6, c.z], walkLook: [c.x, 1.6, c.z - 1] },
      environment: { center: env.center ?? c.toArray() as V3, intensity: env.intensity ?? 1 },
      loadReference: async () => new THREE.Group(),
      referenceKind: 'layout', referenceAvailable: false,
      photos,
    };
  },
};
