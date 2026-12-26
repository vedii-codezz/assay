/** A stamped gold bar on a dark plinth, lit by one warm lamp. It turns a little with the pointer. */
import { useThree } from '@react-three/fiber'
import { useEffect, useMemo, useRef } from 'react'
import { BoxGeometry, EdgesGeometry, type Group } from 'three'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import type { SceneProps } from '../Scene.tsx'
import { BAR, boxFor } from '../opening/dots.ts'
import Stage from './Stage.tsx'
import { Haze, Studio, paint } from './light.tsx'

const FACE = { w: 512, h: Math.round((512 * BAR.h) / BAR.w) }
const DEPTH = 0.26

/** The ASSAY mark (public/mark.svg) and name, pressed into the face: a dark cut with a bright lower edge. */
function stamp(g: CanvasRenderingContext2D) {
  g.fillStyle = '#f2cd78'
  g.fillRect(0, 0, FACE.w, FACE.h)
  const lines = ['M3 3h26v26H3z', 'M11 7h10l4 4v10l-4 4H11l-4-4V11z', 'M11.500 21 16 10.500 20.500 21M13.300 17.500h5.400']
  for (const [offset, color] of [[5, '#ffe6ad'], [0, '#5e4012']] as const) {
    g.save()
    g.translate(FACE.w / 2 - 160, FACE.h * 0.18 + offset)
    g.scale(10, 10)
    g.strokeStyle = color
    g.lineWidth = 1.1
    lines.forEach((d) => g.stroke(new Path2D(d)))
    g.restore()
    g.fillStyle = color
    g.font = '500 62px "Inter Variable", sans-serif'
    g.textAlign = 'center'
    g.letterSpacing = '28px'
    g.fillText('ASSAY', FACE.w / 2 + 14, FACE.h * 0.74 + offset)
  }
  g.strokeStyle = '#8a641f'
  g.lineWidth = 4
  g.strokeRect(34, 34, FACE.w - 68, FACE.h - 68)
}

function Bar() {
  const size = useThree((s) => s.size)
  const camera = useThree((s) => s.camera)
  const invalidate = useThree((s) => s.invalidate)
  const bar = useRef<Group>(null)

  const face = useMemo(() => paint(FACE.w, FACE.h, stamp), [])
  const body = useMemo(() => new RoundedBoxGeometry(BAR.w, BAR.h, DEPTH, 5, 0.045), [])
  const plinth = useMemo(() => new BoxGeometry(1.5, 0.34, 0.8), [])
  const rim = useMemo(() => new EdgesGeometry(plinth), [plinth])
  useEffect(() => () => [face, body, plinth, rim].forEach((x) => x.dispose()), [face, body, plinth, rim])

  useEffect(() => {
    const tilt = (e: PointerEvent) => {
      if (!bar.current || e.pointerType !== 'mouse' || scrollY > innerHeight / 2) return
      bar.current.rotation.y = -BAR.turn + (e.clientX / innerWidth - 0.5) * 0.3
      invalidate()
    }
    addEventListener('pointermove', tilt)
    return () => removeEventListener('pointermove', tilt)
  }, [invalidate])

  // the same place on screen as the dots: pixels turned into world units on the plane z = 0
  const unit = (2 * camera.position.z * Math.tan((21 * Math.PI) / 180)) / size.height
  const box = boxFor(size.width, size.height)
  return (
    <group position={[(box.x - size.width / 2) * unit, -(box.y - size.height / 2) * unit, 0]} scale={box.half * unit}>
      <group ref={bar} position={[0, -BAR.y, 0]} rotation={[0, -BAR.turn, 0]}>
        <mesh geometry={body}>
          <meshStandardMaterial color="#f2cd78" metalness={1} roughness={0.28} />
        </mesh>
        <mesh position={[0, 0, DEPTH / 2 + 0.002]}>
          <planeGeometry args={[BAR.w - 0.09, BAR.h - 0.09]} />
          <meshStandardMaterial map={face} color="#fff" metalness={0.85} roughness={0.36} bumpMap={face} bumpScale={1.4} />
        </mesh>
      </group>
      {/* the plinth, its top under the bar */}
      <group position={[0, -BAR.y - BAR.h / 2 - 0.17, 0]} rotation={[0, -BAR.turn, 0]}>
        <mesh geometry={plinth}>
          <meshStandardMaterial color="#4a4a4a" metalness={0.4} roughness={0.45} />
        </mesh>
        {/* a faint rim, so the dark block keeps its shape */}
        <lineSegments geometry={rim}>
          <lineBasicMaterial color="#8d7a5a" transparent opacity={0.45} />
        </lineSegments>
      </group>
      <Haze position={[0, 0.15, -1.2]} size={[4.2, 4.2]} color="#2a1703" />
      {/* one warm lamp, above and to the left */}
      <pointLight position={[-1.4, 1.5, 1.6]} intensity={16 * (box.half * unit) ** 2} color="#ffdcae" />
    </group>
  )
}

export default function Hero(props: SceneProps) {
  return (
    <Stage {...props} from={[0, 0, 10]} travel={0} look={[0, 0, 0]} fog={[30, 60]} still>
      <Studio intensity={0.55} />
      <Bar />
    </Stage>
  )
}
