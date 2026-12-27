// How the scale moves. No drawing here, so it can be tested on its own.
export const MAX_TIP = 5 * Math.PI / 180       // up and down; sideways has no limit
const HOLD = .115                 // how far a held pan sinks (radians of beam tilt)
const BEAM = 3.3, SWING = 4.6     // natural speeds of the beam and of a hanging pan
const STEP = 1 / 120
const FRICTION = 3               // how fast a glide dies away, per second
const clamp = (v, m) => Math.max(-m, Math.min(m, v))

export function createMotion() {
  const s = { tilt: 0, turn: 0, turnTo: 0, tip: 0, tipTo: 0, press: 0, turning: false, swing: [[0, 0], [0, 0]], still: true }
  let vt = 0, vy = 0, vp = 0, left = 0, minHold = 0, releasing = false, glide = 0, stiff = false, held = false
  const vs = [[0, 0], [0, 0]]
  const step = () => {
    if (releasing && (minHold -= STEP) <= 0) { s.press = 0; releasing = false }
    const damp = s.press ? .42 : .12                          // a finger steadies it; letting go lets it ring
    const at = BEAM * BEAM * (s.press * HOLD - s.tilt) - 2 * damp * BEAM * vt
    vt += at * STEP; s.tilt += vt * STEP
    if (!held) { s.turnTo += glide * STEP; glide *= Math.exp(-FRICTION * STEP); s.tipTo *= Math.exp(-4 * STEP) }   // the tip eases back to level
    const k = stiff ? 900 : 90, c = 2 * .97 * Math.sqrt(k)      // stiff under a finger, soft for the slider
    const ay = k * (s.turnTo - s.turn) - c * vy
    vy += ay * STEP; s.turn += vy * STEP
    vp += (k * (s.tipTo - s.tip) - c * vp) * STEP; s.tip += vp * STEP
    const fling = clamp(ay, 4)                                  // a quick drag must not pin the pans sideways
    for (const i of [0, 1]) {
      const side = i ? 1 : -1, drive = [-side * fling * .55, -at * .42]   // [toward viewer, sideways]
      for (const k of [0, 1]) {
        vs[i][k] += (drive[k] - SWING * SWING * s.swing[i][k] - 2 * .2 * SWING * vs[i][k]) * STEP
        s.swing[i][k] = clamp(s.swing[i][k] + vs[i][k] * STEP, .2)
      }
    }
  }
  s.pressPan = side => { s.press = side < 0 ? 1 : -1; minHold = .16; releasing = false }   // +1: amber side goes down
  s.release = () => { if (s.press) releasing = true }
  s.free = () => { s.press = 0; releasing = false }         // at once: nothing advances while the scale is in pieces
  s.grab = () => { held = stiff = true; glide = 0; s.turnTo = s.turn }
  s.turnBy = (d, tip = 0) => { s.turnTo += d; s.tipTo = clamp(s.tipTo + tip, MAX_TIP) }
  s.letGo = (speed = 0) => { held = false; glide = clamp(speed, 6) }                  // radians a second
  s.face = a => { held = stiff = false; glide = 0; s.turnTo = Math.round(s.turnTo / (2 * Math.PI)) * 2 * Math.PI + a }   // the slider, by the shortest way
  s.advance = dt => {
    left = Math.min(left + dt, .1)
    while (left >= STEP) { step(); left -= STEP }
    const energy = Math.abs(vt) + Math.abs(vy) + Math.abs(s.tilt) + Math.abs(s.turnTo - s.turn) + Math.abs(glide) + Math.abs(vp) + Math.abs(s.tip) + Math.abs(s.tipTo) + vs.flat().concat(s.swing.flat()).reduce((a, v) => a + Math.abs(v), 0)
    s.still = !s.press && energy < .01
    s.turning = held || Math.abs(vy) + Math.abs(vp) > .05     // the pans may still be swinging
  }
  return s
}
