import type { Company, Deal } from './sampleData.ts'

export type Metric = 'evEbitda' | 'evRevenue' | 'pe'
export type Average = 'harmonic' | 'median' | 'mean'

export const METRICS: { id: Metric; label: string }[] = [
  { id: 'evEbitda', label: 'EV / EBITDA' },
  { id: 'evRevenue', label: 'EV / Revenue' },
  { id: 'pe', label: 'P / E' },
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

export function dealMultiple(d: Deal, m: Metric) {
  if (m === 'pe') return d.equityValue / d.netIncome
  return dealEv(d) / (m === 'evEbitda' ? d.ebitda : d.revenue)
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

// the multiple is rounded as displayed, so a reader can redo the sums from the page
const shown = (n: number) => Math.round(n * 100) / 100

/** Range: recompute the average with each peer left out in turn. */
export function valuation(peers: Company[], s: Subject, m: Metric, kind: Average) {
  const values = peers.map((p) => companyMultiple(p, m))
  const multiple = shown(average(values, kind))
  const loo = values.map((_, i) => implied(shown(average(values.filter((_, j) => j !== i), kind)), m, s).perShare)
  return { multiple, ...implied(multiple, m, s), low: Math.min(...loo), high: Math.max(...loo) }
}

export const x = (n: number, dp = 1) => `${n.toFixed(dp)}x`
export const usdm = (n: number, dp = 0) =>
  `${n < 0 ? '−' : ''}$${Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: dp, maximumFractionDigits: dp })}m`
export const usd = (n: number) => `$${n.toFixed(2)}`
