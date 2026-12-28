/** A page's own view of the landing page's scale: the still first, then the same live 3D, which turns when dragged. */
import { useEffect, useRef } from 'react'
import { can3d } from '../scale/can.ts'

// the words stand under this shape of screen's header, above the scale; keep in step with pages.css
const STACKED = 'not all and (min-width: 640px) and (min-aspect-ratio: 3/2)'

export type View = { shot: 'amber' | 'weights' | 'beam' | 'paper'; side: number[] }

export function ScaleView({ view, still, alt }: { view: View; still: string; alt: string }) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let stop: (() => void) | undefined
    let gone = false
    // the 3D files are fetched only where they can run, and after the words and picture
    const load = () => {
      if (can3d()) import('../scale/scale.js').then(({ mountScale }) => { if (!gone) stop = mountScale(ref.current!, STACKED, view) }, () => {})
    }
    const calm = matchMedia('(prefers-reduced-motion: reduce)')
    const start = () => { if (!stop) load() }
    if (document.readyState === 'complete') load()
    else addEventListener('load', load, { once: true })
    calm.addEventListener('change', start)
    return () => {
      gone = true
      removeEventListener('load', load)
      calm.removeEventListener('change', start)
      stop?.()
    }
  }, [view])

  return (
    <div ref={ref} className="view">
    <div className="hero">
      <picture className="view-still">
        <source media={STACKED} srcSet={`/pages/${still}-tall.webp`} />
        <img src={`/pages/${still}-wide.webp`} alt={alt} fetchPriority="high" />
      </picture>
      <div className="view-live" aria-hidden="true">
        <img data-part="hall" alt="" />
        <canvas data-part="pillars" />
        <canvas data-part="view" />
      </div>
      <canvas data-part="page" hidden />
      <div className="view-controls" data-part="controls" hidden>
        <input type="range" data-part="turn" min="-180" max="180" step="5" defaultValue="0" aria-label="Turn the scale" />
      </div>
      <p className="view-hint" data-part="hint" hidden>Drag to turn</p>
    </div>
    </div>
  )
}
