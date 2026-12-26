// Browser check of the Valuation screen. Every price and subject figure here is a made-up TEST value.
// Needs `npm run build`, the loaded database, the cached SEC data for the companies below (~/.cache/assay-sec)
// and an API on a throwaway database, started without SEC_USER_AGENT:
//   cp data/assay.db /tmp/test.db && ASSAY_DB=/tmp/test.db .venv/bin/uvicorn api.main:app
// Screenshots go to shots/.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'

const APP = process.env.APP_URL ?? 'http://127.0.0.1:8000/app'
const API = new URL('/api/v1', APP).href
const NOTE = 'TEST price, not real'
const DAY = new Date(Date.now() - 2 * 864e5).toLocaleDateString('en-CA')
const OLD = new Date(Date.now() - 60 * 864e5).toLocaleDateString('en-CA')
const PEERS = [['FLEXSTEEL', 40], ['TEGNA', 18], ['Apple Inc', 200], ['Riley Exploration', 28], ['Varex', 12], ['IDEAYA', 25],
  ['Monster Beverage', 60], ['HNI CORP', null]]
const SUBJECT = { revenue: 400e6, operating_income: 40e6, depreciation_amortization: 10e6, net_income: 30e6, total_debt: 100e6, cash: 20e6,
  preferred_equity: 0, noncontrolling_interest: 0, finance_lease_liabilities: 0, shares_outstanding: 20e6, dilutive_shares: 1e6 }

async function call(path, method = 'GET', body) {
  const r = await fetch(API + path, { method, headers: body && { 'Content-Type': 'application/json' }, body: body && JSON.stringify(body) })
  assert.ok(r.ok, `${method} ${path}: ${r.status} ${await (r.ok ? '' : r.text())}`)
  return r.status === 204 ? null : r.json()
}

const ids = []
for (const [query] of PEERS) ids.push((await call(`/companies?q=${encodeURIComponent(query)}`)).items[0])
mkdirSync('shots', { recursive: true })
const browser = await chromium.launch({ channel: 'chrome' })
const problems = []

for (const [label, viewport, extra] of [
  ['desktop', { width: 1440, height: 900 }, {}],
  ['mobile', { width: 390, height: 844 }, { isMobile: true, hasTouch: true }],
]) {
  for (const [i, c] of ids.entries()) await call(`/companies/${c.id}/prices`, 'DELETE')
  const screen = await call('/screens', 'POST', { name: 'TEST screen, made-up prices', subject_name: 'Test Subject Co (made up)', business_description: 'furniture and seating' })
  await call(`/screens/${screen.id}/peers`, 'PUT', { items: ids.map((c) => ({ company_id: c.id })) })

  const context = await browser.newContext({ viewport, ...extra })
  const page = await context.newPage()
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()))
  page.on('pageerror', (e) => problems.push(e.message))
  const shot = (name, fullPage = false) => page.screenshot({ path: `shots/valuation-${label}-${name}.png`, fullPage })
  const fits = async () => assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${label}: page scrolls sideways`)
  const row = (name) => page.getByTestId('peer').filter({ hasText: name })
  const flex = ids[0].name
  const loaded = () => page.getByRole('heading', { name: 'Peers', exact: true }).waitFor()
  const settled = async () => { await page.waitForLoadState('networkidle') }

  await page.goto(`${APP}?screen=${screen.id}`)
  await page.getByRole('button', { name: `open Valuation with ${PEERS.length} peers` }).click()
  await loaded()
  assert.equal(await row(flex).getByRole('button', { name: /EV\/EBITDA: NA/ }).count(), 1, 'no price must show NA')
  assert.equal(await page.getByRole('textbox', { name: /Share price/ }).count(), 0)
  for (const input of await page.getByRole('spinbutton', { name: /^Share price/ }).all()) assert.equal(await input.inputValue(), '', 'a price was filled in')
  await shot('1-no-prices')

  // one price typed on screen, the rest through the API
  await page.getByLabel(`Share price of ${flex}, US dollars`).fill('40')
  await page.getByLabel(`Price date for ${flex}`).fill(DAY)
  await page.getByLabel(`Where the price of ${flex} came from (optional)`).fill(NOTE)
  await page.getByRole('button', { name: `Save price for ${flex}` }).click()
  await row(flex).getByText('entered by you').waitFor()
  for (const [i, [query, close]] of PEERS.entries()) {
    if (i && close) await call(`/companies/${ids[i].id}/prices`, 'POST', { price_date: query === 'Varex' ? OLD : DAY, close, note: NOTE })
  }
  for (const [metric, value] of Object.entries(SUBJECT)) {
    await page.locator(`#in-${metric}`).fill(String(value))
    await page.locator(`input[name="${metric}-note"]`).fill('TEST figure, made up')
  }
  await page.getByRole('button', { name: 'save figures' }).click()
  await settled()
  await page.reload()
  await loaded()

  // worked by hand from the SEC facts (docs/research/valuation-screen-example.md)
  for (const [metric, value] of [['Enterprise value', '$163.5m'], ['EV/Revenue', '0.4x'], ['EV/EBITDA', '3.7x'], ['P/E', '5.4x']]) {
    await row(flex).getByRole('button', { name: `${flex}: ${metric}: ${value}, show inputs` }).waitFor()
  }
  await row('Varex').getByText(/old price/).waitFor()
  await row('Monster').getByText(/no finance lease amount/).first().waitFor()
  await row('IDEAYA').getByText(/ebitda is -/).waitFor()
  await row('HNI CORP').getByText(/no share price entered/).first().waitFor()
  await row('HNI CORP').getByText(/SEC financial data not downloaded\./).waitFor()
  await page.getByText('SEC_USER_AGENT=').waitFor()

  // summary and implied value against plain arithmetic on the multiples shown
  const api = await call(`/screens/${screen.id}/valuation`)
  const used = api.rows.map((r) => r.ev_ebitda.value).filter((v) => v !== null).sort((a, b) => a - b)
  const quartile = (p) => { const at = (used.length - 1) * p; const low = Math.floor(at); return used[low] + (used[Math.ceil(at)] - used[low]) * (at - low) }
  const harmonic = used.length / used.reduce((s, v) => s + 1 / v, 0)
  const perShare = (m) => `$${((m * 50e6 - 80e6) / 21e6).toFixed(2)}`
  const summary = page.getByTestId('summary')
  for (const [name, value] of [['Harmonic mean', harmonic], ['Q1', quartile(0.25)], ['Q3', quartile(0.75)]]) {
    await summary.getByRole('row', { name: new RegExp(`^${name}`) }).getByRole('button', { name: new RegExp(`: ${value.toFixed(1)}x,`) }).waitFor()
  }
  const implied = page.getByTestId('implied')
  for (const [at, m] of [['low', quartile(0.25)], ['harmonic mean', harmonic], ['high', quartile(0.75)]]) {
    await implied.getByRole('button', { name: `Value per share at ${at}: ${perShare(m)}, show inputs` }).waitFor()
  }
  console.log({ used: used.map((v) => v.toFixed(3)), harmonic, q1: quartile(0.25), q3: quartile(0.75), perShare: perShare(harmonic) })
  await fits()
  await row(flex).evaluate((e) => e.scrollIntoView({ behavior: 'instant' }))
  await shot('2-valuation')
  await shot('3-full', true)

  // a number opens its inputs, down to the filing
  await row(flex).getByRole('button', { name: `${flex}: EV/EBITDA: 3.7x, show inputs` }).click()
  const panel = page.getByRole('dialog', { name: 'Inputs of a figure' })
  await panel.getByRole('button', { name: 'Inputs of ebitda' }).click()
  await panel.getByRole('button', { name: 'Inputs of operating income' }).click()
  assert.match(await panel.locator('a').first().getAttribute('href'), /^https:\/\/www\.sec\.gov\/Archives\/edgar\/data\/37472\//)
  await shot('4-inputs')
  await page.keyboard.press('Escape')

  // left out of the averages, still on screen, after a reload too
  const before = await summary.getByRole('row', { name: /^Harmonic mean/ }).textContent()
  await page.getByRole('checkbox', { name: `Use ${flex} in averages` }).click()
  await row(flex).getByText('left out of averages').waitFor()
  await settled()
  await page.reload()
  await loaded()
  assert.equal(await page.getByRole('checkbox', { name: `Use ${flex} in averages` }).isChecked(), false)
  assert.equal(await page.getByTestId('peer').count(), PEERS.length)
  assert.notEqual(await summary.getByRole('row', { name: /^Harmonic mean/ }).textContent(), before)
  await shot('5-left-out', true)
  await page.getByText('P/E', { exact: true }).first().click()
  await page.getByRole('heading', { name: 'Summary of P/E' }).waitFor()
  await fits()
  await shot('6-pe', true)
  if (label === 'mobile') {
    await page.setViewportSize({ width: 320, height: 700 })
    await fits()
  }
  // the fetch button, as it looks with SEC_USER_AGENT set; both answers are stubbed, SEC is never contacted
  const errorsBefore = problems.length
  let release, fetches = 0
  await page.route('**/valuation?*', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, json: { ...(await response.json()), sec_configured: true } })
  })
  await page.route('**/financials', async (route) => {
    if (++fetches === 1) await new Promise((r) => (release = r))
    await route.fulfill(fetches === 1 ? { status: 502, json: { error: { code: 'sec_unavailable', message: 'SEC returned HTTP 503' } } } : { json: {} })
  })
  await page.reload()
  await loaded()
  const button = page.getByRole('button', { name: /^Fetch SEC data for HNI/ })
  await button.click()
  await page.getByRole('button', { name: /^Fetch SEC data for HNI/, disabled: true }).waitFor()
  release()
  await page.getByRole('alert').getByText('SEC returned HTTP 503').waitFor()
  await shot('7-fetch-error')
  const reloaded = page.waitForResponse((r) => r.url().includes('/valuation?'))
  await button.click()
  await reloaded
  await page.getByRole('alert').waitFor({ state: 'detached' })
  problems.splice(errorsBefore, problems.length, ...problems.slice(errorsBefore).filter((p) => !p.includes('502')))
  await page.unrouteAll()
  console.log(`${label} ok`)
  await context.close()
}

for (const c of ids) await call(`/companies/${c.id}/prices`, 'DELETE')
await browser.close()
assert.deepEqual(problems, [])
