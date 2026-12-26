import assert from 'node:assert'
import { buildTrees, cast, hitTri } from './tracer.js'
let s = 1; const r = () => (s = s * 16807 % 2147483647) / 2147483647 * 2 - 1
const group = n => { const pos = [], nor = [], index = [], id = []; for (let i = 0; i < n; i++) { const c = [r(), r(), r()]; for (let k = 0; k < 3; k++) { pos.push(...c.map(v => v + r() * .4)); nor.push(0, 0, 1); index.push(i * 3 + k); id.push(1) } } return { pos, nor, index, id } }
const tree = buildTrees([group(1500), group(3), group(700)]); let hits = 0, steps = 0
for (let i = 0; i < 1500; i++) for (const [g, [a, b]] of tree.roots.entries()) {
  const o = [r() * 2, r() * 2, r() * 2], d = o.map(v => r() * .8 - v), [from, to] = [[0, 1500], [1500, 1503], [1503, 2203]][g]; let want = Infinity
  for (let t = from; t < to; t++) want = Math.min(want, hitTri(tree.tris.subarray(t * 12, t * 12 + 12), o, d))
  const got = cast(tree, [a, b], o, d); assert(got.t === want, `ray ${i} group ${g}: ${got.t} vs ${want}`); hits += want < Infinity; steps += got.steps
}
assert(hits > 200); console.log('tracer ok:', hits, 'hits match a full search')
