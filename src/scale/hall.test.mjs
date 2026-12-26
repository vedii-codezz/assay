import assert from 'node:assert'
import { depth, travelled } from './hall.js'
assert.equal(travelled(0), 0); assert(travelled(1) < .05, 'starts gently'); assert(travelled(20) > 3, 'keeps moving')
assert(Math.abs(depth(0, 0) - 1.3) < 1e-9 && Math.abs(depth(6, 0) - 19.9) < 1e-9, 'starts as in the still')
let prev = depth(0, 0), wraps = 0
for (let gone = .01; gone < 80; gone += .01) {
  const d = depth(0, gone)
  if (d > prev) { wraps++; assert(prev < -4.8 && d > 29, 'returns only from behind the camera to the dark far end') }
  else assert(prev - d < .011, 'no jump')
  prev = d
}
assert(wraps >= 2); console.log('hall ok')
