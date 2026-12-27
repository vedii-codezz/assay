// The hall's pillars, drifting very slowly past. Sizes and places are build_scale.py's (Blender z up and y away
// become y up and -z here), and they start where they stand in the still picture.
import * as THREE from 'three'
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'

const FLOOR = -.115, GAP = 3.1, FIRST = 1.3, EACH = 11, NEAR = FIRST - 2 * GAP, SPEED = .22, EASE = 3

/** How far the hall has come after t seconds: from standstill, so the fade from the still shows no double pillars. */
export const travelled = t => SPEED * (t - EASE * (1 - Math.exp(-t / EASE)))
/** Depth of pillar i (Blender y). It leaves past the camera and returns at the dark far end. */
export const depth = (i, gone) => NEAR + (((FIRST + GAP * i - gone - NEAR) % (GAP * EACH)) + GAP * EACH) % (GAP * EACH)

function column() {
  const prof = [[.80, 0], [.80, .62], [.77, .66], [.70, .70], [.70, 1.18], [.74, 1.21], [.74, 1.27], [.66, 1.33], [.62, 1.40], [.60, 1.44], [.60, 2.4], [.60, 3.4], [.60, 5], [.60, 8.2]]
  const side = 6, vs = [], ix = []
  for (const [r, z] of prof) for (let s = 0; s < 4; s++) for (let j = 0; j <= side; j++) {
    const t = -1 + 2 * j / side, [x, y] = [[t, -1], [1, t], [-t, 1], [-1, -t]][s]
    vs.push(x * r * .8, z + FLOOR, -y * r * .8)
  }
  const m = 4 * (side + 1)
  for (let i = 0; i < prof.length - 1; i++) for (let s = 0; s < 4; s++) for (let j = 0; j < side; j++) {
    const a = i * m + s * (side + 1) + j
    ix.push(a, a + 1, a + m + 1, a, a + m + 1, a + m)
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(vs, 3)); g.setIndex(ix)
  const smooth = mergeVertices(g); smooth.computeVertexNormals()
  return smooth
}

export function createHall(canvas, grade) {
  const gl = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true })
  gl.setClearColor(0, 0); gl.toneMapping = THREE.NeutralToneMapping; gl.toneMappingExposure = 1.19
  // stone mottling, baked once
  const n = 256, d = new Uint8Array(n * n)
  for (let octave = 4; octave <= 64; octave *= 4) {
    const g = Array.from({ length: octave * octave }, Math.random), at = (x, y) => g[(y % octave) * octave + (x % octave)]
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const u = x / n * octave, v = y / n * octave, i = Math.floor(u), j = Math.floor(v), a = u - i, b = v - j
      d[y * n + x] += 255 * (octave === 4 ? .55 : octave === 16 ? .3 : .15) * ((at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - b) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * b)
    }
  }
  const stone = new THREE.DataTexture(d, n, n, THREE.RedFormat)
  stone.wrapS = stone.wrapT = THREE.MirroredRepeatWrapping; stone.magFilter = THREE.LinearFilter; stone.minFilter = THREE.LinearMipmapLinearFilter; stone.generateMipmaps = true; stone.needsUpdate = true

  const uSize = { value: new THREE.Vector2(1, 1) }
  const material = mirror => new THREE.ShaderMaterial({
    uniforms: { tStone: { value: stone }, uMirror: { value: mirror }, uSize }, side: THREE.DoubleSide,
    transparent: true, depthWrite: true,
    vertexShader: `uniform float uMirror;varying vec3 vP,vN,vL;varying float vDeep,vSide;
      void main(){
        vec4 w=modelMatrix*vec4(position,1.);vP=w.xyz;vN=normalize(mat3(modelMatrix)*normal);
        vec3 o=modelMatrix[3].xyz;vSide=sign(o.x);vL=vec3(vSide*1.0,6.1,o.z+.35);vDeep=-o.z;
        if(uMirror>0.)w.y=2.*${FLOOR}-w.y;
        gl_Position=projectionMatrix*viewMatrix*w;
      }`,
    fragmentShader: `uniform sampler2D tStone;uniform float uMirror;uniform vec2 uSize;varying vec3 vP,vN,vL;varying float vDeep,vSide;
      void main(){
        float s=texture2D(tStone,vec2(vP.x+vP.z,vP.y)*.55).r*.7+texture2D(tStone,vec2(vP.z-vP.x,vP.y*.6)*.17+.4).r*.6;
        float grain=texture2D(tStone,vec2(vP.x+vP.z,vP.y*.8)*2.3).r;
        vec3 n=normalize(vN);if(!gl_FrontFacing)n=-n;
        vec3 to=vL-vP;float far=dot(to,to),face=max(0.,dot(n,to)/sqrt(far));
        float lamp=(vSide<0.?1.:.72)*face*30./far;                                    // each pillar's raking light, from above
        float fill=.11+.10*max(0.,n.z)+.10*smoothstep(5.,0.,vP.y);
        vec3 c=vec3(.150,.090,.042)*max(.08,1.7*s-.45)*(.6+.8*grain)*(fill*.55+lamp);
        vec2 q=gl_FragCoord.xy/uSize-vec2(.17,1.02);c*=1.+1.3*exp(-q.x*q.x*22.-q.y*q.y*3.5);   // the shaft of light
        c*=pow(.86,max(0.,vDeep-1.3)/${GAP.toFixed(1)}*1.6);
        float a=smoothstep(29.,19.,vDeep);                           // clear, not black, before it wraps
        if(uSize.y>uSize.x)a*=smoothstep(.76,.46,gl_FragCoord.y/uSize.y);      // on phones their tops are lost in the dark
        if(uMirror>0.)a*=.34*exp(-(vP.y-(${FLOOR}))*1.1);
        gl_FragColor=vec4(c,1.);
        #include <tonemapping_fragment>
        ${grade}
        gl_FragColor=vec4(gl_FragColor.rgb*a,a);
      }`,
    premultipliedAlpha: true,
  })
  const scene = new THREE.Scene(), geo = column()
  // the slab only hides what is behind it: the picture underneath already shows it
  const slab = new THREE.Mesh(new THREE.BoxGeometry(2.06, .115, .86), new THREE.MeshBasicMaterial({ colorWrite: false }))
  slab.position.y = -.0575; slab.renderOrder = -1; scene.add(slab)
  const pillars = []
  for (const [mirror, mat] of [[0, material(0)], [1, material(1)]]) for (const s of [-1, 1]) for (let i = 0; i < EACH; i++) {
    const p = new THREE.Mesh(geo, mat); p.position.x = s * 3.62; p.frustumCulled = false; p.renderOrder = mirror
    scene.add(p); pillars.push([p, i])
  }
  return {
    resize(w, h) { gl.setPixelRatio(Math.min(devicePixelRatio, 1) * .75); gl.setSize(w, h, false); gl.getDrawingBufferSize(uSize.value) },   // the originals are a little out of focus
    compile: cam => gl.compileAsync(scene, cam),
    draw(cam, seconds) {
      const gone = travelled(seconds)
      for (const [p, i] of pillars) p.position.z = -depth(i, gone)
      gl.render(scene, cam)
    },
    dispose() { gl.dispose(); gl.forceContextLoss() },
  }
}
