import { Canvas, useFrame } from '@react-three/fiber'
import { useRef, type ReactNode } from 'react'
import type { SceneProps } from '../Scene.tsx'

/** Slow, bounded drift: eases forward and back, so the camera never jumps or passes through anything. */
function Drift({ from, travel, look, portrait }: { from: [number, number, number]; travel: number; look: [number, number, number]; portrait: Shift }) {
  const t = useRef(0)
  useFrame(({ camera, size }, delta) => {
    const tall = size.height > size.width
    const dx = tall ? portrait.x : 0
    const dz = tall ? portrait.z : 0
    t.current += Math.min(delta, 0.05)
    const k = (1 - Math.cos((t.current * Math.PI) / 24)) / 2
    camera.position.set(from[0] + dx + Math.sin(t.current / 11) * 0.25, from[1], from[2] + dz - k * travel)
    camera.lookAt(look[0] + dx, look[1], look[2])
  })
  return null
}

type Shift = { x: number; z: number }

/** still: a fixed camera that draws only when something changes. */
type Props = SceneProps & { children: ReactNode; from: [number, number, number]; travel: number; look: [number, number, number]; fog: [number, number]; portrait?: Shift; still?: boolean }

export default function Stage({ active, onReady, onLost, children, from, travel, look, fog, portrait = { x: 0, z: 0 }, still }: Props) {
  return (
    <Canvas
      frameloop={!active ? 'never' : still ? 'demand' : 'always'}
      dpr={[1, 1.5]}
      camera={{ position: from, fov: 42 }}
      gl={{ antialias: true, powerPreference: 'high-performance' }}
      onCreated={({ gl, camera }) => {
        camera.lookAt(...look)
        gl.domElement.addEventListener('webglcontextlost', onLost, { once: true })
        requestAnimationFrame(() => requestAnimationFrame(onReady))
      }}
    >
      <color attach="background" args={['#030303']} />
      <fog attach="fog" args={['#0b0b0b', ...fog]} />
      {!still && <Drift from={from} travel={travel} look={look} portrait={portrait} />}
      {children}
    </Canvas>
  )
}
