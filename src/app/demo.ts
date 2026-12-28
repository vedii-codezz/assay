/** /demo: the saved API answers in public/demo/ (scripts/export_demo.py) in place of the server. No maths here. */
import type { Method, Metric, Row, Valued } from './api.ts'

export type Meta = { metric: Metric; average_method: Method; left_out: number[] }
export type Saved = { nodes: unknown[]; combos: Record<string, unknown> }

export const UNAVAILABLE = 'Not available in the demo: it has no server.'

/** A saved valuation with every {"@": n} replaced by node n. */
export function expand(value: unknown, nodes: unknown[]): any {
  if (Array.isArray(value)) return value.map((v) => expand(v, nodes))
  if (!value || typeof value !== 'object') return value
  if ('@' in value) return expand(nodes[value['@'] as number], nodes)
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, expand(v, nodes)]))
}

/** The saved answer for this multiple, average and set of peers left out. */
export function valuation(rows: Omit<Row, 'in_average'>[], saved: Saved, choice: Meta): Valued {
  const out = new Set(choice.left_out)
  const mask = rows.reduce((m, r, n) => (out.has(r.company.company_id) ? m : m | (1 << n)), 0)
  return {
    ...expand(saved.combos[`${mask}|${choice.metric}|${choice.average_method}`], saved.nodes),
    rows: rows.map((r) => ({ ...r, in_average: !out.has(r.company.company_id) })),
  }
}

const files = new Map<string, Promise<any>>()
function file(name: string) {
  let found = files.get(name)
  if (!found) {
    found = fetch(`/demo/${name}.json`).then((r) => {
      if (!r.ok) throw new Error('The demo’s saved data could not be loaded.')
      return r.json()
    })
    found.catch(() => files.delete(name)) // so “retry” asks again
    files.set(name, found)
  }
  return found
}

let chosen: Meta | undefined // kept until the page is reloaded

export async function demoApi<T>(path: string, method: string, body?: unknown): Promise<T> {
  const route = `${method} ${path.replace(/\?$/, '')}`
  chosen ??= structuredClone(await file('meta')) as Meta
  if (route === 'GET /screens') return file('screens')
  if (route === 'GET /screens/1') return file('screen')
  if (route === 'GET /screens/1/peer-candidates') return file('candidates')
  if (route === 'GET /filters') return file('filters')
  if (route === 'GET /deals') return file('deals')
  if (route === 'GET /screens/1/valuation') {
    const [rows, saved] = await Promise.all([file('rows'), file('combos')])
    return valuation(rows, saved, chosen) as T
  }
  if (route === 'PATCH /screens/1') {
    const change = body as Partial<Meta>
    chosen = { ...chosen, metric: change.metric ?? chosen.metric, average_method: change.average_method ?? chosen.average_method }
    return undefined as T
  }
  const peer = /^PUT \/screens\/1\/valuation-peers\/(\d+)$/.exec(route)
  if (peer) {
    const id = Number(peer[1])
    const left = chosen.left_out.filter((i) => i !== id)
    chosen = { ...chosen, left_out: (body as { in_average: boolean }).in_average ? left : [...left, id] }
    return undefined as T
  }
  throw new Error(UNAVAILABLE)
}
