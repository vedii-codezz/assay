import test from 'node:test'
import assert from 'node:assert/strict'
import { peers, subject } from './sampleData.ts'
import { AVERAGES, METRICS, average, implied, quantile, valuation } from './valuation.ts'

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
  assert.equal(v.q1.toFixed(2), '11.29')
  assert.equal(v.q3.toFixed(2), '13.46')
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
