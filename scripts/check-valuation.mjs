// Browser check of the Valuation screen. Every price and subject figure here is a made-up TEST value.
// SEC is never contacted: fetching is stubbed here.
// Needs `npm run build`, the loaded database, the cached SEC data for the companies below (~/.cache/assay-sec)
// and an API on a throwaway database, started without SEC_USER_AGENT:
//   cp data/assay.db /tmp/test.db && ASSAY_DB=/tmp/test.db .venv/bin/uvicorn api.main:app
// Screenshots go to shots/.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'

const VALUATION = /\/valuation(\?|$)/  // the figures, not valuation-peers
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
  const fits = async () => {
    for (const width of [320, 390, 768, 1024, 1280, 1440]) {
      await page.setViewportSize({ width, height: viewport.height })
      const wide = await page.evaluate(() => [document.documentElement, ...document.querySelectorAll('table, .val-wrap')]
        .filter((e) => e.scrollWidth > (e === document.documentElement ? innerWidth : e.clientWidth + 1)).map((e) => e.tagName + ' ' + e.className))
      assert.deepEqual(wide, [], `${label}: scrolls sideways at ${width}px`)
    }
    await page.setViewportSize(viewport)
  }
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
  await shot('1-no-prices-full', true)

  // one price typed on screen, the rest through the API
  await page.getByLabel(`Share price of ${flex}, US dollars`).fill('40')
  await page.getByLabel(`Price date for ${flex}`).fill(DAY)
  await page.getByLabel(`Where the price of ${flex} came from (optional)`).fill(NOTE)
  await page.getByRole('button', { name: `Save price for ${flex}` }).click()
  const edit = page.getByRole('button', { name: `Edit price for ${flex}` })
  await edit.waitFor()
  assert.equal(await row(flex).locator('.price').innerText(), `$40.00 · ${DAY}\nedit`.replace('\n', (await row(flex).locator('.price').innerText()).includes('\n') ? '\n' : ' '))
  assert.equal(await page.getByLabel(`Share price of ${flex}, US dollars`).count(), 0)
  assert.equal(await edit.evaluate((e) => e === document.activeElement), true, 'focus goes to edit after saving')
  // edit by keyboard, then cancel: the form opens filled in, and focus comes back
  await page.keyboard.press('Enter')
  const input = page.getByLabel(`Share price of ${flex}, US dollars`)
  assert.equal(await input.inputValue(), '40')
  assert.equal(await input.evaluate((e) => e === document.activeElement), true)
  await page.keyboard.press('Escape')
  assert.equal(await edit.evaluate((e) => e === document.activeElement), true, 'focus returns to edit')
  // saving the same price closes the form too
  await edit.click()
  await page.getByRole('button', { name: `Save price for ${flex}` }).click()
  await edit.waitFor()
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
  for (const [metric, value] of [['Enterprise value', '$163.5m'], ['EV/Revenue', '0.35x'], ['EV/EBITDA', '3.7x'], ['P/E', '5.4x']]) {
    await row(flex).getByRole('button', { name: `${flex}: ${metric}: ${value}, show source` }).waitFor()
  }
  await row('Varex').getByText(/price is over 30 days old/i).waitFor()
  await row('Monster').getByText(/finance leases are as reported at 2025-03-31/i).waitFor()
  await row('Varex').getByRole('link', { name: /^DEFM14A filed/ }).waitFor()
  await row('IDEAYA').getByText('EBITDA is negative').waitFor()
  await row('HNI CORP').getByText(/no share price entered/i).first().waitFor()
  await row('HNI CORP').getByText(/SEC financial data not downloaded\./).waitFor()
  await page.getByText('SEC_USER_AGENT=').waitFor()
  // amber for what could change a company's value, grey for routine notes
  await row(flex).locator('[data-flags="warning"]').getByText(/dilution missing/i).waitFor()
  await row('TEGNA').locator('[data-flags="routine"]').getByText(/EV item not reported/i).waitFor()
  assert.equal(await page.locator('[data-flags="warning"]').getByText(/EV item not reported|no finance leases reported|no debt reported/i).count(), 0)

  // summary and implied value against plain arithmetic on the multiples shown
  const api = await call(`/screens/${screen.id}/valuation`)
  const used = api.rows.map((r) => r.ev_ebitda.value).filter((v) => v !== null).sort((a, b) => a - b)
  const quartile = (p) => { const at = (used.length - 1) * p; const low = Math.floor(at); return used[low] + (used[Math.ceil(at)] - used[low]) * (at - low) }
  const harmonic = used.length / used.reduce((s, v) => s + 1 / v, 0)
  const perShare = (m) => `$${((m * 50e6 - 80e6) / 21e6).toFixed(2)}`
  const summary = page.getByTestId('summary')
  for (const [name, value] of [['Harmonic mean', harmonic], ['Q1', quartile(0.25)], ['Q3', quartile(0.75)]]) {
    await summary.getByRole('button', { name: `${name} EV/EBITDA: ${value.toFixed(1)}x, show source` }).waitFor()
  }
  const implied = page.getByTestId('implied')
  for (const [at, m] of [['Low (Q1)', quartile(0.25)], ['Harmonic mean', harmonic], ['High (Q3)', quartile(0.75)]]) {
    await implied.getByRole('button', { name: `Value per share at ${at}: ${perShare(m)}, show source` }).waitFor()
  }
  console.log({ used: used.map((v) => v.toFixed(3)), harmonic, q1: quartile(0.25), q3: quartile(0.75), perShare: perShare(harmonic) })
  await fits()
  await row(flex).evaluate((e) => e.scrollIntoView({ behavior: 'instant' }))
  await shot('2-valuation')
  await shot('3-full', true)

  // the working figures of the hand example, as the inputs show them
  const panelText = async (metric, value, ...steps) => {
    await row(flex).getByRole('button', { name: `${flex}: ${metric}: ${value}, show source` }).click()
    const dialog = page.getByRole('dialog', { name: 'Source Trail' })
    for (const step of steps) await dialog.getByRole('button', { name: `Source of ${step}` }).click()
    const text = await dialog.innerText()
    await page.keyboard.press('Escape')
    await dialog.waitFor({ state: 'hidden' })
    return text
  }
  assert.match(await panelText('EV/Revenue', '0.35x'), /\$462\.7m/)
  assert.match(await panelText('EV/EBITDA', '3.7x'), /\$44\.5m/)
  assert.match(await panelText('P/E', '5.4x'), /\$167\.9m[\s\S]*\$31\.2m/)
  assert.match(await panelText('P/E', '5.4x', 'market cap'), /4,197,262/)

  // a number opens its inputs, down to the filing
  await row(flex).getByRole('button', { name: `${flex}: EV/EBITDA: 3.7x, show source` }).click()
  const panel = page.getByRole('dialog', { name: 'Source Trail' })
  await panel.getByRole('button', { name: 'Source of ebitda' }).click()
  await panel.getByRole('button', { name: 'Source of operating income' }).click()
  assert.match(await panel.locator('a').first().getAttribute('href'), /^https:\/\/www\.sec\.gov\/Archives\/edgar\/data\/37472\//)
  assert.match(await panel.innerText(), /\$42\.6m \+ \$6\.9m − \$9\.0m → \$40\.5m/)
  await shot('4-inputs')
  await page.keyboard.press('Escape')
  await panel.waitFor({ state: 'hidden' })
  // from an average to one peer and on to its filing figures, each naming that company
  await summary.getByRole('button', { name: /^Harmonic mean/ }).click()
  await panel.getByRole('button', { name: new RegExp(`^Source of ${flex}`, 'i') }).click()
  await panel.getByRole('button', { name: 'Source of ebitda' }).click()
  await panel.getByRole('button', { name: 'Source of operating income' }).click()
  assert.match(await panel.innerText(), new RegExp(`Company\\s+${flex}`, 'i'))
  await page.keyboard.press('Escape')
  await panel.waitFor({ state: 'hidden' })

  // the workbook downloads for the multiple on screen
  const download = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Export to Excel' }).click()
  const file = await download
  assert.match(file.suggestedFilename(), /^assay-valuation-\d+-ev_ebitda\.xlsx$/)
  // and its Summary says what the screen says, warnings and notes alike
  const notes = JSON.parse(execFileSync('.venv/bin/python', ['-I', '-c',
    'import json, sys, openpyxl; s = openpyxl.load_workbook(open(sys.argv[1], "rb"))["Summary"]; print(json.dumps([s.cell(n, 1).value for n in range(17, s.max_row + 1)]))',
    await file.path()], { encoding: 'utf8' }))
  for (const [section, about] of [['averages', 'the averages of EV/EBITDA'], ['implied', 'the implied value']]) {
    for (const [kind, name] of [['warning', 'Warnings'], ['routine', 'Notes']]) {
      const onScreen = (await page.locator(`section[aria-labelledby="${section}"] [data-flags="${kind}"]`).allInnerTexts()).map((t) => t.replace(/\.$/, ''))
      const inFile = notes.filter((n) => n.startsWith(`${name} on ${about}: `)).map((n) => n.slice(`${name} on ${about}: `.length, -1)).filter((t) => t !== 'none')
      assert.deepEqual(inFile, onScreen, `${label}: ${name} on ${about}`)
    }
  }
  const blocked = await page.locator('section[aria-labelledby="implied"] li').allInnerTexts()
  assert.deepEqual(notes.filter((n) => n.startsWith('Step that can’t be done: ')).map((n) => n.slice('Step that can’t be done: '.length)), blocked)
  const review = page.locator('section[aria-labelledby="implied"] p', { hasText: 'Needs review:' })
  assert.deepEqual(notes.filter((n) => n.startsWith('Needs review:')), await review.allInnerTexts())

  // left out of the averages, still on screen, after a reload too
  const chosen = summary.getByRole('button', { name: /^Harmonic mean/ })
  const before = await chosen.textContent()
  await page.getByRole('checkbox', { name: `Use ${flex} in averages` }).click()
  await row(flex).getByText('left out of averages').waitFor()
  await settled()
  await page.reload()
  await loaded()
  assert.equal(await page.getByRole('checkbox', { name: `Use ${flex} in averages` }).isChecked(), false)
  assert.equal(await page.getByTestId('peer').count(), PEERS.length)
  assert.notEqual(await chosen.textContent(), before)
  await shot('5-left-out', true)
  // while the next figures load, the old heading stays with the old figures
  let deliver
  const slow = new Promise((r) => (deliver = r))
  await page.route(VALUATION, async (route) => {
    await slow
    await route.continue()
  })
  const shown = await implied.textContent()
  await page.getByRole('radio', { name: 'P/E' }).click({ force: true })
  await page.getByRole('heading', { name: 'Averages of EV/EBITDA' }).waitFor()
  assert.equal(await implied.textContent(), shown)
  deliver()
  await page.getByRole('heading', { name: 'Averages of P/E' }).waitFor()
  await page.unroute(VALUATION)
  await fits()
  await shot('6-pe', true)
  for (const width of [768, 1280]) {
    await page.setViewportSize({ width, height: 900 })
    await shot(`width-${width}`, true)
  }
  await page.setViewportSize(viewport)
  // the fetch button, as it looks with SEC_USER_AGENT set; both answers are stubbed, SEC is never contacted
  const errorsBefore = problems.length
  let release, fetches = 0
  await page.route(VALUATION, async (route) => {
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
  const reloaded = page.waitForResponse((r) => VALUATION.test(r.url()))
  await button.click()
  await reloaded
  await page.getByRole('alert').waitFor({ state: 'detached' })
  problems.splice(errorsBefore, problems.length, ...problems.slice(errorsBefore).filter((p) => !p.includes('502')))
  await page.unrouteAll()

  // fetch all: HNI and two peers the stub calls not fetched. One fails; the others are kept.
  const stubbed = ['TEGNA', 'Apple', 'HNI CORP'].map((n) => ids.find((c) => c.name.toUpperCase().includes(n.toUpperCase())))
  const have = new Set(), calls = []
  let fail2 = true, inFlight = 0, gate
  await page.route(VALUATION, async (route) => {
    const response = await route.fetch()
    const json = await response.json()
    for (const r of json.rows) {
      const stub = stubbed.find((c) => c.name === r.company.name)
      if (stub) Object.assign(r, { fetched: have.has(stub.id), data_problem: null })
    }
    await route.fulfill({ response, json: { ...json, sec_configured: true } })
  })
  await page.route('**/financials', async (route) => {
    const id = Number(route.request().url().match(/companies\/(\d+)/)[1])
    calls.push(id)
    assert.equal(++inFlight, 1, 'two fetches at once')
    await new Promise((r) => (gate = r))
    inFlight--
    if (fail2 && id === stubbed[1].id) return route.fulfill({ status: 502, json: { error: { code: 'sec_unavailable', message: 'SEC returned HTTP 503' } } })
    have.add(id)
    await route.fulfill({ json: { company_id: id } })
  })
  const errorsBeforeAll = problems.length
  await page.reload()
  await loaded()
  const all = page.getByRole('button', { name: /^(fetch all from SEC|fetching…)$/ })
  const status = page.getByRole('status')
  // the order of the rows on screen is the order of the calls
  const order = (await page.getByTestId('peer').locator('th > span:first-child').allInnerTexts())
    .map((t) => stubbed.find((c) => t.startsWith(c.name))).filter(Boolean)
  assert.equal(order.length, 3)
  await page.getByText(`3 of ${PEERS.length} included peers still need SEC data.`).waitFor()
  await all.click()
  for (const [n, c] of order.entries()) {
    await status.getByText(`Fetching ${n + 1} of 3: ${c.name}`).waitFor()
    assert.equal(await all.isDisabled(), true)
    if (n === 1) {
      await shot('13-fetching')
      // the multiple changes mid-run and must stay changed
      await page.getByRole('radio', { name: 'EV/Revenue' }).click({ force: true })
      await page.getByRole('heading', { name: 'Averages of EV/Revenue' }).waitFor()
    }
    while (!gate) await page.waitForTimeout(20)
    const go = gate
    gate = undefined
    go()
  }
  const failure = page.getByRole('alert').filter({ hasText: 'Could not fetch' })
  await failure.getByText(`${stubbed[1].name}: SEC returned HTTP 503`).waitFor()
  await page.getByText(`1 of ${PEERS.length} included peers still needs SEC data.`).waitFor()
  await page.getByRole('heading', { name: 'Averages of EV/Revenue' }).waitFor()
  assert.equal(await failure.count(), 1)
  assert.deepEqual(calls, order.map((c) => c.id))
  await fits()
  await shot('14-fetch-failed')
  // EV/Revenue: two places in the averages and in their inputs
  const average = page.getByTestId('summary').getByRole('button', { name: /^Harmonic mean EV\/Revenue: \d+\.\d\dx/ })
  await average.click()
  const ratios = (await page.getByRole('dialog').innerText()).match(/[\d,.]+x\b/g)
  assert.ok(ratios.length > 1 && ratios.every((r) => /\.\d\dx$/.test(r)), `EV/Revenue inputs: ${ratios}`)
  await page.keyboard.press('Escape')
  // trying again asks only for the one that failed; then the panel goes
  fail2 = false
  calls.length = 0
  await all.click()
  while (!gate) await page.waitForTimeout(20)
  gate()
  await page.getByRole('status').getByText('Fetched 1 of 1.').waitFor()
  await page.getByText(/still needs? SEC data/).waitFor({ state: 'detached' })
  assert.deepEqual(calls, [stubbed[1].id])
  assert.equal(await failure.count(), 0)
  problems.splice(errorsBeforeAll, problems.length, ...problems.slice(errorsBeforeAll).filter((p) => !p.includes('502')))
  await page.unrouteAll()

  // only a public subject lacks data, and fetching is off: the note its link points to is still there
  await page.route(VALUATION, async (route) => {
    const response = await route.fetch()
    const json = await response.json()
    for (const r of json.rows) Object.assign(r, { fetched: true, data_problem: null })
    const company = json.rows[0].company
    Object.assign(json.subject, { company, fetched: false, data_problem: null })
    await route.fulfill({ response, json: { ...json, sec_configured: false } })
  })
  await page.reload()
  await loaded()
  await page.getByRole('link', { name: 'See how to turn fetching on' }).waitFor()
  await page.locator('#sec-setup').getByText('SEC_USER_AGENT=').waitFor()
  assert.equal(await page.getByText(/still needs? SEC data/).count(), 0)
  await page.unrouteAll()

  // loading, then a failed load, then try again
  const errors = problems.length
  let fail = true, open
  const held = new Promise((r) => (open = r))
  await page.route(VALUATION, async (route) => {
    if (!fail) return route.continue()
    await held
    await route.fulfill({ status: 500, json: { error: { code: 'internal', message: 'TEST failure' } } })
  })
  await page.reload()
  await page.getByRole('status').filter({ hasText: 'Loading…' }).waitFor()
  await fits()
  await shot('8-loading')
  open()
  await page.getByRole('alert').getByText('TEST failure').waitFor()
  await fits()
  await shot('9-error')
  fail = false
  await page.getByRole('button', { name: 'try again' }).click()
  await loaded()
  await page.unrouteAll()

  // nothing to value: a screen with no peers, and no screen at all
  const bare = await call('/screens', 'POST', { name: 'TEST empty screen', subject_name: 'Test Subject Co (made up)', business_description: 'furniture' })
  await page.goto(`${APP}?screen=${bare.id}&view=valuation`)
  await page.getByText('No peers selected').waitFor()
  await fits()
  await shot('10-no-peers')
  await page.goto(`${APP}?view=valuation`)
  await page.getByText('Valuation works from a saved screen').waitFor()
  await fits()
  await shot('11-no-screen')
  problems.splice(errors, problems.length, ...problems.slice(errors).filter((p) => !/500|422/.test(p)))

  // the sidebar does not offer Valuation while a change of peers is unsaved
  let save
  const saving = new Promise((r) => (save = r))
  await page.route('**/peers', async (route) => {
    await saving
    await route.continue()
  })
  await page.goto(`${APP}?screen=${screen.id}`)
  const sidebar = page.getByRole('navigation', { name: 'Screens' })
  await sidebar.getByRole('link', { name: 'Valuation' }).waitFor()
  await page.locator('button[aria-pressed="false"]').first().click()
  await sidebar.getByText('Valuation (peers not saved yet)').waitFor()
  assert.equal(await sidebar.getByRole('link', { name: 'Valuation' }).count(), 0)
  save()
  await sidebar.getByRole('link', { name: 'Valuation' }).click()
  await loaded()
  // Peer Finder keeps the saved screen: from Valuation, from itself, and by way of Home
  const kept = async () => {
    await sidebar.getByRole('link', { name: 'Peer Finder' }).click()
    await page.waitForURL(`**?screen=${screen.id}`)
    await page.getByRole('heading', { name: screen.name }).waitFor()
  }
  await kept()
  await kept()
  await sidebar.getByRole('link', { name: 'Home' }).click()
  await page.getByRole('heading', { name: 'Saved screens' }).waitFor()
  await kept()
  await page.unrouteAll()

  // Home lists the real saved screens, newest first, and each one opens
  const list = (await call('/screens')).items
  assert.deepEqual(list.map((s) => s.id), [...list.map((s) => s.id)].sort((a, b) => b - a))
  await page.goto(APP)
  await page.getByRole('heading', { name: 'Saved screens' }).waitFor()
  const cards = page.locator('main li a')
  await cards.first().waitFor()
  assert.deepEqual(await cards.evaluateAll((all) => all.map((a) => a.getAttribute('href'))), list.map((s) => `?screen=${s.id}`))
  await fits()
  await shot('12-home', true)
  await page.locator(`main a[href="?screen=${screen.id}"]`).click()
  await page.getByRole('heading', { name: screen.name }).waitFor()
  console.log(`${label} ok`)
  await context.close()
}

for (const c of ids) await call(`/companies/${c.id}/prices`, 'DELETE')
await browser.close()
assert.deepEqual(problems, [])
