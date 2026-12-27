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
import { peers, subject } from './sampleData.ts'
import { usd, valuation } from './valuation.ts'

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

const LINES = ['see where every number comes from.', 'weigh it against companies like it.', 'know what it’s really worth.']
// on desktop the large captions break where these spaces are
const BROKEN = [<>see where <br />every number <br />comes from.</>, LINES[1], LINES[2]]
const WEIGHED = peers.slice(0, 3).map((p) => p.name.split(' ')[0]) // the names engraved on the weights
const STILLS = [
  { name: 'source', alt: 'A sample filing page on the paper pan of the scale: a heading, lines of text and a small table with one line lit amber' },
  { name: 'weigh', alt: `The scale level, with three dark brass weights engraved ${WEIGHED.join(', ')} in front of the paper` },
  { name: 'value', alt: 'The amber on its pan, glowing warmly' },
]

/** The sample company's implied value per share at the peers' Q1, harmonic mean and Q3. */
function Range() {
  const v = valuation(peers, subject, 'evEbitda', 'harmonic')
  return (
    <dl className="range">
      <p className="sample">Implied value per share</p>
      <p className="sample pb-2">{subject.name} · EV/EBITDA</p>
      {([['high', v.high], ['middle', v.perShare], ['low', v.low]] as const).map(([name, n]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{usd(n)}</dd>
        </div>
      ))}
    </dl>
  )
}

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
    root.addEventListener('story', close)
    return () => {
      query.removeEventListener('change', change)
      removeEventListener('scroll', fade)
      root.removeEventListener('story', close)
    }
  }, [])

  useEffect(() => {
    // the scale gives up the pinned scroll on a slow device or a failed file, and takes it back
    const root = ref.current!
    const change = (e: Event) => setPin((e as CustomEvent<boolean>).detail)
    root.addEventListener('pin', change)
    return () => root.removeEventListener('pin', change)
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
    <>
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
      <div className="hero-words" onFocus={() => ref.current!.hasAttribute('data-story') && scrollTo({ top: 0, behavior: 'instant' })}>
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
      {pin && (
        <>
          <canvas className="story-page" data-part="page" role="img" aria-label={STILLS[0].alt} />
          <div className="hero-story">
            {LINES.map((line, i) => (
              <div key={line} className="story-line" style={{ opacity: `var(--c${i + 1}, 0)` }}>
                <h2>{BROKEN[i]}</h2>
                {i === 1 && (
                  <p className="story-names">
                    {WEIGHED.map((n) => (
                      <span key={n}>{n}</span>
                    ))}
                  </p>
                )}
              </div>
            ))}
            <div className="story-range">
              <Range />
            </div>
            <p className="story-sample sample">Sample data</p>
          </div>
        </>
      )}
    </section>
      {pin && <span id="story" className="story-mark" />}
    </div>
    {!pin && (
      <section id="story" className="story-still">
        <p className="sample">Sample data</p>
        {LINES.map((line, i) => (
          <div key={line}>
            <img src={`/story-${STILLS[i].name}.jpg`} alt={STILLS[i].alt} width={1200} height={1200} loading="lazy" />
            <h2>{line}</h2>
            {i === 1 && <p className="text-sm text-soft">{WEIGHED.join(' · ')}</p>}
            {i === 2 && <Range />}
          </div>
        ))}
      </section>
    )}
    </>
  )
}
