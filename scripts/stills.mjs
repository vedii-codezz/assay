// Re-captures public/deals*.jpg and the story's still pictures from the live scenes. Needs `npm run preview -- --port 4317`,
// or pass the address in URL=. Pass names to re-capture only those: node scripts/stills.mjs deals story
import { chromium } from 'playwright-core'

const URL = process.env.URL ?? 'http://localhost:4317/'
const names = process.argv.length > 2 ? process.argv.slice(2) : ['deals', 'story']
const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=gl', '--enable-gpu'] })
for (const [suffix, viewport] of names.includes('deals') ? [['', { width: 1600, height: 1000 }], ['-tall', { width: 780, height: 1688 }]] : []) {
  const page = await browser.newPage({ viewport })
  page.on('console', (m) => m.type() === 'error' && console.log(m.text()))
  await page.goto(URL)
  for (const name of ['deals']) {
    const scene = page.locator(`[data-scene="${name}"]`)
    await scene.scrollIntoViewIfNeeded()
    await page.locator(`[data-scene="${name}"][data-live="true"]`).waitFor({ timeout: 20000 })
    await page.waitForTimeout(2500)
    const hide = await page.addStyleTag({ content: `header, [data-scene="${name}"] ~ * { visibility: hidden !important }` })
    // clip to the viewport: the element's own bounds are fractional and add a row of pixels
    const { x, y } = await scene.boundingBox()
    await page.screenshot({ path: `public/${name}${suffix}.jpg`, type: 'jpeg', quality: 86, clip: { x: Math.round(x), y: Math.round(y), ...viewport } })
    await hide.evaluate((el) => el.remove())
  }
  await page.close()
}
// what reduced motion and no WebGL show: each step of the story as the live scale draws it, without its words
if (names.includes('story')) {
  const page = await browser.newPage({ viewport: { width: 1200, height: 900 }, deviceScaleFactor: 1.5 })
  await page.goto(URL)
  await page.locator('.hero-track[data-live]').waitFor({ timeout: 30000 })
  await page.waitForFunction(() => scaleStats.ready, null, { timeout: 30000 })
  await page.addStyleTag({ content: 'header, .hero-story, .hero-fade { display: none !important }' })
  // screens scrolled, and where the left edge of the square picture falls
  for (const [name, screens, x] of [['source', 1, 400], ['weigh', 2.87, 400], ['value', 3.45, 182]]) {
    await page.evaluate((s) => scrollTo({ top: 16 + s * innerHeight, behavior: 'instant' }), screens)
    await page.waitForTimeout(1500)
    await page.waitForFunction(() => scaleStats.refined && !scaleStats.running, null, { timeout: 30000 })
    await page.screenshot({ path: `public/story-${name}.jpg`, type: 'jpeg', quality: 84, clip: { x, y: 60, width: 800, height: 800 } })
  }
  await page.close()
}
await browser.close()
