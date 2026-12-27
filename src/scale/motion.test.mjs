import assert from 'node:assert'
import { createMotion, MAX_TIP } from './motion.js'
const go = (m, s, f = () => {}) => { for (let i = 0; i < s * 60; i++) { m.advance(1 / 60); f() } }
let m = createMotion(), hi = 0
m.pressPan(-1); go(m, 3, () => { hi = Math.max(hi, m.tilt) })
assert(Math.abs(m.tilt - .115) < .004, 'a held pan settles low'); assert(hi < .2, 'never tips far enough to hit the slab')
m.release(); let swings = 0, was = 1, t = 0, settled = 0
go(m, 25, () => { t += 1 / 60; const s = Math.sign(m.tilt); if (s !== was) { swings++; was = s } if (m.still && !settled) settled = t })
assert(swings >= 4, 'it swings after release'); assert(settled > 4 && settled < 22, 'it comes to rest'); assert(Math.abs(m.tilt) < .002)
m = createMotion(); m.pressPan(1); m.release(); hi = 0; go(m, 2, () => { hi = Math.min(hi, m.tilt) }); assert(hi < -.02, 'a quick tap is visible')
m = createMotion(); m.grab(); m.turnBy(9, 9); go(m, 2); assert(Math.abs(m.turn - 9) < .01, 'turns all the way round, no limit'); assert(Math.abs(m.tip - MAX_TIP) < .002, 'tip is limited')
m = createMotion(); m.grab(); m.turnBy(1); go(m, .15); assert(m.turn > .85, 'follows a drag closely')
go(m, 1); m.letGo(2); go(m, .2); const early = m.turn; go(m, 10); assert(early > 1.2 && m.turn > early && Math.abs(m.turn - 1 - 2 / 3) < .05 && m.still, 'glides to a stop'); assert(Math.abs(m.tip) < .002)
m = createMotion(); m.grab(); m.turnBy(1); go(m, 1); m.letGo(0); go(m, 2); assert(Math.abs(m.turn - 1) < .01, 'no glide after a pause')
m = createMotion(); m.grab(); m.turnBy(4 * Math.PI + .2); go(m, 1); m.letGo(); m.face(-.5); go(m, 4); assert(Math.abs(m.turn - 4 * Math.PI + .5) < .01, 'slider takes the short way')
console.log('motion ok: swings', swings, 'settles in', settled.toFixed(1), 's')
{
  const m = createMotion(); m.pressPan(-1); m.release(); m.free(); assert.equal(m.press, 0, 'free lets go without advancing')
}
