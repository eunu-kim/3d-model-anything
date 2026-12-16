import fs from 'fs';
const d = process.argv[2]; const R = Object.fromEntries(['three','before','after'].map(m => [m, JSON.parse(fs.readFileSync(`${d}/res-${m}.json`))]));
const f = (s) => { if (!s) return '-'; const a = s.along_u[1] >= s.along_v[1] ? 'u' : 'v'; const r = a === 'u' ? 'v' : 'u';
  return `along=${a} ${s['along_'+a][1]} [${s['along_'+a][0]}..${s['along_'+a][2]}] around=${s['around_'+r][1]>=s['around_'+a][1]?r:a} ${Math.max(s['around_'+r][1],s['around_'+a][1])} [${s['around_'+r][0]}..${s['around_'+r][2]}] cross:${s['along_'+r][1]}/${s['around_'+a][1]}`; };
console.log('repeats per metre (median [p10..p90]); along=<axis that changes along the body>; cross = off-axis leak along/around');
for (const id of Object.keys(R.three)) for (const reg of ['side','cap']) {
  if (!R.three[id][reg] && !R.after[id][reg]) continue;
  console.log(`${id} ${reg}\n  three : ${f(R.three[id][reg])}\n  before: ${f(R.before[id][reg])} prims=${R.before[id]._glb.prims} faceted=${R.before[id]._glb.faceted}\n  after : ${f(R.after[id][reg])} prims=${R.after[id]._glb.prims} faceted=${R.after[id]._glb.faceted}`);
}
