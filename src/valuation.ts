import type { Company, Deal } from './sampleData.ts'

export type Metric = 'evEbitda' | 'evRevenue' | 'pe'
export type Average = 'harmonic' | 'median' | 'mean'

export const METRICS: { id: Metric; label: string }[] = [
  { id: 'evEbitda', label: 'EV/EBITDA' },
  { id: 'evRevenue', label: 'EV/Revenue' },
  { id: 'pe', label: 'P/E' },
]
export const AVERAGES: { id: Average; label: string }[] = [
  { id: 'harmonic', label: 'harmonic mean' },
  { id: 'median', label: 'median' },
  { id: 'mean', label: 'mean' },
]

export const marketCap = (c: Company) => c.price * c.shares
export const companyEv = (c: Company) => marketCap(c) + c.debt - c.cash
export const dealEv = (d: Deal) => d.equityValue + d.netDebt

export function companyMultiple(c: Company, m: Metric) {
  if (m === 'pe') return marketCap(c) / c.netIncome
  return companyEv(c) / (m === 'evEbitda' ? c.ebitda : c.revenue)
}

/** Null is "NM": a multiple of zero or negative earnings means nothing. */
export function dealMultiple(d: Deal, m: Metric) {
  const driver = m === 'pe' ? d.netIncome : m === 'evEbitda' ? d.ebitda : d.revenue
  return driver > 0 ? (m === 'pe' ? d.equityValue : dealEv(d)) / driver : null
}

// Assumes positive multiples; a loss-making peer would need to be excluded first.
export function average(values: number[], kind: Average) {
  const n = values.length
  if (kind === 'mean') return values.reduce((a, b) => a + b, 0) / n
  if (kind === 'harmonic') return n / values.reduce((a, b) => a + 1 / b, 0)
  const s = [...values].sort((a, b) => a - b)
  return (s[Math.floor((n - 1) / 2)] + s[Math.ceil((n - 1) / 2)]) / 2
}

type Subject = { shares: number; debt: number; cash: number; revenue: number; ebitda: number; netIncome: number }

export function implied(multiple: number, m: Metric, s: Subject) {
  const netDebt = s.debt - s.cash
  const driver = m === 'evEbitda' ? s.ebitda : m === 'evRevenue' ? s.revenue : s.netIncome
  const ev = m === 'pe' ? multiple * driver + netDebt : multiple * driver
  const equity = ev - netDebt
  return { ev, equity, perShare: equity / s.shares }
}

/** Inclusive quantile, as Excel QUARTILE.INC and pandas' default. */
export function quantile(values: number[], p: number) {
  const s = [...values].sort((a, b) => a - b)
  const at = (s.length - 1) * p
  const lo = Math.floor(at)
  return s[lo] + (s[Math.ceil(at)] - s[lo]) * (at - lo)
}

/**
 * Null when the average is inside Q1 to Q3. `index` is the value whose removal brings it back inside
 * (the biggest mover if several do), or null when no single value explains it.
 */
export function outsideRange(values: number[], kind: Average) {
  const multiple = average(values, kind)
  const q1 = quantile(values, 0.25)
  const q3 = quantile(values, 0.75)
  if (multiple >= q1 && multiple <= q3) return null
  let index: number | null = null
  let moved = 0
  values.forEach((_, i) => {
    const without = average(values.filter((_, j) => j !== i), kind)
    if (without >= q1 && without <= q3 && Math.abs(multiple - without) > moved) {
      index = i
      moved = Math.abs(multiple - without)
    }
  })
  return { side: multiple > q3 ? 'above' : 'below', index: index as number | null }
}

/**
 * Full precision throughout; round only for display.
 * Range: value at the Q1 and Q3 peer multiples. Sensitivity: leave each peer out in turn.
 */
export function valuation(peers: Company[], s: Subject, m: Metric, kind: Average) {
  const values = peers.map((p) => companyMultiple(p, m))
  const multiple = average(values, kind)
  const perShare = (mult: number) => implied(mult, m, s).perShare
  const q1 = quantile(values, 0.25)
  const q3 = quantile(values, 0.75)
  const loo = values.map((_, i) => perShare(average(values.filter((_, j) => j !== i), kind)))
  return {
    multiple,
    ...implied(multiple, m, s),
    q1,
    q3,
    low: perShare(q1),
    high: perShare(q3),
    sensitivityLow: Math.min(...loo),
    sensitivityHigh: Math.max(...loo),
  }
}

export const x = (n: number, dp = 1) => `${n.toFixed(dp)}x`
export const multipleText = (n: number | null) => (n === null ? 'NM' : x(n))
export const usdm = (n: number, dp = 0) =>
  `${n < 0 ? '−' : ''}$${Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: dp, maximumFractionDigits: dp })}m`
export const usd = (n: number) => `$${n.toFixed(2)}`
