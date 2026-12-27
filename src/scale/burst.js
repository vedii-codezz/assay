// The scale in pieces, then three pictures: one set of points throughout. Points are sampled once on its real surfaces; where each one is at any moment of the
// burst comes only from the point's own seed and the scroll position, so scrolling back rebuilds it exactly.
import * as THREE from 'three'
import { MeshSurfaceSampler } from 'three/addons/math/MeshSurfaceSampler.js'
import { shapes } from './shapes.ts'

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
  const slots = ['aPeers', 'aPage', 'aChart'].map(name => { const a = new THREE.BufferAttribute(new Float32Array(count * 4), 4); geo.setAttribute(name, a); return a })
  let across = 0
  // the order of places from left to right in narrow columns, bottom to top in each: matching two such orders
  // sends every point somewhere near, so one shape flows into the next instead of crossing into a cloud
  const ranked = (xyz, size) => {
    // the value and the point's number packed into one, so the fast numeric sort does it
    const key = new Float64Array(count), list = new Uint32Array(count), column = Math.ceil(count / 48)
    const sort = (from, to, axis) => {
      for (let k = from; k < to; k++) key[k] = Math.round((xyz[list[k] * size + axis] + 8) * 65536) * 131072 + list[k]
      key.subarray(from, to).sort()
      for (let k = from; k < to; k++) list[k] = key[k] % 131072
    }
    for (let i = 0; i < count; i++) list[i] = i
    sort(0, count, 0)
    for (let at = 0; at < count; at += column) sort(at, Math.min(count, at + column), 1)
    return list
  }
  const rest = new Float32Array(count * 3)
  for (let i = 0; i < count; i++) p.fromArray(pos, i * 3).applyMatrix4(parts[owner[i]].matrixWorld).toArray(rest, i * 3)
  // lay the pictures out for a space 2a wide
  const layout = a => {
    if (Math.abs(a - across) < .02) return
    across = a; uniforms.uA.value = a
    let from = ranked(rest, 3)
    Object.values(shapes(count, a)).forEach((made, s) => {
      const to = ranked(made, 4), out = slots[s].array
      for (let k = 0; k < count; k++) out.set(made.subarray(to[k] * 4, to[k] * 4 + 4), from[k] * 4)
      slots[s].needsUpdate = true
      from = ranked(out, 4)
    })
  }
  const uniforms = {
    uPart: { value: [0, 1, 2, 3].map(() => new THREE.Matrix4()) }, tFrame: { value: null }, uP: { value: 0 }, uTime: { value: 0 }, uPx: { value: 3 },
    uCore: { value: new THREE.Vector2(.5, .25) }, uRatio: { value: 1.6 }, uReach: { value: .34 }, uFrom: { value: new THREE.Vector3(0, .42, 0) },
    uStage: { value: 0 }, uA: { value: 1 }, uBox: { value: new THREE.Vector4(0, 0, .5, .8) }, uTurn: { value: new THREE.Vector2() }, uDot: { value: 2 },
  }
  const mat = new THREE.ShaderMaterial({
    uniforms, transparent: true, depthTest: false, depthWrite: false,
    // premultiplied: solid where it still is the scale, adding light once it flies
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    vertexShader: `attribute vec3 aBase;attribute vec4 aSeed,aPeers,aPage,aChart;attribute float aPart;
      uniform mat4 uPart[4];uniform sampler2D tFrame;uniform float uP,uTime,uPx,uStage,uA,uDot;uniform vec3 uFrom;uniform vec4 uBox;uniform vec2 uTurn;
      varying vec3 vC,vS;varying float vA,vFly,vW;
      ${RELEASE}
      vec3 ink(float t){vec3 bronze=vec3(.50,.29,.09),paper=vec3(.82,.68,.44),amber=vec3(1.,.57,.10),white=vec3(1.,.90,.64);
        return t<.4?mix(bronze,paper,t/.4):t<.7?mix(paper,amber,(t-.4)/.3):mix(amber,white,(t-.7)/.3);}
      // one picture's point: turned a little, in perspective. xy in the picture's space, z is how near it is
      vec3 turned(vec3 q,float yaw,float pitch){
        yaw+=uTurn.x;pitch+=uTurn.y;
        q.xz=vec2(q.x*cos(yaw)+q.z*sin(yaw),q.z*cos(yaw)-q.x*sin(yaw));
        q.yz=vec2(q.y*cos(pitch)-q.z*sin(pitch),q.z*cos(pitch)+q.y*sin(pitch));
        float f=3.6/(3.6-q.z);return vec3(q.xy*f,f);
      }
      void picture(int k,out vec3 at,out vec3 col,out float alpha){
        vec4 s=k==1?aPeers:k==2?aPage:aChart;
        if(k==4){                                            // thinned out, settling to the floor
          at=vec3((aSeed.x*2.-1.)*uA*1.25,-1.15+aSeed.y*aSeed.y*.7,1.);col=ink(.3);alpha=step(aSeed.w,.2)*.45;return;}
        at=turned(s.xyz,k==1?.06*sin(uTime*.12):k==2?-.40:-.22,k==2?.05:0.);
        col=ink(s.w)*mix(.6,1.,smoothstep(.75,1.1,at.z));
        alpha=.42+.58*min(1.,s.w/.7);
      }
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
        vFly=smoothstep(0.,.14,t);vW=0.;vS=vec3(0.);
        float solid=step(go-.012,uP)*max(seenC,smoothstep(.02,.1,t));
        vA=solid*smoothstep(1.,2.6,-mv.z);
        gl_PointSize=min(uPx*mix(1.,.35+1.05*aSeed.z*aSeed.z,k)*(-(viewMatrix*vec4(w,1.)).z/-mv.z),uPx*4.);
        if(uStage>0.){
          // from wherever it is to its place in the next picture, on a curve, each a little after the other
          int i=int(min(floor(uStage),3.));
          float e=smoothstep(0.,1.,clamp((uStage-float(i)-aSeed.y*.4)/.6,0.,1.));
          vec3 a,b,ca,cb;float aa,ab;
          if(i==0){a=vec3((gl_Position.xy/gl_Position.w-uBox.xy)/uBox.zw,1.);ca=vec3(0.);aa=vA;}else picture(i,a,ca,aa);
          picture(i+1,b,cb,ab);
          vec2 d=b.xy-a.xy;float arc=sin(e*3.14159);
          vec2 at=mix(a.xy,b.xy,e)+arc*(vec2(-d.y,d.x)*(.18+.22*aSeed.z)+.06*vec2(sin(aSeed.x*6.28),cos(aSeed.w*6.28)));
          gl_Position=vec4(uBox.xy+at*uBox.zw,0.,1.);
          vW=i==0?e:1.;vS=i==0?cb:mix(ca,cb,e);vA=mix(aa,ab,e);
          float size=uDot*mix(a.z,b.z,e)*(.75+.5*aSeed.z);
          gl_PointSize=i==0?mix(gl_PointSize,size,e):size;
          vFly=mix(vFly,1.,vW);
        }
        if(vA<=0.)gl_Position=vec4(2.,2.,2.,1.);
      }`,
    fragmentShader: `varying vec3 vC,vS;varying float vA,vFly,vW;
      void main(){
        float a=vA*mix(1.,smoothstep(.5,mix(.12,.3,vW),length(gl_PointCoord-.5)),vFly);if(a<.004)discard;
        gl_FragColor=vec4(vC,1.);
        #include <tonemapping_fragment>
        ${grade}
        // flying dust adds its light; a picture's dots lie over one another, so they keep their colour
        gl_FragColor=vec4(mix(gl_FragColor.rgb,vS,vW)*a,a*(1.-.55*vFly*(1.-vW)));
      }`,
  })
  const points = new THREE.Points(geo, mat)
  points.frustumCulled = false
  return { points, uniforms, layout }
}
