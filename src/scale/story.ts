// The scroll story as plain numbers. Everything here comes from the screens scrolled and nothing else, so scrolling back reverses it exactly.
export const SIDE = '(min-width: 640px) and (min-aspect-ratio: 11/10)' // words beside the picture; hero.css uses the same
export const SCREENS = 4

const clamp = (t: number) => Math.max(0, Math.min(1, t))
// starts and stops with no jerk, like a heavy camera head
export const ramp = (s: number, a: number, b: number) => {
  const t = clamp((s - a) / (b - a))
  return t * t * t * (t * (6 * t - 15) + 10)
}

export const LOW = 0.16                       // beam tilt with the amber pan hanging low (radians)
export const FALL = 0.2                       // screens each weight takes to come down, and then to settle
export const LAND = [1.85, 2.05, 2.25, 2.45, 2.65]

// ---- the weights, in the paper hanger's space: an arc across the front of the pan, in the gap between the two front chains.
// They land from the ends inwards, so none has to pass one already down.
export const WEIGHT = { r: 0.0335, h: 0.092 }
export const REST = [130, 50, 110, 70, 90].map((deg) => {
  const a = (deg * Math.PI) / 180
  return [0.205 * Math.cos(a), -0.574, 0.205 * Math.sin(a)] as const
})
/** Where weight i is: it comes in from the front and above, slowing to nothing as it touches down. */
export function weightAt(i: number, s: number) {
  const u = clamp((s - LAND[i] + FALL) / FALL)
  const d = (1 - u) * (1 - u)
  const [x, y, z] = REST[i]
  return { x, y: y + 0.22 * d, z: z + 0.2 * d, show: clamp(u / 0.3) }
}

/** The beam: level, then amber low, then up a step with each weight and a short swing. Exactly level after the fifth. */
export function beam(s: number) {
  const i = LAND.reduce((n, at) => n + +(s >= at), 0)
  if (!i) return { tilt: LOW * ramp(s, 0.2, 0.9), sway: 0 }
  const now = LOW * (1 - i / 5), step = LOW / 5, u = clamp((s - LAND[i - 1]) / FALL), rest = (1 - u) * (1 - u)
  return { tilt: now + step * rest * Math.cos(u * 3 * Math.PI), sway: 0.035 * rest * Math.sin(u * 3 * Math.PI), }
}

export function story(s: number) {
  const caption = (from: number, to: number) => ramp(s, from, from + 0.2) * (1 - ramp(s, to, to + 0.15))
  return {
    ...beam(s),
    front: ramp(s, 0, 0.2),                                    // the visitor's turn eases back to the front
    words: 1 - ramp(s, 0, 0.2),
    away: ramp(s, 0.08, 0.28) * (1 - ramp(s, 3.85, 4)),        // the flat hall picture gives way to a real slab
    toPage: ramp(s, 0.2, 0.95), toWeigh: ramp(s, 1.3, 1.75), toValue: ramp(s, 2.9, 3.35), toEnd: ramp(s, 3.6, 4),
    ink: ramp(s, 0.25, 0.7),                                   // writing appears on the top sheet
    sharp: ramp(s, 0.75, 0.93) * (1 - ramp(s, 1.25, 1.38)),    // the full-resolution page laid over it
    captions: [caption(0.75, 1.2), caption(1.75, 2.9), caption(3.2, 3.6)],
    landed: LAND.reduce((n, at) => n + +(s >= at), 0),
    glow: 1 + 0.9 * ramp(s, 2.95, 3.35) * (1 - ramp(s, 3.6, 3.95)),
    range: ramp(s, 3.15, 3.35) * (1 - ramp(s, 3.6, 3.75)),
    dim: ramp(s, 3.65, 4) * 0.5,
    sample: ramp(s, 0.3, 0.5),
  }
}
