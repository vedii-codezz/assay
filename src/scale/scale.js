/** The live, ray-traced balance on the first screen. Source model: build_scale.py (Blender), exported to public/scale.glb. */
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { createMotion } from './motion.js'
import { TRACE } from './tracer.js'
import { can3d } from './can.ts'
import { createHall } from './hall.js'
import { LOW, REST as SEATS, SCREENS, SIDE, story, WEIGHT, weightAt } from './story.ts'
import { PAGE, SHEET, drawPage, makeSheet, makeSlab, makeWeights, onto } from './props.js'
import { aim, between, blank, fit } from './camera.js'
// match the Blender pictures' finish: neutral tone curve, then a 0.8 gamma
const GRADE = '#include <colorspace_fragment>\n#ifdef TONE_MAPPING\n gl_FragColor.rgb = pow(max(gl_FragColor.rgb, 0.), vec3(1.25));\n#endif\n'

/**
 * The still picture is always there first. Any failure or slow device simply leaves it in place. Returns a function that stops it.
 * fixed: a tool page's own held look at the scale in place of the scroll story: { shot, side } where shot is a name in VIEWS
 * and side is [x0, x1, y0, y1] fractions of the page's wide still, used when the words stand beside the scale.
 */
export function mountScale(root, tallQuery, fixed) {
  const calm = matchMedia('(prefers-reduced-motion: reduce)')
  let stop
  const start = () => { if (!stop && can3d()) stop = run(root, tallQuery, fixed) }
  const quit = () => { stop?.(); stop = null }
  const change = () => calm.matches ? quit() : start()
  calm.addEventListener('change', change)
  start()
  return () => { calm.removeEventListener('change', change); quit() }
}

// lets input and painting happen between the heavy steps of loading
const breathe = () => new Promise(r => setTimeout(r))

const buildAway = (groups, signal) => new Promise((resolve, reject) => {
  const worker = new Worker(new URL('./trees.worker.js', import.meta.url), { type: 'module' })
  signal.addEventListener('abort', () => worker.terminate())
  worker.onmessage = e => { worker.terminate(); resolve(e.data) }
  worker.onerror = () => { worker.terminate(); reject(new Error('could not build the ray-tracing data')) }
  worker.postMessage(groups)
})

const VARS = ['--words', '--away', '--dim', '--range', '--sample', '--hall', '--edge', '--c1', '--c2', '--c3']
const UP = Math.PI / 180
// the tool pages' views: what the visitor's drag turns the scale about, and how bright the amber burns
const VIEWS = {
  amber: { axis: [-.614, 0, .007], glow: 1.9 }, weights: { axis: [.6, 0, 0], glow: 1 },
  beam: { axis: [0, 0, 0], glow: 1 }, paper: { axis: [.6, 0, 0], glow: 1 },
}

function run(root, tallQuery, fixed) {
  const $ = name => root.querySelector(`[data-part="${name}"]`)
  const off = new AbortController(), { signal } = off
  let disposeView = () => {}
  // add or drop the pinned scroll length without the page below jumping
  const pin = on => {
    if (root.hasAttribute('data-pin') === on) return
    const next = root.nextElementSibling, html = document.documentElement, was = next?.getBoundingClientRect().top
    html.style.overflowAnchor = 'none'
    root.toggleAttribute('data-pin', on)
    root.dispatchEvent(new CustomEvent('pin', { detail: on }))     // the page shows the story as still pictures without it
    if (next && was <= 0) scrollBy({ top: next.getBoundingClientRect().top - was, behavior: 'instant' })
    html.style.overflowAnchor = ''
    dispatchEvent(new Event('resize'))                            // scroll-linked animations measure again
  }
  if (!fixed) pin(true)
  const end = () => { off.abort(); disposeView(); pin(false); delete root.dataset.live; delete root.dataset.story; delete root.dataset.gone; delete root.dataset.landed; delete root.dataset.one; $('page').removeAttribute('style'); for (const v of VARS) root.style.removeProperty(v); root.querySelectorAll('.hero-spot').forEach(b => ['style', 'data-far', 'data-hot'].forEach(a => b.removeAttribute(a))); $('controls').hidden = $('hint').hidden = true }
  build().catch(e => { if (!signal.aborted) { console.warn('3D scale unavailable, keeping the still picture', e); end() } })
  return end

  async function build() {
    const gltf = await new GLTFLoader().loadAsync('/scale.glb')
    if (signal.aborted) return
    const V = (x, y, z) => new THREE.Vector3(x, y, z)
    const canvas = $('view'), backdrop = $('hall'), hero = root.querySelector('.hero'), tall = matchMedia(tallQuery), move = createMotion()
    const FLOOR = -.115                                         // slab top is y = 0
    // the same cameras as build_scale.py
    const CAMS = { wide: { at: [0, .34, 9], lens: 62, shift: .124, w: 16, h: 9 }, tall: { at: [0, .30, 5], lens: 69, shift: .402, w: 9, h: 16 } }

    await breathe(); if (signal.aborted) return
    const gl = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: false, powerPreference: 'high-performance' })
    await breathe()
    const pillars = createHall($('pillars'), GRADE)
    disposeView = () => { gl.setAnimationLoop(null); gl.dispose(); gl.forceContextLoss(); pillars.dispose() }
    gl.setClearColor(0, 0); gl.toneMapping = THREE.NeutralToneMapping; gl.toneMappingExposure = .98
    gl.autoClear = false

    const scene = new THREE.Scene(), world = new THREE.Group(), table = new THREE.Group(), cam = new THREE.PerspectiveCamera()
    scene.add(world); world.add(table); table.add(gltf.scene)

    // until the graphics chip has caught up: asking it anything before then holds the whole page
    const gpuDone = async () => {
      const ctx = gl.getContext(), fence = ctx.fenceSync(ctx.SYNC_GPU_COMMANDS_COMPLETE, 0)
      ctx.flush()
      do await new Promise(r => setTimeout(r, 16))
      while (!signal.aborted && ctx.getSyncParameter(fence, ctx.SYNC_STATUS) !== ctx.SIGNALED)
      ctx.deleteSync(fence)
    }

    // ---- light: the studio cards from Blender become the reflections in the metal
    const cards = new THREE.Scene(), HOT = [1, .84, .64], WARM = [1, .74, .48]
    for (const [x, y, z, w, h, e, c] of [
      [-1.9, 1.3, 1.9, .30, 2.4, 42, HOT], [2.3, 1.0, 1.3, .18, 2.2, 22, WARM], [-1.6, 1.5, -1.8, .34, 1.8, 62, HOT],
      [1.8, 1.3, -1.7, .34, 1.8, 54, WARM], [-.7, 1.9, 3.4, 1.6, 1.0, 5.5, HOT], [-1.2, 5.2, .6, 1.0, 1.0, 26, HOT],
      [-3.4, 1.4, -1.6, .5, 4, 1.1, WARM], [3.4, 1.4, -1.6, .5, 4, .8, WARM]]) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(...c).multiplyScalar(e), side: THREE.DoubleSide }))
      m.position.set(x, y - .5, z); m.lookAt(0, 0, 0); cards.add(m)
    }
    const floorCard = new THREE.Mesh(new THREE.PlaneGeometry(9, 9), new THREE.MeshBasicMaterial({ color: new THREE.Color(.02, .014, .008) }))
    floorCard.rotation.x = -Math.PI / 2; floorCard.position.y = -.65; cards.add(floorCard)
    cards.background = new THREE.Color(.012, .008, .005)
    await breathe(); if (signal.aborted) return
    // the cards' shader first, in the background, for the kind of target the reflections are drawn into
    const probe = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType })
    gl.setRenderTarget(probe); await gl.compileAsync(cards, cam); gl.setRenderTarget(null); probe.dispose()
    if (signal.aborted) return
    const pm = new THREE.PMREMGenerator(gl)
    // tiny runs first: they build the generator's own shaders, a few at a time, without the heavy drawing that would hold the page up
    for (const blur of [0, .012]) {
      pm.fromScene(cards, blur, .1, 30, { size: 16 }).dispose()
      await gpuDone(); if (signal.aborted) return
    }
    scene.environment = pm.fromScene(cards, .012, .1, 30, { size: 512 }).texture; pm.dispose()
    const key = new THREE.DirectionalLight(new THREE.Color(...HOT), 2.2); key.position.set(-3, 5.2, 1.6); key.target.position.set(0, .4, 0)
    scene.add(key, key.target)
    const glow = new THREE.PointLight(new THREE.Color(1, .48, .12), .55, 1.1, 2)

    // ---- ray tracing data: Trace0..3 are light copies of the stand, the beam and the two hangers
    const copies = [0, 1, 2, 3].map(i => gltf.scene.getObjectByName(`Trace${i}`))
    const trees = await buildAway(copies.map(({ geometry: { attributes: a, index }, scale, position: c }) => {
      const out = { pos: [], nor: [], id: [], index: index.array }
      for (let i = 0; i < a.position.count; i++) { out.pos.push(a.position.getX(i) * scale.x + c.x, a.position.getY(i) * scale.x + c.y, a.position.getZ(i) * scale.x + c.z); out.nor.push(a.normal.getX(i), a.normal.getY(i), a.normal.getZ(i)); out.id.push(Math.round(a._ao.getX(i) * 255)) }
      return out
    }), signal)
    if (signal.aborted) return
    copies.forEach(o => o.removeFromParent())
    const table2d = d => { const h = Math.ceil(d.length / 4096), full = new Float32Array(h * 4096); full.set(d); const t = new THREE.DataTexture(full, 1024, h, THREE.RGBAFormat, THREE.FloatType); t.needsUpdate = true; return t }
    const rays = { tNodes: { value: table2d(trees.nodes) }, tTris: { value: table2d(trees.tris) }, uRoot: { value: trees.roots.map(q => new THREE.Vector2(...q)) }, uIn: { value: [0, 1, 2, 3].map(() => new THREE.Matrix4()) },
      uTrace: { value: 1 }, uRest: { value: 0 }, uSeed: { value: 0 } }

    // ---- materials
    const NOISE = `float h3(vec3 p){p=fract(p*.3183099+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
      float vn(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
      float fbm(vec3 p){return vn(p)*.5+vn(p*2.03+7.)*.27+vn(p*4.1+3.)*.15+vn(p*8.3)*.08;}
      float lin(float v,float a,float b){return clamp((v-a)/(b-a),0.,1.);}`
    const extend = (mat, k, defs, body, rough = '', ao = true) => {
      mat.onBeforeCompile = sh => {
        Object.assign(sh.uniforms, rays, { uK: { value: k }, uGlow: glowAmount })
        sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>\nuniform float uK;varying vec3 vP;varying vec3 vNo;varying vec4 vAo;${ao ? 'attribute vec4 _ao;' : ''}`)
          .replace('#include <begin_vertex>', `#include <begin_vertex>\nvP=position*uK;vNo=normal;vAo=${ao ? '_ao' : 'vec4(1.,1.,0.,0.)'};`)
        sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vP;varying vec3 vNo;varying vec4 vAo;uniform float uGlow;${NOISE}${defs}`)
          .replace('#include <color_fragment>', body).replace('#include <envmap_physical_pars_fragment>', '#include <envmap_physical_pars_fragment>\n' + TRACE)
          .replace('#include <lights_fragment_begin>', `
            vec3 wO=transpose(mat3(viewMatrix))*vViewPosition,wN=transformDirectionByInverseViewMatrix(normal,viewMatrix),wV=normalize(wO),wP=cameraPosition-wO;
            float keyLit=1.;
            if(uTrace>.5){pixel=uint(gl_FragCoord.x)+uint(gl_FragCoord.y)*8192u;
              vec3 L=normalize(vec3(-3.,4.8,1.6));if(uRest>.5)L=tilted(L,.22);
              if(dot(wN,L)>0.&&trace(wP+wN*.003,L,true).id>=0.)keyLit=0.;}
            ` + THREE.ShaderChunk.lights_fragment_begin.replace('getDirectionalLightInfo( directionalLight, directLight );', '$&\ndirectLight.color*=keyLit;'))
          .replace('#include <opaque_fragment>', 'outgoingLight=clamp(outgoingLight,0.,3.);\n#include <opaque_fragment>')   // tiny glints would never average out
          .replace('#include <lights_fragment_maps>', `#include <lights_fragment_maps>
            if(uTrace>.5){vec3 d=reflect(-wV,wN);float q=material.roughness;
              if(uRest>.5){d=reflect(-wV,tilted(wN,q*.72));if(dot(d,wN)<=0.)d=reflect(d,wN);radiance=follow(wP+wN*.003,d,q*.7)*envMapIntensity;}   // at rest: many blurred rays, averaged
              else radiance=mix(radiance,follow(wP+wN*.003,d,q)*envMapIntensity,.8);}                                                       // moving: one clean ray
          `)
          .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>\n${rough}`)
          .replace('#include <aomap_fragment>', 'float shade=mix(uTrace>.5?.5:.05,1.,vAo.y*vAo.y);reflectedLight.indirectSpecular*=shade*mix(.35,1.,vAo.x);reflectedLight.indirectDiffuse*=shade;')
      }
      mat.customProgramCacheKey = () => body + ao
      return mat
    }
    const glowAmount = { value: 1 }, lit = { value: 0 }
    const spots = [$('spot-value'), $('spot-sources')].filter(Boolean)   // left pan first; a page view has none
    const metal = (k, ao) => extend(new THREE.MeshStandardMaterial({ metalness: 1, roughness: .3 }), k, 'float grime;', `
      grime=lin(vAo.x,.30,.9)*mix(.45,1.,lin(fbm(vP*22.),.32,.58));
      vec3 lo=mix(vec3(.045,.027,.013),vec3(.020,.013,.007),vAo.w),hi=mix(vec3(.57,.388,.168),vec3(.128,.086,.04),vAo.w);
      diffuseColor.rgb=mix(lo,hi,grime);diffuseColor.rgb=mix(diffuseColor.rgb,min(vec3(1.),hi*1.45),.55*lin(vAo.z,.55,.85));`,
      'roughnessFactor=clamp(mix(.55,.25,grime)+.14*lin(fbm(vP*120.),.3,.7)-.05+.17*vAo.w,.08,1.);', ao)
    const paper = k => extend(new THREE.MeshStandardMaterial({ roughness: .85 }), k, '', 'diffuseColor.rgb=mix(vec3(.76,.60,.38),vec3(.88,.73,.50),vAo.w)*mix(.45,1.,vAo.x);', '', true)
    // amber: march a short way through the stone along the bent view ray, gathering honey-coloured light
    const amberMat = k => {
      const m = extend(new THREE.MeshStandardMaterial({ roughness: .1, color: 0x120500, envMapIntensity: .8 }), k, 'varying vec3 vEyeO;', '', '', false), first = m.onBeforeCompile
      m.onBeforeCompile = sh => {
        first(sh)
        sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vEyeO;').replace('#include <project_vertex>', '#include <project_vertex>\nvEyeO=(inverse(modelViewMatrix)*vec4(0.,0.,0.,1.)).xyz*uK;')
        sh.fragmentShader = sh.fragmentShader.replace('#include <emissivemap_fragment>', `
          vec3 v=normalize(vP-vEyeO),n=normalize(vNo),r=refract(v,n,1./1.54),R=vec3(.148,.095,.124),q=vP/R,d=r/R;
          float B=dot(q,d),A=dot(d,d),far=max(.02,-2.*B/A),dt=far/9.,T=1.;vec3 sum=vec3(0.);
          for(int i=0;i<9;i++){vec3 p=vP+r*dt*(float(i)+.5);float h=lin(p.y,.075,-.085)*mix(.62,1.,lin(fbm(p*13.),.3,.7));
            float veil=smoothstep(.60,.72,fbm(p*vec3(9.,30.,9.)+4.));
            vec3 c=mix(vec3(.74,.23,.008),vec3(1.,.60,.09),h)*(.16+3.0*pow(h,1.7))+veil*vec3(.5,.26,.05);
            sum+=T*c*dt*9.;T*=exp(-dt*9.);}
          totalEmissiveRadiance+=sum*uGlow*1.3;`)
      }
      m.customProgramCacheKey = () => 'amber'
      return m
    }
    const part = {}
    gltf.scene.traverse(o => {
      part[o.name] = o
      if (!o.isMesh) return
      const k = Math.abs(o.scale.y)
      o.material = o.name === 'Amber' ? amberMat(k) : o.name === 'Paper' ? paper(k) : metal(o.isInstancedMesh ? .3 : k, !o.isInstancedMesh)
      o.frustumCulled = false
    })
    part.Paper.material.emissive.setRGB(.76, .55, .3); part.Paper.material.emissiveIntensity = 0
    const beam = part.Beam, hang = [part.HangerL, part.HangerR]
    // the model's engraving is on the front of the beam only: copy those raised triangles to the back
    const front = part.BeamMetal, at = front.geometry.attributes.position, all = front.geometry.index.array
    const raised = v => { const x = Math.abs(at.getX(v)) * front.scale.x, z = at.getZ(v) * front.scale.x; return x > .06 && x < .52 && z > .0125 && z < .0165 }
    const relief = new THREE.BufferGeometry(), keep = []
    for (let i = 0; i < all.length; i += 3) if (raised(all[i]) && raised(all[i + 1]) && raised(all[i + 2])) keep.push(all[i], all[i + 1], all[i + 2])
    for (const [name, a] of Object.entries(front.geometry.attributes)) relief.setAttribute(name, a)
    relief.setIndex(keep)
    const back = new THREE.Mesh(relief, front.material); back.position.copy(front.position).x *= -1; back.scale.copy(front.scale); back.rotation.y = Math.PI
    back.frustumCulled = false; beam.add(back)
    hang[0].add(glow); glow.position.set(0, -.47, .02)
    // unseen, generous shapes to press on
    const pads = hang.map((h, i) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(.3, .3, .3, 16)); m.position.y = -.50; m.visible = false; m.userData.side = i ? 1 : -1; h.add(m); return m })

    // ---- floor reflection: draw the scale upside down below the floor, soften it, add it to the picture
    const block = new THREE.Mesh(new THREE.BoxGeometry(2.06, .23, .86), new THREE.MeshBasicMaterial({ color: 0 })); block.position.y = FLOOR; block.visible = false; world.add(block)
    const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 2 })
    const flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), sheet = new THREE.Scene()
    const mirrorMat = new THREE.ShaderMaterial({
      uniforms: { t: { value: rt.texture }, edge: { value: 0 }, unit: { value: 1 }, gain: { value: 1 } }, depthTest: false, depthWrite: false, transparent: true,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor,
      vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}',
      fragmentShader: `varying vec2 u;uniform sampler2D t;uniform float edge,unit,gain;
        void main(){float d=max(0.,(edge-u.y)/unit);vec3 c=vec3(0.);float w=0.;
          for(int i=-5;i<=5;i++)for(int j=-1;j<=1;j++){float g=exp(-float(i*i)*.09-float(j*j)*.6);c+=g*clamp(texture2D(t,u+unit*vec2(float(j)*.0035,float(i)*.011)*(.25+d*1.3)).rgb,0.,1.3);w+=g;}
          gl_FragColor=vec4(c/w*.20*gain,1.);
          #include <tonemapping_fragment>
          ${GRADE}
        }` })
    const plane = new THREE.PlaneGeometry(2, 2), pass = (mat, s = new THREE.Scene()) => { s.add(new THREE.Mesh(plane, mat)); return s }
    pass(mirrorMat, sheet)
    // the scale is drawn to `now`; at rest, frames are averaged in `sum` until the grain is gone
    const target = (samples, filter = THREE.NearestFilter) => new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples, minFilter: filter, magFilter: filter })
    const now2d = target(2, THREE.LinearFilter), sum = [target(0), target(0)]; sum.forEach(t => { t.depthBuffer = false })
    const quad = 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', plain = { depthTest: false, depthWrite: false, vertexShader: quad }
    const blendMat = new THREE.ShaderMaterial({ ...plain, uniforms: { a: { value: null }, b: { value: now2d.texture }, k: { value: 1 } }, blending: THREE.NoBlending,
      fragmentShader: 'varying vec2 u;uniform sampler2D a,b;uniform float k;void main(){vec4 old=texture2D(a,u),c=texture2D(b,u);bool ok=c.r>=0.&&c.g>=0.&&c.b>=0.&&c.a>=0.&&c.r<4.&&c.g<4.&&c.b<4.;gl_FragColor=k==1.?(ok?c:vec4(0.)):mix(old,ok?c:old,k);}' })
    const showMat = new THREE.ShaderMaterial({ ...plain, uniforms: { t: { value: null } }, transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      fragmentShader: `varying vec2 u;uniform sampler2D t;void main(){vec4 c=texture2D(t,u);gl_FragColor=vec4(c.rgb/max(c.a,1e-4),1.);
        #include <tonemapping_fragment>
        ${GRADE}
        gl_FragColor=vec4(gl_FragColor.rgb*c.a,c.a);}` })
    const blend = pass(blendMat), show = pass(showMat)
    await breathe(); if (signal.aborted) return
    // ---- what the story brings: the writing, the weights, the slab
    await document.fonts.ready
    if (signal.aborted) return
    const pageCanvas = $('page'); drawPage(pageCanvas)
    const sheetMesh = makeSheet(pageCanvas), slab = makeSlab()
    const weights = makeWeights(() => metal(1, true), 0, !!fixed)     // a page's weights carry no names
    const extras = fixed ? [] : [[world, slab], [hang[1], sheetMesh], ...weights.flatMap(w => [[hang[1], w.group], [hang[1], w.under]])]   // added once the scale is up
    if (fixed) world.add(slab)                                   // a page view starts on the slab, without writing
    if (fixed?.shot === 'weights') for (const w of weights) hang[1].add(w.group, w.under)

    // ---- size: reproduce the same crop as the pictures
    let quality = 0, view, W = 1, H = 1, settled = 0, arm = 180
    const pads2d = [$('pressL'), $('pressR')].filter(Boolean)
    // where the hanger pivots are at a given beam tilt, and the shots, worked out once per size
    const pivot = (side, tilt) => V(side * .6 * Math.cos(tilt) + .0095 * Math.sin(tilt), .8 + side * .6 * Math.sin(tilt) - .0095 * Math.cos(tilt), 0)
    const from3 = (yaw, pitch) => V(Math.sin(yaw * UP) * Math.cos(pitch * UP), Math.sin(pitch * UP), Math.cos(yaw * UP) * Math.cos(pitch * UP))
    let shots
    const now3d = blank(), mid = blank()
    const frame3d = () => {
      // the free part of the screen for the object, beside the words or under them
      const vis = Math.min(hero.clientHeight, innerHeight), side = matchMedia(SIDE).matches, top = H - vis
      const box = (x0, x1, y0, y1) => [W * x0, W * x1, top + vis * y0, top + vis * y1]
      const c = CAMS[view], opening = { target: V(c.at[0], c.at[1], 0), turn: new THREE.Quaternion(), dist: c.at[2] }
      const half = 18 / c.lens, k = Math.max(W / c.w, H / c.h), right = half * W / (c.w * k), hh = half * c.h / c.w
      const low = 2 * half * c.shift - hh, high = low + 2 * hh * H / (c.h * k)
      Object.assign(opening, { wide: 2 * right * opening.dist, ox: 0, oy: (low + high) / 2 / (2 * right) })
      const paperAt = pivot(1, LOW), amberAt = pivot(-1, 0).add(V(-.014, -.49, .007))
      // the whole scale: the rims of both pans, level, as far out as the metal goes
      const scalePoints = [V(0, 1.02, 0), V(-.25, 0, .25), V(.25, 0, .25)]
      for (const end of [-1, 1]) for (const [x, z] of [[.275, 0], [-.275, 0], [0, .275], [0, -.275]]) scalePoints.push(pivot(end, 0).add(V(x, -.56, z)))
      // close on the paper pan and the end of the beam; the camera holds still, so the pan is seen to sink
      const closePoints = [pivot(1, LOW).add(V(.3, -.56, 0)), pivot(1, LOW).add(V(-.3, -.56, 0)), pivot(1, 0).add(V(0, -.6, .3)), pivot(1, LOW).add(V(0, -.03, 0))]
      const amberPoints = [V(-.17, -.13, 0), V(.17, -.13, 0), V(-.17, .24, 0), V(.17, .24, 0)].map(p => p.add(amberAt))
      shots = {
        opening,
        page: fit(SHEET.map(p => V(...p).add(paperAt)), from3(0, 68), .36, side ? box(.43, .98, .12, .9) : box(.03, .97, .34, .84), W, H),
        close: fit(closePoints, from3(0, 27), 2.2, side ? box(.48, .97, .1, .94) : box(.03, .97, .46, .92), W, H),
        weigh: fit(scalePoints, from3(0, 15), 4, side ? box(.38, .99, .1, .93) : box(.015, .985, .54, .9), W, H),
        value: fit(amberPoints, from3(-6, 14), 1.5, side ? box(.35, .62, .2, .86) : box(.14, .86, .24, .59), W, H),
      }
      if (fixed) holdShot(scalePoints, amberPoints)
    }
    // a page view's shot. It is framed inside the page's still (16:9 covering the screen beside the words, a square
    // contained in the room under them), so the live scale lands exactly on the picture it replaces
    const holdShot = (whole, amber) => {
      const wide = view === 'wide', [sw, sh] = wide ? [16, 9] : [1, 1], u = (wide ? Math.max : Math.min)(W / sw, H / sh)
      const box = ([x0, x1, y0, y1]) => [x0, x1].map(x => (W - sw * u) / 2 + sw * u * x).concat([y0, y1].map(y => (H - sh * u) / 2 + sh * u * y))
      const pan = end => [[.275, 0], [-.275, 0], [0, .275], [0, -.275], [0, 0]].map(([x, z]) => pivot(end, 0).add(V(x, x || z ? -.56 : -.61, z)))
      const at = (x, y, z) => pivot(1, 0).add(V(x, y, z))
      const [subject, dir, dist, framed] = {
        amber: [pan(-1), from3(-6, 14), 1.5, wide ? amber : [...pan(-1), pivot(-1, 0)]],
        weights: [[...pan(1), ...SEATS.map(([x, y, z]) => at(x, y + WEIGHT.h, z))], from3(0, 20), 1.8],
        beam: [whole, from3(-32, 17), 4.6],
        paper: [[...pan(1), at(-.15, -.44, -.1), at(.15, -.44, .1)], from3(16, 36), 1.3],
      }[fixed.shot]
      shots.value = fit(framed ?? subject, dir, dist, box(wide ? fixed.side : [.06, .94, .12, .9]), W, H)
      shots.subject = subject
    }
    const shoot = () => {
      const s = told
      between(shots.opening, shots.page, s.toPage, now3d)
      if (s.toWeigh) between(shots.page, shots.close, s.toWeigh, now3d)
      if (s.toWide) between(shots.close, shots.weigh, s.toWide, now3d)
      if (s.toValue) { between(shots.weigh, shots.value, s.toValue, now3d); now3d.target.y += .22 * Math.sin(Math.PI * s.toValue) }   // along the beam
      if (s.toEnd) { between(shots.value, shots.opening, s.toEnd, mid); between(mid, mid, 0, now3d) }
      aim(cam, now3d, W, H)
      gl.toneMappingExposure = .98 - .3 * s.toPage * (1 - s.toWeigh)     // the pan close up would outshine the page
      const e = V(0, FLOOR, .43).project(cam), up = V(0, 1 + FLOOR, .43).project(cam)
      mirrorMat.uniforms.edge.value = e.y / 2 + .5; mirrorMat.uniforms.unit.value = (up.y - e.y) / 2
      mirrorMat.uniforms.gain.value = 1 - s.away
    }
    const resize = () => {
      W = hero.clientWidth; H = hero.clientHeight
      const name = tall.matches ? 'tall' : 'wide'
      if (view !== name) { view = name; const src = `/scale-${name}-hall.webp`; if (backdrop.getAttribute('src') !== src) backdrop.src = src }
      frame3d()
      aim(cam, shots.opening, W, H)
      const dpr = Math.min(devicePixelRatio, [2, 1.25, 1, 1][quality], Math.max(1, Math.sqrt(2.6e6 / (W * H))))   // big sharp screens start at a size most graphics chips can trace
      gl.setPixelRatio(dpr); gl.setSize(W, H, false); pillars.resize(W, H)
      const f = quality ? .35 : .5; rt.setSize(Math.ceil(W * dpr * f), Math.ceil(H * dpr * f)); for (const t of [now2d, ...sum]) t.setSize(canvas.width, canvas.height)
      arm = fixed ? Math.min(W, 600) / 3 : V(.6, .29, 0).project(cam).x * W / 2   // drag this far to turn one radian
      pads2d.forEach((b, i) => { const p = V(i ? .6 : -.6, .29, 0).project(cam), r = V((i ? .6 : -.6) + .3, .29, 0).project(cam)
        b.style.left = (p.x * .5 + .5) * 100 + '%'; b.style.top = (.5 - p.y * .5) * 100 + '%'; b.style.width = b.style.height = (r.x - p.x) * W + 'px' })
      shoot(); hall()
      settled = 0; scrolled(); wake()
    }

    // ---- drawing: only while something moves
    let running = false, looping = false, last = 0, seen = true, hot = 0, slow = 0, count = 0
    // a page view is one shot held still (shoot() ends on shots.value), with the visitor still free to turn it
    const look = fixed && VIEWS[fixed.shot]
    const held3d = fixed && { ...story(0), front: 0, away: 1, toPage: 1, toWeigh: 1, toWide: 1, toValue: 1, glow: look.glow, hall: .3 }
    const rest = held3d ? held3d.glow : 1, axis = fixed && V(...look.axis)
    let ready = false, p = 0, goal = 0, kept = null, rolled = 0, told = held3d || story(0)
    const pose = () => {
      const s = told, k = s.front, was = kept ?? move                 // the story starts from however the visitor left it
      const turn = kept ? Math.atan2(Math.sin(kept.turn), Math.cos(kept.turn)) : move.turn, tilt = was.tilt + (s.tilt - was.tilt) * k
      table.rotation.set(fixed ? 0 : was.tip * (1 - k), turn * (1 - k), 0); beam.rotation.z = tilt
      if (fixed) table.position.copy(axis).applyQuaternion(table.quaternion).negate().add(axis)     // turns about what the page looks at, so it stays in frame
      hang.forEach((h, i) => h.rotation.set(was.swing[i][0] * (1 - k), 0, -tilt + was.swing[i][1] * (1 - k) + (i ? s.sway : 0)))
      if (kept) { glowAmount.value = s.glow; lit.value = 0 }
      else {
        glowAmount.value += (rest + (hot === -1 ? .3 : 0) - glowAmount.value) * .12
        lit.value += ((hot === 1 ? .14 : 0) - lit.value) * .12
      }
      glow.intensity = .55 * glowAmount.value; part.Paper.material.emissiveIntensity = lit.value
      sheetMesh.material.opacity = s.ink; sheetMesh.visible = s.ink > 0
      // close up it has to match the flat page laid over it, so the tone curve is undone for it (numbers solved for #eee3ca at this exposure)
      const near = s.toPage * (1 - s.toWeigh)
      sheetMesh.material.color.setRGB(.89 + .91 * near, .79 + 1.05 * near, .63 + 1.32 * near)
      slab.material.forEach(m => m.opacity = s.away); slab.visible = s.away > 0
      weights.forEach((w, i) => {
        const at = fixed?.shot === 'weights' ? { x: SEATS[i][0], y: SEATS[i][1], z: SEATS[i][2], show: 1 } : weightAt(i, (kept ? p : 0) * length)
        w.group.visible = w.under.visible = at.show > 0
        w.group.position.set(at.x, at.y, at.z); w.under.position.set(at.x, SEATS[i][1] + .0002, at.z)
        w.fade(at.show); w.under.material.opacity = at.show * Math.max(0, 1 - (at.y - SEATS[i][1]) * 7)
      })
    }
    // the object buttons ride on the amber and the paper; where they overlap, the farther one fades
    const place = () => {
      const seenAt = [part.Amber, part.Paper].map(o => { const p = o.getWorldPosition(V(0, 0, 0)), far = p.distanceTo(cam.position); p.project(cam); return { x: (p.x * .5 + .5), y: (.5 - p.y * .5), far } })
      spots.forEach((b, i) => { const p = seenAt[i], q = seenAt[1 - i]; b.style.left = p.x * 100 + '%'; b.style.top = p.y * 100 + '%'; b.style.bottom = 'auto'
        b.toggleAttribute('data-far', p.far > q.far && Math.hypot((p.x - q.x) * W, (p.y - q.y) * H) < 44) })
      pageCanvas.style.opacity = told.sharp
      pageCanvas.style.visibility = told.sharp > 0 ? 'visible' : 'hidden'
      if (told.sharp > 0) pageCanvas.style.transform = onto(PAGE.w, PAGE.h, SHEET.map(c => {
        const q = hang[1].localToWorld(V(c[0], c[1] + .0004, c[2])).project(cam)
        return [(q.x * .5 + .5) * W, (.5 - q.y * .5) * H]
      }))
    }
    const REST = 96                                             // frames averaged once it stops
    let turnwise = 0, began = 0
    // from 1.3 screens the pillars are seen from where the story began, so they stay standing behind the close shots
    const hallCam = new THREE.PerspectiveCamera()
    const hall = () => {
      if (!shots || told.toWeigh === 0) return pillars.draw(cam, rolled)
      aim(hallCam, shots.opening, W, H); pillars.draw(hallCam, rolled)
    }
    const mirror = () => {
      if (told.away === 1) return void (rays.uTrace.value = +(quality < 3), gl.setRenderTarget(rt), gl.clear(), world.updateMatrixWorld())
      const off = [slab, sheetMesh, ...weights.flatMap(w => [w.group, w.under])].filter(o => o.visible)
      off.forEach(o => o.visible = false)
      world.scale.y = -1; world.position.y = 2 * FLOOR; block.visible = true; rays.uTrace.value = 0
      const lit = [key.intensity, glow.intensity]; key.intensity = glow.intensity = 0   // these would light the mirrored undersides
      gl.setRenderTarget(rt); gl.clear(); gl.render(scene, cam)
      world.scale.y = 1; world.position.y = 0; block.visible = false; rays.uTrace.value = +(quality < 3); [key.intensity, glow.intensity] = lit
      off.forEach(o => o.visible = true)
      world.updateMatrixWorld()
    }
    const present = t => { showMat.uniforms.t.value = t.texture; gl.setRenderTarget(null); gl.clear(); gl.render(sheet, flat); gl.render(show, flat) }
    const draw = all => {
      pose()
      // fewer pixels while it moves on big screens; fewer still in the story, where the camera is close and tracing costs most (it sharpens at rest)
      // fewest pixels while the camera travels; more while it holds, so the engraving stays sharp as the weights land
      const travelling = ['toPage', 'toWeigh', 'toWide', 'toValue', 'toEnd'].some(k => told[k] > 0 && told[k] < 1)
      const budget = p !== goal ? (travelling ? 4e5 : 6.5e5) : move.turning && !all ? 1.5e6 : 0
      const small = budget ? Math.min(1, Math.sqrt(budget / (canvas.width * canvas.height))) : 1
      now2d.setSize(Math.round(canvas.width * small), Math.round(canvas.height * small))
      if (all || ++turnwise % 2) mirror(); else world.updateMatrixWorld()
      place()
      ;[table, beam, ...hang].forEach((o, i) => rays.uIn.value[i].copy(o.matrixWorld).invert())
      gl.setRenderTarget(now2d); gl.clear(); gl.render(scene, cam); present(now2d); settled = 0
    }
    const refine = () => {                                      // same pose, new random rays and a tiny shift for smooth edges
      if (!settled) { began = performance.now(); draw(true); blendMat.uniforms.k.value = 1; gl.setRenderTarget(sum[0]); gl.render(blend, flat); settled = 6 }   // start from the moving picture so nothing flashes
      const e = cam.projectionMatrix.elements, [x, y] = [e[8], e[9]], n = settled - 5
      e[8] += ((n * .7549) % 1 - .5) * 2 / canvas.width; e[9] += ((n * .5698) % 1 - .5) * 2 / canvas.height
      rays.uRest.value = 1; rays.uSeed.value = n; gl.setRenderTarget(now2d); gl.clear(); gl.render(scene, cam); rays.uRest.value = 0; e[8] = x; e[9] = y
      blendMat.uniforms.a.value = sum[0].texture; blendMat.uniforms.k.value = 1 / ++settled
      gl.setRenderTarget(sum[1]); gl.render(blend, flat); sum.reverse(); present(sum[0])
      return settled > REST || performance.now() - began > 4000   // slow devices stop early, a little grainier
    }
    const frame = now => {
      const ms = now - last; last = now
      if (quality < 2) rolled += Math.min(ms, 100) / 1000          // slow devices keep the pillars still
      const moved = p !== goal
      if (moved) { p += (goal - p) * Math.min(1, ms / 1000 * 9); if (Math.abs(goal - p) < .0008) p = goal; advance(); running = true; settled = 0 }
      hall()
      if (!running) return
      if (!kept) move.advance(Math.min(ms / 1000, .05))
      stats.frames++
      const quiet = kept ? !moved : move.still && Math.abs(glowAmount.value - rest - (hot === -1 ? .3 : 0)) < .004 && Math.abs(lit.value - (hot === 1 ? .14 : 0)) < .002
      if (quiet) { if (quality > 2 ? (draw(true), true) : refine()) { running = false; stats.refined = true } return }
      stats.refined = false; draw()
      if (ms > 0 && ms < 400) { stats.ms = stats.ms * .92 + ms * .08; count++; slow = ms > 30 ? slow + ms / 30 : Math.max(0, slow - 1) }
      if (held === null && count > 12 && slow > 30) {                            // too slow: lower the detail twice, then stop tracing rays, then keep the still picture
        slow = count = 0
        if (quality === 3 && kept) return                                        // never drop the page out from under a reader mid-story
        if (++quality > 3) { console.warn('3D scale too slow here, using the still picture'); return end() }
        resize()
      }
    }
    const loop = () => { if (!ready || looping || !seen || document.hidden || signal.aborted) return; looping = true; last = performance.now(); gl.setAnimationLoop(frame) }
    const halt = () => { looping = false; gl.setAnimationLoop(null) }
    const wake = () => { if (!running && seen && !signal.aborted) { running = true; settled = 0 } loop() }
    // ---- the story follows the scroll; 0 is the opening, 1 the end of the pinned stretch
    let length = SCREENS
    const scrolled = () => {
      if (fixed) return loop()
      const run = root.offsetHeight - innerHeight, top = -root.getBoundingClientRect().top
      length = Math.max(1, run - 16) / innerHeight
      // one "sample data" label at a time: the story's steps aside once the next section's is on screen
      const next = root.nextElementSibling?.querySelector('.sample')
      root.toggleAttribute('data-one', !!next && next.getBoundingClientRect().top < innerHeight)
      goal = run > 0 ? Math.max(0, Math.min(1, (top - 16) / (run - 16))) : 0      // a nudge of a few pixels leaves it as it was
      loop()
    }
    const advance = () => {
      if (fixed) return                                           // a page view holds its shot, on screen or off
      told = story(p * length)
      for (const [name, v] of [['words', told.words], ['away', told.away], ['dim', told.dim], ['range', told.range], ['sample', told.sample], ['hall', told.hall], ['edge', told.edge], ...told.captions.map((o, i) => [`c${i + 1}`, o])])
        root.style.setProperty(`--${name}`, v.toFixed(3))
      root.dataset.landed = told.landed
      root.toggleAttribute('data-gone', seen && told.words < .1)                // off screen they stay reachable
      if (p > 0 && !kept) {                                                     // remember the pose, to give it back
        if (held !== null) drop({ type: 'pointercancel' })
        move.free(); hover(0); pick = 0; canvas.classList.remove('turning')
        kept = { turn: move.turn, tip: move.tip, tilt: move.tilt, swing: move.swing.map(a => [...a]) }
        root.toggleAttribute('data-story', true); root.dispatchEvent(new Event('story'))
      } else if (p === 0 && kept) { kept = null; root.toggleAttribute('data-story', false); wake() }
      shoot()
    }
    // where the two ends of the beam are on screen, amber's first: the checks read the tilt as a visitor sees it
    const ends = () => [-.6, .6].map(x => { const q = beam.localToWorld(V(x, 0, 0)).project(cam); return [(q.x * .5 + .5) * W, (.5 - q.y * .5) * H] })
    // the box on screen around what a page view shows, [left, top, right, bottom] in the window
    const subject = () => { const b = canvas.getBoundingClientRect(), at = shots.subject.map(q => q.clone().applyMatrix4(table.matrixWorld).project(cam))
      const xs = at.map(q => b.left + (q.x * .5 + .5) * b.width), ys = at.map(q => b.top + (.5 - q.y * .5) * b.height)
      return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] }
    const stats = window.scaleStats = { ends, subject, frames: 0, ms: 16, refined: false, move, get quality() { return quality }, get running() { return running }, get looping() { return looping }, get p() { return p }, get story() { return told },
      get pose() { return [table.rotation.x, table.rotation.y, beam.rotation.z, ...hang.map(h => h.rotation.z), ...weights.flatMap(w => [+w.group.visible, ...w.group.position.toArray()])] }, get camera() { return [...cam.position.toArray(), ...cam.quaternion.toArray(), ...cam.projectionMatrix.elements] }, get triangles() { return gl.info.render.triangles } }

    // ---- pointer: sideways drag turns, a press on a pan tips. Vertical swipes stay with the page.
    const ray = new THREE.Raycaster(), pt = new THREE.Vector2()
    const padAt = e => { const b = canvas.getBoundingClientRect(); pt.set((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2)
      ray.ray.origin.copy(cam.position); ray.ray.direction.set(pt.x, pt.y, .5).unproject(cam).sub(cam.position).normalize(); return ray.intersectObjects(pads)[0]?.object.userData.side ?? 0 }
    let held = null, side = 0, pick = 0, x0 = 0, y0 = 0, from = [0, 0], since = 0, travel = 0, trail = []
    const used = () => $('hint').classList.add('done')
    const wrap = a => Math.atan2(Math.sin(a), Math.cos(a)) * 180 / Math.PI
    const hover = over => {
      canvas.classList.toggle('over', !!over); spots.forEach((b, i) => b.toggleAttribute('data-hot', over === (i ? 1 : -1)))
      if (over !== hot) { hot = over; wake() }
    }
    const drop = e => {
      if (held === null) return
      held = null; move.release(); canvas.classList.remove('turning')
      const now = performance.now(), recent = trail.filter(([t]) => now - t < 90)
      move.letGo(recent.reduce((a, [, d]) => a + d, 0) / .09)
      // only a short press that stayed put counts as a click; a scroll ends in pointercancel
      pick = e.type === 'pointerup' && travel < (e.pointerType === 'touch' ? 10 : 5) && now - since < 500 ? side : 0
      wake()
    }
    const on = (t, n, f, o) => t.addEventListener(n, f, { signal, ...o })
    on(canvas, 'pointerdown', e => {
      if (held !== null || e.button) return
      held = e.pointerId; x0 = e.clientX; y0 = e.clientY; from = [x0, y0]; since = performance.now(); travel = 0; trail = []; canvas.setPointerCapture(held)
      move.grab(); side = padAt(e); pick = 0; if (side) { move.pressPan(side); used() }
      if (e.pointerType === 'touch') hover(0)
      wake()
    })
    on(canvas, 'pointermove', e => {
      if (held === null) { if (e.pointerType !== 'touch') hover(padAt(e)); return }
      if (e.pointerId !== held) return
      const dx = e.clientX - x0, dy = e.clientY - y0; x0 = e.clientX; y0 = e.clientY
      const was = travel; travel = Math.max(travel, Math.hypot(x0 - from[0], y0 - from[1]))
      if (travel < 5) return
      if (was < 5 && performance.now() - since < 250) move.release()   // a drag, not a hold: let the pan go
      trail.push([performance.now(), dx / arm]); if (trail.length > 20) trail.shift()
      move.turnBy(dx / arm, dy / arm * .3); $('turn').value = wrap(move.turnTo); canvas.classList.add('turning'); used(); wake()
    })
    for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) on(canvas, n, e => e.pointerId === held && drop(e))
    on(canvas, 'click', () => { if (pick) spots[pick < 0 ? 0 : 1]?.click(); pick = 0 })
    on(canvas, 'pointerleave', () => hover(0))
    on(canvas, 'contextmenu', e => e.preventDefault())
    spots.forEach((b, i) => on(b, 'click', () => { move.pressPan(i ? 1 : -1); move.release(); used(); wake() }))   // the pan dips as the panel opens
    // ---- keyboard and screen readers
    pads2d.forEach((b, i) => {
      const side = i ? 1 : -1, down = () => { move.pressPan(side); used(); wake() }, up = () => { move.release(); wake() }
      on(b, 'keydown', e => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) down(); if (e.key === ' ' || e.key === 'Enter') e.preventDefault() })
      on(b, 'keyup', up); on(b, 'blur', up)
      on(b, 'click', () => { down(); up() })                    // assistive tools send a plain click
    })
    on(window, 'scroll', scrolled, { passive: true })
    on(document, 'visibilitychange', () => document.hidden ? halt() : loop())
    on($('turn'), 'focus', e => { e.target.value = wrap(move.turnTo) })   // a glide moves on after the last drag
    on($('turn'), 'input', e => { move.face(e.target.value * Math.PI / 180); used(); wake() })

    on(canvas, 'webglcontextlost', e => { e.preventDefault(); if (!signal.aborted) end() })

    // every shader, for the target it will draw to, compiled in the background: left to the first draw they freeze the page
    for (const [scene_, camera, into] of [[scene, cam, rt], [scene, cam, now2d], [sheet, flat, null], [show, flat, null], [blend, flat, sum[0]]]) {
      gl.setRenderTarget(into)
      await gl.compileAsync(scene_, camera)
      if (signal.aborted) return
    }
    await pillars.compile(cam)
    await breathe(); if (signal.aborted) return
    resize(); await backdrop.decode()
    await breathe(); if (signal.aborted) return
    const ro = new ResizeObserver(resize); ro.observe(hero); ro.observe(root)
    const io = new IntersectionObserver(([e]) => { seen = e.isIntersecting; scrolled()
      if (seen) wake(); else { halt(); p = goal; advance(); settled = 0; running = true } }); io.observe(root)
    signal.addEventListener('abort', () => { ro.disconnect(); io.disconnect() })
    // the first use of each pass uploads its data: one at a time, so the page stays answering
    for (const first of [
      () => { pose(); mirror() },
      () => { gl.setRenderTarget(now2d); gl.clear(); gl.render(scene, cam) },
      () => { gl.setRenderTarget(null); gl.render(show, flat) },
    ]) {
      first(); await gpuDone()
      if (signal.aborted) return
    }
    draw(true)
    ready = true
    root.dataset.live = ''; $('controls').hidden = $('hint').hidden = false
    scrolled(); wake()
    setTimeout(() => { if (!signal.aborted && held === null && !p) { move.pressPan(-1); move.release(); wake() } }, 1100)   // one small dip shows that it moves
    // what the story adds: nothing on the first screen needs it, so it neither delays that nor lengthens its freeze
    const spare = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType })
    for (const [parent, o] of extras) {
      await breathe(); if (signal.aborted) return
      parent.add(o)
      gl.setRenderTarget(spare); const compiled = gl.compileAsync(o, cam, scene); gl.setRenderTarget(null)
      await compiled
      if (signal.aborted) return
      const was = o.visible; o.visible = true
      gl.setRenderTarget(spare); gl.render(scene, cam); gl.setRenderTarget(null); o.visible = was     // its upload, before the first scroll
    }
    spare.dispose()
    stats.ready = true; if (p) { running = true; settled = 0 }
  }
}
