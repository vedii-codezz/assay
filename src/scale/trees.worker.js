// the ray-tracing trees take a few hundred milliseconds to build: not on the page's own thread
import { buildTrees } from './tracer.js'
onmessage = e => { const t = buildTrees(e.data); postMessage(t, [t.nodes.buffer, t.tris.buffer]) }
