// Re-captures public/deals*.jpg, the story's still pictures and the tool pages' stills and share images (public/pages/) from the live scenes. Needs `npm run preview -- --port 4317`,
// or pass the address in URL=. Pass names to re-capture only those: node scripts/stills.mjs deals story valuation peer-finder
import { writeFileSync } from 'node:fs'
import { chromium } from 'playwright-core'

const URL = process.env.URL ?? 'http://localhost:4317/'
const TOOLS = ['valuation', 'peer-finder', 'precedent-deals', 'source-trail']
const names = process.argv.length > 2 ? process.argv.slice(2) : ['deals', 'story', ...TOOLS]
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
// each tool page: its view of the scale as a still (for first paint, reduced motion and no WebGL) and its share image
for (const name of TOOLS.filter((t) => names.includes(t))) {
  // wide: the screen with the words beside the scale. tall: the square the scale takes under the words, and what shows above and below it
  const shots = [['wide', { width: 1600, height: 900 }], ['tall', { width: 900, height: 1400 }], ['share', { width: 1200, height: 630 }]]
  for (const [kind, viewport] of shots) {
    const page = await browser.newPage({ viewport })
    // a still is taken at full detail however slow this machine is: the scene is given a clock that says every frame was quick
    await page.addInitScript(() => {
      const frame = requestAnimationFrame.bind(window)
      let clock = 0, seen
      performance.now = () => clock
      // one step per drawn frame, however many things ask for it
      window.requestAnimationFrame = (draw) => frame((real) => { if (real !== seen) { seen = real; clock += 16 } draw(clock) })
    })
    await page.goto(new globalThis.URL(`${name}/`, URL).href)
    await page.locator('.view[data-live]').waitFor({ timeout: 90000 })
    await page.waitForFunction(() => scaleStats.refined && !scaleStats.running, null, { timeout: 90000 })
    if (kind !== 'share') await page.addStyleTag({ content: `header, .view-hint, .opening-words { display: none !important } .view { mask-image: none !important }${kind === 'tall' ? ' .view-live [data-part="pillars"] { display: none }' : ''}` })
    else await page.addStyleTag({ content: 'header, .view-hint { visibility: hidden !important }' })
    // the scale is framed again once the words have gone and it has the whole screen
    await page.waitForTimeout(1000)
    await page.waitForFunction(() => scaleStats.refined && !scaleStats.running, null, { timeout: 90000 })
    if (kind === 'share') await page.screenshot({ path: `public/pages/${name}-share.jpg`, type: 'jpeg', quality: 86 })
    else {
      // the browser writes the webp, so no image library is needed
      const png = (await page.screenshot()).toString('base64')
      const webp = await page.evaluate(async (data) => {
        const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob())
        const canvas = Object.assign(document.createElement('canvas'), { width: image.width, height: image.height })
        canvas.getContext('2d').drawImage(image, 0, 0)
        return canvas.toDataURL('image/webp', 0.84).split(',')[1]
      }, png)
      writeFileSync(`public/pages/${name}-${kind}.webp`, Buffer.from(webp, 'base64'))
    }
    await page.close()
  }
}
await browser.close()
