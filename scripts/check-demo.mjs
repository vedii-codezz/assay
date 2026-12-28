// Browser check of /demo with no API. Needs `npm run build` and `npm run preview -- --port 4317` (or APP_URL).
// Fails if anything asks /api for anything. Screenshots go to shots/.
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright-core'

const SITE = process.env.APP_URL ?? 'http://localhost:4317'
mkdirSync('shots', { recursive: true })
const browser = await chromium.launch({ channel: 'chrome' })
let failures = 0
const ok = (name, pass, detail = '') => {
  if (!pass) failures++
  console.log(`${pass ? 'ok  ' : 'FAIL'} ${name}${pass || !detail ? '' : `: ${detail}`}`)
}

for (const [label, viewport] of [['desktop', { width: 1280, height: 800 }], ['phone', { width: 390, height: 844 }]]) {
  const page = await browser.newPage({ viewport, acceptDownloads: true })
  const api = [], bad = [], errors = []
  page.on('request', (r) => new URL(r.url()).pathname.startsWith('/api') && api.push(r.url()))
  page.on('requestfailed', (r) => bad.push(r.url()))
  page.on('response', (r) => r.status() >= 400 && bad.push(`${r.status()} ${r.url()}`))
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()))
  const shot = (name, fullPage = false) => page.screenshot({ path: `shots/demo-${label}-${name}.png`, fullPage })
  const text = () => page.locator('body').innerText()
  const headline = () => page.getByTestId('headline').innerText().then((t) => t.replace(/\s+/g, ' '))
  const wide = () => page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)
  const settles = async (want) => {
    for (let i = 0; i < 50 && !(await headline()).includes(want); i++) await page.waitForTimeout(100)
    return (await headline()).includes(want)
  }

  await page.goto(`${SITE}/demo/`)
  await page.getByTestId('headline').waitFor()
  await page.waitForLoadState('networkidle')
  ok(`${label}: first view`, await settles('$33.25 range $24.44 to $43.66'), await headline())
  const box = await page.getByTestId('headline').boundingBox()
  ok(`${label}: value and range visible without scrolling`, box.y + box.height <= viewport.height)
  ok(`${label}: banner`, (await text()).includes('Demo with saved data. Share prices from 24 December 2026. Not investment advice.'))
  ok(`${label}: no price editing or fetching`, (await page.getByRole('button', { name: /edit|save price|fetch/i }).count()) === 0)
  await shot('1-valuation')
  await shot('2-valuation-full', true)

  const pick = (name) => page.locator('label', { hasText: new RegExp(`^${name}$`) }).click()
  await page.getByRole('checkbox', { name: 'Use Marqeta, Inc. in averages' }).click()
  ok(`${label}: add Marqeta`, await settles('$30.88 range $24.01 to $40.47'), await headline())
  await page.getByRole('checkbox', { name: 'Use Marqeta, Inc. in averages' }).click()
  await pick('EV/EBITDA')
  ok(`${label}: EV/EBITDA`, await settles('$21.93 range $25.64 to $34.90'), await headline())
  await pick('P/E')
  ok(`${label}: P/E`, await settles('$54.67 range $51.52 to $69.46'), await headline())
  await pick('EV/Revenue')
  await pick('Median')
  await page.waitForTimeout(300)
  ok(`${label}: median changes the value`, !(await headline()).includes('$33.25'), await headline())
  await pick('Harmonic mean')
  ok(`${label}: back to the saved figures`, await settles('$33.25'), await headline())

  const download = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Download Excel (saved $33.25 version)' }).click()
  ok(`${label}: Excel downloads`, (await (await download).failure()) === null)

  await page.getByRole('button', { name: /^Value per share at Harmonic mean/ }).click()
  const panel = page.getByRole('dialog', { name: 'Source Trail' })
  ok(`${label}: Source Trail opens`, (await panel.innerText()).includes('How it is worked out') || (await panel.innerText()).toLowerCase().includes('how it is worked out'))
  await shot('3-source-trail')
  await page.keyboard.press('Escape')

  for (const box of await page.getByRole('checkbox').all()) if (await box.isChecked()) await box.click()
  ok(`${label}: no peers in the averages`, await settles('NA range NA to NA'), await headline())
  ok(`${label}: no sideways scroll`, !(await wide()))

  const nav = (name) => page.getByRole('navigation', { name: 'Screens' }).getByRole('link', { name }).click()
  await nav('Peer Finder')
  await page.getByRole('button', { name: 'Include Block, Inc.' }).waitFor()
  ok(`${label}: picks are off`, await page.getByRole('button', { name: 'Include Block, Inc.' }).isDisabled())
  ok(`${label}: no company search`, (await page.getByRole('searchbox').count()) === 0)
  await page.getByRole('button', { name: /^Why this peer: Block/ }).click()
  ok(`${label}: why this peer quotes a filing`, (await page.getByRole('dialog', { name: 'Why this peer' }).locator('blockquote').count()) > 0)
  await page.keyboard.press('Escape')
  await shot('4-peer-finder')

  await nav('Precedent Deals')
  await page.getByTestId('deal').first().waitFor()
  ok(`${label}: 20 deals`, (await page.getByTestId('deal').count()) === 20)
  ok(`${label}: date filters are off`, await page.getByLabel('Announced from').isDisabled())
  ok(`${label}: no sideways scroll on deals`, !(await wide()))
  await shot('5-deals')

  await nav('Home')
  await page.getByText('Valuing Toast').waitFor()
  ok(`${label}: no New screen link`, (await page.getByRole('link', { name: 'New screen' }).count()) === 0)
  await page.goto(`${SITE}/demo/?view=new`)
  ok(`${label}: new screen says why not`, (await text()).includes('New screens need the server'))

  await page.goto(`${SITE}/`)
  const link = page.getByRole('link', { name: 'Try the demo with real data: Toast' })
  ok(`${label}: landing page link`, (await link.getAttribute('href')) === '/demo')

  ok(`${label}: nothing asked /api`, api.length === 0, api.join(' '))
  ok(`${label}: no failed requests`, bad.length === 0, bad.join(' '))
  ok(`${label}: no page errors`, errors.length === 0, errors.join(' | '))
  await page.close()
}
await browser.close()
process.exit(failures ? 1 : 0)
