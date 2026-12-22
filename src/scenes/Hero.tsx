import { useEffect, useMemo } from 'react'
import { AdditiveBlending, BoxGeometry, EdgesGeometry } from 'three'
import { peers } from '../sampleData.ts'
import { companyMultiple } from '../valuation.ts'
import type { SceneProps } from '../Scene.tsx'
import Stage from './Stage.tsx'
import { Haze, Studio, paint } from './light.tsx'

const AMBER = '#ff8a14'

// Bar heights come from the sample peers' EV / EBITDA (the outlier is capped so it stays in frame).
const heights = peers.map((p) => Math.min(companyMultiple(p, 'evEbitda'), 17) / 3)

type Slab = { x: number; z: number; h: number; w: number }
const slabs: Slab[] = []
// two receding walls of the hall, deliberately unequal
for (let i = 0; i < 9; i++) {
  slabs.push({ x: -5.4 - (i % 2) * 0.35, z: 3 - i * 2.2, h: heights[i % 6] + 1.6 - i * 0.04, w: 1.15 })
  slabs.push({ x: 5.9 + (i % 3) * 0.3, z: 2 - i * 2.4, h: heights[(i + 3) % 6] + 0.9, w: 0.95 })
}
// the bar chart across the far end
;[0, 2, 5, 1, 3, 4, 0, 1].forEach((p, i) => slabs.push({ x: -4.6 + i * 1.22, z: -13 - (i % 2) * 0.3, h: heights[p] * 0.85, w: 0.8 }))

// the company being valued
const target = { x: 4.5, z: -5.5, h: 3.1, w: 0.66 }

// unit-box outline, scaled per slab, so the dark slabs keep a readable rim
const box = new BoxGeometry(1, 1, 1)
const edges = new EdgesGeometry(box)

export default function Hero(props: SceneProps) {
  // hotter at the foot, like metal cooling upward
  const molten = useMemo(
    () =>
      paint(8, 256, (g) => {
        const r = g.createLinearGradient(0, 256, 0, 0)
        r.addColorStop(0, '#ffe2a8')
        r.addColorStop(0.3, '#ff9a1f')
        r.addColorStop(1, '#a84a00')
        g.fillStyle = r
        g.fillRect(0, 0, 8, 256)
      }),
    [],
  )
  const reflection = useMemo(
    () =>
      paint(64, 256, (g) => {
        for (let x = 0; x < 64; x++) {
          const edge = Math.sin((x / 63) * Math.PI) ** 2
          const r = g.createLinearGradient(0, 0, 0, 256)
          r.addColorStop(0, `rgb(${170 * edge} ${90 * edge} ${15 * edge})`)
          r.addColorStop(1, '#000')
          g.fillStyle = r
          g.fillRect(x, 0, 1, 256)
        }
      }),
    [],
  )
  useEffect(() => () => [molten, reflection].forEach((t) => t.dispose()), [molten, reflection])

  return (
    <Stage {...props} from={[0, 2.3, 10]} travel={3.2} look={[0, 3.6, -8]} portrait={{ x: 3.6, z: 0 }} fog={[12, 38]}>
      <Studio intensity={0.75} />
      <hemisphereLight args={['#929292', '#050505', 0.45]} />
      <directionalLight position={[-7, 5, 7]} intensity={0.8} color="#d4d4d4" />
      <directionalLight position={[6, 4, 9]} intensity={0.35} color="#d4d4d4" />
      <Haze position={[0, 1.8, -18]} size={[42, 18]} color="#6c6c6c" />

      {slabs.map((s, i) => (
        <group key={i} position={[s.x, s.h / 2, s.z]} scale={[s.w, s.h, 0.5]}>
          <mesh geometry={box}>
            <meshStandardMaterial color="#4d4d4d" metalness={0.2} roughness={0.55} />
          </mesh>
          <lineSegments geometry={edges}>
            <lineBasicMaterial color="#909090" transparent opacity={0.22} />
          </lineSegments>
        </group>
      ))}

      <mesh position={[target.x, target.h / 2, target.z]}>
        <boxGeometry args={[target.w, target.h, 0.45]} />
        <meshStandardMaterial color="#000" emissive="#fff" emissiveMap={molten} emissiveIntensity={1.15} toneMapped={false} />
      </mesh>
      <pointLight position={[target.x, 1.3, target.z + 0.8]} intensity={14} distance={6} color={AMBER} />
      <Haze position={[target.x, 1.4, target.z - 0.5]} size={[4, 6]} color="#3d1e00" />
      {/* the slab's reflection, starting at its foot */}
      <mesh position={[target.x, 0.01, target.z + 2.2]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[target.w * 1.5, 4]} />
        <meshBasicMaterial map={reflection} blending={AdditiveBlending} depthWrite={false} />
      </mesh>

      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[60, 60]} />
        <meshStandardMaterial color="#181818" metalness={0} roughness={0.9} />
      </mesh>
    </Stage>
  )
}
