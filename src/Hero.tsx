/**
 * The first screen: a photograph-like still of a balance in a dark hall, with slow light on top.
 * The picture, glow and dust share one box with the image's proportions, so they stay aligned at any size.
 */
import { useRef, useState } from 'react'
import gsap from 'gsap'
import { useGSAP } from '@gsap/react'
import './hero.css'

// keep in step with the same query in hero.css
const PHONE = '(max-aspect-ratio: 5/8), (max-width: 480px) and (orientation: portrait)'
const set = (name: string, widths: number[], type: string) => widths.map((w) => `/${name}-${w}.${type} ${w}w`).join(', ')
const WIDE_WIDTHS = [960, 1280, 1672]
const PHONE_WIDTHS = [390, 560]
// the wide picture covers the screen, so a tall window needs a file wider than itself
const WIDE_SIZES = 'max(100vw, 178vh)'

/** Motes along the beam, in the 1672×941 picture's own coordinates; scattered by two unrelated steps. */
const DUST = Array.from({ length: 28 }, (_, i) => {
  const t = (i * 0.7549) % 1
  const across = ((i * 0.5698) % 1) * 2 - 1
  return {
    left: `${((200 + 320 * t + across * (20 + 60 * t)) / 1672) * 100}%`,
    top: `${((40 + 480 * t - across * (10 + 20 * t)) / 941) * 100}%`,
    size: 1 + (i % 3) * 0.6,
    seconds: 16 + (i % 7) * 2,
  }
})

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

  return (
    <section id="top" ref={ref} className="hero" data-lit={lit}>
      <div className="hero-art" aria-hidden="true">
        <div className="hero-light">
          <picture>
            <source media={PHONE} type="image/avif" srcSet={set('balance-phone', PHONE_WIDTHS, 'avif')} sizes="100vw" />
            <source media={PHONE} type="image/webp" srcSet={set('balance-phone', PHONE_WIDTHS, 'webp')} sizes="100vw" />
            <source type="image/avif" srcSet={set('balance', WIDE_WIDTHS, 'avif')} sizes={WIDE_SIZES} />
            <img src="/balance-1672.webp" srcSet={set('balance', WIDE_WIDTHS, 'webp')} sizes={WIDE_SIZES} alt="" fetchPriority="high" onLoad={() => setLit(true)} />
          </picture>
          <span className="hero-glow" />
          {DUST.map((d, i) => (
            <span key={i} className="hero-dust" style={{ left: d.left, top: d.top, width: d.size, height: d.size, animationDuration: `${d.seconds}s`, animationDelay: `${-i * 1.7}s` }} />
          ))}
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
    </section>
  )
}
