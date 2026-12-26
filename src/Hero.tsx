/**
 * The first screen: a brass balance in a dark hall. The words and a still picture come first;
 * the live 3D scale then fades in over the same picture. It turns when dragged and tips when a pan is pressed.
 */
import { useEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { useGSAP } from '@gsap/react'
import './hero.css'
import { Modal } from './ui.tsx'
import { can3d } from './scale/can.ts'

// keep in step with the same query in hero.css
const TALL = '(max-aspect-ratio: 5/8), (max-width: 420px) and (orientation: portrait)'

// left pan first, as in scale.js
const SPOTS = [
  {
    id: 'value', label: 'the value', title: 'what it’s really worth.', href: '#demo', go: 'try the demo',
    text: 'ASSAY applies the multiples of comparable public companies to your figures. The middle half of those peers, Q1 to Q3, gives a value range.',
  },
  {
    id: 'sources', label: 'the sources', title: 'every number has a source.', href: '#product', go: 'see the source filing',
    text: 'Company figures come from SEC filings and link back to them; share prices are the ones you enter. This page shows sample data.',
  },
]

export function Hero() {
  const ref = useRef<HTMLDivElement>(null)
  const [lit, setLit] = useState(false)
  const [pin, setPin] = useState(can3d) // reserved before first paint, so links land right; scale.js gives it up if the 3D fails
  const [calm, setCalm] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [panel, setPanel] = useState<{ spot: (typeof SPOTS)[number]; left: boolean } | null>(null)
  const shown = useRef(SPOTS[0]) // the words stay while the panel closes
  if (panel) shown.current = panel.spot
  const spot = shown.current

  useGSAP(
    () => {
      // without the 3D the camera moves a little closer; it grows from the top of the scale, away from the words
      gsap.matchMedia().add('(prefers-reduced-motion: no-preference)', () => {
        if (!pin) gsap.to('.hero-art', { scale: 1.05, ease: 'none', scrollTrigger: { trigger: ref.current, start: 'top top', end: 'bottom top', scrub: 0.6 } })
      })
    },
    { scope: ref },
  )

  useEffect(() => {
    const query = matchMedia('(prefers-reduced-motion: reduce)')
    const change = () => setCalm(query.matches)
    // reduced motion: nothing moves, the scale just fades into the empty hall as the screen scrolls away
    const fade = () => ref.current!.style.setProperty('--fade', query.matches ? String(Math.min(1, scrollY / (innerHeight * 0.6))) : '0')
    const close = () => setPanel(null)
    const root = ref.current!
    fade()
    query.addEventListener('change', change)
    addEventListener('scroll', fade, { passive: true })
    root.addEventListener('broken', close)
    return () => {
      query.removeEventListener('change', change)
      removeEventListener('scroll', fade)
      root.removeEventListener('broken', close)
    }
  }, [])

  useEffect(() => {
    let stop: (() => void) | undefined
    let gone = false
    const load = () =>
      import('./scale/scale.js').then(({ mountScale }) => { if (!gone) stop = mountScale(ref.current!, TALL) }, () => setPin(false)) // no 3D file: the still stays, with no pinned stretch
    // after everything else, so the words and picture never wait for it
    if (document.readyState === 'complete') load()
    else addEventListener('load', load, { once: true })
    return () => {
      gone = true
      removeEventListener('load', load)
      stop?.()
    }
  }, [])

  return (
    <div id="top" ref={ref} className="hero-track" data-lit={lit} data-pin={pin ? '' : undefined} data-calm={calm ? '' : undefined}>
    <section className="hero">
      <div className="hero-art">
        {calm && (
          <picture className="hero-empty">
            <source media={TALL} srcSet="/scale-tall-backdrop.webp" />
            <img src="/scale-wide-backdrop.webp" alt="" />
          </picture>
        )}
        <picture className="hero-still">
          <source media={TALL} srcSet="/scale-tall-still.webp" />
          <img
            src="/scale-wide-still.webp"
            alt="A brass balance scale in a dark stone hall. One pan holds a glowing piece of amber, the other a stack of blank paper."
            fetchPriority="high"
            onLoad={() => setLit(true)}
          />
        </picture>
        <div className="hero-live" aria-hidden="true">
          <img data-part="hall" alt="" />
          <canvas data-part="pillars" />
          <canvas data-part="view" />
        </div>
        <div className="hero-controls" data-part="controls" hidden>
          <button type="button" data-part="pressL" className="hero-pan">Press the amber pan</button>
          <button type="button" data-part="pressR" className="hero-pan">Press the paper pan</button>
          <input type="range" data-part="turn" min="-180" max="180" step="1" defaultValue="0" aria-label="Turn the scale" />
        </div>
        <div className="hero-fade" />
      </div>
      <div className="hero-words" onFocus={() => ref.current!.hasAttribute('data-broken') && scrollTo({ top: 0, behavior: 'instant' })}>
        <h1>
          <span className="block">know what it’s</span> <span className="block">really worth.</span>
        </h1>
        <p className="lede !mt-[min(1.5rem,2.5svh)] !max-w-xl !text-neutral-200">Find the right comparables, and see the source of every number.</p>
        <a href="#demo" className="box-btn mt-[min(1.75rem,3svh)] shrink-0 bg-black/50">
          try the demo
        </a>
      </div>
      <div className="hero-art hero-spots">
        {SPOTS.map((s) => (
          <button
            key={s.id}
            type="button"
            className="hero-spot"
            data-part={`spot-${s.id}`}
            aria-haspopup="dialog"
            onClick={(e) => {
              e.currentTarget.focus({ preventScroll: true }) // closing the panel returns focus here
              const b = e.currentTarget.getBoundingClientRect()
              setPanel({ spot: s, left: b.x + b.width / 2 > innerWidth / 2 }) // on the side away from the object
            }}
          >
            <span>{s.label}</span>
          </button>
        ))}
      </div>
      <p className="hero-hint" data-part="hint" hidden>Drag to turn. Tap an object, or hold to tip a pan.</p>
      <Modal open={!!panel} onClose={() => setPanel(null)} label={spot.title} className={`hero-panel ${panel?.left ? 'left' : ''}`}>
        <div className="p-5">
          <button type="button" className="box-btn float-right ml-3 !min-h-11 !px-4" onClick={() => setPanel(null)}>
            close
          </button>
          <h2 className="text-2xl">{spot.title}</h2>
          <p className="clear-both pt-3 text-sm leading-relaxed text-soft">{spot.text}</p>
          <a href={spot.href} className="box-btn mt-4 w-full" onClick={() => setPanel(null)}>
            {spot.go}
          </a>
        </div>
      </Modal>
    </section>
    </div>
  )
}
