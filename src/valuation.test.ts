import test from 'node:test'
import assert from 'node:assert/strict'
import { deals, peers, subject } from './sampleData.ts'
import { AVERAGES, METRICS, average, dealMultiple, implied, outsideRange, quantile, valuation } from './valuation.ts'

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

test('inclusive quartiles of the sample EV/EBITDA multiples', () => {
  const v = valuation(peers, subject, 'evEbitda', 'harmonic')
  assert.equal(v.q1.toFixed(2), '10.64')
  assert.equal(v.q3.toFixed(2), '14.21')
  assert.equal(quantile([1, 2, 3, 4], 0.25), 1.75)
})

test('average changes the value and sensitivity, not the range', () => {
  for (const m of METRICS) {
    const out = AVERAGES.map((a) => valuation(peers, subject, m.id, a.id))
    assert.equal(new Set(out.map((o) => o.perShare.toFixed(2))).size, 3, m.id)
    assert.equal(new Set(out.map((o) => `${o.sensitivityLow.toFixed(2)}-${o.sensitivityHigh.toFixed(2)}`)).size, 3, m.id)
    assert.equal(new Set(out.map((o) => `${o.low}-${o.high}`)).size, 1, m.id)
    for (const o of out) assert.ok(o.low <= o.high && o.sensitivityLow <= o.perShare && o.perShare <= o.sensitivityHigh)
  }
})

test('nothing is rounded before the value is calculated', () => {
  const v = valuation(peers, subject, 'evEbitda', 'harmonic')
  assert.equal(v.ev, v.multiple * subject.ebitda)
  assert.notEqual(v.multiple, Number(v.multiple.toFixed(2)))
})

test('sample data: harmonic mean and median sit inside Q1 to Q3, and the outlier pulls the mean above it', () => {
  for (const m of METRICS) {
    for (const kind of ['harmonic', 'median'] as const) {
      const v = valuation(peers, subject, m.id, kind)
      assert.ok(v.q1 <= v.multiple && v.multiple <= v.q3, `${m.id} ${kind}: ${v.multiple} outside ${v.q1}-${v.q3}`)
    }
  }
  for (const id of ['evEbitda', 'pe'] as const) {
    const v = valuation(peers, subject, id, 'mean')
    assert.ok(v.multiple > v.q3, id)
  }
})

test('an average outside Q1 to Q3 names the value that pulls it there', () => {
  assert.equal(outsideRange([10, 12, 14], 'mean'), null)
  assert.deepEqual(outsideRange([10, 10, 50, 10, 10], 'mean'), { side: 'above', index: 2 })
  assert.deepEqual(outsideRange([1, 10, 10, 10, 10], 'harmonic'), { side: 'below', index: 0 })
  assert.deepEqual(outsideRange([10, 10, 10, 10, 10, 10, 10, 50, 50], 'mean'), { side: 'above', index: null })
})

test('EBITDA is operating income plus D&A', () => {
  for (const f of [subject, ...peers, ...deals]) assert.equal(f.ebitda, f.operatingIncome + f.da)
  assert.deepEqual(peers.map((p) => p.ebitda), [115, 131, 62, 112, 51, 22, 88, 85, 74, 86])
  assert.equal(subject.ebitda, 78)
})

test('a deal with negative earnings has no EV/EBITDA or P/E, but keeps EV/Revenue', () => {
  const loss = deals.find((d) => d.netIncome < 0)!
  assert.ok(loss.ebitda < 0)
  assert.equal(dealMultiple(loss, 'evEbitda'), null)
  assert.equal(dealMultiple(loss, 'pe'), null)
  assert.ok(dealMultiple(loss, 'evRevenue')! > 0)
})
