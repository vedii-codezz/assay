// End-to-end check of the built site. Needs `npm run preview -- --port 4317`. Screenshots go to shots/.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'

const URL = process.argv[2] ?? 'http://localhost:4317/' // another address if that port is taken
mkdirSync('shots', { recursive: true })
const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=gl', '--enable-gpu'] })
const problems = []

async function open(viewport, extra = {}) {
  const context = await browser.newContext({ viewport, ...extra })
  const page = await context.newPage()
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()))
  page.on('pageerror', (e) => problems.push(e.message))
  const requests = []
  page.on('request', (r) => requests.push(r.url()))
  await page.goto(URL)
  await page.evaluate(() => document.fonts.ready)
  return { page, context, requests }
}

const to = async (page, selector, offset = 0) => {
  await page.evaluate(
    ([s, o]) => window.scrollTo({ top: document.querySelector(s).getBoundingClientRect().top + scrollY + o * innerHeight, behavior: 'instant' }),
    [selector, offset],
  )
  await page.waitForTimeout(1600)
}

const SHOTS = [
  ['1-hero', '#top', 0], ['2-story-mid', '#story', 0], ['3-product', '#product', 0], ['3b-screens', '.screens', -0.12],
  ['4-deals', '#deals', 0], ['4b-table', '#deals .sheet', -0.3], ['5-demo', '#demo', 0], ['5b-result', '#demo ul', -0.6],
  ['6-excel', '#export', 0], ['6b-faq', '#faq', -0.1], ['6c-final', '#faq + section', 0], ['6d-footer', 'footer', -0.6],
]

for (const [label, viewport] of [['desktop', { width: 1440, height: 900 }], ['mobile', { width: 390, height: 844 }]]) {
  const { page, context, requests } = await open(viewport, label === 'mobile' ? { isMobile: true, hasTouch: true } : {})
  for (const [name, selector, offset] of SHOTS) {
    await to(page, selector, offset)
    await page.screenshot({ path: `shots/${label}-${name}.png` })
  }
  const deals = requests.filter((u) => /Stage-|Deals-/.test(u))
  if (label === 'mobile') assert.equal(deals.length, 0, 'phones must not download the deals scene')
  else assert.ok(deals.length >= 1, 'the deals scene should load on desktop')
  // one still and one hall, both the crop for this screen
  const crop = label === 'mobile' ? 'tall' : 'wide'
  assert.deepEqual(requests.filter((u) => /scale-.*webp/.test(u)).map((u) => u.split('/').pop()).sort(), [`scale-${crop}-hall.webp`, `scale-${crop}-still.webp`])
  await context.close()
}

// the header action, a deal multiple and the demo result are really in view
for (const viewport of [{ width: 1440, height: 900 }, { width: 1024, height: 768 }, { width: 768, height: 1024 }, { width: 390, height: 844 }]) {
  const { page, context } = await open(viewport)
  const inside = async (locator, what) => {
    const b = await locator.boundingBox()
    assert.ok(b && b.x >= 0 && b.y >= 0 && b.x + b.width <= viewport.width && b.y + b.height <= viewport.height, `${what} not in view at ${viewport.width}`)
  }
  await inside(page.locator('header a[href="#demo"]'), 'header button')
  await page.locator('header a[href="#demo"]').click()
  await page.waitForTimeout(2500)
  await inside(page.getByTestId('subject'), 'sample label')
  await inside(page.getByTestId('value'), 'value')
  await inside(page.getByTestId('range'), 'range')
  await page.screenshot({ path: `shots/after-demo-${viewport.width}.png` })
  await to(page, '#deals .sheet', -0.3)
  for (const button of await page.locator('#deals .src-btn').all()) await inside(button, 'deal multiple')
  await to(page, '.screen-c', -0.15)
  await inside(page.locator('.screen-c thead th').last(), 'comps P/E column')
  await page.screenshot({ path: `shots/comps-${viewport.width}.png` })
  await context.close()
}

// a 1920x1080 screen leaves about 950px of page: the implied value and the source button fit with the panels
{
  const { page, context } = await open({ width: 1920, height: 950 })
  await to(page, '.screens', -0.12)
  for (const [what, locator] of [['implied value', page.locator('.screen-c > p')], ['source button', page.locator('.screen-r button')]]) {
    const b = await locator.boundingBox()
    assert.ok(b && b.y >= 0 && b.y + b.height <= 950, `${what} not in view at 1920`)
  }
  // and no filler gap is left above either of them
  for (const [above, below] of [['.screen-c .scroll-x', '.screen-c > p'], ['.screen-r [role="region"]', '.screen-r button']]) {
    const gap = await page.evaluate(([a, b]) => document.querySelector(b).offsetTop - document.querySelector(a).offsetTop - document.querySelector(a).offsetHeight, [above, below])
    assert.ok(gap < 40, `${gap}px gap above ${below}`)
  }
  await context.close()
}

// the comps table fits its panel, so its right border shows
for (const width of [1280, 1366, 1920]) {
  const { page, context } = await open({ width, height: 800 })
  const cut = await page.locator('.screen-c .scroll-x').evaluate((e) => e.scrollWidth - e.clientWidth)
  assert.ok(cut <= 0, `comps table cut off by ${cut}px at ${width}`)
  await context.close()
}

// the hero: words clear of the header and the scale, the whole scale on screen, also part-way through the zoom
for (const [width, height] of [[320, 568], [360, 560], [375, 553], [390, 664], [390, 844], [768, 1024], [1024, 768], [1366, 650], [1440, 900], [1920, 1080]]) {
  const { page, context } = await open({ width, height })
  await page.locator('.hero-track[data-lit="true"]').waitFor()
  for (const part of [0, 0.15]) {
    await page.evaluate((part) => scrollTo({ top: part * innerHeight, behavior: 'instant' }), part)
    await page.waitForTimeout(900)
    const at = await page.evaluate(() => {
      const box = (s) => document.querySelector(s).getBoundingClientRect()
      // the scale in the picture, as parts of its size: top, bottom of the slab, and how far the pans reach from the middle
      const art = box('.hero-art'), tall = matchMedia('(max-aspect-ratio: 5/8), (max-width: 420px) and (orientation: portrait)').matches
      const high = Math.max(art.height, (art.width * (tall ? 16 : 9)) / (tall ? 9 : 16)), wide = (high * (tall ? 9 : 16)) / (tall ? 16 : 9)
      const [top, foot, reach] = tall ? [0.424, 0.159, 0.345] : [0.504, 0.108, 0.165], middle = art.left + art.width / 2
      return {
        header: box('header a[aria-label]').bottom, title: box('#top h1').top, button: box('#top a[href="#demo"]').bottom,
        finial: art.bottom - high * top, foot: art.bottom - high * foot, left: middle - wide * reach, right: middle + wide * reach,
        scroll: scrollY,
      }
    })
    const where = `at ${width}x${height}, scrolled ${Math.round(at.scroll)}`
    if (!part) {
      assert.ok(at.title >= at.header, `headline under the header ${where}`)
      // short phones in landscape aside, the whole scale is on the first screen
      assert.ok(at.foot <= height, `slab below the fold ${where}`)
    }
    assert.ok(at.button < at.finial - 4, `button ${at.button} reaches the scale ${at.finial} ${where}`)
    assert.ok(at.left >= 0 && at.right <= width, `pans cut off (${at.left} to ${at.right}) ${where}`)
  }
  await context.close()
}
// keyboard reaches the hero button, with a visible ring
{
  const { page, context } = await open({ width: 1440, height: 900 })
  const button = page.locator('#top a[href="#demo"]')
  for (let i = 0; i < 8 && !(await button.evaluate((e) => e === document.activeElement)); i++) await page.keyboard.press('Tab')
  assert.equal(await button.evaluate((e) => e === document.activeElement && getComputedStyle(e).outlineStyle), 'solid', 'focus on the hero button')
  await context.close()
}

// the two objects: each opens its own panel; the button gets focus back
const PANELS = [['value', 'what it’s really worth.', '#demo'], ['sources', 'every number has a source.', '#product']]
const spot = (page, id) => page.locator(`[data-part="spot-${id}"]`)
const panel = (page) => page.locator('dialog.hero-panel[open]')
const focused = (locator) => locator.evaluate((e) => e === document.activeElement)
const closed = async (page, what) => { await page.waitForTimeout(150); assert.equal(await panel(page).count(), 0, what) }

// the live scale: clicks, drags, press, turn, keys, rest; and on a phone a swipe that starts on it scrolls the page
const tilt = (page) => page.evaluate(() => scaleStats.move.tilt)
const middle = async (page, part) => { const b = await page.locator(`[data-part="${part}"]`).boundingBox(); return [b.x + b.width / 2, b.y + b.height / 2] }
{
  const { page, context } = await open({ width: 1440, height: 900 })
  await page.locator('.hero-track[data-live]').waitFor({ timeout: 20000 })
  await page.waitForTimeout(1500)
  for (const back of [false, true]) {
    if (back) { await page.locator('[data-part="turn"]').fill('180'); await page.waitForTimeout(2500) }
    for (const [id, title] of PANELS) {
      const [sx, sy] = await middle(page, `spot-${id}`)
      await page.mouse.move(sx, sy)
      assert.equal(await spot(page, id).locator('span').evaluate((e) => new Promise((r) => setTimeout(() => r(getComputedStyle(e).opacity), 400))), '1', `${id}: label on hover`)
      assert.equal(await page.locator('[data-part="view"]').evaluate((e) => getComputedStyle(e).cursor), 'pointer')
      await page.mouse.down(); await page.mouse.up()
      await panel(page).filter({ hasText: title }).waitFor()
      const b = await panel(page).boundingBox()
      assert.ok(sx < b.x - 22 || sx > b.x + b.width + 22, `${id}: the panel covers the object`)
      await page.screenshot({ path: `shots/desktop-panel-${id}${back ? '-back' : ''}.png` })
      await page.keyboard.press('Escape')
      await closed(page, `${id}: Escape closes`)
      assert.ok(await focused(spot(page, id)), `${id}: focus returns`)
      await page.evaluate(() => document.activeElement.blur())
    }
    if (back) await page.screenshot({ path: 'shots/desktop-hero-back.png' })
  }
  await page.locator('[data-part="turn"]').fill('0')
  await page.waitForTimeout(2500)

  // close button, a click outside, and the panel's link
  for (const [id, , href] of PANELS) {
    await spot(page, id).focus(); await page.keyboard.press('Enter')
    await panel(page).waitFor()
    assert.ok(await panel(page).evaluate((e) => e.contains(document.activeElement)), 'focus moves into the panel')
    await panel(page).getByRole('button', { name: 'close' }).click()
    await closed(page, 'the close button')
    await spot(page, id).press(' ')
    await panel(page).waitFor()
    await page.mouse.click(700, 120)
    await closed(page, 'a click outside')
    await spot(page, id).press('Enter')
    await panel(page).locator('a').click()
    await page.waitForFunction((h) => Math.abs(document.querySelector(h).getBoundingClientRect().top) < 140, href, { timeout: 8000 })
    await closed(page, 'the link closes it')
    await to(page, '#top')
  }

  // a drag from an object, even back to where it began, and a long hold open nothing
  const [ox, oy] = await middle(page, 'spot-sources')
  await page.mouse.move(ox, oy); await page.mouse.down()
  await page.mouse.move(ox + 120, oy + 30, { steps: 6 }); await page.mouse.move(ox, oy, { steps: 6 }); await page.mouse.up()
  await closed(page, 'a drag is not a click')
  await page.waitForTimeout(2500)
  await page.mouse.move(...(await middle(page, 'spot-sources'))); await page.mouse.down(); await page.waitForTimeout(900); await page.mouse.up()
  await closed(page, 'a hold is not a click')

  // one full sweep goes past the back; count the frames drawn while dragging
  await page.locator('[data-part="turn"]').fill('0')
  await page.waitForTimeout(2500)
  await page.mouse.move(100, 700); await page.mouse.down()
  const before = await page.evaluate(() => [scaleStats.frames, performance.now(), scaleStats.move.turn])
  for (let i = 1; i <= 180; i++) { await page.mouse.move(100 + i * 7, 700); await page.waitForTimeout(8) }
  const after = await page.evaluate(() => [scaleStats.frames, performance.now(), scaleStats.move.turn])
  await page.mouse.up()
  console.log('fps while dragging, 1440x900:', Math.round(((after[0] - before[0]) / (after[1] - before[1])) * 1000))
  assert.ok(after[2] - before[2] > 2 * Math.PI, 'turns all the way round')
  await page.waitForTimeout(3000)
  await page.locator('[data-part="turn"]').fill('0')
  await page.waitForTimeout(2500)

  // after a glide the slider starts from where the scale ended up
  await page.mouse.move(100, 700); await page.mouse.down(); await page.mouse.move(200, 700, { steps: 5 }); await page.mouse.up()
  await page.waitForTimeout(3000)
  const rest = await page.evaluate(() => scaleStats.move.turn)
  await page.locator('[data-part="turn"]').focus(); await page.keyboard.press('ArrowRight')
  await page.waitForTimeout(2000)
  const step = (await page.evaluate(() => scaleStats.move.turn)) - rest
  assert.ok(Math.abs(step) < 0.05, `an arrow key after a glide jumps ${step}`)
  await page.locator('[data-part="turn"]').fill('0'); await page.evaluate(() => document.activeElement.blur())
  await page.waitForTimeout(2500)

  const [x, y] = await middle(page, 'pressL')
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.waitForTimeout(1500)
  assert.ok((await tilt(page)) > 0.08, 'holding the amber pan lowers it')
  await page.mouse.move(x + 160, y, { steps: 12 })
  await page.waitForTimeout(900)
  assert.ok((await page.evaluate(() => scaleStats.move.turn)) > 0.15, 'dragging turns it')
  await page.screenshot({ path: 'shots/desktop-hero-held.png' })
  await page.mouse.up()
  await page.locator('[data-part="turn"]').focus()
  const from = await page.evaluate(() => scaleStats.move.turn)
  await page.keyboard.press('Home')
  await page.waitForTimeout(1200)
  assert.ok(Math.abs((await page.evaluate(() => scaleStats.move.turn)) - from) > 0.5, 'keys turn it')
  await page.locator('[data-part="pressR"]').focus()
  await page.keyboard.down(' ')
  await page.waitForTimeout(1200)
  assert.ok((await tilt(page)) < -0.08, 'Space presses the paper pan')
  await page.keyboard.up(' ')
  await page.evaluate(() => document.activeElement.blur())
  await page.mouse.move(5, 5)
  await page.waitForFunction(() => scaleStats.refined && !scaleStats.running, null, { timeout: 25000 })
  await to(page, '#product', 0.5)
  const frames = await page.evaluate(() => scaleStats.frames)
  await page.waitForTimeout(400)
  assert.equal(await page.evaluate(() => scaleStats.frames), frames, 'draws nothing at rest')
  await context.close()
}
{
  const { page, context } = await open({ width: 390, height: 844 }, { isMobile: true, hasTouch: true })
  await page.locator('.hero-track[data-live]').waitFor({ timeout: 20000 })
  await page.waitForTimeout(2500)
  const cdp = await context.newCDPSession(page)
  for (const [id, title] of PANELS) {
    await page.touchscreen.tap(...(await middle(page, `spot-${id}`)))
    await panel(page).filter({ hasText: title }).waitFor()
    const b = await panel(page).boundingBox()
    assert.ok(b.x === 0 && b.width === 390 && Math.abs(b.y + b.height - 844) < 2, 'a bottom sheet on phones')
    await page.screenshot({ path: `shots/mobile-panel-${id}.png` })
    await panel(page).getByRole('button', { name: 'close' }).tap()
    await closed(page, 'closes by touch')
    await page.waitForTimeout(1500)
  }
  await page.evaluate(() => document.activeElement.blur())
  let [x, y] = await middle(page, 'spot-sources')
  const touch = (type, dy = 0, dx = 0) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x: x + dx, y: y - dy }] })
  // a sideways swipe turns the scale without scrolling, and the marks follow
  await touch('touchStart')
  for (let i = 1; i <= 12; i++) { await touch('touchMove', 0, -i * 12); await page.waitForTimeout(16) }
  await touch('touchEnd')
  await page.waitForTimeout(2000)
  assert.ok((await page.evaluate(() => scaleStats.move.turn)) < -0.6, 'a sideways swipe turns it')
  assert.equal(await page.evaluate(() => scrollY), 0)
  await closed(page, 'a swipe opens nothing')
  assert.ok(Math.abs((await middle(page, 'spot-sources'))[0] - x) > 20, 'the mark moves with the paper')
  await page.screenshot({ path: 'shots/mobile-hero-turned.png' })
  await page.locator('[data-part="turn"]').evaluate((e) => { e.value = 0; e.dispatchEvent(new Event('input')) })
  await page.waitForTimeout(2500)
  ;[x, y] = await middle(page, 'pressR')
  await touch('touchStart')
  await page.waitForTimeout(900)
  assert.ok((await tilt(page)) < -0.05, 'a held touch tips it')
  await touch('touchEnd')
  await touch('touchStart')
  for (let i = 1; i <= 15; i++) { await touch('touchMove', i * 20); await page.waitForTimeout(16) }
  await touch('touchEnd')
  await page.waitForTimeout(500)
  assert.ok((await page.evaluate(() => scrollY)) > 150, 'swiping up on the scale scrolls the page')
  await closed(page, 'scrolling opens nothing')
  assert.equal(await page.evaluate(() => scaleStats.move.press), 0, 'scrolling lets go of the pan')
  await context.close()
}

// scrolling breaks the scale into points, and scrolling back makes it whole and usable again
for (const [label, viewport, extra] of [['desktop', { width: 1440, height: 900 }, {}], ['mobile', { width: 390, height: 844 }, { isMobile: true, hasTouch: true }]]) {
  const { page, context } = await open(viewport, extra)
  await page.locator('.hero-track[data-live]').waitFor({ timeout: 20000 })
  await page.waitForFunction(() => scaleStats.refined, null, { timeout: 30000 })
  const at = (part) => page.evaluate((part) => { const t = document.querySelector('.hero-track'); scrollTo({ top: part * (t.offsetHeight - innerHeight), behavior: 'instant' }) }, part)
  const settle = (p) => page.waitForFunction((p) => scaleStats.p === p, p, { timeout: 8000 })
  const length = await page.evaluate(() => (document.querySelector('.hero-track').offsetHeight - innerHeight) / innerHeight)
  assert.ok(length > 4.3 && length < 4.8, `pinned for ${length} screens`)
  const pose = () => page.evaluate(() => [scaleStats.move.turn, scaleStats.move.tilt].map((n) => n.toFixed(4)))
  const before = await pose()
  await page.screenshot({ path: `shots/${label}-burst-000.png` })
  // a panel left open closes as the burst starts
  await spot(page, 'sources').evaluate((e) => e.click())
  await panel(page).waitFor()
  await page.waitForTimeout(400)
  await page.evaluate(() => scrollTo({ top: 40, behavior: 'instant' }))
  await page.waitForFunction(() => scaleStats.p > 0, null, { timeout: 8000 })
  await closed(page, 'the burst closes the panel')
  // by screens scrolled: each picture and each change between, in order, with its own line and no other
  const fps = () => page.evaluate(() => new Promise((r) => { let n = 0; const from = performance.now(); const tick = (t) => { n++; if (t - from < 2000) requestAnimationFrame(tick); else r(Math.round((n / (t - from)) * 1000)) }; requestAnimationFrame(tick) }))
  const go = async (screens) => {
    await page.evaluate((s) => scrollTo({ top: 16 + s * innerHeight, behavior: 'instant' }), screens)
    await page.waitForFunction((s) => Math.abs(scaleStats.p - Math.min(1, s / ((document.querySelector('.hero-track').offsetHeight - innerHeight - 16) / innerHeight))) < 0.003, screens, { timeout: 8000 })
    await page.waitForTimeout(400)
  }
  const captions = () => page.locator('.hero-story h2').evaluateAll((all) => all.map((h) => Math.round(Number(getComputedStyle(h).opacity))))
  const rates = []
  let seen = 0
  for (const [name, screens, stage, lines] of [
    ['burst', 0.6, 0], ['to-peers', 1.35], ['peers', 1.85, 1, [1, 0, 0]], ['to-filing', 2.35], ['filing', 2.85, 2, [0, 1, 0]],
    ['to-value', 3.35], ['value', 3.85, 3, [0, 0, 1]], ['settling', 4.45],
  ]) {
    await go(screens)
    const at = await page.evaluate(() => scaleStats.stage)
    assert.ok(at > seen || (screens < 1 && at === 0), `${name}: the pictures come in order`)
    seen = at
    if (stage !== undefined) assert.equal(at, stage, `${name}: holds still`)
    if (lines) assert.deepEqual(await captions(), lines, `${name}: its own line`)
    await page.screenshot({ path: `shots/${label}-story-${name}.png` })
    rates.push(`${name} ${await fps()}`)
    if (name === 'burst') {
      assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector('.hero-words')).visibility), 'hidden', 'the words are gone')
      assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector('.hero canvas[data-part="view"]')).pointerEvents), 'none')
      await page.mouse.click(viewport.width * 0.5, viewport.height * 0.75)
      await closed(page, 'no clicks on a scale in pieces')
    }
  }
  console.log(`fps, ${label}: ${rates.join(', ')}`)
  await at(0)
  await settle(0)
  assert.equal((await pose())[0], before[0], 'the same scale comes back')
  await page.waitForFunction(() => Math.abs(scaleStats.move.tilt) < 0.005, null, { timeout: 15000 })   // it swings back to level
  assert.equal(await page.evaluate(() => document.querySelector('.hero-track').hasAttribute('data-broken')), false)
  for (const [id, title] of PANELS) {
    await spot(page, id).focus()
    await page.keyboard.press('Enter')
    await panel(page).filter({ hasText: title }).waitFor()
    await page.keyboard.press('Escape')
    await closed(page, `${id}: works after the burst`)
  }
  const turned = await page.evaluate(() => scaleStats.move.turn)
  if (label === 'desktop') {
    await page.mouse.move(100, 700); await page.mouse.down(); await page.mouse.move(300, 700, { steps: 8 }); await page.mouse.up()
    await page.waitForTimeout(800)
    assert.ok(Math.abs((await page.evaluate(() => scaleStats.move.turn)) - turned) > 0.3, 'turns again')
  }
  // "why it matters" lands on the first picture
  await page.getByRole('button', { name: 'Open menu' }).click()
  await page.getByRole('dialog').getByRole('link', { name: 'why it matters' }).click()
  await page.waitForFunction(() => scaleStats.stage === 1, null, { timeout: 10000 })
  await at(0)
  await settle(0)
  // the logo goes back to the top from mid-burst
  await at(0.5)
  await page.waitForTimeout(600)
  await page.locator('header a[aria-label]').click()
  await page.waitForFunction(() => scrollY < 2 && scaleStats.p === 0, null, { timeout: 8000 })
  // idle speed, then nothing is drawn once the opening is off screen
  await page.waitForFunction(() => scaleStats.refined, null, { timeout: 30000 })
  const rate = await page.evaluate(() => new Promise((r) => { let n = 0; const from = performance.now(); const tick = (t) => { n++; if (t - from < 2000) requestAnimationFrame(tick); else r(Math.round((n / (t - from)) * 1000)) }; requestAnimationFrame(tick) }))
  console.log(`fps at rest, ${label}: ${rate}`)
  await to(page, '#product', 0.5)
  assert.equal(await page.evaluate(() => scaleStats.looping), false, 'all drawing stops off screen')
  await context.close()
}

// a 3D file that never arrives leaves no empty scroll
for (const file of [/\/assets\/scale-[^/]*\.js$/, /scale\.glb$/]) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await context.newPage()
  let aborted = 0
  await page.route(file, (route) => { aborted++; return route.abort() })
  await page.goto(URL)
  await page.waitForFunction(() => !document.querySelector('.hero-track[data-pin]'), null, { timeout: 20000 })
  assert.ok(aborted > 0, `${file} was asked for`)
  assert.equal(await page.evaluate(() => document.querySelector('.hero-track').offsetHeight - document.querySelector('.hero').offsetHeight), 0, `${file}: no extra scroll`)
  await context.close()
}

// no horizontal page scroll
for (const width of [320, 390, 768, 1024, 1366, 1440, 1920]) {
  const { page, context } = await open({ width, height: width === 1366 ? 650 : 800 })
  const wide = await page.evaluate(() => {
    const max = document.documentElement.clientWidth
    return document.documentElement.scrollWidth - max
  })
  assert.ok(wide <= 0, `horizontal overflow of ${wide}px at ${width}`)
  await context.close()
}

// headlines: two lines at most on desktop
for (const width of [1024, 1440, 1920]) {
  const { page, context } = await open({ width, height: 900 })
  const tall = await page.$$eval('h1, h2', (els) =>
    els.map((e) => [e.textContent, Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight))]).filter(([, n]) => n > 2),
  )
  assert.deepEqual(tall, [], `headlines over two lines at ${width}`)
  await context.close()
}

// interactions, desktop
{
  const { page, context } = await open({ width: 1440, height: 900 })
  const dialog = page.locator('dialog[open]')

  // live scene renders, then pauses off screen
  const scene = page.locator('[data-scene="deals"]')
  await to(page, '#deals')
  await page.locator('[data-scene="deals"][data-live="true"]').waitFor({ timeout: 20000 })
  assert.equal(await scene.getAttribute('data-active'), 'true')
  await to(page, '#demo')
  assert.equal(await scene.getAttribute('data-active'), 'false', 'scene pauses off screen')

  // menu by keyboard: open, escape, focus returns
  await to(page, '#top')
  const menu = page.getByRole('button', { name: 'Open menu' })
  await menu.focus()
  await page.keyboard.press('Enter')
  await dialog.waitFor()
  await page.screenshot({ path: 'shots/desktop-menu.png' })
  await page.keyboard.press('Escape')
  await dialog.waitFor({ state: 'detached' }).catch(() => {})
  assert.equal(await dialog.count(), 0)
  assert.equal(await menu.evaluate((e) => e === document.activeElement), true, 'focus returns to menu button')
  for (const name of ['why it matters', 'the comps page', 'precedent deals', 'questions', 'try the demo']) {
    await menu.click()
    await dialog.getByRole('link', { name }).click()
    assert.equal(await dialog.count(), 0, `menu closes after ${name}`)
  }

  // every "try the demo" link reaches the demo
  await to(page, '#top') // the hero's own button is hidden while the dust is up
  const links = page.locator('a[href="#demo"]:visible')
  const count = await links.count()
  assert.ok(count >= 3)
  for (let i = 0; i < count; i++) {
    await to(page, '#top')
    await links.nth(i).evaluate((e) => e.click())
    await page.waitForFunction(() => Math.abs(document.querySelector('#demo').getBoundingClientRect().top - 112) < 40, null, { timeout: 8000 })
  }

  // product: every peer updates the note and the source
  await to(page, '.screens', -0.1)
  for (const name of ['Orrery Dynamics', 'Pellucid Arc']) {
    await page.locator('.screen-l').getByRole('button', { name }).click()
    await page.locator('.screen-r blockquote').filter({ hasText: name }).waitFor()
  }
  await page.getByRole('button', { name: 'open this source' }).click()
  await dialog.filter({ hasText: 'Pellucid Arc' }).waitFor()
  await dialog.getByRole('button', { name: 'close' }).click()

  // every deal multiple opens a passage whose working ends in the same figure
  const cells = page.locator('#deals .src-btn')
  assert.equal(await cells.count(), 12)
  assert.equal((await cells.allInnerTexts()).filter((t) => t === 'NM').length, 2)
  for (let i = 0; i < 12; i++) {
    const shown = await cells.nth(i).innerText()
    await cells.nth(i).focus()
    await page.keyboard.press('Enter')
    await dialog.waitFor()
    const text = await dialog.innerText()
    if (shown === 'NM') assert.match(text, /is NM \(not meaningful\): (net income is −\$19m|EBITDA is −\$8m)/, `deal source ${i} says why`)
    else assert.ok(text.includes(`= ${shown}`), `deal source ${i} shows ${shown}`)
    if (i === 0) await page.screenshot({ path: 'shots/desktop-source.png' })
    await page.keyboard.press('Escape')
    assert.equal(await cells.nth(i).evaluate((e) => e === document.activeElement), true, 'focus returns to cell')
  }

  // demo: harmonic is default; each average changes value and range
  await to(page, '#demo')
  assert.equal(await page.getByRole('radio', { name: 'harmonic mean' }).isChecked(), true)
  for (const metric of ['EV/EBITDA', 'EV/Revenue', 'P/E']) {
    await page.getByText(metric, { exact: true }).first().locator('visible=true').count()
    await page.locator('#demo label', { hasText: metric }).click()
    const seen = []
    for (const kind of ['harmonic mean', 'median', 'mean']) {
      await page.locator('#demo label').filter({ hasText: new RegExp(`^${kind}$`) }).click()
      // the line shows only when the average is outside the range, and names the sample outlier
      const note = page.getByTestId('outside')
      if (kind === 'mean' && metric !== 'EV/Revenue') assert.match(await note.innerText(), /Pellucid Arc, pulls the mean above the range/)
      else assert.equal(await note.count(), 0, `${metric} ${kind}: no line inside the range`)
      seen.push([await page.getByTestId('value').innerText(), await page.getByTestId('range').innerText(), await page.getByTestId('sensitivity').innerText()])
    }
    console.log(metric, seen.map(([v, r]) => `${v} [${r.split(',')[0]}]`).join(' | '))
    assert.equal(new Set(seen.map((s) => s[0])).size, 3)
    assert.equal(new Set(seen.map((s) => s[1])).size, 1, 'range does not depend on the average')
    assert.equal(new Set(seen.map((s) => s[2])).size, 3)
  }
  // radios by keyboard
  await page.getByRole('radio', { name: 'harmonic mean' }).focus()
  await page.keyboard.press('Space')
  await page.keyboard.press('ArrowRight')
  assert.equal(await page.getByRole('radio', { name: 'median' }).isChecked(), true)
  const peerCells = page.locator('#demo ul .src-btn')
  assert.equal(await peerCells.count(), 10)
  for (let i = 0; i < 10; i++) {
    const shown = await peerCells.nth(i).innerText()
    await peerCells.nth(i).click()
    assert.ok((await dialog.innerText()).includes(`= ${shown}`), `peer source ${i} shows ${shown}`)
    await dialog.getByRole('button', { name: 'close' }).click()
  }

  // FAQ by mouse and keyboard
  const questions = page.locator('#faq summary')
  for (let i = 0; i < (await questions.count()); i++) {
    await questions.nth(i).click()
    assert.equal(await page.locator('#faq details').nth(i).getAttribute('open'), '')
    await questions.nth(i).focus()
    await page.keyboard.press('Enter')
    assert.equal(await page.locator('#faq details').nth(i).getAttribute('open'), null)
  }
  await context.close()
}

// reduced motion and no WebGL: stills, no three.js, fully visible text
for (const [mode, extra, breakGl, width, height] of [['reduced', { reducedMotion: 'reduce' }, false], ['nowebgl', {}, true]].flatMap((m) => [[...m, 1440, 900], [...m, 390, 844]])) {
  const label = width > 640 ? mode : `${mode}-mobile`
  const context = await browser.newContext({ viewport: { width, height }, ...extra })
  if (breakGl) {
    await context.addInitScript(() => {
      const get = HTMLCanvasElement.prototype.getContext
      HTMLCanvasElement.prototype.getContext = function (type, ...rest) {
        return type.startsWith('webgl') ? null : get.call(this, type, ...rest)
      }
    })
  }
  const page = await context.newPage()
  page.on('pageerror', (e) => problems.push(e.message))
  const requests = []
  page.on('request', (r) => requests.push(r.url()))
  await page.goto(URL)
  await to(page, '#top')
  await page.screenshot({ path: `shots/${label}-hero.png` })
  await to(page, '#story')
  await page.screenshot({ path: `shots/${label}-story.png` })
  await to(page, '#deals')
  await page.screenshot({ path: `shots/${label}-deals.png` })
  assert.equal(await page.locator('[data-scene] canvas, .hero-track[data-live]').count(), 0, `${label}: nothing live`)
  for (const name of ['deals']) {
    const [src, loaded] = await page.locator(`[data-scene="${name}"] img`).evaluate((i) => [i.currentSrc, i.complete && i.naturalWidth > 0])
    assert.ok(loaded && src.endsWith(`/${name}${width > height ? '' : '-tall'}.jpg`), `${label}: ${name} still is ${src}`)
  }
  assert.equal(requests.filter((u) => /Stage-|Deals-|scale.*glb/.test(u)).length, 0, `${label}: no scene chunks`)
  // no 3D, no pinned stretch: the page scrolls as normal
  assert.equal(await page.evaluate(() => document.querySelector('.hero-track').offsetHeight - document.querySelector('.hero').offsetHeight), 0, `${label}: no extra scroll`)
  await to(page, '#top', 0.7)
  // the story is three still pictures with their lines
  assert.deepEqual(await page.locator('#story h2').allTextContents(), ['find the companies like it.', 'see where every number comes from.', 'know what it’s really worth.'])
  const inked = await page.locator('#story canvas').evaluateAll((all) => all.map((c) => c.getContext('2d').getImageData(0, 0, c.width, c.height).data.filter((v, i) => i % 4 === 3 && v > 0).length))
  assert.ok(inked.length === 3 && inked.every((n) => n > 5000), `${label}: still pictures drawn ${inked}`)
  await page.locator('#story').screenshot({ path: `shots/${label}-story-still.png` })
  const faded = await page.evaluate(() => getComputedStyle(document.querySelector('.hero-still')).opacity)
  if (mode === 'reduced') assert.equal(faded, '0', `${label}: the scale fades into the empty hall`)
  else assert.equal(faded, '1', `${label}: the still stays`)
  await page.screenshot({ path: `shots/${label}-scrolled.png` })
  // without the 3D, the two buttons still work over the still picture
  await to(page, '#top')
  for (const [id, title] of PANELS) {
    await spot(page, id).click()
    await panel(page).filter({ hasText: title }).waitFor()
    await page.screenshot({ path: `shots/${label}-panel-${id}.png` })
    await page.keyboard.press('Escape')
    await closed(page, `${label}: Escape closes`)
    assert.ok(await focused(spot(page, id)), `${label}: focus returns`)
  }
  await page.evaluate(() => document.activeElement.blur())
  if (mode === 'reduced') {
    // a still picture: nothing animating, no controls, and no zoom on scroll
    await to(page, '#top', 0.3)
    const moving = await page.evaluate(() => [document.getAnimations().length, getComputedStyle(document.querySelector('.hero-art')).transform, document.querySelector('[data-part="controls"]').hidden])
    assert.deepEqual(moving, [0, 'none', true], `${label}: hero holds still`)
  }
  await context.close()
}

await browser.close()
assert.deepEqual(problems, [], 'console errors')
console.log('ALL CHECKS PASSED')
