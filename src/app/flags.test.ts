import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { REASONS, ROUTINE } from './flags.ts'

const section = (file: string, heading: string) => readFileSync(new URL(`../../docs/${file}`, import.meta.url), 'utf8').split(`\n${heading}\n`)[1].split('\n## ')[0]
const rows = (text: string) => text.split('\n').filter((l) => l.startsWith('| `')).map((l) => l.split('|').map((c) => c.trim()))
const codes = (cell: string) => [...cell.matchAll(/`([a-z_]+)`/g)].map((m) => m[1])

test('docs/DESIGN.md gives every flag its colour, and the screen uses it', () => {
  const defined = rows(section('DATA_MODEL.md', '## Flags')).flatMap((r) => codes(r[1])).filter((c) => c !== 'flags')
  const coloured = rows(section('DESIGN.md', '## Flag colours'))
  assert.deepEqual(coloured.map((r) => codes(r[1])[0]).sort(), [...defined].sort())
  assert.deepEqual(coloured.filter((r) => r[2] === 'grey').map((r) => codes(r[1])[0]).sort(), [...ROUTINE].sort())
  assert.ok(coloured.every((r) => r[2] === 'grey' || r[2] === 'amber'))
  assert.deepEqual(REASONS, Object.fromEntries(coloured.map((r) => [codes(r[1])[0], r[3]])))
})
