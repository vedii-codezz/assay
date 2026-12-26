import assert from 'node:assert'
import { createMotion, MAX_TURN } from './motion.js'
const go = (m, s, f = () => {}) => { for (let i = 0; i < s * 60; i++) { m.advance(1 / 60); f() } }
let m = createMotion(), hi = 0
m.pressPan(-1); go(m, 3, () => { hi = Math.max(hi, m.tilt) })
assert(Math.abs(m.tilt - .115) < .004, 'a held pan settles low'); assert(hi < .2, 'never tips far enough to hit the slab')
m.release(); let swings = 0, was = 1, t = 0, settled = 0
go(m, 25, () => { t += 1 / 60; const s = Math.sign(m.tilt); if (s !== was) { swings++; was = s } if (m.still && !settled) settled = t })
assert(swings >= 4, 'it swings after release'); assert(settled > 4 && settled < 22, 'it comes to rest'); assert(Math.abs(m.tilt) < .002)
m = createMotion(); m.pressPan(1); m.release(); hi = 0; go(m, 2, () => { hi = Math.min(hi, m.tilt) }); assert(hi < -.02, 'a quick tap is visible')
m = createMotion(); m.turnBy(9); go(m, 3); assert(Math.abs(m.turn - MAX_TURN) < .01, 'turning stops at the limit')
console.log('motion ok: swings', swings, 'settles in', settled.toFixed(1), 's')
