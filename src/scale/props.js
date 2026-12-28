// What the story adds to the scale: a written page on the top sheet, five brass weights and a real slab to stand on.
import * as THREE from 'three'
import { peers } from '../sampleData.ts'
import { usdm } from '../valuation.ts'
import { WEIGHT } from './story.ts'

export const PAGE = { w: 1776, h: 1200 }
// the top sheet's corners in the paper hanger's space: back left, back right, front right, front left
export const SHEET = [[-.151, -.4472, -.0928], [.1447, -.4472, -.1063], [.1538, -.4472, .0934], [-.1419, -.4472, .1069]]

/** A sample filing: heading, lines of text, a small table and one line lit amber. All figures from sampleData. */
export function drawPage(canvas) {
  const c = peers[0], g = canvas.getContext('2d'), { w, h } = PAGE
  const sans = getComputedStyle(document.body).fontFamily, serif = `'Instrument Serif', serif`
  canvas.width = w; canvas.height = h
  g.fillStyle = '#eee3ca'; g.fillRect(0, 0, w, h)
  const text = (s, x, y, size, font = sans, colour = '#1d1810', align = 'left') => {
    g.font = `${size}px ${font}`; g.fillStyle = colour; g.textAlign = align; g.fillText(s, x, y, w - 200)
  }
  const rule = (y, weight = 3) => { g.fillStyle = '#6d6250'; g.fillRect(100, y, w - 200, weight) }
  text('SAMPLE DATA · FICTIONAL FILING', 100, 100, 36, sans, '#6d6250')
  text(`FORM ${c.filing.form} · PAGE ${c.filing.page}`, w - 100, 100, 36, sans, '#6d6250', 'right')
  text(c.name, 100, 230, 124, serif)
  text(`Accession ${c.filing.accession}`, 100, 300, 40, sans, '#6d6250')
  rule(336, 5)
  ;[`For ${c.filing.period}, ${c.name}`,
    `reported revenue of ${usdm(c.revenue)} and net income of ${usdm(c.netIncome)}.`,
    `It had ${c.shares}m diluted shares, total debt of ${usdm(c.debt)}`,
    `and cash of ${usdm(c.cash)}.`].forEach((line, i) => text(line, 100, 425 + i * 72, 54))
  text('In USD millions', 100, 760, 38, sans, '#6d6250'); rule(785)
  const rows = [['Revenue', c.revenue], ['Operating income', c.operatingIncome], ['Depreciation and amortization', c.da], ['Net income', c.netIncome]]
  rows.forEach(([name, value], i) => {
    const y = 870 + i * 84
    if (i === 1) {                                            // the one line the figure is traced to
      g.save(); g.shadowColor = '#f0a23c'; g.shadowBlur = 60; g.fillStyle = '#f0a23c'; g.fillRect(84, y - 60, w - 168, 82); g.restore()
    }
    text(name, 100, y, 54); text(String(value), w - 100, y, 54, sans, '#1d1810', 'right')
    rule(y + 24, 2)
  })
}

export function makeSheet(canvas) {
  const map = new THREE.CanvasTexture(canvas); map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 16
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(SHEET.flat(), 3))
  geo.setAttribute('uv', new THREE.Float32BufferAttribute([0, 1, 1, 1, 1, 0, 0, 0], 2))
  geo.setIndex([0, 3, 2, 0, 2, 1]); geo.computeVertexNormals()
  // unlit, a shade under white so the tone curve leaves the ink readable
  const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ map, color: 0xf2e6d0, transparent: true, side: THREE.DoubleSide }))
  mesh.position.y = .0004; mesh.renderOrder = 1
  return mesh
}

const soft = () => {                                          // a wide, soft shadow, so a weight sits on the pan
  const c = document.createElement('canvas'); c.width = c.height = 128
  const g = c.getContext('2d'), fade = g.createRadialGradient(64, 64, 18, 64, 64, 64)
  fade.addColorStop(0, 'rgba(0,0,0,.9)'); fade.addColorStop(.5, 'rgba(0,0,0,.5)'); fade.addColorStop(1, 'rgba(0,0,0,0)')
  g.fillStyle = fade; g.fillRect(0, 0, 128, 128)
  return new THREE.CanvasTexture(c)
}

const engraving = name => {
  const c = document.createElement('canvas'); c.width = 512; c.height = 288
  const g = c.getContext('2d'), font = size => `700 ${size}px 'Instrument Serif', serif`
  g.textAlign = 'center'; g.textBaseline = 'middle'
  // a blackened band with the letters polished bright: the strongest contrast brass gives
  g.fillStyle = '#160d03'; g.fillRect(0, 0, 512, 288); g.font = font(100)
  g.font = font(Math.min(230, 100 * 400 / g.measureText(name).width))     // as large as the face allows
  g.lineWidth = 3; g.strokeStyle = g.fillStyle = '#ffe2a8'; g.strokeText(name, 256, 150); g.fillText(name, 256, 150)
  g.fillStyle = '#c99440'; g.fillRect(0, 0, 512, 12); g.fillRect(0, 276, 512, 12)
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16
  return t
}

// light catching the silhouette, so dark brass stands clear of the pale paper behind it
const rim = () => new THREE.ShaderMaterial({
  uniforms: { k: { value: 1 } }, depthWrite: false, transparent: true,
  blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor,
  vertexShader: 'varying vec3 n,v;varying float up;void main(){vec4 m=modelViewMatrix*vec4(position,1.);up=abs(normal.y);n=normalMatrix*normal;v=-m.xyz;gl_Position=projectionMatrix*m;}',
  fragmentShader: 'uniform float k;varying vec3 n,v;varying float up;void main(){float f=pow(1.-abs(dot(normalize(n),normalize(v))),4.)*(1.-up);gl_FragColor=vec4(vec3(1.8,1.2,.55)*f*k,0.);}',
})

/** brass() gives each weight its own copy of the scale's metal, so it can fade in. facing: which way the names look; blank leaves them off. */
export function makeWeights(brass, facing, blank) {
  const { r, h } = WEIGHT
  const profile = [[0, 0], [.94, 0], [1, .03], [1, .09], [.93, .12], [.9, .14], [.9, .7], [.96, .72], [.93, .75], [.62, .8], [.3, .82], [.26, .86], [.42, .9], [.42, .96], [.25, 1], [0, 1]]
  const body = new THREE.LatheGeometry(profile.map(([x, y]) => new THREE.Vector2(x * r, y * h)), 48)
  const band = new THREE.CylinderGeometry(r * .906, r * .906, h * .52, 40, 1, true, facing - 1.2, 2.4)
  // read by the scale's own metal shader, so the weights need none of their own: darker brass (w), worn bright on the edges (z)
  const at = body.attributes.position, ao = []
  for (let i = 0; i < at.count; i++) {
    const y = at.getY(i) / h
    ao.push(1, 1, [.03, .09, .72, .96].some(edge => Math.abs(y - edge) < .006) ? 1 : 0, 1)
  }
  body.setAttribute('_ao', new THREE.Float32BufferAttribute(ao, 4))
  const disc = new THREE.PlaneGeometry(r * 4.4, r * 4.4); disc.rotateX(-Math.PI / 2)
  const shadow = soft()
  return peers.slice(0, 3).map(c => {
    const group = new THREE.Group()
    const metal = new THREE.Mesh(body, brass()); metal.renderOrder = 1       // drawn after the pan, so it can fade in over it
    // fading by blend state alone: marking it transparent would compile the whole tracing shader again
    Object.assign(metal.material, { blending: THREE.CustomBlending, blendSrc: THREE.ConstantAlphaFactor, blendDst: THREE.OneMinusConstantAlphaFactor,
      blendSrcAlpha: THREE.ConstantAlphaFactor, blendDstAlpha: THREE.OneMinusConstantAlphaFactor, blendAlpha: 1 })
    const name = blank ? null : new THREE.Mesh(band, new THREE.MeshBasicMaterial({ map: engraving(c.name.split(' ')[0]), transparent: true, depthWrite: false }))
    if (name) { name.position.y = h * .42; name.renderOrder = 2; group.add(name) }
    const edge = new THREE.Mesh(body, rim()); edge.renderOrder = 3
    group.add(metal, edge)
    const under = new THREE.Mesh(disc, new THREE.MeshBasicMaterial({ map: shadow, transparent: true, depthWrite: false }))
    return { group, under, fade: o => { metal.material.blendAlpha = edge.material.uniforms.k.value = o; if (name) name.material.opacity = o } }
  })
}

/** The slab under the scale, for when the camera leaves the flat picture of it. */
export function makeSlab() {
  // flat colours per face (ends, ends, top, bottom, front, back): nothing to light, and next to nothing to compile
  const faces = [0x0b0704, 0x0b0704, 0x1d150d, 0x000000, 0x120c07, 0x0b0704].map(color => new THREE.MeshBasicMaterial({ color, transparent: true }))
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(2.06, .115, .86), faces)
  mesh.position.y = -.0576
  return mesh
}

/** The CSS matrix3d that lays a w × h box onto four screen points: top left, top right, bottom right, bottom left. */
export function onto(w, h, [[x0, y0], [x1, y1], [x2, y2], [x3, y3]]) {
  const dx1 = x1 - x2, dx2 = x3 - x2, dy1 = y1 - y2, dy2 = y3 - y2, sx = x0 - x1 + x2 - x3, sy = y0 - y1 + y2 - y3
  const det = dx1 * dy2 - dx2 * dy1, g = (sx * dy2 - dx2 * sy) / det, k = (dx1 * sy - sx * dy1) / det
  return `matrix3d(${[(x1 - x0 + g * x1) / w, (y1 - y0 + g * y1) / w, 0, g / w, (x3 - x0 + k * x3) / h, (y3 - y0 + k * y3) / h, 0, k / h, 0, 0, 1, 0, x0, y0, 0, 1].join(',')})`
}
