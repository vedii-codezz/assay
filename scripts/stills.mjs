// Re-captures public/hero*.jpg and public/deals*.jpg from the live scenes. Needs `npm run preview -- --port 4317`.
import { chromium } from 'playwright-core'

const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=gl', '--enable-gpu'] })
for (const [suffix, viewport] of [['', { width: 1600, height: 1000 }], ['-tall', { width: 780, height: 1688 }]]) {
  const page = await browser.newPage({ viewport })
  page.on('console', (m) => m.type() === 'error' && console.log(m.text()))
  await page.goto('http://localhost:4317/')
  // pass scene names to re-capture only those: node scripts/stills.mjs deals
  for (const name of process.argv[2] ? process.argv.slice(2) : ['hero', 'deals']) {
    const scene = page.locator(`[data-scene="${name}"]`)
    await scene.scrollIntoViewIfNeeded()
    await page.locator(`[data-scene="${name}"][data-live="true"]`).waitFor({ timeout: 20000 })
    await page.waitForTimeout(2500)
    const hide = await page.addStyleTag({ content: `header, [data-scene="${name}"] ~ *, [data-opening-text], [data-testid="dots"] { visibility: hidden !important }` })
    // clip to the viewport: the element's own bounds are fractional and add a row of pixels
    const { x, y } = await scene.boundingBox()
    await page.screenshot({ path: `public/${name}${suffix}.jpg`, type: 'jpeg', quality: 86, clip: { x: Math.round(x), y: Math.round(y), ...viewport } })
    await hide.evaluate((el) => el.remove())
  }
  await page.close()
}
await browser.close()
