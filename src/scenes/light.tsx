import { useThree } from '@react-three/fiber'
import { useEffect, useMemo } from 'react'
import { AdditiveBlending, CanvasTexture, EquirectangularReflectionMapping, SRGBColorSpace } from 'three'

export function paint(width: number, height: number, draw: (g: CanvasRenderingContext2D) => void) {
  const c = document.createElement('canvas')
  c.width = width
  c.height = height
  draw(c.getContext('2d')!)
  const t = new CanvasTexture(c)
  t.colorSpace = SRGBColorSpace
  return t
}

function glow(g: CanvasRenderingContext2D, x: number, y: number, rx: number, ry: number, color: string) {
  g.save()
  g.translate(x, y)
  g.scale(rx, ry)
  const r = g.createRadialGradient(0, 0, 0, 0, 0, 1)
  r.addColorStop(0, color)
  r.addColorStop(1, 'rgba(0,0,0,0)')
  g.fillStyle = r
  g.fillRect(-1, -1, 2, 2)
  g.restore()
}

/** A small painted studio, so metal and glass have something to reflect. No download. */
export function Studio({ intensity = 1 }) {
  const scene = useThree((s) => s.scene)
  const env = useMemo(() => {
    const t = paint(512, 256, (g) => {
      g.fillStyle = '#000'
      g.fillRect(0, 0, 512, 256)
      glow(g, 128, 110, 14, 110, '#d0d0d0') // tall strip, left
      glow(g, 384, 100, 10, 100, '#959595') // tall strip, right
      glow(g, 256, 40, 130, 26, '#727272') // ceiling
      glow(g, 300, 200, 90, 36, '#f0902a') // molten floor
    })
    t.mapping = EquirectangularReflectionMapping
    return t
  }, [])
  useEffect(() => {
    scene.environment = env
    scene.environmentIntensity = intensity
    return () => {
      scene.environment = null
      env.dispose()
    }
  }, [scene, env, intensity])
  return null
}

/** Soft haze behind the scene, so dark objects read as silhouettes. */
export function Haze({ position, size, color, dithering }: { position: [number, number, number]; size: [number, number]; color: string; dithering?: boolean }) {
  const map = useMemo(() => paint(256, 256, (g) => glow(g, 128, 128, 128, 128, color)), [color])
  useEffect(() => () => map.dispose(), [map])
  return (
    <mesh position={position}>
      <planeGeometry args={size} />
      <meshBasicMaterial map={map} dithering={dithering} fog={false} blending={AdditiveBlending} depthWrite={false} />
    </mesh>
  )
}
