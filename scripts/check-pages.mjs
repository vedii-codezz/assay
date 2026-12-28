// Browser check of the tool pages. Needs `npm run build` and `npm run preview -- --port 4317` (or APP_URL). Screenshots go to shots/.
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright-core'

const SITE = process.env.APP_URL ?? 'http://localhost:4317'
const PATH = process.env.PAGE_PATH ?? '/valuation/' // vite preview needs the slash; Vercel does not
mkdirSync('shots', { recursive: true })
const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=gl', '--enable-gpu'] })
let failures = 0
const ok = (name, pass, detail = '') => {
  if (!pass) failures++
  console.log(`${pass ? 'ok  ' : 'FAIL'} ${name}${pass || !detail ? '' : `: ${detail}`}`)
}

async function open(viewport, extra = {}, init) {
  const context = await browser.newContext({ viewport, ...extra })
  if (process.env.SHARE) await (await context.newPage()).goto(process.env.SHARE) // a protected preview: take its cookie first
  const page = await context.newPage()
  const bad = [], asked = []
  page.on('request', (r) => asked.push(r.url()))
  page.on('requestfailed', (r) => bad.push(r.url()))
  page.on('response', (r) => r.status() >= 400 && bad.push(`${r.status()} ${r.url()}`))
  page.on('pageerror', (e) => bad.push(e.message))
  page.on('console', (m) => m.type() === 'error' && bad.push(m.text()))
  if (init) await page.addInitScript(init)
  await page.goto(SITE + PATH)
  await page.waitForLoadState('networkidle')
  return { context, page, bad, asked }
}
const live = (page) => page.waitForFunction(() => window.scaleStats?.ready, null, { timeout: 40000 })
const turn = (page) => page.evaluate(() => window.scaleStats.move.turnTo)

// the lowest contrast of each opening line against the brightest thing drawn behind it
async function contrast(page) {
  const boxes = await page.locator('.opening-words :is(h1, p)').evaluateAll((all) =>
    all.map((e) => {
      const range = document.createRange()
      range.selectNodeContents(e)
      return { colour: getComputedStyle(e).color, rects: [...range.getClientRects()].map((r) => ({ x: r.x, y: r.y, width: r.width, height: r.height })) }
    }),
  )
  const hide = await page.addStyleTag({ content: '.opening-words :is(h1, p) { visibility: hidden !important }' })
  const worst = []
  for (const { colour, rects } of boxes) {
    let low = 21
    for (const clip of rects) {
      const data = (await page.screenshot({ clip })).toString('base64')
      const ratio = await page.evaluate(async ([data, colour]) => {
        const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob())
        const canvas = new OffscreenCanvas(image.width, image.height), g = canvas.getContext('2d')
        g.drawImage(image, 0, 0)
        const light = (r, gr, b) => [r, gr, b].map((v) => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0)
        const px = g.getImageData(0, 0, image.width, image.height).data
        let back = 0
        for (let i = 0; i < px.length; i += 4) back = Math.max(back, light(px[i], px[i + 1], px[i + 2]))
        // the text's own colour as sRGB numbers, whatever way CSS wrote it
        g.fillStyle = colour
        g.fillRect(0, 0, 1, 1)
        const [r, gr, b] = g.getImageData(0, 0, 1, 1).data
        return (light(r, gr, b) + 0.05) / (back + 0.05)
      }, [data, colour])
      low = Math.min(low, ratio)
    }
    worst.push(low)
  }
  await hide.evaluate((e) => e.remove())
  return worst
}

for (const [label, viewport, extra] of [['desktop', { width: 1280, height: 800 }, {}], ['phone', { width: 390, height: 844 }, { isMobile: true, hasTouch: true }]]) {
  const { context, page, bad } = await open(viewport, extra)
  const text = (await page.locator('body').innerText()).replace(/\s+/g, ' ')
  ok(`${label}: opens at its own address`, (await page.title()) === 'valuation | ASSAY', await page.title())
  for (const figure of ['$33.25', 'range $24.44 to $43.66', '$34.37', '24 December 2026', '$30.88', '$24.01 to $40.47', '$12,988.3m', '$18,353.2m', '$26,574.4m', '2.57x'])
    ok(`${label}: says ${figure}`, text.includes(figure))
  ok(`${label}: not online, not advice`, text.includes('The app isn’t online yet. ASSAY is not investment advice.'))
  await live(page)
  ok(`${label}: the 3D comes in`, (await page.locator('.view[data-live]').count()) === 1)
  await page.waitForTimeout(2500)
  await page.screenshot({ path: `shots/page-${label}-top.png` })
  const ratios = await contrast(page)
  ok(`${label}: opening text has AA contrast over the scene`, ratios.every((r) => r >= 4.5), ratios.map((r) => r.toFixed(1)).join(' '))

  // drag sideways, then the keyboard
  const before = await turn(page)
  const y = viewport.height * 0.75
  await page.mouse.move(viewport.width * 0.6, y)
  await page.mouse.down()
  await page.mouse.move(viewport.width * 0.6 + 150, y, { steps: 12 })
  await page.mouse.up()
  ok(`${label}: dragging turns it`, Math.abs((await turn(page)) - before) > 0.3)
  const slider = page.getByRole('slider', { name: 'Turn the scale' })
  await slider.focus()
  ok(`${label}: the slider shows when focused`, (await slider.evaluate((e) => getComputedStyle(e).opacity)) === '1')
  const held = await turn(page)
  for (let i = 0; i < 8; i++) await page.keyboard.press('ArrowRight')
  ok(`${label}: arrow keys turn it`, Math.abs((await turn(page)) - held) > 0.3)

  // down the page: every picture loads, nothing scrolls sideways
  for (let at = 0; at < (await page.evaluate(() => document.body.scrollHeight)); at += viewport.height) {
    await page.evaluate((top) => scrollTo({ top, behavior: 'instant' }), at)
    await page.waitForTimeout(150)
  }
  await page.waitForLoadState('networkidle')
  await page.evaluate(() => scrollTo({ top: 0, behavior: 'instant' }))
  await page.waitForTimeout(1500)
  ok(`${label}: still on the amber after scrolling away and back`, await page.evaluate(() => window.scaleStats.story.away === 1))
  ok(`${label}: screenshots load`, await page.locator('.page-step img').evaluateAll((all) => all.length === 3 && all.every((i) => i.complete && i.naturalWidth > 0)))
  ok(`${label}: phone pictures on phones`, await page.locator('.page-step img').evaluateAll((all, tall) => all.every((i) => i.currentSrc.includes(tall ? '-tall' : '-wide')), viewport.width < 640))
  const at = () => page.locator('.page-step picture').first().evaluate((e) => getComputedStyle(e).transform)
  await page.locator('.page-step').first().scrollIntoViewIfNeeded()
  await page.waitForTimeout(1200)
  const first = await at()
  await page.mouse.wheel(0, 200)
  await page.waitForTimeout(1200)
  ok(`${label}: pictures move with the scroll`, first !== (await at()))
  for (const width of [320, viewport.width]) {
    await page.setViewportSize({ width, height: viewport.height })
    await page.waitForTimeout(300)
    ok(`${label}: no sideways scroll at ${width}px`, await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  await page.evaluate(() => { document.activeElement.blur(); scrollTo({ top: 0, behavior: 'instant' }) })
  await page.waitForTimeout(2500)
  await page.screenshot({ path: `shots/page-${label}-full.png`, fullPage: true })

  // every link goes somewhere
  for (const href of await page.locator('a[href]').evaluateAll((all) => [...new Set(all.map((a) => a.getAttribute('href')))])) {
    if (!href.startsWith('/')) { ok(`${label}: outside link ${href}`, href === 'https://github.com/vedii-codezz/assay'); continue }
    const [path, hash] = href.split('#')
    const other = await context.newPage()
    const response = await other.goto(SITE + (path === '/valuation' ? PATH : path) + (hash ? `#${hash}` : ''))
    ok(`${label}: ${href} opens`, !response || response.ok())
    if (hash) ok(`${label}: ${href} has its section`, await other.locator(`#${hash}`).waitFor({ state: 'attached', timeout: 15000 }).then(() => true, () => false))
    await other.close()
  }
  await page.getByRole('button', { name: 'Open menu' }).click()
  ok(`${label}: menu lists valuation`, (await page.getByRole('dialog', { name: 'Menu' }).getByRole('link', { name: 'valuation' }).getAttribute('href')) === '/valuation')
  await page.keyboard.press('Escape')
  // a section link from the menu lands on its section, which scrolls into view under the pinned opening
  await page.getByRole('button', { name: 'Open menu' }).click()
  await page.getByRole('dialog', { name: 'Menu' }).getByRole('link', { name: 'precedent deals' }).click()
  ok(`${label}: menu reaches the landing page's deals`, await page.waitForFunction(() => {
    const at = document.querySelector('#deals')?.getBoundingClientRect()
    return !!at && at.top < innerHeight / 2 && at.bottom > innerHeight / 2
  }, null, { timeout: 20000 }).then(() => true, () => false), page.url())
  ok(`${label}: no failed requests or errors`, bad.length === 0, bad.join(' | '))
  await context.close()
}

const noGl = `const get = HTMLCanvasElement.prototype.getContext
HTMLCanvasElement.prototype.getContext = function (kind, ...rest) { return String(kind).startsWith('webgl') ? null : get.call(this, kind, ...rest) }`
for (const [label, extra, init] of [['reduced motion', { reducedMotion: 'reduce' }], ['no WebGL', {}, noGl]]) {
  for (const viewport of [{ width: 1280, height: 800 }, { width: 390, height: 844 }]) {
    const { context, page, bad, asked } = await open(viewport, extra, init)
    const name = `${label} ${viewport.width}px`
    await page.waitForTimeout(1500)
    const still = page.locator('.view-still img')
    ok(`${name}: the still shows`, (await still.isVisible()) && (await still.evaluate((i) => i.naturalWidth > 0)))
    ok(`${name}: no 3D is fetched`, !asked.some((u) => /scale\.glb|assets\/scale-/.test(u)), asked.filter((u) => /scale/.test(u)).join(' '))
    const ratios = await contrast(page)
    ok(`${name}: opening text has AA contrast`, ratios.every((r) => r >= 4.5), ratios.map((r) => r.toFixed(1)).join(' '))
    ok(`${name}: no failed requests or errors`, bad.length === 0, bad.join(' | '))
    await page.screenshot({ path: `shots/page-still-${label.replace(' ', '-')}-${viewport.width}.png` })
    await context.close()
  }
}
{
  const { context, page } = await open({ width: 1280, height: 800 })
  await page.goto(SITE)
  ok('landing: footer links to valuation', (await page.locator('footer a', { hasText: 'valuation' }).getAttribute('href')) === '/valuation')
  await context.close()
}
await browser.close()
process.exit(failures ? 1 : 0)
