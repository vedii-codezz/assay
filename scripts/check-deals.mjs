// Browser check of Precedent Deals against the real endpoint. Needs `npm run build` and the API serving it
// (APP_URL, default http://localhost:8000/app). Only error, loading and retry are stubbed. Screenshots in shots/.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'

const APP = process.env.APP_URL ?? 'http://localhost:8000/app'
mkdirSync('shots', { recursive: true })
const browser = await chromium.launch({ channel: 'chrome' })

for (const [label, viewport, extra] of [
  ['desktop', { width: 1440, height: 900 }, {}],
  ['mobile', { width: 390, height: 844 }, { isMobile: true, hasTouch: true }],
]) {
  const page = await browser.newPage({ viewport, ...extra })
  const problems = []
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()))
  page.on('pageerror', (e) => problems.push(e.message))
  const shot = (name, fullPage = false) => page.screenshot({ path: `shots/deals-${label}-${name}.png`, fullPage })
  const rows = page.getByTestId('deal')

  await page.goto(`${APP}?view=deals`)
  await rows.first().waitFor()
  assert.equal(await page.title(), 'Precedent Deals | ASSAY')
  assert.equal(await page.getByRole('navigation', { name: 'Screens' }).getByRole('link', { name: 'Precedent Deals' }).getAttribute('aria-current'), 'page')
  assert.equal(await rows.count(), 20)
  assert.match(await rows.first().innerText(), /RXO/)
  assert.equal(await rows.getByText('needs review', { exact: true }).count(), 20)
  assert.match(await rows.filter({ hasText: 'McGrath' }).innerText(), /Called off 17 Sept? 2024[\s\S]*Left out of averages/)
  assert.match(await page.getByTestId('ev_revenue').innerText(), /1\.81x[\s\S]*15 of 20/)
  assert.match(await page.getByTestId('ev_ebitda').innerText(), /19\.1x[\s\S]*8 of 20/)
  for (const href of await rows.getByRole('link').evaluateAll((all) => all.map((a) => a.href))) assert.match(href, /^https:\/\/www\.sec\.gov\/Archives\//)
  await shot('1-list')
  await shot('2-full', true)

  for (const width of [320, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: viewport.height })
    const wide = await page.evaluate(() => [document.documentElement, ...document.querySelectorAll('table, .val-wrap')]
      .filter((e) => e.scrollWidth > (e === document.documentElement ? innerWidth : e.clientWidth + 1)).map((e) => e.tagName + ' ' + e.className))
    assert.deepEqual(wide, [], `${label}: scrolls sideways at ${width}px`)
  }
  await page.setViewportSize(viewport)

  // a figure opens its inputs, down to a filing link; Escape closes and focus returns
  const figure = page.getByRole('button', { name: /^Varex Imaging: EV\/Revenue/ })
  await figure.press('Enter')
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('button', { name: 'Inputs of revenue' }).click()
  await dialog.getByRole('link', { name: /10-Q filed/ }).first().waitFor()
  await shot('3-inputs')
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'hidden' })
  assert.equal(await figure.evaluate((e) => e === document.activeElement), true, 'focus did not return')

  await page.getByLabel('Announced from').fill('2026-08-01')
  await page.getByText('2 deals, newest first').waitFor()
  assert.match(await page.getByTestId('ev_revenue').innerText(), /2 of 2/)
  await shot('4-filtered', true)
  await page.getByLabel('Announced from').fill('2030-01-01')
  await page.getByText('No deal was announced in these dates. There are 20 in all.').waitFor()
  await shot('5-empty')
  await page.getByRole('button', { name: 'show all dates' }).click()
  await rows.first().waitFor()
  assert.deepEqual(problems, [])

  let release, fail = true
  const held = new Promise((r) => (release = r))
  await page.route('**/api/v1/deals*', async (route) => {
    if (!fail) return route.continue()
    await held
    await route.fulfill({ status: 500, json: { error: { code: 'internal_error', message: 'TEST failure' } } })
  })
  await page.reload()
  await page.getByRole('status').filter({ hasText: 'Loading…' }).waitFor()
  await shot('6-loading')
  release()
  await page.getByRole('alert').filter({ hasText: 'TEST failure' }).waitFor()
  await shot('7-error')
  fail = false
  await page.getByRole('button', { name: 'try again' }).click()
  await rows.first().waitFor()
  await page.close()
  console.log(`${label}: ok`)
}
await browser.close()
console.log('ALL CHECKS PASSED')
