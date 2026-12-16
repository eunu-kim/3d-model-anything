import * as THREE from 'file:///F:/Github/MoP/Modules/VIEW/node_modules/three/build/three.module.js';
import fs from 'fs';
const dir = process.argv[2];
const cases = JSON.parse(fs.readFileSync(dir + '/cases.json'));
const R = [2, 3];
const out = {};
for (const c of cases) {
  let g, sc = [1, 1, 1];
  if (c.fn === 'lathe') g = new THREE.LatheGeometry(c.points.map(([r, y]) => new THREE.Vector2(r, y)), 32);
  if (c.fn === 'tube') g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(c.points.map(p => new THREE.Vector3(...p))), 32, c.radius, 8, false);
  if (c.fn === 'cylinder') g = new THREE.CylinderGeometry(c.radius, c.radius_bottom ?? c.radius, c.height, c.segments);
  if (c.fn === 'sphere') { g = new THREE.SphereGeometry(c.radius, 24, 16); sc = c.scale; }
  g.scale(...sc);
  if (!g.index) g.setIndex([...Array(g.attributes.position.count).keys()]);
  const uv = Array.from(g.attributes.uv.array).map((v, i) => v * (c.fit ? 1 : 1) * R[i % 2]);
  out[c.id] = [{ pos: Array.from(g.attributes.position.array), uv, idx: Array.from(g.index.array) }];
}
fs.writeFileSync(dir + '/three.json', JSON.stringify(out));
console.log('three', THREE.REVISION, Object.keys(out).length);
