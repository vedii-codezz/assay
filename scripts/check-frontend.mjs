// Browser check of the app's Home and Valuation screens, which run on sample data: no API needed.
// Needs `npm run build` and `npm run preview -- --port 4317` (or APP_URL). Screenshots go to shots/.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'

const APP = process.env.APP_URL ?? 'http://localhost:4317/app'
const DATA = (url) => /\/sampleData[^/]*\.json$/.test(url.pathname) && !url.searchParams.has('import') // the fetch, not the dev server's module
mkdirSync('shots', { recursive: true })
const browser = await chromium.launch({ channel: 'chrome' })

for (const [label, viewport, extra] of [
  ['desktop', { width: 1440, height: 900 }, {}],
  ['mobile', { width: 390, height: 844 }, { isMobile: true, hasTouch: true }],
]) {
  const context = await browser.newContext({ viewport, ...extra })
  const page = await context.newPage()
  const problems = []
  const apiCalls = []
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()))
  page.on('pageerror', (e) => problems.push(e.message))
  page.on('request', (r) => r.url().includes('/api/') && apiCalls.push(r.url()))
  const shot = (name, fullPage = false) => page.screenshot({ path: `shots/front-${label}-${name}.png`, fullPage })
  const heading = (name) => page.getByRole('heading', { name, exact: true }).waitFor()
  const sampled = () => page.getByText('Sample data.', { exact: true }).waitFor()
  const fits = async () => {
    for (const width of [320, 390, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: viewport.height })
      const wide = await page.evaluate(() => [document.documentElement, ...document.querySelectorAll('table, .val-wrap')]
        .filter((e) => e.scrollWidth > (e === document.documentElement ? innerWidth : e.clientWidth + 1)).map((e) => e.tagName + ' ' + e.className))
      assert.deepEqual(wide, [], `${label}: scrolls sideways at ${width}px on ${page.url()}`)
    }
    await page.setViewportSize(viewport)
  }

  await page.goto(APP)
  await heading('Saved screens')
  await sampled()
  assert.equal(await page.title(), 'Home | ASSAY')
  await shot('1-home', true)
  await fits()

  // keyboard: tab to a saved screen, see the focus ring, open it
  const gauge = page.getByRole('link', { name: /Project Gauge/ })
  for (let i = 0; i < 20 && !(await gauge.evaluate((e) => e === document.activeElement)); i++) await page.keyboard.press('Tab')
  assert.equal(await gauge.evaluate((e) => getComputedStyle(e).outlineStyle), 'solid', 'no visible focus')
  await page.keyboard.press('Enter')
  await heading('Peers')
  await sampled()
  assert.match(page.url(), /view=valuation&sample=1$/)
  assert.equal(await page.title(), 'Valuation | ASSAY')
  assert.equal(await page.getByRole('button', { name: /Excel Export/ }).isDisabled(), true)
  for (const text of ['EBITDA is negative', 'No share price entered', 'No finance lease liabilities']) await page.getByText(text).first().waitFor()
  await page.getByText('Price is over 30 days old').waitFor()
  await page.getByText(/Needs review: net debt and EBITDA unchecked/).first().waitFor()
  await shot('2-valuation')
  await shot('3-valuation-full', true)
  await fits()

  // a typed price changes nothing and says so
  const implied = page.getByRole('region', { name: 'Implied value range' })
  const before = await implied.textContent()
  await page.getByLabel('Share price of Orrery Dynamics, US dollars').fill('99')
  await page.getByText(/Not used\. Results keep the sample price/).waitFor()
  assert.equal(await implied.textContent(), before)
  await page.getByLabel('Share price of Orrery Dynamics, US dollars').evaluate((e) => e.closest('tr').scrollIntoView({ behavior: 'instant' }))
  await shot('4-typed-price')

  // while the next figures load, the old heading stays with the old figures
  let deliver
  const slow = new Promise((r) => (deliver = r))
  await page.route(DATA, async (route) => {
    await slow
    await route.continue()
  })

  // the choices are radio groups: arrows move them
  await page.getByRole('radio', { name: 'EV/EBITDA' }).focus()
  await page.keyboard.press('ArrowRight')
  assert.equal(await page.getByRole('radio', { name: 'EV/Revenue' }).isChecked(), true)
  await heading('Averages of EV/EBITDA')
  assert.equal(await implied.textContent(), before)
  deliver()
  await heading('Averages of EV/Revenue')
  assert.notEqual(await implied.textContent(), before)
  await page.unroute(DATA)
  await page.getByText('The chosen average is outside Q1 to Q3.').waitFor()
  await page.getByRole('radio', { name: 'P/E' }).check({ force: true })
  await page.getByRole('radio', { name: 'Median' }).check({ force: true })
  await heading('Averages of P/E')
  await page.getByText('Median (chosen)').waitFor()

  // back returns through the app, forward again
  await page.goBack()
  await heading('Saved screens')
  await page.goForward()
  await heading('Peers')

  // empty: a screen with no peers, and no saved screens
  await page.goto(`${APP}?view=valuation&sample=2`)
  await page.getByText('No peers selected').waitFor()
  await shot('5-no-peers', true)
  await fits()
  await page.route(DATA, (route) => route.fulfill({ json: { screens: { items: [] }, valuations: {} } }))
  await page.goto(APP)
  await page.getByText('No saved screens yet').waitFor()
  await shot('6-no-screens', true)
  await fits()
  await page.unroute(DATA)
  assert.deepEqual(problems, [])

  // loading, then error, then try again
  for (const [name, url, ready] of [['home', APP, 'Saved screens'], ['valuation', `${APP}?view=valuation`, 'Peers']]) {
    let release
    const held = new Promise((r) => (release = r))
    let fail = true
    await page.route(DATA, async (route) => {
      if (!fail) return route.continue()
      await held
      await route.fulfill({ status: 500, body: '' })
    })
    await page.goto(url)
    await page.getByRole('status').filter({ hasText: 'Loading…' }).waitFor()
    await shot(`7-${name}-loading`)
    await fits()
    await sampled()
    release()
    await page.getByRole('alert').getByText('The sample data could not be loaded.').waitFor()
    await shot(`8-${name}-error`)
    await fits()
    fail = false
    await page.getByRole('button', { name: 'try again' }).click()
    await heading(ready)
    await page.unroute(DATA)
  }

  assert.deepEqual(apiCalls, [], 'a sample screen called the real API')
  console.log(`${label} ok`)
  await context.close()
}
await browser.close()
