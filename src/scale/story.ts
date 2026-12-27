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
export const FALL = 0.17                      // screens each weight takes to come down, and then to settle
export const LAND = [1.95, 2.2, 2.65]         // two seen close up, the last as the whole scale comes into view

// ---- the weights, in the paper hanger's space: a row across the pan in front of the paper, left to right as they land
export const WEIGHT = { r: 0.046, h: 0.125 }
// the paper pan's inside, highest point at each distance from its middle (measured from scale.glb): flat, then up to the rim
const DISH = [[0, -0.595], [0.1, -0.595], [0.15, -0.5936], [0.18, -0.5892], [0.2, -0.5839], [0.22, -0.5755], [0.23, -0.5691], [0.24, -0.5501], [0.25, -0.5154], [0.26, -0.513], [0.28, -0.513]]
export function dishY(r: number) {
  const k = DISH.findIndex(([at]) => at >= r)
  if (k <= 0) return DISH[k < 0 ? DISH.length - 1 : 0][1]
  const [[a, ya], [b, yb]] = [DISH[k - 1], DISH[k]]
  return ya + ((yb - ya) * (r - a)) / (b - a)
}
// each stands on the dish under its rim-side edge, so no part of it sinks into the metal
export const REST = [-0.098, 0, 0.098].map((x) => [x, dishY(Math.hypot(x, 0.158) + WEIGHT.r), 0.158] as const)
/** Where weight i is: it comes straight down between the chains, slowing to nothing as it touches. */
export function weightAt(i: number, s: number) {
  const u = clamp((s - LAND[i] + FALL) / FALL)
  const d = (1 - u) * (1 - u)
  const [x, y, z] = REST[i]
  return { x, y: y + 0.24 * d, z, show: clamp(u / 0.2) }
}

/** The beam: level, then amber low, then up a step with each weight and a short swing. Exactly level after the fifth. */
export function beam(s: number) {
  const i = LAND.reduce((n, at) => n + +(s >= at), 0)
  if (!i) return { tilt: LOW * ramp(s, 0.2, 0.9), sway: 0 }
  const now = LOW * (1 - i / 3), step = LOW / 3, u = clamp((s - LAND[i - 1]) / FALL), rest = (1 - u) * (1 - u)
  return { tilt: now + step * rest * Math.cos(u * 3 * Math.PI), sway: 0.035 * rest * Math.sin(u * 3 * Math.PI), }
}

export function story(s: number) {
  const caption = (from: number, to: number) => ramp(s, from, from + 0.2) * (1 - ramp(s, to, to + 0.15))
  return {
    ...beam(s),
    front: ramp(s, 0, 0.2),                                    // the visitor's turn eases back to the front
    words: 1 - ramp(s, 0, 0.2),
    away: ramp(s, 0.08, 0.28) * (1 - ramp(s, 3.85, 4)),        // the flat hall picture gives way to a real slab
    toPage: ramp(s, 0.2, 0.95), toWeigh: ramp(s, 1.3, 1.7), toWide: ramp(s, 2.25, 2.6), toValue: ramp(s, 2.9, 3.35), toEnd: ramp(s, 3.6, 4),
    ink: ramp(s, 0.25, 0.7),                                   // writing appears on the top sheet
    sharp: ramp(s, 0.86, 0.95) * (1 - ramp(s, 1.24, 1.3)),      // only while the chains are clear of it    // the full-resolution page laid over it
    captions: [caption(0.75, 1.3), caption(1.5, 2.9), caption(3.15, 3.6)],   // each fully lit for as long as its shot holds
    // the hall behind: as in the opening, gone for the page, then a dim trace of it seen from where the story began
    hall: 1 - ramp(s, 0.95, 1.25) + 0.3 * ramp(s, 1.35, 1.7) + 0.7 * ramp(s, 3.6, 4),
    edge: 35 - 6 * ramp(s, 2.25, 2.6) - 5 * ramp(s, 2.9, 3.35),     // how far across the screen the text's dark ground reaches (%)
    landed: LAND.reduce((n, at) => n + +(s >= at), 0),
    glow: 1 + 0.9 * ramp(s, 2.95, 3.35) * (1 - ramp(s, 3.6, 3.95)),
    range: ramp(s, 3.15, 3.35) * (1 - ramp(s, 3.6, 3.75)),
    dim: ramp(s, 3.65, 4) * 0.5,
    sample: ramp(s, 0.3, 0.5),
  }
}
