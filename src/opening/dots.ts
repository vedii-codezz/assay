/** The 866 dots: where each one sits at every step, and how to draw them. Pure, apart from the drawing. */
export const DOTS = 866

type P = [number, number]
const GOLDEN = 2.39996
const FRIENDS = 20 // dot 0 is the one; dots 1 to 20 gather round it

/** Where the gold bar stands, in the units every layout uses (x and y from -1 to 1, y down). */
export const BAR = { w: 0.9, h: 1.4, y: -0.08, turn: 0.34 }
export const PAGE = { w: 1.5, h: 2 }

const range = <T>(n: number, f: (i: number) => T) => Array.from({ length: n }, (_, i) => f(i))
const disc = (i: number, n: number, inner: number): P => {
  const r = Math.sqrt(inner * inner + ((i + 0.5) / n) * (1 - inner * inner))
  return [r * Math.cos(i * GOLDEN), r * Math.sin(i * GOLDEN)]
}
/** A fixed shuffle (401 shares no factor with 866), so the chosen dots start far apart. */
const mixed = (i: number) => (i * 401) % DOTS

// on the face of the bar, in an even grid
const COLS = 26
const bar: P[] = range(DOTS, (i) => {
  const n = mixed(i)
  const rows = Math.ceil(DOTS / COLS)
  const x = ((n % COLS) / (COLS - 1) - 0.5) * BAR.w * 0.94
  const y = (Math.floor(n / COLS) / (rows - 1) - 0.5) * BAR.h * 0.95
  return [x * Math.cos(BAR.turn), y + BAR.y]
})

const scatter: P[] = range(DOTS, (i) => disc(mixed(i), DOTS, 0))

const cluster: P[] = range(DOTS, (i) => {
  if (i === 0) return [0, 0]
  if (i > FRIENDS) return disc(i - FRIENDS - 1, DOTS - FRIENDS - 1, 0.45)
  const [ring, of, at] = i <= 8 ? [0.14, 8, i - 1] : [0.27, 12, i - 9]
  const a = (at / of) * Math.PI * 2 + ring * 3
  return [ring * Math.cos(a), ring * Math.sin(a)]
})

/** A filing page: rows of dots as lines of text. Dots 0 to 20 are one sentence, the highlighted line. */
function filingPage(): P[] {
  const across = 33
  const step = 1.3 / (across - 1)
  const places: P[] = []
  const marked: P[] = []
  for (let row = 0; places.length < DOTS - FRIENDS - 1; row++) {
    if (row === 13) marked.push(...range<P>(FRIENDS + 1, (c) => [c, row]))
    else if (row % 7 !== 6) {
      const length = row % 7 === 5 ? 19 : row === 0 ? 14 : across
      for (let c = 0; c < length && places.length < DOTS - FRIENDS - 1; c++) places.push([c, row])
    }
  }
  const last = places[places.length - 1][1]
  return [...marked, ...places].map(([c, row]) => [-0.65 + c * step, -0.88 + (row / last) * 1.76])
}
const page = filingPage()

const layouts = [bar, scatter, cluster, page]

export const smooth = (from: number, to: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - from) / (to - from)))
  return t * t * (3 - 2 * t)
}

/** Dot i at progress p, from 0 (the bar) to 3 (the filing page). It rests at each whole number. */
export function place(i: number, p: number): P {
  const k = Math.min(2, Math.floor(p))
  const t = smooth(0.15, 0.85, p - k)
  const [a, b] = [layouts[k][i], layouts[k + 1][i]]
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
}

const blend = (a: number[], b: number[], t: number) => a.map((v, i) => Math.round(v + (b[i] - v) * t))
const GOLD = [228, 176, 82]
const GREY = [170, 170, 170]
const AMBER = [240, 162, 60]
const WHITE = [255, 255, 255]

/** The three looks: the one, its 20, and the other 845. */
export function look(p: number) {
  const chosen = smooth(1.3, 1.8, p)
  const line = smooth(2.3, 2.8, p)
  const base = blend(GOLD, GREY, smooth(0.1, 0.9, p))
  return [
    { from: 0, to: 1, color: blend(base, AMBER, chosen), size: 1 + 1.6 * chosen * (1 - line) + 0.25 * line, alpha: 1 },
    { from: 1, to: FRIENDS + 1, color: blend(blend(base, WHITE, chosen), AMBER, line), size: 1 + 0.35 * chosen, alpha: 1 },
    { from: FRIENDS + 1, to: DOTS, color: base, size: 1, alpha: 1 - 0.68 * chosen + 0.3 * line },
  ]
}

export type Box = { x: number; y: number; half: number }

/** Where the object goes on screen: beside the words on wide screens, under them on tall ones. */
export const wide = (w: number, h: number) => w >= 768 && w > h
export const boxFor = (w: number, h: number): Box =>
  wide(w, h)
    ? { x: w * 0.71, y: h * 0.52, half: Math.min(w * 0.24, h * 0.38) }
    : // wider than a phone but not tall (a narrow window): lower and smaller, clear of the hero button
      w > 640 && h < 900
      ? { x: w * 0.5, y: h * 0.76, half: Math.min(w * 0.43, h * 0.2) }
      : { x: w * 0.5, y: h * 0.7, half: Math.min(w * 0.43, h * 0.25) }

export function draw(g: CanvasRenderingContext2D, p: number, box: Box) {
  const shown = smooth(0.05, 0.3, p)
  if (!shown) return
  const sheet = smooth(2.4, 2.9, p)
  if (sheet) {
    g.globalAlpha = sheet
    g.strokeStyle = '#3a3a3a'
    g.strokeRect(box.x - (PAGE.w / 2) * box.half, box.y - (PAGE.h / 2) * box.half, PAGE.w * box.half, PAGE.h * box.half)
  }
  const radius = Math.max(1.3, box.half * 0.012)
  for (const { from, to, color, size, alpha } of look(p)) {
    g.globalAlpha = shown * alpha
    g.fillStyle = `rgb(${color})`
    g.beginPath()
    for (let i = from; i < to; i++) {
      const [x, y] = place(i, p)
      const [cx, cy] = [box.x + x * box.half, box.y + y * box.half]
      g.moveTo(cx + radius * size, cy)
      g.arc(cx, cy, radius * size, 0, Math.PI * 2)
    }
    g.fill()
  }
  g.globalAlpha = 1
}
