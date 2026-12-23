import { useThree } from '@react-three/fiber'
import { useEffect, useMemo } from 'react'
import { BoxGeometry, EdgesGeometry, type BufferGeometry, type Texture } from 'three'
import { deals, type Deal } from '../sampleData.ts'
import { dealEv, usdm } from '../valuation.ts'
import type { SceneProps } from '../Scene.tsx'
import Stage from './Stage.tsx'
import { Haze, Studio, paint } from './light.tsx'

/** A filing page drawn from the sample data. */
const pageTexture = (d: Deal) =>
  paint(360, 480, (g) => {
    g.fillStyle = '#d6d1c7'
    g.fillRect(0, 0, 360, 480)
    g.fillStyle = '#111'
    g.font = '600 20px sans-serif'
    g.fillText(`${d.filing.form} · SAMPLE`, 28, 46)
    g.font = '30px serif'
    g.fillText(d.target, 28, 92)
    g.fillRect(28, 108, 304, 1)
    g.font = '18px serif'
    g.fillText(`Enterprise value ${usdm(dealEv(d))}`, 28, 140)
    const lines = [
      `Operating ${d.operatingIncome < 0 ? 'loss' : 'income'} ${usdm(d.operatingIncome)}`,
      `D&A ${usdm(d.da)}`,
      ...(d.netIncome < 0 ? [`Net loss ${usdm(d.netIncome)}`] : []),
    ]
    lines.forEach((line, i) => {
      g.fillStyle = '#f0a23c'
      g.fillRect(28, 154 + i * 26, 230, 24)
      g.fillStyle = '#111'
      g.fillText(line, 30, 172 + i * 26)
    })
    g.fillStyle = '#5c5a55'
    for (let i = 0; i < 10; i++) g.fillRect(28, 246 + i * 19, i % 4 === 3 ? 190 : 304, 5)
  })

type Spot = { p: [number, number, number]; r: number; s: number }
const spots: Spot[] = [
  { p: [-4.9, -0.2, 0.4], r: 0.55, s: 1.15 },
  { p: [5.4, -0.7, 0], r: -0.6, s: 1.2 },
  { p: [-2.3, -1.5, -3], r: 0.34, s: 1 },
  { p: [2.4, 1.3, -3.5], r: -0.36, s: 1 },
  { p: [-5, 2.9, -5], r: 0.6, s: 0.9 },
  { p: [5.4, 2.9, -6], r: -0.5, s: 0.9 },
]

// Portrait: two whole cards, above and below the headline, so no names or figures are cut at the edges.
const loss = deals.findIndex((d) => d.netIncome < 0)
const tallSpots: (Spot & { page: number })[] = [
  { p: [0.7, 2.15, -3], r: -0.28, s: 0.95, page: loss },
  { p: [-0.7, -2.5, -3], r: 0.42, s: 0.95, page: (loss + deals.length - 1) % deals.length },
]

function Cards({ pages, edges }: { pages: Texture[]; edges: BufferGeometry }) {
  const tall = useThree((s) => s.size.height > s.size.width)
  return (tall ? tallSpots : spots.map((b, i) => ({ ...b, page: i % pages.length }))).map((b, i) => (
    <group key={i} position={b.p} rotation={[0, b.r, b.r / 8]} scale={b.s}>
      <mesh>
        <planeGeometry args={[1.35, 1.8]} />
        <meshBasicMaterial map={pages[b.page]} color="#bdbdbd" />
      </mesh>
      <mesh>
        <boxGeometry args={[2, 2.6, 0.8]} />
        <meshPhysicalMaterial color="#cccccc" transmission={0.96} thickness={0.6} roughness={0.06} ior={1.4} clearcoat={1} />
      </mesh>
      <lineSegments geometry={edges}>
        <lineBasicMaterial color="#cacaca" transparent opacity={0.75} />
      </lineSegments>
    </group>
  ))
}

export default function Deals(props: SceneProps) {
  const pages = useMemo(() => deals.map(pageTexture), [])
  const edges = useMemo(() => {
    const box = new BoxGeometry(2, 2.6, 0.8)
    const e = new EdgesGeometry(box)
    box.dispose()
    return e
  }, [])
  useEffect(() => () => [...pages, edges].forEach((t) => t.dispose()), [pages, edges])
  return (
    <Stage {...props} from={[0, 0.2, 8.5]} travel={1.6} look={[0, 0, -3]} portrait={{ x: 0, z: 4 }} fog={[12, 28]}>
      <Studio intensity={1.3} />
      <ambientLight intensity={0.3} />
      <directionalLight position={[2, 5, 5]} intensity={1.2} color="#e4e4e4" />
      <pointLight position={[0, -3.5, -1]} intensity={90} distance={14} color="#ff8a14" />
      <Haze position={[0, -3, -9]} size={[30, 12]} color="#70430f" dithering />
      <Haze position={[0, 1, -10]} size={[34, 18]} color="#303030" dithering />
      <Cards pages={pages} edges={edges} />
    </Stage>
  )
}
