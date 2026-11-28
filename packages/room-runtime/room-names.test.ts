// Run: node --experimental-strip-types --import ./packages/room-runtime/test-loader.mjs --test packages/room-runtime/room-names.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { buildWall, type WallDef } from './walls.ts';
import { checkSiblingNames, RoomNameError } from './names.ts';

const { cases } = JSON.parse(readFileSync(new URL('./room-names.cases.json', import.meta.url), 'utf8'));
const mat = new THREE.MeshBasicMaterial();
const m = { wall: mat, trim: mat, glass: mat } as never;

function scene(c: any) {
  const root = new THREE.Group();
  root.name = 'room';
  for (const w of c.walls ?? []) {
    const def: WallDef = {
      name: w.name, origin: new THREE.Vector3(), u: new THREE.Vector3(1, 0, 0), n: new THREE.Vector3(0, 0, 1),
      length: 5, thickness: 0.15, openings: w.openings, panels: [], crown: false,
    };
    root.add(buildWall(def, m));
  }
  for (const e of c.extras ?? []) {
    const g = new THREE.Group();
    g.name = e.parent;
    for (const n of e.names) { const o = new THREE.Object3D(); o.name = n; g.add(o); }
    root.add(g);
  }
  return root;
}

for (const c of cases) {
  test(`case ${c.id}`, () => {
    const root = scene(c);
    const x = c.expect;
    for (const n of x.names ?? []) assert.ok(root.getObjectByName(n), `missing part ${n}`);
    let err: RoomNameError | undefined;
    try { checkSiblingNames(root); } catch (e) { if (e instanceof RoomNameError) err = e; else throw e; }
    assert.equal(err?.problems.length ?? 0, x.problems, err?.message);
    if (!err) return;
    const lines = err.message.split('\n');
    if (x.lines) assert.deepEqual(lines, x.lines);
    for (const s of x.contains ?? []) assert.ok(err.message.includes(s), `no "${s}" in:\n${err.message}`);
    if (x.lineCount) assert.equal(lines.length, x.lineCount);
    if (x.first) assert.equal(lines[0], x.first);
    if (x.last) assert.equal(lines.at(-1), x.last);
  });
}
