// Browser check of the Peer Finder at /app. Needs the loaded database, `npm run build`, then
// `uvicorn api.main:app` and `npm run preview -- --port 4317`. It saves screens in that database
// (set ASSAY_DB on the API to keep yours clean). Screenshots go to shots/.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'

const URL = process.env.APP_URL ?? 'http://localhost:4317/app'
mkdirSync('shots', { recursive: true })
const browser = await chromium.launch({ channel: 'chrome' })
const problems = []

for (const [label, viewport, extra] of [
  ['desktop', { width: 1440, height: 900 }, {}],
  ['mobile', { width: 390, height: 844 }, { isMobile: true, hasTouch: true }],
]) {
  const context = await browser.newContext({ viewport, ...extra })
  const page = await context.newPage()
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()))
  page.on('pageerror', (e) => problems.push(e.message))
  const shot = (name, fullPage = false) => page.screenshot({ path: `shots/app-${label}-${name}.png`, fullPage })
  const rows = page.getByRole('region', { name: 'Top candidates' }).locator('tbody tr')
  const pressed = (name) => page.getByRole('button', { name, exact: true }).getAttribute('aria-pressed')
  const saved = () => page.getByText('Saved', { exact: true }).waitFor()
  const warned = async () => {
    const counts = await rows.evaluateAll((all) => all.map((r) => r.querySelectorAll('th .text-amber').length))
    assert.ok(counts.every((n) => n <= 1), `${label}: a company shows two warnings`)
  }
  const noSideScroll = async () => {
    const fits = (width) => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)
      .then((ok) => assert.ok(ok, `${label}: page scrolls sideways at ${width}px`))
    await fits(viewport.width)
    // the page can fit while a table scrolls inside its own box
    const inside = () => page.locator('.scroll-x').evaluateAll((all) => all.filter((e) => e.scrollWidth > e.clientWidth).length)
    for (const width of label === 'mobile' ? [320, viewport.width] : [1024, viewport.width]) {
      await page.setViewportSize({ width, height: viewport.height })
      await fits(width)
      assert.equal(await inside(), 0, `results scroll sideways at ${width}px`)
    }
  }

  await page.goto(`${URL}?view=new`)
  for (const [symbol, holding] of [['XOM', 'ExxonMobil Holdings Corp'], ['CLMT', 'Calumet, Inc. /DE'], ['SYY', 'Sysco Holdings Corp']]) {
    await page.getByLabel('Company', { exact: true }).fill(symbol)
    await page.getByRole('button', { name: new RegExp(`${symbol} · now ${holding}, per 8-K12B filed`) }).waitFor()
  }
  await page.getByLabel('Company', { exact: true }).fill('OLO')
  await page.getByRole('button', { name: /^Olo Inc/ }).click()
  await page.getByText('described by its 10-K filed').waitFor()
  await shot('1-setup')
  await noSideScroll()
  await page.getByRole('button', { name: 'find peers' }).click()
  await rows.first().waitFor()
  assert.equal(await rows.count(), 20)
  assert.match(await page.getByTestId('searched').textContent(), /^Searching \d+ companies$/)
  assert.match(await page.getByTestId('not-searched').textContent(), /^\d+ downloaded\. Not searched: .*the company you started from/)
  assert.equal(await page.getByRole('heading', { level: 1 }).textContent(), 'Peers of Olo Inc.')

  const name = async (i) => (await rows.nth(i).locator('th').evaluate((th) => th.firstChild.textContent)).trim()
  const [first, second] = [await name(0), await name(1)]
  await page.getByRole('button', { name: `Include ${first}`, exact: true }).click()
  await page.getByRole('button', { name: `Exclude ${second}`, exact: true }).click()
  await page.getByLabel('Add a peer by hand').fill('AECOM')
  await page.getByRole('button', { name: /^AECOM/ }).click()
  await saved()
  await page.evaluate(() => scrollTo(0, 0))
  await shot('2-results')
  await shot('2-results-full', true)
  await warned()
  await noSideScroll()
  if (label === 'desktop') {
    await page.setViewportSize({ width: 1024, height: viewport.height })
    await shot('2-results-1024')
    await page.setViewportSize(viewport)
  }

  await page.getByRole('button', { name: `Why this peer: ${first}`, exact: true }).click()
  const panel = page.getByRole('dialog', { name: 'Why this peer' })
  assert.equal(await panel.locator('blockquote').count(), 2)
  assert.match(await panel.locator('a').first().getAttribute('href'), /^https:\/\/www\.sec\.gov\/Archives\//)
  await shot('3-why')
  await page.keyboard.press('Escape')
  await noSideScroll()

  // a filter that hides the picks must not drop them
  await page.getByLabel('State or country').selectOption('TX')
  await page.getByText('Your picks not in the list above').waitFor()
  await rows.first().waitFor()
  const third = await name(0)
  await page.getByRole('button', { name: `Include ${third}`, exact: true }).click()
  await saved()
  await page.reload()
  await rows.first().waitFor()
  assert.equal(await page.getByLabel('State or country').inputValue(), 'TX')
  assert.equal(await pressed(`Include ${first}`), 'true')
  assert.equal(await pressed(`Exclude ${second}`), 'true')
  assert.equal(await pressed('Include AECOM'), 'true')
  assert.equal(await pressed(`Include ${third}`), 'true')
  assert.equal(await page.getByTestId('selected').textContent(), '3 included')
  await shot('4-reloaded')

  // two quick clicks: "Saved" must wait for the second save
  let release, puts = 0
  const held = new Promise((r) => (release = r))
  await page.route('**/peers', async (route) => {
    if (++puts === 2) await held
    await route.continue()
  })
  const firstSave = page.waitForResponse((r) => r.request().method() === 'PUT')
  await page.getByRole('button', { name: `Include ${third}`, exact: true }).click()
  await page.getByRole('button', { name: `Include ${third}`, exact: true }).click()
  await firstSave
  await page.waitForTimeout(300)
  assert.equal(await page.getByText('Saved', { exact: true }).count(), 0, 'Saved shown with a save still queued')
  release()
  await saved()
  await page.unroute('**/peers')

  // typed description: peer's 10-K only
  await page.getByRole('link', { name: 'Home', exact: true }).click()
  await page.getByRole('main').getByRole('link', { name: 'New screen' }).click()
  await page.getByLabel('A typed description').check()
  await page.getByLabel('Business description').fill('Sells cloud software to restaurants for online ordering, delivery and payment processing.')
  await page.getByRole('button', { name: 'find peers' }).click()
  await rows.first().waitFor()
  assert.equal(await page.getByRole('heading', { level: 1 }).textContent(), 'Peers of a typed description')
  await page.getByText('Starting from a company usually works better').waitFor()
  await page.getByText('weak match', { exact: true }).first().waitFor()
  await page.getByText('OLO · ticker from 10-K filed').waitFor()
  await page.getByText('not in SEC’s current ticker list, may no longer be listed').first().waitFor()
  await warned()
  await page.getByRole('button', { name: /^Why this peer: / }).first().click()
  assert.equal(await panel.locator('blockquote').count(), 1)
  await page.keyboard.press('Escape')
  await shot('5-typed')
  await noSideScroll()
  const linked = (symbol) => page.getByRole('row').filter({ hasText: `${symbol} · now ` }).getByRole('link', { name: /8-K12B filed/ })
  assert.match(await linked('SYY').getAttribute('href'), /\/data\/2134688\//)
  for (const [symbol, name] of [['XOM', /^EXXON MOBIL/], ['CLMT', /^Calumet/]]) {
    await page.getByLabel('Add a peer by hand').fill(symbol)
    await page.getByRole('button', { name }).click()
    assert.match(await linked(symbol).getAttribute('href'), /^https:\/\/www\.sec\.gov\/Archives\//)
  }
  await saved()
  await shot('6-successors', true)
  await noSideScroll()
  console.log(`${label} ok`)
  await context.close()
}

await browser.close()
assert.deepEqual(problems, [])
