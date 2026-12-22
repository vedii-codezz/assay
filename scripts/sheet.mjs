// Contact sheets of shots/ for quick visual review.
import { chromium } from 'playwright-core'
import { readdirSync, readFileSync } from 'node:fs'

const b = await chromium.launch({ channel: 'chrome' })
const p = await b.newPage({ viewport: { width: 1600, height: 100 } })
const all = readdirSync('shots').filter((f) => f.endsWith('.png') && !f.startsWith('sheet'))
const sheet = async (name, files, cols) => {
  const cells = files.map((f) => `<figure style="margin:0"><figcaption>${f}</figcaption><img style="width:100%" src="data:image/png;base64,${readFileSync('shots/' + f).toString('base64')}"></figure>`)
  await p.setContent(`<body style="margin:8px;background:#633;color:#fff;font:14px sans-serif;display:grid;gap:8px;grid-template-columns:repeat(${cols},1fr)">${cells.join('')}</body>`)
  await p.screenshot({ path: `shots/sheet-${name}.png`, fullPage: true })
}
const d = all.filter((f) => f.startsWith('desktop-')).sort()
await sheet('desktop-a', d.slice(0, 6), 2)
await sheet('desktop-b', d.slice(6), 2)
await sheet('mobile', all.filter((f) => f.startsWith('mobile-')).sort(), 6)
await b.close()
