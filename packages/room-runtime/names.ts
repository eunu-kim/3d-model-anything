import type * as THREE from 'three';

/** Valid opening id: non-empty short word. */
export const OPENING_ID = /^[a-z0-9-]+$/;
const MAX_LINES = 8;

type OpeningData = { wall: string; id: string; kind: 'rect' | 'arch'; u0: number; u1: number; v0: number; v1?: number; spring?: number };

export interface RoomNameProblem {
  type: 'bad_id' | 'duplicate_sibling';
  parent: string;
  name: string;
  /** number of siblings sharing the name (1 for bad_id) */
  count: number;
  /** opening facts, when every part involved came from an opening */
  openings: OpeningData[];
}

export class RoomNameError extends Error {
  readonly problems: RoomNameProblem[];
  constructor(problems: RoomNameProblem[]) {
    super(formatProblems(problems));
    this.problems = problems;
    this.name = 'RoomNameError';
  }
}

const m = (x: number) => x.toFixed(2);
function describe(o: OpeningData) {
  const v = o.kind === 'arch' ? `v ${m(o.v0)}–${m(o.spring!)}` : `v ${m(o.v0)}–${m(o.v1!)}`;
  return `${o.kind} (u ${m(o.u0)}–${m(o.u1)}, ${v})`;
}

function line(p: RoomNameProblem) {
  if (p.type === 'bad_id') {
    const o = p.openings[0];
    return `bad id '${o.id}' on wall ${o.wall}: ${describe(o)} (use a short word, [a-z0-9-]+)`;
  }
  if (p.openings.length) {
    const id = p.openings[0].id;
    return `duplicate id '${id}' under ${p.parent}: ${p.openings.map(describe).join(', ')}`;
  }
  return `duplicate sibling '${p.name}' x${p.count} under '${p.parent}'`;
}

export function formatProblems(problems: RoomNameProblem[]) {
  const lines = [`${problems.length} room name problem${problems.length === 1 ? '' : 's'}`];
  const room = MAX_LINES - 1;
  const shown = problems.length > room ? problems.slice(0, room - 1) : problems;
  for (const p of shown) lines.push(line(p));
  if (shown.length < problems.length) lines.push(`… and ${problems.length - shown.length} more`);
  return lines.join('\n');
}

/**
 * Walk the scene once. Names must be unique among siblings (unnamed nodes are
 * skipped); the same name under different parents is fine. Every problem is
 * collected, then one RoomNameError is thrown.
 */
export function checkSiblingNames(root: THREE.Object3D) {
  const problems: RoomNameProblem[] = [];
  root.traverse((parent) => {
    const byName = new Map<string, THREE.Object3D[]>();
    const listed = parent.userData?.openings as OpeningData[] | undefined;
    for (const child of parent.children) {
      const op = child.userData?.opening as OpeningData | undefined;
      if (!listed && op && !OPENING_ID.test(op.id ?? '')) {
        problems.push({ type: 'bad_id', parent: parent.name, name: child.name, count: 1, openings: [op] });
      }
      if (!child.name) continue;
      const list = byName.get(child.name) ?? [];
      list.push(child);
      byName.set(child.name, list);
    }
    // Opening ids per wall, from the list buildWall records (covers casing:false openings).
    // Ids are checked here too, so openings that make no part (casing:false) are covered.
    const reported = new Set<string>();
    if (listed) {
      for (const o of listed) {
        if (!OPENING_ID.test(o.id ?? '')) problems.push({ type: 'bad_id', parent: parent.name, name: o.id, count: 1, openings: [o] });
      }
      const byId = new Map<string, OpeningData[]>();
      for (const o of listed) byId.set(o.id, [...(byId.get(o.id) ?? []), o]);
      for (const [id, ops] of byId) {
        if (ops.length < 2) continue;
        problems.push({ type: 'duplicate_sibling', parent: parent.name, name: id, count: ops.length, openings: ops });
        reported.add(id);
      }
    }
    for (const [name, list] of byName) {
      if (list.length < 2) continue;
      const fromOpening = list[0].userData?.opening as OpeningData | undefined;
      if (fromOpening && reported.has(fromOpening.id)) continue;
      const openings = list.map((c) => c.userData?.opening as OpeningData | undefined).filter((o): o is OpeningData => !!o);
      problems.push({
        type: 'duplicate_sibling', parent: parent.name || '(root)', name, count: list.length,
        openings: openings.length === list.length ? openings : [],
      });
    }
  });
  if (problems.length) throw new RoomNameError(problems);
}
