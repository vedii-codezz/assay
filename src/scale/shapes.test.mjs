import assert from 'node:assert'
import { shapes } from './shapes.ts'
for (const [n, a] of [[64000, 1.2], [24000, 0.6], [6000, 0.8]]) {
  const s = shapes(n, a)
  for (const [name, p] of Object.entries(s)) {
    assert.equal(p.length, n * 4)
    let unused = 0, lit = 0
    for (let i = 0; i < n; i++) {
      const [x, y, , tone] = p.subarray(i * 4, i * 4 + 4)
      assert(Math.abs(x) <= a * 1.3 && Math.abs(y) <= 1.2, `${name}: a point off the picture`)
      if (x === 0 && y === 0 && tone === 0) unused++
      if (tone > 0.25) lit++
    }
    assert(unused < n * 0.01, `${name}: ${unused} points unplaced`)
    assert(lit > n * 0.4, `${name}: too faint to read, ${lit} lit of ${n}`)
  }
}
console.log('shapes ok')
