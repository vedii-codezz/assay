/**
 * The first screen: a brass balance in a dark hall. The words and a still picture come first;
 * the live 3D scale then fades in over the same picture. It turns when dragged and tips when a pan is pressed.
 */
import { useEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { useGSAP } from '@gsap/react'
import './hero.css'

// keep in step with the same query in hero.css
const TALL = '(max-aspect-ratio: 5/8), (max-width: 420px) and (orientation: portrait)'

export function Hero() {
  const ref = useRef<HTMLElement>(null)
  const [lit, setLit] = useState(false)

  useGSAP(
    () => {
      // the camera moves a little closer; it grows from the top of the scale, away from the words
      gsap.matchMedia().add('(prefers-reduced-motion: no-preference)', () => {
        gsap.to('.hero-art', { scale: 1.05, ease: 'none', scrollTrigger: { trigger: ref.current, start: 'top top', end: 'bottom top', scrub: 0.6 } })
      })
    },
    { scope: ref },
  )

  useEffect(() => {
    let stop: (() => void) | undefined
    let gone = false
    const load = () =>
      import('./scale/scale.js').then(({ mountScale }) => { if (!gone) stop = mountScale(ref.current!, TALL) }, () => {}) // no 3D file: the still stays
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
    <section id="top" ref={ref} className="hero" data-lit={lit}>
      <div className="hero-art">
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
          <canvas data-part="view" />
        </div>
        <div className="hero-controls" data-part="controls" hidden>
          <button type="button" data-part="pressL" className="hero-pan">Press the amber pan</button>
          <button type="button" data-part="pressR" className="hero-pan">Press the paper pan</button>
          <input type="range" data-part="turn" min="-35" max="35" step="1" defaultValue="0" aria-label="Turn the scale" />
        </div>
        <div className="hero-fade" />
      </div>
      <div className="hero-words">
        <h1>
          <span className="block">know what it’s</span> <span className="block">really worth.</span>
        </h1>
        <p className="lede !mt-[min(1.5rem,2.5svh)] !max-w-xl !text-neutral-200">Find the right comparables, and see the source of every number.</p>
        <a href="#demo" className="box-btn mt-[min(1.75rem,3svh)] shrink-0 bg-black/50">
          try the demo
        </a>
      </div>
      <p className="hero-hint" data-part="hint" hidden>Drag to turn it. Press a pan to tip it.</p>
    </section>
  )
}
