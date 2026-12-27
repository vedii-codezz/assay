// Ray tracing for the scale: a tree of boxes over a light copy of the model, walked in the pixel shader.
// Each rigid part (stand, beam, two hangers) has its own tree, so moving a part only changes a matrix.
const LEAF = 4, BINS = 12
const pack = (x, y, z, id) => {                                 // unit normal as two 11-bit numbers, plus a 2-bit material
  const s = Math.abs(x) + Math.abs(y) + Math.abs(z) || 1; let a = x / s, b = y / s
  if (z < 0) [a, b] = [(1 - Math.abs(b)) * (a < 0 ? -1 : 1), (1 - Math.abs(a)) * (b < 0 ? -1 : 1)]
  return Math.round((a * .5 + .5) * 2047) + Math.round((b * .5 + .5) * 2047) * 2048 + id * 4194304
}

/** groups: [{ pos, nor, index, id }], id one material per vertex. Returns texel data and [first, end) node of each group. */
export function buildTrees(groups) {
  const nodes = [], tris = [], roots = []
  for (const { pos, nor, index, id } of groups) {
    const n = index.length / 3, lo = new Float32Array(n * 3), hi = new Float32Array(n * 3), order = Array.from({ length: n }, (_, i) => i)
    for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) {
      const v = [0, 1, 2].map(c => pos[index[i * 3 + c] * 3 + k]); lo[i * 3 + k] = Math.min(...v); hi[i * 3 + k] = Math.max(...v)
    }
    const box = list => { const b = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]
      for (const i of list) for (let k = 0; k < 3; k++) { b[k] = Math.min(b[k], lo[i * 3 + k]); b[k + 3] = Math.max(b[k + 3], hi[i * 3 + k]) } return b }
    const area = b => { const x = b[3] - b[0], y = b[4] - b[1], z = b[5] - b[2]; return x * y + y * z + z * x }
    const mid = (i, k) => lo[i * 3 + k] + hi[i * 3 + k]
    const split = list => {                                     // cheapest of a few cuts along each axis
      let best = Infinity, cut
      for (let k = 0; k < 3; k++) {
        let a = Infinity, b = -Infinity; for (const i of list) { const m = mid(i, k); a = Math.min(a, m); b = Math.max(b, m) }
        if (b - a < 1e-9) continue
        for (let j = 1; j < BINS; j++) {
          const at = a + (b - a) * j / BINS, L = list.filter(i => mid(i, k) < at), R = list.filter(i => mid(i, k) >= at)
          if (!L.length || !R.length) continue
          const c = area(box(L)) * L.length + area(box(R)) * R.length; if (c < best) { best = c; cut = [L, R] }
        }
      }
      return cut ?? [list.slice(0, list.length >> 1), list.slice(list.length >> 1)]
    }
    const start = nodes.length / 8
    const visit = list => {
      const at = nodes.length, b = box(list); nodes.push(b[0], b[1], b[2], -1, b[3], b[4], b[5], 0)
      if (list.length <= LEAF) {
        nodes[at + 3] = tris.length / 12
        for (const i of list) {
          const [a, c, d] = [0, 1, 2].map(j => index[i * 3 + j]), P = (v, k) => pos[v * 3 + k]
          tris.push(P(a, 0), P(a, 1), P(a, 2), pack(nor[a * 3], nor[a * 3 + 1], nor[a * 3 + 2], id[a]))
          for (const v of [c, d]) tris.push(P(v, 0) - P(a, 0), P(v, 1) - P(a, 1), P(v, 2) - P(a, 2), pack(nor[v * 3], nor[v * 3 + 1], nor[v * 3 + 2], id[v]))
        }
      } else split(list).forEach(visit)
      nodes[at + 7] = nodes.length / 8 * 8 + (list.length <= LEAF ? list.length : 0)   // where to go after a miss, and the leaf size
    }
    if (n) visit(order)
    roots.push([start, nodes.length / 8])
  }
  return { nodes: new Float32Array(nodes), tris: new Float32Array(tris), roots }
}

/** The same walk as the shader, for tests. Returns the nearest front-facing distance. */
export function cast({ nodes, tris }, [first, end], o, d) {
  let best = Infinity, steps = 0
  for (let i = first; i < end;) {
    steps++
    const q = i * 8; let a = 0, b = best
    for (let k = 0; k < 3; k++) { const u = (nodes[q + k] - o[k]) / d[k], v = (nodes[q + 4 + k] - o[k]) / d[k]; a = Math.max(a, Math.min(u, v)); b = Math.min(b, Math.max(u, v)) }
    const miss = Math.floor(nodes[q + 7] / 8), count = nodes[q + 7] - miss * 8
    if (a > b) { i = miss; continue }
    for (let t = nodes[q + 3]; t < nodes[q + 3] + count; t++) best = Math.min(best, hitTri(tris.subarray(t * 12, t * 12 + 12), o, d))
    i = count ? miss : i + 1
  }
  return { t: best, steps }
}
export function hitTri(T, o, d) {
  const e1 = [T[4], T[5], T[6]], e2 = [T[8], T[9], T[10]], X = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], D = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
  const p = X(d, e2), det = D(e1, p); if (det < 1e-12) return Infinity
  const s = [o[0] - T[0], o[1] - T[1], o[2] - T[2]], u = D(s, p) / det, q = X(s, e1), v = D(d, q) / det, t = D(e2, q) / det
  return u >= 0 && v >= 0 && u + v <= 1 && t > 1e-4 ? t : Infinity
}

export const TRACE = /* glsl */`
uniform highp sampler2D tNodes,tTris;uniform ivec2 uRoot[4];uniform mat4 uIn[4];uniform float uTrace,uRest,uSeed;
vec4 texel(highp sampler2D t,int i){return texelFetch(t,ivec2(i&1023,i>>10),0);}
vec3 unpackN(float f){f=mod(f,4194304.);float b=floor(f/2048.);vec2 e=vec2(f-b*2048.,b)/2047.*2.-1.;vec3 n=vec3(e,1.-abs(e.x)-abs(e.y));
  if(n.z<0.)n.xy=(1.-abs(n.yx))*vec2(n.x<0.?-1.:1.,n.y<0.?-1.:1.);return normalize(n);}
// evenly spread random numbers: a different start per pixel, then golden-ratio steps per frame
uint pixel;int dim=0;const float STEP[4]=float[4](.8566749,.7338919,.6287067,.5385973);
float rnd(){pixel=pixel*747796405u+2891336453u;uint w=((pixel>>((pixel>>28u)+4u))^pixel)*277803737u;return fract(float((w>>22u)^w)/4294967296.+uSeed*STEP[dim++&3]);}
struct Hit{float t;vec3 n;float id;};
void walk(int g,vec3 O,vec3 D,bool any,inout Hit h){
  vec3 o=(uIn[g]*vec4(O,1.)).xyz,d=mat3(uIn[g])*D;d=mix(d,vec3(1e-7),lessThan(abs(d),vec3(1e-7)));vec3 inv=1./d;int i=uRoot[g].x,end=uRoot[g].y;
  for(int s=0;s<400&&i<end;s++){
    vec4 A=texel(tNodes,i*2),B=texel(tNodes,i*2+1);vec3 u=(A.xyz-o)*inv,v=(B.xyz-o)*inv,mn=min(u,v),mx=max(u,v);
    int m=int(B.w),next=m>>3,count=m&7;
    if(max(max(mn.x,mn.y),max(mn.z,0.))>min(min(mx.x,mx.y),min(mx.z,h.t))){i=next;continue;}
    for(int k=0;k<count;k++){int q=(int(A.w)+k)*3;vec4 a=texel(tTris,q),b=texel(tTris,q+1),c=texel(tTris,q+2);
      vec3 p=cross(d,c.xyz);float det=dot(b.xyz,p);if(det<1e-12)continue;                      // back faces never block: hides the gap between model and copy
      vec3 r=o-a.xyz;float x=dot(r,p)/det;vec3 w=cross(r,b.xyz);float y=dot(d,w)/det,t=dot(c.xyz,w)/det;
      if(x<0.||y<0.||x+y>1.||t<1e-4||t>=h.t)continue;
      h.t=t;h.id=floor(a.w/4194304.);if(any)return;
      h.n=normalize((unpackN(a.w)*(1.-x-y)+unpackN(b.w)*x+unpackN(c.w)*y)*mat3(uIn[g]));}
    i=count>0?next:i+1;}}
Hit trace(vec3 o,vec3 d,bool any){Hit h=Hit(1e5,vec3(0.),-1.);for(int g=0;g<4;g++){walk(g,o,d,any,h);if(any&&h.id>=0.)break;}return h;}
vec3 sky(vec3 d,float r){return textureLod(envMap,envMapRotation*d,roughnessToMip(r)).rgb;}
// light arriving along a ray: follow up to two bounces around the scale, then out to the studio lights
vec3 follow(vec3 o,vec3 d,float r){
  vec3 k=vec3(1.),sum=vec3(0.);
  for(int b=0;b<2;b++){
    Hit h=trace(o,d,false);float s=d.y<-.001?-o.y/d.y:-1.;vec3 q=o+d*s;
    if(s>0.&&s<h.t&&abs(q.x)<1.03&&abs(q.z)<.43)return sum+k*vec3(.016,.013,.010);              // the black stone slab
    if(h.id<0.)return sum+k*min(sky(d,r),vec3(14.));
    vec3 p=o+d*h.t;
    if(h.id>1.5)return sum+k*vec3(.82,.66,.44)*(sky(h.n,1.)+vec3(1.,.84,.64)*.7*max(0.,dot(h.n,normalize(vec3(-3.,4.8,1.6)))));   // paper
    if(h.id>.5)return sum+k*(mix(vec3(.50,.16,.006),vec3(1.5,.80,.12),.5-.5*h.n.y)*uGlow+.05*sky(reflect(d,h.n),.1));               // amber
    k*=vec3(.55,.37,.16);d=reflect(d,h.n);o=p+h.n*.0015;r=max(r,.32);
  }
  return sum+k*sky(d,.5)*.5;
}
vec3 tilted(vec3 d,float r){                                                                     // a random direction inside a rough surface's blur
  float a=r*r,u=rnd(),p=6.2831853*rnd(),c=sqrt((1.-u)/(1.+(a*a-1.)*u)),s=sqrt(max(0.,1.-c*c));
  vec3 t=normalize(cross(d,abs(d.y)<.9?vec3(0.,1.,0.):vec3(1.,0.,0.)));return normalize(d*c+(t*cos(p)+cross(d,t)*sin(p))*s);}
`
