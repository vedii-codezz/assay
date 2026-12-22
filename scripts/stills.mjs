// Re-captures public/hero.jpg and public/deals.jpg from the live scenes. Needs `npm run preview -- --port 4317`.
import { chromium } from 'playwright-core'

const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=gl', '--enable-gpu'] })
for (const [suffix, viewport] of [['', { width: 1600, height: 1000 }], ['-tall', { width: 780, height: 1688 }]]) {
  const page = await browser.newPage({ viewport })
  page.on('console', (m) => m.type() === 'error' && console.log(m.text()))
  await page.goto('http://localhost:4317/')
  for (const name of ['hero', 'deals']) {
    const scene = page.locator(`[data-scene="${name}"]`)
    await scene.scrollIntoViewIfNeeded()
    await page.locator(`[data-scene="${name}"][data-live="true"]`).waitFor({ timeout: 20000 })
    await page.waitForTimeout(2500)
    const hide = await page.addStyleTag({ content: `header, [data-scene="${name}"] ~ * { visibility: hidden !important }` })
    await scene.screenshot({ path: `public/${name}${suffix}.jpg`, type: 'jpeg', quality: 82 })
    await hide.evaluate((el) => el.remove())
  }
  await page.close()
}
await browser.close()
