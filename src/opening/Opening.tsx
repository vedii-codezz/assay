/**
 * The opening of the landing page: a gold bar breaks into 866 dots, one finds its 20, they become a filing
 * page, and the page turns off-white for "Why this peer". One sticky stage behind ordinary text sections.
 * Reduced motion, short screens and no WebGL get the same steps as still pictures.
 */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import Scene, { hasWebGL } from '../Scene.tsx'
import { why } from '../sampleData.ts'
import { PAGE, boxFor, draw, look, place, smooth } from './dots.ts'

const STATIC_QUERY = '(prefers-reduced-motion: reduce), (max-height: 480px)'

const Key = ({ children }: { children: ReactNode }) => <span className="text-amber">{children}</span>

const STEPS: ReactNode[] = [
  <><span className="block">866 companies.</span> <span className="block"><Key>one</Key> question.</span></>,
  <><span className="block">find the ones</span> <span className="block">that <Key>compare.</Key></span></>,
  <><span className="block">see the line</span> <span className="block">that <Key>proves</Key> it.</span></>,
]
const DESCRIPTIONS = [
  'A field of 866 dots.',
  'One amber dot, with 20 dots gathered close to it.',
  'Dots laid out as a filing page, with one line highlighted in amber.',
]

/** One step as a still picture, drawn from the same positions as the moving one. */
function Figure({ step }: { step: number }) {
  const p = step + 1
  return (
    <svg viewBox="-1.05 -1.05 2.1 2.1" className="h-full w-full" role="img" aria-label={DESCRIPTIONS[step]}>
      {p === 3 && <rect x={-PAGE.w / 2} y={-PAGE.h / 2} width={PAGE.w} height={PAGE.h} fill="none" stroke="#3a3a3a" strokeWidth="0.005" />}
      {look(p).map(({ from, to, color, size, alpha }) => (
        <g key={from} fill={`rgb(${color})`} opacity={alpha}>
          {Array.from({ length: to - from }, (_, i) => {
            const [x, y] = place(from + i, p)
            return <circle key={i} cx={x.toFixed(3)} cy={y.toFixed(3)} r={0.012 * size} />
          })}
        </g>
      ))}
    </svg>
  )
}

/** Words on one side (wide screens) or on top (tall ones), with a dark cloud behind so they read over dots. */
function Words({ children }: { children: ReactNode }) {
  return (
    <div data-opening-text className="relative z-10 px-5 pt-[max(15svh,6rem)] text-center sm:px-10 md:landscape:w-[48%] md:landscape:pt-0 md:landscape:pl-[5vw] md:landscape:text-left">
      <div aria-hidden="true" className="pointer-events-none absolute -inset-x-4 -inset-y-6 -z-10 bg-black/85 blur-2xl" />
      {children}
    </div>
  )
}

/** The bar's picture; on short portrait screens it sits lower, clear of the button. */
const ART = 'absolute inset-0 [@media(max-height:620px)_and_(orientation:portrait)]:translate-y-16'
const STEP = 'relative flex min-h-svh flex-col justify-start md:landscape:justify-center'
const HEAD = 'mx-auto max-w-[9em] text-[clamp(2.8rem,11vw,5rem)] md:landscape:mx-0 md:landscape:text-[clamp(3rem,6vw,6.5rem)]'

function HeroWords() {
  return (
    <Words>
      <h1 className={HEAD.replace('max-w-[9em]', 'max-w-[11em]')}>
        <span className="block">know what it’s</span> <span className="block">really <Key>worth.</Key></span>
      </h1>
      <p className="lede !text-neutral-200 md:landscape:!mx-0 md:landscape:!text-left">
        ASSAY finds the right comparables and links every multiple to its source.
      </p>
      <a href="#demo" className="box-btn mt-8 bg-black/50">
        try the demo
      </a>
    </Words>
  )
}

/** Scroll drives the dots, the bar's fade and the turn to off-white. No React state changes while scrolling. */
function Moving({ onFail }: { onFail: () => void }) {
  const root = useRef<HTMLElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const bar = useRef<HTMLDivElement>(null)
  const paper = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const el = canvas.current!
    const g = el.getContext('2d')
    if (!g) return onFail()
    const steps = [...root.current!.querySelectorAll<HTMLElement>('[data-step]')]
    let frame = 0
    const paint = () => {
      frame = 0
      const { top, bottom } = root.current!.getBoundingClientRect()
      const h = el.clientHeight
      if (bottom < 0 || top > h) return
      // progress: 0 at the hero, 1 to 3 at each step, then the fade
      const y = -top
      let k = 0
      while (k < steps.length - 1 && y >= steps[k + 1].offsetTop) k++
      const span = (steps[k + 1]?.offsetTop ?? steps[k].offsetTop + h) - steps[k].offsetTop
      const p = Math.max(0, k + (y - steps[k].offsetTop) / span)
      const ratio = Math.min(devicePixelRatio, 2)
      const w = el.clientWidth
      if (el.width !== w * ratio || el.height !== h * ratio) {
        el.width = w * ratio
        el.height = h * ratio
      }
      g.setTransform(ratio, 0, 0, ratio, 0, 0)
      g.clearRect(0, 0, w, h)
      draw(g, Math.min(p, 3), boxFor(w, h))
      bar.current!.style.opacity = String(1 - smooth(0.05, 0.4, p))
      // the last step is a full screen of black turning to paper
      paper.current!.style.opacity = String(smooth(3.55, 3.95, p))
      root.current!.dataset.progress = p.toFixed(2)
    }
    const ask = () => (frame ||= requestAnimationFrame(paint))
    const size = new ResizeObserver(ask)
    size.observe(el)
    addEventListener('scroll', ask, { passive: true })
    paint()
    return () => {
      cancelAnimationFrame(frame)
      size.disconnect()
      removeEventListener('scroll', ask)
    }
  }, [onFail])

  return (
    <section id="top" ref={root} className="relative overflow-x-clip">
      <div className="sticky top-0 h-svh overflow-clip">
        <div ref={bar} className={ART}>
          <Scene name="hero" />
        </div>
        <canvas ref={canvas} className="absolute inset-0 h-full w-full" aria-hidden="true" data-testid="dots" />
      </div>
      <div className="relative -mt-[100svh]">
        <div data-step className={STEP}>
          <HeroWords />
        </div>
        {STEPS.map((title, i) => (
          <div data-step key={i} className={STEP}>
            <Words>
              <h2 className={HEAD}>{title}</h2>
              <p className="sr-only">{DESCRIPTIONS[i]}</p>
            </Words>
          </div>
        ))}
        <div className="h-svh" />
      </div>
      {/* above the words, so they leave with the black instead of turning unreadable on paper */}
      <div ref={paper} data-fade className="pointer-events-none sticky bottom-0 z-20 -mt-[100svh] h-svh bg-paper opacity-0" />
    </section>
  )
}

function Still() {
  return (
    <section id="top" className="overflow-x-clip">
      <div className="relative flex min-h-svh flex-col overflow-clip">
        <div className={ART}>
          <Scene name="hero" />
        </div>
        <div className={`${STEP} grow`}>
          <HeroWords />
        </div>
      </div>
      {STEPS.map((title, i) => (
        <div key={i} className="flex min-h-svh flex-col items-center justify-center gap-10 px-5 py-20 text-center md:landscape:flex-row md:landscape:text-left">
          <div className="md:landscape:w-1/2 md:landscape:pl-[calc(5vw-1.25rem)]">
            <h2 className={HEAD}>{title}</h2>
          </div>
          <div className="aspect-square w-full max-w-xl md:landscape:w-1/2">
            <Figure step={i} />
          </div>
        </div>
      ))}
    </section>
  )
}

function Quote({ name, filing, passage }: typeof why.match) {
  return (
    <section className="mt-6">
      <h3 className="sample">{name}</h3>
      <blockquote className="mt-2 border-l border-amber pl-4 font-serif text-xl leading-relaxed text-neutral-200 sm:text-2xl">
        {passage.split(new RegExp(`(${why.terms.join('|')})`, 'i')).map((part, i) => (i % 2 ? <mark key={i} className="bg-transparent text-amber">{part}</mark> : part))}
      </blockquote>
      <p className="mt-2 text-sm break-words text-soft">
        {filing.form} · Item 1 · page {filing.page} · {filing.accession}
      </p>
    </section>
  )
}

/** Peer Finder's "Why this peer", laid out as in the app, on sample companies. */
function Why() {
  return (
    <section id="why" aria-labelledby="why-title" className="flex min-h-svh flex-col items-center justify-center bg-paper px-4 py-28">
      <div className="w-full max-w-2xl border border-[#3a3a3a] bg-[#070707] p-5 text-white shadow-[0_30px_80px_rgb(0_0_0/0.25)] sm:p-8">
        <p className="sample">Peer Finder · sample data</p>
        <h2 id="why-title" className="mt-3 text-5xl">why this peer</h2>
        <p className="mt-4 text-sm text-soft">
          {why.peer.name}, a peer for {why.subject.name}
          <br />
          Main shared terms: <span className="text-white">{why.terms.join(', ')}</span>
        </p>
        <Quote {...why.subject} />
        <Quote {...why.match} />
      </div>
    </section>
  )
}

export function Opening() {
  const [reduced, setReduced] = useState(() => matchMedia(STATIC_QUERY).matches)
  const [broken, setBroken] = useState(() => !hasWebGL())
  useEffect(() => {
    const mq = matchMedia(STATIC_QUERY)
    const change = () => setReduced(mq.matches)
    mq.addEventListener('change', change)
    return () => mq.removeEventListener('change', change)
  }, [])
  // onFail must be stable: the drawing effect depends on it
  const [fail] = useState(() => () => setBroken(true))
  return (
    <>
      {reduced || broken ? <Still /> : <Moving onFail={fail} />}
      <Why />
    </>
  )
}

