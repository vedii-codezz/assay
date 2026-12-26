// Browser check of the app shell and Home’s states. The saved-screens list is stubbed: no API needed.
// Home against the real endpoint, and the Valuation screen: see check-valuation.mjs.
// Needs `npm run build` and `npm run preview -- --port 4317` (or APP_URL). Screenshots go to shots/.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'

const APP = process.env.APP_URL ?? 'http://localhost:4317/app'
const LIST = '**/api/v1/screens'
const SAVED = { items: [{ id: 2, name: 'TEST newer', subject_name: 'Test Subject (made up)', as_of_date: '2026-12-26', peer_count: 1 },
  { id: 1, name: 'TEST older', subject_name: 'Test Subject (made up)', as_of_date: '2026-12-20', peer_count: 0 }] }
mkdirSync('shots', { recursive: true })
const browser = await chromium.launch({ channel: 'chrome' })

for (const [label, viewport, extra] of [
  ['desktop', { width: 1440, height: 900 }, {}],
  ['mobile', { width: 390, height: 844 }, { isMobile: true, hasTouch: true }],
]) {
  const context = await browser.newContext({ viewport, ...extra })
  const page = await context.newPage()
  const problems = []
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()))
  page.on('pageerror', (e) => problems.push(e.message))
  const shot = (name, fullPage = false) => page.screenshot({ path: `shots/front-${label}-${name}.png`, fullPage })
  const heading = (name) => page.getByRole('heading', { name, exact: true }).waitFor()
  const fits = async () => {
    for (const width of [320, 390, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: viewport.height })
      const wide = await page.evaluate(() => [document.documentElement, ...document.querySelectorAll('table, .val-wrap')]
        .filter((e) => e.scrollWidth > (e === document.documentElement ? innerWidth : e.clientWidth + 1)).map((e) => e.tagName + ' ' + e.className))
      assert.deepEqual(wide, [], `${label}: scrolls sideways at ${width}px on ${page.url()}`)
    }
    await page.setViewportSize(viewport)
  }

  await page.route(LIST, (route) => route.fulfill({ json: SAVED }))
  await page.goto(APP)
  await page.getByRole('link', { name: /TEST newer/ }).waitFor()
  assert.equal(await page.title(), 'Home | ASSAY')
  assert.equal(await page.getByText('Sample data').count(), 0)
  assert.deepEqual(await page.getByRole('link', { name: /^TEST/ }).evaluateAll((all) => all.map((a) => a.getAttribute('href'))), ['?screen=2', '?screen=1'])
  await shot('1-home', true)
  await fits()

  // keyboard: tab to “New screen”, see the focus ring; it is the only way to the form
  const fresh = page.getByRole('link', { name: 'New screen' })
  for (let i = 0; i < 20 && !(await fresh.evaluate((e) => e === document.activeElement)); i++) await page.keyboard.press('Tab')
  assert.equal(await fresh.evaluate((e) => getComputedStyle(e).outlineStyle), 'solid', 'no visible focus')
  const sidebar = page.getByRole('navigation', { name: 'Screens' })
  for (const name of ['Peer Finder', 'Valuation']) {
    await sidebar.getByRole('link', { name }).click()
    await page.getByText(`${name} works from a saved screen`).waitFor()
    assert.equal(await page.getByRole('button', { name: 'find peers' }).count(), 0)
    await fits()
  }
  await shot('2-valuation-no-screen', true)
  await page.getByRole('main').getByRole('link', { name: 'New screen' }).click()
  await page.getByRole('button', { name: 'find peers' }).waitFor()
  assert.equal(await page.title(), 'New screen | ASSAY')
  await page.unroute(LIST)

  // empty: no saved screens
  await page.route(LIST, (route) => route.fulfill({ json: { items: [] } }))
  await page.goto(APP)
  await page.getByText('No saved screens yet').waitFor()
  await shot('6-no-screens', true)
  await fits()
  await page.unroute(LIST)
  assert.deepEqual(problems, [])

  // loading, then error, then try again
  let release, fail = true
  const held = new Promise((r) => (release = r))
  await page.route(LIST, async (route) => {
    if (!fail) return route.fulfill({ json: SAVED })
    await held
    await route.fulfill({ status: 500, json: { error: { code: 'internal_error', message: 'TEST failure' } } })
  })
  await page.goto(APP)
  await page.getByRole('status').filter({ hasText: 'Loading…' }).waitFor()
  await shot('7-home-loading')
  await fits()
  release()
  await page.getByRole('alert').getByText('TEST failure').waitFor()
  await shot('8-home-error')
  await fits()
  fail = false
  await page.getByRole('button', { name: 'try again' }).click()
  await page.getByRole('link', { name: /TEST older/ }).waitFor()
  console.log(`${label} ok`)
  await context.close()
}
await browser.close()
