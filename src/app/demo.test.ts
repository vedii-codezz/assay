import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { valuation, type Meta } from './demo.ts'

const load = (name: string) => JSON.parse(readFileSync(new URL(`../../public/demo/${name}.json`, import.meta.url), 'utf8'))
const [meta, rows, saved] = [load('meta') as Meta, load('rows'), load('combos')]
const id = (name: string) => rows.find((r: { company: { name: string } }) => r.company.name.startsWith(name)).company.company_id
const shown = (choice: Partial<Meta>) => {
  const v = valuation(rows, saved, { ...meta, ...choice })
  return [v.implied_value_per_share, v.range_low, v.range_high].map((f) => f.value?.toFixed(2) ?? f.status)
}

test('the demo’s saved answers give the app’s figures', () => {
  assert.deepEqual(shown({}), ['33.25', '24.44', '43.66'])
  assert.deepEqual(shown({ left_out: [id('BILL')] }), ['30.88', '24.01', '40.47'])
  assert.deepEqual(shown({ metric: 'ev_ebitda' }), ['21.93', '25.64', '34.90'])
  assert.deepEqual(shown({ metric: 'pe' }), ['54.67', '51.52', '69.46'])
  assert.deepEqual(shown({ left_out: rows.map((r: { company: { company_id: number } }) => r.company.company_id) }), ['NA', 'NA', 'NA'])
})

test('there is a saved answer for every choice', () => {
  assert.equal(Object.keys(saved.combos).length, 2 ** rows.length * 3 * 3)
})
