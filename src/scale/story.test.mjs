import assert from 'node:assert'
import { FALL, LAND, LOW, REST, SCREENS, WEIGHT, beam, dishY, story, weightAt } from './story.ts'

const start = story(0)
// each caption is fully bright for as long as its shot holds
for (const [s, on] of [[0.95, 0], [1.3, 0], [1.7, 1], [2.9, 1], [3.35, 2], [3.6, 2]]) assert.equal(story(s).captions[on], 1, `caption ${on} at ${s}`)
assert.equal(start.front + start.away + start.toPage + start.ink + start.sharp + start.dim + start.range + start.tilt, 0, 'scroll 0 is the opening')
assert.equal(start.words, 1)
assert.deepEqual(story(1.15).captions, [1, 0, 0]); assert.deepEqual(story(2.4).captions, [0, 1, 0]); assert.deepEqual(story(3.55).captions, [0, 0, 1])
assert.equal(story(1.8).tilt, LOW, 'the amber hangs low before the first weight')
for (let i = 0; i < 3; i++) assert(Math.abs(beam(LAND[i] + FALL - 1e-9).tilt - LOW * (1 - (i + 1) / 3)) < 1e-9, `level ${i + 1} holds`)
for (const s of [2.86, 3, SCREENS]) assert.equal(beam(s).tilt, 0, 'exactly level after the third')
let last = start
for (let s = 0; s <= SCREENS; s += 0.002) {
  const now = story(s)
  for (const k of ['tilt', 'sway', 'toPage', 'toWeigh', 'toWide', 'hall', 'edge', 'toValue', 'toEnd', 'away', 'dim']) assert(Math.abs(now[k] - last[k]) < (k === 'edge' ? 0.1 : 0.03), `${k} jumps at ${s}`)
  last = now
}

// a weight never passes through the pan, the paper, a chain or a weight already down (the paper hanger's space, measured from scale.glb)
const chains = [20, 140, -100].map((d) => [(0.254 * Math.cos((d * Math.PI) / 180)), (0.254 * Math.sin((d * Math.PI) / 180))])
for (let i = 0; i < 3; i++) {
  for (let s = LAND[i] - FALL; s <= LAND[i]; s += 0.001) {
    const w = weightAt(i, s)
    for (let a = 0; a < 2 * Math.PI; a += 0.05) {                  // its whole foot stays above the dish and rim
      const r = Math.hypot(w.x + WEIGHT.r * Math.cos(a), w.z + WEIGHT.r * Math.sin(a))
      assert(r > 0.3 || w.y >= dishY(r) - 1e-6, `weight ${i} cuts the pan at ${s.toFixed(3)}`)
    }
    assert(!(Math.abs(w.x) < 0.155 + WEIGHT.r && Math.abs(w.z) < 0.108 + WEIGHT.r && w.y < -0.447), `weight ${i} cuts the paper`)
    for (const [cx, cz] of chains)
      for (let t = 0; t <= 1; t += 0.002) {
        const x = cx * t, y = -0.09 - 0.418 * t, z = cz * t
        assert(!(y > w.y && y < w.y + WEIGHT.h && Math.hypot(x - w.x, z - w.z) < WEIGHT.r + 0.006), `weight ${i} meets a chain at ${s.toFixed(3)}`)
      }
    for (let j = 0; j < i; j++) assert(Math.hypot(w.x - REST[j][0], w.z - REST[j][2]) > 2 * WEIGHT.r, `weight ${i} meets weight ${j}`)
  }
}
console.log('story ok')
