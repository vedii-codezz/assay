// Browser check of the tool pages. Needs `npm run build` and `npm run preview -- --port 4317` (or APP_URL). Screenshots go to shots/.
// Pass page names to check only those: node scripts/check-pages.mjs valuation
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright-core'

const SITE = process.env.APP_URL ?? 'http://localhost:4317'
const SLASH = process.env.NO_SLASH ? '' : '/' // vite preview needs the slash; a Vercel preview is checked without it
// each page: what it must say, and what it must not
const PAGES = {
  valuation: {
    says: ['$33.25', 'range $24.44 to $43.66', '24 December 2026', 'typed in by hand', 'scored it highest of the seven', 'before any share prices were entered',
      'Two of the seven are left out later', '$30.88', '$24.01 to $40.47', '$12,988.3m', '$18,353.2m', '$26,574.4m', '2.57x'],
    never: ['$34.37'],
  },
  'peer-finder': {
    says: ['63.9%', '29.8%', 'On 17 test companies', 'It is an average: 6 of the 17 scored below 50%', '“Matched” means the peers that could be tied to an SEC filer with a usable 10-K', 'no AI', '866'],
    never: ['$'],
  },
  'precedent-deals': {
    says: ['1.44x', '1.31x to 2.65x', '1.81x', '15 of 20', '13.3x to 40.5x', '7 of 20', 'McGrath RentCorp, whose sale was called off', 'needs review',
      'does not subtract short-term investments', 'don’t quote the passage yet'],
    never: ['$'],
  },
  'source-trail': {
    says: ['$25,646.4m', '$24,193.7m', '$19,393.9m', '$17,941.2m', '0001628280-26-012254', '0001628280-26-069524', 'from two filings', 'don’t quote the passage yet'],
    never: ['$34.37', '$74.35'],
  },
}
const names = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(PAGES)
mkdirSync('shots', { recursive: true })
const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=gl', '--enable-gpu'] })
let failures = 0
const ok = (name, pass, detail = '') => {
  if (!pass) failures++
  console.log(`${pass ? 'ok  ' : 'FAIL'} ${name}${pass || !detail ? '' : `: ${detail}`}`)
}

async function open(name, viewport, extra = {}, init) {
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
  await page.goto(`${SITE}/${name}${SLASH}`)
  await page.waitForLoadState('networkidle')
  return { context, page, bad, asked }
}
const live = (page) => page.waitForFunction(() => window.scaleStats?.ready, null, { timeout: 40000 })
const turn = (page) => page.evaluate(() => window.scaleStats.move.turnTo)

// the first screen: the headline and sentence are whole, nothing is drawn behind them, and what the page looks at is in view
async function fits(page, label, isLive) {
  const { width, height } = page.viewportSize()
  const rects = await page.locator('.opening-words :is(h1, p)').evaluateAll((all) =>
    all.flatMap((e) => { const range = document.createRange(); range.selectNodeContents(e); return [...range.getClientRects()].map((r) => [r.left, r.top, r.right, r.bottom]) }))
  ok(`${label}: headline and sentence fit the first screen`, rects.every(([l, t, r, b]) => l >= 0 && t >= 0 && r <= width && b <= height), JSON.stringify(rects.map((r) => r.map(Math.round))))
  const hide = await page.addStyleTag({ content: '.opening-words :is(h1, p), header { visibility: hidden !important } .view-live [data-part="pillars"] { opacity: 0 !important }' })
  let brightest = 0
  for (const [l, t, r, b] of rects) {
    const data = (await page.screenshot({ clip: { x: l, y: t, width: r - l, height: b - t } })).toString('base64')
    brightest = Math.max(brightest, await page.evaluate(async (data) => {
      const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob())
      const g = new OffscreenCanvas(image.width, image.height).getContext('2d')
      g.drawImage(image, 0, 0)
      return g.getImageData(0, 0, image.width, image.height).data.reduce((top, v, i) => (i % 4 < 3 && v > top ? v : top), 0)
    }, data))
  }
  await hide.evaluate((e) => e.remove())
  ok(`${label}: no metal behind the words`, brightest <= 40, `brightest ${brightest}`)
  if (!isLive) return
  const [l, t, r, b] = await page.evaluate(() => window.scaleStats.subject())
  ok(`${label}: the whole main object is in view`, l >= 0 && t >= 0 && r <= width && b <= height, [l, t, r, b].map(Math.round).join(' '))
  ok(`${label}: the words are clear of the main object`, rects.every(([x0, y0, x1, y1]) => x1 <= l || x0 >= r || y1 <= t || y0 >= b), [l, t, r, b].map(Math.round).join(' '))
}

// how far the live scale is from the still it replaces: mean difference in the bright metal of either
async function jump(page) {
  const hide = await page.addStyleTag({ content: 'header, .view-hint, .opening-words, .view-live [data-part="pillars"] { visibility: hidden !important }' })
  const live = (await page.screenshot()).toString('base64')
  const swap = await page.addStyleTag({ content: '.view .view-still { visibility: visible !important; transition: none !important } .view-live { display: none }' })
  const still = (await page.screenshot()).toString('base64')
  await swap.evaluate((e) => e.remove())
  await hide.evaluate((e) => e.remove())
  // the left, top and right edges of the bright metal in each: the furthest any one moved, in pixels
  return page.evaluate(async (both) => {
    const [a, b] = await Promise.all(both.map(async (data) => {
      const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob())
      const g = new OffscreenCanvas(image.width, image.height).getContext('2d')
      g.drawImage(image, 0, 0)
      const px = g.getImageData(0, 0, image.width, image.height).data
      let left = image.width, top = image.height, right = 0
      for (let y = 0; y < image.height; y++) for (let x = 0; x < image.width; x++) if (px[(y * image.width + x) * 4] > 110) { left = Math.min(left, x); right = Math.max(right, x); top = Math.min(top, y) }
      return [left, top, right]
    }))
    return { a, b, worst: Math.max(...a.map((v, i) => Math.abs(v - b[i]))) }
  }, [live, still])
}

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

for (const name of names) {
  const { says, never } = PAGES[name]
  for (const [size, viewport, extra] of [['desktop', { width: 1440, height: 900 }, {}], ['phone', { width: 390, height: 844 }, { isMobile: true, hasTouch: true }]]) {
    const label = `${name} ${size}`
    const { context, page, bad } = await open(name, viewport, extra)
    const text = (await page.locator('body').innerText()).replace(/\s+/g, ' ')
    ok(`${label}: opens at its own address`, (await page.title()) === `${name.replaceAll('-', ' ')} | ASSAY`, await page.title())
    for (const figure of says) ok(`${label}: says ${figure}`, text.includes(figure))
    for (const figure of never) ok(`${label}: never says ${figure}`, !text.includes(figure))
    ok(`${label}: says it is not online once, at the end`, text.split(/isn’t online/i).length === 2 && text.includes('The app isn’t online yet. ASSAY is not investment advice.'))
    ok(`${label}: says not investment advice once`, text.split(/not investment advice/i).length === 2)
    await live(page)
    ok(`${label}: the 3D comes in`, (await page.locator('.view[data-live]').count()) === 1)
    await page.waitForTimeout(2500)
    await page.screenshot({ path: `shots/${name}-${size}-top.png` })
    const ratios = await contrast(page)
    ok(`${label}: opening text has AA contrast over the scene`, ratios.every((r) => r >= 4.5), ratios.map((r) => r.toFixed(1)).join(' '))
    await fits(page, label, true)
    const off = await jump(page)
    ok(`${label}: the still and the live scale line up`, off.worst <= 8, JSON.stringify(off))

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
  const camera = await page.evaluate(() => window.scaleStats.camera)
  for (let at = 0; at < (await page.evaluate(() => document.body.scrollHeight)); at += viewport.height) {
    await page.evaluate((top) => scrollTo({ top, behavior: 'instant' }), at)
    await page.waitForTimeout(150)
  }
  await page.waitForLoadState('networkidle')
  await page.evaluate(() => scrollTo({ top: 0, behavior: 'instant' }))
  await page.waitForTimeout(1500)
  const moved = (await page.evaluate(() => window.scaleStats.camera)).map((v, i) => Math.abs(v - camera[i]))
  ok(`${label}: the same view after scrolling away and back`, Math.max(...moved) < 1e-3, String(Math.max(...moved)))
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
  await page.screenshot({ path: `shots/${name}-${size}-full.png`, fullPage: true })

  // every link goes somewhere
  for (const href of await page.locator('a[href]').evaluateAll((all) => [...new Set(all.map((a) => a.getAttribute('href')))])) {
    if (!href.startsWith('/')) { ok(`${label}: outside link ${href}`, /^https:\/\/(github\.com\/vedii-codezz\/assay(\/|$)|www\.sec\.gov\/Archives\/)/.test(href)); continue }
    const [path, hash] = href.split('#')
    const other = await context.newPage()
    const response = await other.goto(SITE + path + (path.length > 1 ? SLASH : '') + (hash ? `#${hash}` : ''))
    ok(`${label}: ${href} opens`, !response || response.ok())
    if (hash) ok(`${label}: ${href} has its section`, await other.locator(`#${hash}`).waitFor({ state: 'attached', timeout: 15000 }).then(() => true, () => false))
    await other.close()
  }
  await page.getByRole('button', { name: 'Open menu' }).click()
  for (const other of Object.keys(PAGES)) {
    const link = page.getByRole('dialog', { name: 'Menu' }).getByRole('link', { name: other.replaceAll('-', ' '), exact: true })
    ok(`${label}: menu lists ${other}`, (await link.getAttribute('href')) === `/${other}`)
  }
  await page.keyboard.press('Escape')
  // a section link from the menu lands on its section, which scrolls into view under the pinned opening
  await page.getByRole('button', { name: 'Open menu' }).click()
  await page.getByRole('dialog', { name: 'Menu' }).getByRole('link', { name: 'sample deals' }).click()
  ok(`${label}: menu reaches the landing page's deals`, await page.waitForFunction(() => {
    const at = document.querySelector('#deals')?.getBoundingClientRect()
    return !!at && at.top < innerHeight / 2 && at.bottom > innerHeight / 2
  }, null, { timeout: 20000 }).then(() => true, () => false), page.url())
  ok(`${label}: no failed requests or errors`, bad.length === 0, bad.join(' | '))
  await context.close()
  }

  // when the 3D stops (a slow machine, or reduced motion switched on) its dead canvas, which paints white, goes at once
  {
    const { context, page } = await open(name, { width: 1440, height: 900 })
    await live(page)
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.locator('.view:not([data-live])').waitFor()
    // the fade's length, not the opacity of the moment: a slow machine can read it after a fade has finished
    const fade = await page.locator('.view-live').evaluate((e) => getComputedStyle(e).transitionDuration)
    ok(`${name}: no white flash when the 3D stops`, fade === '0s' && (await page.locator('.view-still img').isVisible()), `the dead canvas fades out over ${fade}`)
    await context.close()
  }

  // short, upright tablet and small phone screens, live
  for (const [width, height] of [[844, 390], [768, 1024], [320, 568]]) {
    const { context, page, bad } = await open(name, { width, height }, { isMobile: true, hasTouch: true })
    await live(page)
    await page.waitForTimeout(2500)
    await page.screenshot({ path: `shots/${name}-${width}x${height}.png` })
    await fits(page, `${name} ${width}x${height}`, true)
    await page.getByRole('button', { name: 'Open menu' }).click()
    const last = page.getByRole('dialog', { name: 'Menu' }).getByRole('link').last()
    let reached = false
    for (let i = 0; i < 20 && !reached; i++) { await page.keyboard.press('Tab'); reached = await last.evaluate((e) => e === document.activeElement) }
    ok(`${name} ${width}x${height}: the last menu link is reachable by keyboard and scrolls into view`, reached && (await last.evaluate((e) => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight })))
    await last.evaluate((e) => e.closest('dialog').scrollTo(0, 0))
    await last.scrollIntoViewIfNeeded()
    ok(`${name} ${width}x${height}: the last menu link is reachable by scrolling`, await last.evaluate((e) => { const r = e.getBoundingClientRect(); return r.bottom <= innerHeight && document.elementFromPoint(r.x + 5, r.y + r.height / 2) === e }))
    await page.keyboard.press('Escape')
    ok(`${name} ${width}x${height}: no failed requests or errors`, bad.length === 0, bad.join(' | '))
    await context.close()
  }
}

const noGl = `const get = HTMLCanvasElement.prototype.getContext
HTMLCanvasElement.prototype.getContext = function (kind, ...rest) { return String(kind).startsWith('webgl') ? null : get.call(this, kind, ...rest) }`
for (const [page_, [mode, extra, init]] of names.flatMap((n) => [['reduced motion', { reducedMotion: 'reduce' }], ['no WebGL', {}, noGl]].map((m) => [n, m]))) {
  for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }, { width: 844, height: 390 }, { width: 768, height: 1024 }, { width: 320, height: 568 }]) {
    const { context, page, bad, asked } = await open(page_, viewport, extra, init)
    const name = `${page_} ${mode} ${viewport.width}x${viewport.height}`
    await page.waitForTimeout(1500)
    const still = page.locator('.view-still img')
    ok(`${name}: the still shows`, (await still.isVisible()) && (await still.evaluate((i) => i.naturalWidth > 0)))
    ok(`${name}: no 3D is fetched`, !asked.some((u) => /scale\.glb|assets\/scale-/.test(u)), asked.filter((u) => /scale/.test(u)).join(' '))
    const ratios = await contrast(page)
    ok(`${name}: opening text has AA contrast`, ratios.every((r) => r >= 4.5), ratios.map((r) => r.toFixed(1)).join(' '))
    ok(`${name}: no failed requests or errors`, bad.length === 0, bad.join(' | '))
    await fits(page, name, false)
    await page.screenshot({ path: `shots/${page_}-still-${mode.replace(' ', '-')}-${viewport.width}x${viewport.height}.png` })
    await context.close()
  }
}
{
  const { context, page } = await open(names[0], { width: 1280, height: 800 })
  await page.goto(SITE)
  for (const other of Object.keys(PAGES)) ok(`landing: footer links to ${other}`, (await page.locator(`footer a[href="/${other}"]`).count()) === 1)
  await context.close()
}
await browser.close()
process.exit(failures ? 1 : 0)
