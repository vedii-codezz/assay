// Browser check of the app shell and Home, which run on sample data: no API needed.
// The Valuation screen needs the API: see check-valuation.mjs.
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

  // keyboard: tab to “New screen”, see the focus ring; the examples are not links
  const fresh = page.getByRole('link', { name: 'New screen' })
  for (let i = 0; i < 20 && !(await fresh.evaluate((e) => e === document.activeElement)); i++) await page.keyboard.press('Tab')
  assert.equal(await fresh.evaluate((e) => getComputedStyle(e).outlineStyle), 'solid', 'no visible focus')
  assert.equal(await page.getByRole('link', { name: /Project/ }).count(), 0)
  await page.getByRole('link', { name: 'Valuation' }).click()
  await page.getByText('Valuation works from a saved screen').waitFor()
  assert.equal(await page.title(), 'Valuation | ASSAY')
  await shot('2-valuation-no-screen', true)
  await fits()
  await page.goBack()
  await heading('Saved screens')

  // empty: no saved screens
  await page.route(DATA, (route) => route.fulfill({ json: { screens: { items: [] } } }))
  await page.goto(APP)
  await page.getByText('No saved screens yet').waitFor()
  await shot('6-no-screens', true)
  await fits()
  await page.unroute(DATA)
  assert.deepEqual(problems, [])

  // loading, then error, then try again
  for (const [name, url, ready] of [['home', APP, 'Saved screens']]) {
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
