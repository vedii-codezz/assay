import test from 'node:test'
import assert from 'node:assert/strict'
import { peers, subject } from './sampleData.ts'
import { AVERAGES, METRICS, average, implied, usd, usdm, valuation, x } from './valuation.ts'

test('averages', () => {
  assert.equal(average([10, 12, 50], 'mean'), 24)
  assert.equal(average([10, 12, 50], 'median'), 12)
  assert.ok(Math.abs(average([10, 12, 50], 'harmonic') - 14.754) < 0.001)
  assert.equal(average([1, 2, 3, 4], 'median'), 2.5)
})

test('bridge through net debt', () => {
  const s = { shares: 22, debt: 150, cash: 30, revenue: 0, ebitda: 50, netIncome: 0 }
  assert.deepEqual(implied(9, 'evEbitda', s), { ev: 450, equity: 330, perShare: 15 })
})

test('choice of average visibly changes every result and range', () => {
  for (const m of METRICS) {
    const out = AVERAGES.map((a) => valuation(peers, subject, m.id, a.id))
    assert.equal(new Set(out.map((o) => o.perShare.toFixed(2))).size, 3, m.id)
    assert.equal(new Set(out.map((o) => `${o.low.toFixed(2)}-${o.high.toFixed(2)}`)).size, 3, m.id)
    for (const o of out) assert.ok(o.low <= o.perShare && o.perShare <= o.high)
  }
})

test('displayed figures recompute by hand', () => {
  const num = (s: string) => Number(s.replace(/[$,mx]/g, '').replace('−', '-'))
  const netDebt = subject.debt - subject.cash
  const driver = { evEbitda: subject.ebitda, evRevenue: subject.revenue, pe: subject.netIncome }
  for (const m of METRICS) {
    for (const a of AVERAGES) {
      const v = valuation(peers, subject, m.id, a.id)
      const product = num(x(v.multiple, 2)) * driver[m.id]
      const ev = m.id === 'pe' ? product + netDebt : product
      assert.equal(usdm(ev, 2), usdm(v.ev, 2), `${m.id} ${a.id} EV`)
      assert.equal(usdm(num(usdm(v.ev, 2)) - netDebt, 2), usdm(v.equity, 2), `${m.id} ${a.id} equity`)
      assert.equal(usd(num(usdm(v.equity, 2)) / subject.shares), usd(v.perShare), `${m.id} ${a.id} per share`)
    }
  }
})
