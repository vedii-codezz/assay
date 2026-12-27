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
  assert.match(await page.getByTestId('ev_ebitda').innerText(), /[\d.]+x[\s\S]*7 of 20/)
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
  const dialog = page.getByRole('dialog', { name: 'Source Trail' })
  await dialog.waitFor()
  // a panel on the right; on phones a sheet from the bottom
  const box = await dialog.boundingBox(), size = page.viewportSize()
  if (label === 'desktop') assert.ok(Math.abs(box.x + box.width - size.width) < 2 && box.x > size.width / 2 && box.height > size.height - 2, JSON.stringify(box))
  else assert.ok(Math.abs(box.y + box.height - size.height) < 2 && box.y > size.height * 0.2 && box.width > size.width - 2, JSON.stringify(box))
  const steps = dialog.getByRole('list').first()
  assert.match(await steps.innerText(), /\$865\.0m = full year \+ year to date − year to date a year earlier|revenue = full year/)
  assert.match(await steps.innerText(), /\$844\.6m \+ \$636\.1m − \$615\.7m → \$865\.0m/)
  assert.match(await steps.innerText(), /\$1,114\.6m ÷ \$865\.0m → 1\.29x/)
  assert.match(await steps.innerText(), /\$18\.90 × \(42,463,446 \+ 2,356,893 \+ 1,625,000 × \(1 − \$24\.88 ÷ \$18\.90\)\) → \$847\.1m/)
  await shot('3a-steps')
  await dialog.getByRole('button', { name: 'Source of revenue' }).click()
  await dialog.getByText(/10-Q filed/).first().waitFor()
  assert.match(await dialog.getByRole('link', { name: 'open the filing' }).first().getAttribute('href'), /^https:\/\/www\.sec\.gov\/Archives\//)
  await shot('3-inputs')
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'hidden' })
  assert.equal(await figure.evaluate((e) => e === document.activeElement), true, 'focus did not return')

  // several lines under one name are bracketed, and a warning says why
  await page.getByRole('button', { name: /^Varex Imaging: EV\/EBITDA/ }).press('Enter')
  assert.match(await dialog.getByRole('list').first().innerText(), /\(\$23\.2m \+ \$4\.0m\) \+ \(\$17\.3m \+ \$3\.3m\) − \(\$17\.6m \+ \$2\.9m\) → \$27\.3m/)
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'hidden' })
  await page.getByRole('button', { name: /^RXO: EV\/EBITDA/ }).press('Enter')
  await dialog.getByText(/under 1% of revenue/).first().waitFor()
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'hidden' })

  // closing one panel and opening another before the page has caught up leaves the second open
  const next = page.getByRole('button', { name: /^RXO: announced/ })
  for (const how of ['Escape', 'close button']) {
    await figure.press('Enter')
    await dialog.waitFor()
    await next.scrollIntoViewIfNeeded()
    const at = await next.boundingBox()
    const shut = how === 'Escape' ? null : await dialog.getByRole('button', { name: 'close' }).boundingBox()
    // keep the page busy, so both inputs are already waiting when it looks
    const busy = page.evaluate(() => new Promise((done) => setTimeout(() => { const t = performance.now(); while (performance.now() - t < 300); done() }, 20)))
    await page.waitForTimeout(60)
    const closing = shut ? page.mouse.click(shut.x + shut.width / 2, shut.y + shut.height / 2) : page.keyboard.press('Escape')
    await Promise.all([busy, closing, page.mouse.click(at.x + at.width / 2, at.y + at.height / 2)])
    await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))))  // the late event has fired
    assert.equal(await dialog.getByText(/issued a joint press release|agree/i).count() > 0 && await dialog.isVisible(), true, `${label}: the panel opened after ${how} did not stay open`)
    await page.keyboard.press('Escape')
    await dialog.waitFor({ state: 'hidden' })
  }

  // a date is a fact with its passage; a tag that was never stored says so
  await page.getByRole('button', { name: /^Varex Imaging: announced/ }).press('Enter')
  await dialog.getByText(/issued a joint press release announcing/).waitFor()
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'hidden' })
  await figure.press('Enter')
  await dialog.getByRole('button', { name: 'Source of revenue' }).click()
  assert.ok(await dialog.getByText('source detail not available').count() >= 1)
  await dialog.getByRole('button', { name: 'close' }).click()
  await dialog.waitFor({ state: 'hidden' })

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
