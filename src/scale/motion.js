// How the scale moves. No drawing here, so it can be tested on its own.
export const MAX_TURN = 35 * Math.PI / 180
const HOLD = .115                 // how far a held pan sinks (radians of beam tilt)
const BEAM = 3.3, SWING = 4.6     // natural speeds of the beam and of a hanging pan
const STEP = 1 / 120
const clamp = (v, m) => Math.max(-m, Math.min(m, v))

export function createMotion() {
  const s = { tilt: 0, turn: 0, turnTo: 0, press: 0, swing: [[0, 0], [0, 0]], still: true }
  let vt = 0, vy = 0, left = 0, minHold = 0, releasing = false
  const vs = [[0, 0], [0, 0]]
  const step = () => {
    if (releasing && (minHold -= STEP) <= 0) { s.press = 0; releasing = false }
    const damp = s.press ? .42 : .12                          // a finger steadies it; letting go lets it ring
    const at = BEAM * BEAM * (s.press * HOLD - s.tilt) - 2 * damp * BEAM * vt
    vt += at * STEP; s.tilt += vt * STEP
    const ay = 90 * (s.turnTo - s.turn) - 2 * .95 * 9.5 * vy
    vy += ay * STEP; s.turn += vy * STEP
    for (const i of [0, 1]) {
      const side = i ? 1 : -1, drive = [-side * ay * .55, -at * .42]   // [toward viewer, sideways]
      for (const k of [0, 1]) {
        vs[i][k] += (drive[k] - SWING * SWING * s.swing[i][k] - 2 * .07 * SWING * vs[i][k]) * STEP
        s.swing[i][k] = clamp(s.swing[i][k] + vs[i][k] * STEP, .2)
      }
    }
  }
  s.pressPan = side => { s.press = side < 0 ? 1 : -1; minHold = .16; releasing = false }   // +1: amber side goes down
  s.release = () => { if (s.press) releasing = true }
  s.turnBy = d => { s.turnTo = clamp(s.turnTo + d, MAX_TURN) }
  s.advance = dt => {
    left = Math.min(left + dt, .1)
    while (left >= STEP) { step(); left -= STEP }
    const energy = Math.abs(vt) + Math.abs(vy) + Math.abs(s.tilt) + Math.abs(s.turnTo - s.turn) + vs.flat().concat(s.swing.flat()).reduce((a, v) => a + Math.abs(v), 0)
    s.still = !s.press && energy < .01
  }
  return s
}
