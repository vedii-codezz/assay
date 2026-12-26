// The scroll story's timeline, in screens scrolled. Each picture holds still before it changes.
export const SIDE = '(min-width: 640px) and (min-aspect-ratio: 11/10)' // words beside the picture; hero.css uses the same

const ramp = (s: number, a: number, b: number) => {
  const t = Math.max(0, Math.min(1, (s - a) / (b - a)))
  return t * t * (3 - 2 * t)
}

export function story(s: number) {
  const caption = (from: number, to: number) => ramp(s, from, from + 0.3) * (1 - ramp(s, to, to + 0.25))
  return {
    burst: Math.min(0.75, s * 0.5), // the burst's own 0..1
    stage: ramp(s, 1.05, 1.65) + ramp(s, 2.05, 2.65) + ramp(s, 3.05, 3.65) + ramp(s, 4.05, 4.5), // 0 dust, 1 peers, 2 page, 3 chart, 4 settled
    captions: [caption(1.35, 2.05), caption(2.35, 3.05), caption(3.35, 4.05)],
    dim: ramp(s, 0.3, 1.4) * 0.72, // the hall darkens so the dust stands out
  }
}
