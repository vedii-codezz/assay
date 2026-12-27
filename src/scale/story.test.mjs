import assert from 'node:assert'
import { story } from './story.ts'
assert.equal(story(0).burst, 0); assert.equal(story(0).stage, 0); assert.equal(story(0).dim, 0)
for (const [s, stage] of [[1.85, 1], [2.85, 2], [3.85, 3], [4.5, 4]]) assert.equal(story(s).stage, stage, `holds at ${s}`)
assert.deepEqual(story(1.85).captions, [1, 0, 0]); assert.deepEqual(story(2.85).captions, [0, 1, 0]); assert.deepEqual(story(3.85).captions, [0, 0, 1])
let last = 0
for (let s = 0; s <= 4.5; s += 0.01) { const t = story(s).stage; assert(t >= last && t - last < 0.05, 'in order, no jump'); last = t }
console.log('story ok')
