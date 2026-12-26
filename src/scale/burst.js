// The scale in pieces. Points are sampled once on its real surfaces; where each one is at any moment of the
// burst comes only from the point's own seed and the scroll position, so scrolling back rebuilds it exactly.
import * as THREE from 'three'
import { MeshSurfaceSampler } from 'three/addons/math/MeshSurfaceSampler.js'

// when the piece of the picture at this spot lets go (0..1 of the burst): from the middle outwards, raggedly.
// The picture and the points both use it, so one vanishes exactly as the other appears.
export const RELEASE = `uniform vec2 uCore;uniform float uRatio,uReach;
  float h2(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
  float vnoise(vec2 x){vec2 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(h2(i),h2(i+vec2(1,0)),f.x),mix(h2(i+vec2(0,1)),h2(i+vec2(1,1)),f.x),f.y);}
  float release(vec2 uv){vec2 q=uv*vec2(uRatio,1.);return .09+.30*clamp(length(q-uCore*vec2(uRatio,1.))/uReach,0.,1.)+.07*vnoise(q*34.);}`

/** sources: [{ mesh, part, colour }], part 0..3 = stand, beam, left and right hanger (matrixWorld read from `parts`). */
export function createBurst(sources, parts, count, grade) {
  const all = []
  for (const { mesh, part, colour, weight = 1 } of sources) {
    mesh.updateWorldMatrix(true, false)
    const into = parts[part].matrixWorld.clone().invert().multiply(mesh.matrixWorld)   // the mesh's place within its moving part
    const places = mesh.isInstancedMesh ? Array.from({ length: mesh.count }, (_, i) => { const m = new THREE.Matrix4(); mesh.getMatrixAt(i, m); return into.clone().multiply(m) }) : [into]
    const sampler = new MeshSurfaceSampler(mesh).build()
    const scale = new THREE.Vector3().setFromMatrixScale(places[0]).x
    all.push({ sampler, places, part, colour, area: sampler.distribution.at(-1) * scale * scale * places.length * weight })
  }
  const total = all.reduce((a, s) => a + s.area, 0)
  const pos = new Float32Array(count * 3), nor = new Float32Array(count * 3), base = new Float32Array(count * 3), seed = new Float32Array(count * 4), owner = new Float32Array(count)
  const p = new THREE.Vector3(), n = new THREE.Vector3()
  // shuffled, so drawing only the first points still covers the whole scale
  const order = Uint32Array.from({ length: count }, (_, i) => i)
  for (let i = count - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [order[i], order[j]] = [order[j], order[i]] }
  let at = 0, sum = 0
  for (const s of all) {
    sum += s.area
    for (const end = Math.round(count * sum / total); at < end; at++) {
      const i = order[at], m = s.places[Math.floor(Math.random() * s.places.length)]
      s.sampler.sample(p, n)
      p.applyMatrix4(m).toArray(pos, i * 3); n.transformDirection(m).toArray(nor, i * 3)
      base.set(s.colour, i * 3); owner[i] = s.part
      seed.set([Math.random(), Math.random(), Math.random(), Math.random()], i * 4)
    }
  }
  const geo = new THREE.BufferGeometry()
  for (const [name, array, size] of [['position', pos, 3], ['normal', nor, 3], ['aBase', base, 3], ['aSeed', seed, 4], ['aPart', owner, 1]]) geo.setAttribute(name, new THREE.BufferAttribute(array, size))
  const uniforms = {
    uPart: { value: [0, 1, 2, 3].map(() => new THREE.Matrix4()) }, tFrame: { value: null }, uP: { value: 0 }, uTime: { value: 0 }, uPx: { value: 3 },
    uCore: { value: new THREE.Vector2(.5, .25) }, uRatio: { value: 1.6 }, uReach: { value: .34 }, uFrom: { value: new THREE.Vector3(0, .42, 0) },
  }
  const mat = new THREE.ShaderMaterial({
    uniforms, transparent: true, depthTest: false, depthWrite: false,
    // premultiplied: solid where it still is the scale, adding light once it flies
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    vertexShader: `attribute vec3 aBase;attribute vec4 aSeed;attribute float aPart;
      uniform mat4 uPart[4];uniform sampler2D tFrame;uniform float uP,uTime,uPx;uniform vec3 uFrom;
      varying vec3 vC;varying float vA,vFly;
      ${RELEASE}
      void main(){
        mat4 m=uPart[int(aPart)];vec3 w=(m*vec4(position,1.)).xyz,wn=normalize(mat3(m)*normal);
        vec4 c0=projectionMatrix*viewMatrix*vec4(w,1.);vec2 uv=c0.xy/c0.w*.5+.5;
        float go=release(uv),t=max(0.,uP-go),k=1.-exp(-t*t*24.),front=step(0.,dot(wn,cameraPosition-w));
        // neighbours leave together, so it tears into pieces before it turns to dust
        vec3 cell=floor(w*11.),chunk=fract(sin(vec3(dot(cell,vec3(12.9,78.2,37.7)),dot(cell,vec3(39.3,11.1,83.1)),dot(cell,vec3(73.2,52.2,9.1))))*43758.5453)-.5;
        vec3 away=normalize(w-uFrom+wn*.12+chunk*.55+(aSeed.xyz-.5)*.45);
        if(aSeed.w>.78)away=normalize(away+vec3(0.,0.,1.6));                      // some come at the viewer
        vec3 q=w+away*k*(.18+1.35*aSeed.x*aSeed.x+.35*aSeed.w);
        float turn=t*t*(1.6+2.2*aSeed.y),cs=cos(turn),sn=sin(turn);q.xz=mat2(cs,sn,-sn,cs)*q.xz;
        float loose=smoothstep(0.,.3,t);
        q+=loose*.035*vec3(sin(uTime*.7+aSeed.y*6.3+q.y*6.),cos(uTime*.55+aSeed.z*6.3+q.x*5.),sin(uTime*.6+aSeed.x*6.3));
        q.y-=.22*t*t;q.z=min(q.z,cameraPosition.z-1.6);
        vec4 mv=viewMatrix*vec4(q,1.);gl_Position=projectionMatrix*mv;
        vec4 f=texture2D(tFrame,uv);float seenC=step(.35,f.a)*front;
        vec3 col=mix(aBase,f.rgb/max(f.a,1e-4),seenC);
        vec3 dust=col*min(1.,.34/max(.001,dot(col,vec3(.3,.6,.1))));        // pale paper would pile up into a white cloud
        vC=mix(col,dust*1.35+vec3(.15,.078,.016)*(.4+aSeed.z),smoothstep(0.,.09,t));
        vFly=smoothstep(0.,.14,t);
        float solid=step(go-.012,uP)*max(seenC,smoothstep(.02,.1,t));
        vA=solid*(1.-smoothstep(.66+.18*aSeed.y,.82+.18*aSeed.y,uP))*smoothstep(1.,2.6,-mv.z);
        gl_PointSize=min(uPx*mix(1.,.35+1.05*aSeed.z*aSeed.z,k)*(-(viewMatrix*vec4(w,1.)).z/-mv.z),uPx*4.);
        if(vA<=0.)gl_Position=vec4(2.,2.,2.,1.);
      }`,
    fragmentShader: `varying vec3 vC;varying float vA,vFly;
      void main(){
        float a=vA*mix(1.,smoothstep(.5,.12,length(gl_PointCoord-.5)),vFly);if(a<.004)discard;
        gl_FragColor=vec4(vC,1.);
        #include <tonemapping_fragment>
        ${grade}
        gl_FragColor=vec4(gl_FragColor.rgb*a,a*(1.-.55*vFly));
      }`,
  })
  const points = new THREE.Points(geo, mat)
  points.frustumCulled = false
  return { points, uniforms }
}
