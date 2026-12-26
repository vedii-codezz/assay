import { Component, Suspense, lazy, useEffect, useRef, useState, type ReactNode } from 'react'

const scenes = {
  hero: lazy(() => import('./scenes/Hero.tsx')),
  deals: lazy(() => import('./scenes/Deals.tsx')),
}

export type SceneProps = { active: boolean; onReady: () => void; onLost: () => void }

const STILL_QUERY = '(max-width: 640px), (max-height: 480px), (prefers-reduced-motion: reduce)'

export function hasWebGL() {
  try {
    const gl = document.createElement('canvas').getContext('webgl2')
    gl?.getExtension('WEBGL_lose_context')?.loseContext()
    return !!gl
  } catch {
    return false
  }
}

class Fallback extends Component<{ onError: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch() {
    this.props.onError()
  }
  render() {
    return this.state.failed ? null : this.props.children
  }
}

/** Still image first; the 3D scene loads near the viewport and renders only while visible. */
export default function Scene({ name }: { name: keyof typeof scenes }) {
  const ref = useRef<HTMLDivElement>(null)
  const [still, setStill] = useState(() => matchMedia(STILL_QUERY).matches)
  const [failed, setFailed] = useState(false)
  const [near, setNear] = useState(false)
  const [active, setActive] = useState(false)
  const [ready, setReady] = useState(false)
  const live = !still && !failed && near

  useEffect(() => {
    const mq = matchMedia(STILL_QUERY)
    const change = () => {
      setStill(mq.matches)
      setReady(false)
    }
    mq.addEventListener('change', change)
    return () => mq.removeEventListener('change', change)
  }, [])

  useEffect(() => {
    if (still || failed) return
    if (!hasWebGL()) return setFailed(true)
    const load = new IntersectionObserver(([e]) => e.isIntersecting && setNear(true), { rootMargin: '600px' })
    const play = new IntersectionObserver(([e]) => setActive(e.isIntersecting))
    load.observe(ref.current!)
    play.observe(ref.current!)
    return () => {
      load.disconnect()
      play.disconnect()
    }
  }, [still, failed])

  const Live = scenes[name]
  const lose = () => {
    setFailed(true)
    setReady(false)
  }

  return (
    <div ref={ref} className="absolute inset-0" aria-hidden="true" data-scene={name} data-live={live && ready} data-active={active}>
      <picture>
        <source media="(max-aspect-ratio: 1/1)" srcSet={`/${name}-tall.jpg`} />
        <img
          src={`/${name}.jpg`}
          alt=""
          // cover would push the bar off a squarish window, so the hero's tall still is shown whole there
          className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-700 ${name === 'hero' ? '[@media(min-aspect-ratio:3/5)_and_(max-aspect-ratio:1/1)]:object-contain' : ''}`}
          style={{ opacity: live && ready ? 0 : 1 }} />
      </picture>
      {live && (
        <Fallback onError={lose}>
          <Suspense fallback={null}>
            <div className="absolute inset-0 transition-opacity duration-700" style={{ opacity: ready ? 1 : 0 }}>
              <Live active={active} onReady={() => setReady(true)} onLost={lose} />
            </div>
          </Suspense>
        </Fallback>
      )}
    </div>
  )
}
