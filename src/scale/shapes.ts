// The three pictures the gold dust makes, as points: x, y, z and a tone (0 dim bronze, .4 paper, .7 amber, 1 bright).
// y runs -1..1 up the space the picture has; x runs -a..a, so each is redrawn for a narrow space, not shrunk.
// Illustrations only: no names, no figures.

export type Shapes = { peers: Float32Array; page: Float32Array; chart: Float32Array }

function pen(n: number) {
  let s = 7
  const rand = () => ((s = (s * 16807) % 2147483647) / 2147483647)
  const out = new Float32Array(n * 4)
  let at = 0
  const dot = (x: number, y: number, z: number, tone: number) => {
    if (at < n) out.set([x, y, z, tone], at++ * 4)
  }
  const share = (f: number) => Math.round(n * f)
  const jit = (w: number) => (rand() - 0.5) * w
  // evenly along the line, so edges read as edges
  const line = (x0: number, y0: number, x1: number, y1: number, count: number, tone: number, width = 0.008, z = 0) => {
    for (let i = 0; i < count; i++) {
      const t = (i + rand()) / count
      dot(x0 + (x1 - x0) * t + jit(width), y0 + (y1 - y0) * t + jit(width), z, tone)
    }
  }
  const disc = (x: number, y: number, z: number, r: number, count: number, tone: number) => {
    for (let i = 0; i < count; i++) {
      const d = r * Math.sqrt((i + 0.5) / count), a = i * 2.39996
      dot(x + d * Math.cos(a), y + d * Math.sin(a), z, tone)
    }
  }
  const block = (x0: number, y0: number, x1: number, y1: number, count: number, tone: number, z = 0) => {
    for (let i = 0; i < count; i++) dot(x0 + (x1 - x0) * rand(), y0 + (y1 - y0) * ((i + rand()) / count), z, tone)
  }
  const rest = () => n - at
  return { out, rand, jit, dot, line, disc, block, share, rest }
}

/** One company, about twenty like it, in a deep field of others. */
function peers(n: number, a: number) {
  const p = pen(n)
  p.disc(0, 0, 0.2, 0.095, p.share(0.045), 1)
  for (let i = 0; i < p.share(0.02); i++) {
    const t = p.rand() * 2 * Math.PI
    p.dot(Math.cos(t) * 0.14, Math.sin(t) * 0.14, 0.2, 0.7)
  }
  for (let i = 0; i < 20; i++) {
    const t = ((i + p.jit(0.6)) / 20) * 2 * Math.PI, far = i % 2 ? 0.95 - p.rand() * 0.12 : 0.55 + p.rand() * 0.14
    const x = Math.cos(t) * a * 0.9 * far, y = Math.sin(t) * 0.88 * far, z = p.jit(0.6)
    p.disc(x, y, z, 0.038, p.share(0.009), 0.72)
    const count = p.share(0.011)
    for (let k = 0; k < count; k++) {
      const u = 0.14 + 0.82 * ((k + p.rand()) / count)
      p.dot(x * u + p.jit(0.005), y * u + p.jit(0.005), 0.2 + (z - 0.2) * u, 0.5)
    }
  }
  const field = Math.round(260 + n / 200), each = Math.max(3, Math.floor(p.rest() / field))
  for (let i = 0; i < field; i++) p.disc(p.jit(2.5 * a), p.jit(2.3), p.jit(1.5) - 0.2, 0.006 + p.rand() * 0.008, each, p.rand() * 0.16)
  while (p.rest()) p.dot(p.jit(2.5 * a), p.jit(2.3), p.jit(1.5) - 0.2, 0)
  return p.out
}

/** A filing: heading, lines of text, a small table, one line marked. */
function page(n: number, a: number) {
  const p = pen(n)
  const w = Math.min(0.72, a * 0.88), h = 0.96, fold = 0.2
  const corners = [[-w, -h], [w, -h], [w, h - fold], [w - fold, h], [-w, h]]
  const lengths = corners.map((c, i) => Math.hypot(corners[(i + 1) % 5][0] - c[0], corners[(i + 1) % 5][1] - c[1]))
  const around = lengths.reduce((s, l) => s + l, 0)
  corners.forEach(([x, y], i) => p.line(x, y, corners[(i + 1) % 5][0], corners[(i + 1) % 5][1], p.share(0.24 * (lengths[i] / around)), 0.5, 0.01))
  p.line(w - fold, h, w - fold, h - fold, p.share(0.012), 0.5)
  p.line(w - fold, h - fold, w, h - fold, p.share(0.012), 0.5)
  // a second sheet behind, for depth
  p.line(-w + 0.1, h + 0.06, w - fold + 0.1, h + 0.06, p.share(0.012), 0.1, 0.008, -0.3)
  p.line(w + 0.1, h - fold + 0.06, w + 0.1, -h + 0.06, p.share(0.025), 0.1, 0.008, -0.3)
  const l = -w * 0.8, span = w * 1.6
  p.block(l, 0.66, l + span * 0.72, 0.74, p.share(0.07), 0.55)
  p.block(l, 0.55, l + span * 0.42, 0.59, p.share(0.025), 0.4)
  const rows = [0.4, 0.3, 0.2, 0.1, 0.0, -0.1, -0.2]
  rows.forEach((y, row) => {
    if (row === 3) {
      p.block(l - 0.03, y - 0.032, l + span + 0.03, y + 0.032, p.share(0.1), 0.72, 0.06)
      p.block(l - 0.08, y - 0.065, l + span + 0.08, y + 0.065, p.share(0.02), 0.62, 0.06)
      return
    }
    const end = l + span * (row === rows.length - 1 ? 0.55 : 1)
    for (let x = l; x < end - 0.04; ) {
      const word = Math.min(0.06 + p.rand() * 0.14, end - x)
      p.block(x, y - 0.012, x + word, y + 0.012, p.share(word * 0.026 * (1.44 / span)), 0.34)
      x += word + 0.035
    }
  })
  const top = -0.34, step = 0.13
  for (let r = 0; r <= 4; r++) p.line(l, top - r * step, l + span, top - r * step, p.share(0.016), r < 2 ? 0.5 : 0.34, 0.006)
  for (const c of [0, 0.46, 0.73, 1]) p.line(l + span * c, top, l + span * c, top - 4 * step, p.share(0.01), 0.34, 0.006)
  for (let r = 0; r < 4; r++)
    for (const [from, to] of [[0.04, 0.3], [0.56, 0.69], [0.83, 0.96]])
      p.block(l + span * from, top - r * step - 0.077, l + span * to, top - r * step - 0.053, p.share(0.006), r ? 0.36 : 0.55)
  while (p.rest()) p.dot(p.jit(2 * w), p.jit(2 * h), 0, 0.02)
  return p.out
}

/** A valuation chart: four ranges and the line that crosses them. */
function chart(n: number, a: number) {
  const p = pen(n)
  const w = Math.min(1.25, a * 0.94), x = (f: number) => -w + 2 * w * f
  p.line(x(0), 0.82, x(0), -0.82, p.share(0.035), 0.34)
  p.line(x(0), -0.82, x(1), -0.82, p.share(0.035), 0.34)
  for (let i = 1; i <= 6; i++) p.line(x(i / 6), -0.82, x(i / 6), -0.88, p.share(0.004), 0.34)
  const ranges = [[0.14, 0.66], [0.34, 0.95], [0.24, 0.6], [0.4, 0.82]]
  ranges.forEach(([from, to], i) => {
    const y = 0.56 - i * 0.37, x0 = x(from), x1 = x(to), t = 0.1
    p.block(x0, y - t, x1, y + t, p.share(0.11 * ((to - from) / 0.44) * 0.9), 0.3 + (i % 2) * 0.1)
    p.line(x0, y + t, x1, y + t, p.share(0.022), 0.72, 0.007)
    p.line(x0, y - t, x1, y - t, p.share(0.018), 0.55, 0.007)
    for (const e of [x0, x1]) p.line(e, y - t, e, y + t, p.share(0.008), 0.72, 0.007)
    // the far edge of each bar, so it has thickness
    p.line(x0 + 0.05, y + t + 0.04, x1 + 0.05, y + t + 0.04, p.share(0.01), 0.14, 0.006, -0.22)
  })
  p.line(x(0.5), 0.88, x(0.5), -0.82, p.share(0.11), 1, 0.014, 0.12)
  while (p.rest()) p.dot(p.jit(2.4 * w), p.jit(2), p.jit(1) - 0.3, 0)
  return p.out
}

/** n points for each picture, in a space 2a wide and 2 high. */
export const shapes = (n: number, a: number): Shapes => ({ peers: peers(n, a), page: page(n, a), chart: chart(n, a) })
