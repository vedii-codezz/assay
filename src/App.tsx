import { useEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { useGSAP } from '@gsap/react'
import Scene from './Scene.tsx'
import { Demo } from './Demo.tsx'
import { Opening } from './opening/Opening.tsx'
import { FilingPassage, Logo, Modal, SourceProvider, companySource, dealSource, useSource } from './ui.tsx'
import { deals, peers, subject } from './sampleData.ts'
import { METRICS, companyEv, companyMultiple, dealEv, dealMultiple, multipleText, usd, usdm, valuation, x } from './valuation.ts'

gsap.registerPlugin(ScrollTrigger, useGSAP)

const SECTIONS = [
  ['#story', 'why it matters'],
  ['#product', 'the comps page'],
  ['#deals', 'precedent deals'],
  ['#faq', 'questions'],
]

function Header() {
  const [open, setOpen] = useState(false)
  const [onPaper, setOnPaper] = useState(false)
  const [clear, setClear] = useState(false)
  useEffect(() => {
    const check = () => {
      const why = document.getElementById('why')!.getBoundingClientRect()
      // the moving opening turns to paper before the section arrives; the still one does not
      const fade = document.querySelector('[data-fade]')
      setOnPaper(why.top < (fade ? innerHeight * 1.25 : 60) && why.bottom > 60)
      // no header shade while the page is between black and paper: either colour would show as a band
      setClear(!!fade && why.top > 60 && why.top < innerHeight * 1.45)
    }
    check()
    addEventListener('scroll', check, { passive: true })
    return () => removeEventListener('scroll', check)
  }, [])
  return (
    <header
      data-paper={onPaper}
      className={`pointer-events-none fixed inset-x-0 top-0 z-30 flex items-center justify-between gap-3 bg-gradient-to-b from-60% via-75% to-transparent px-3 pt-4 pb-8 sm:px-10 sm:pt-7 ${
        onPaper ? 'from-paper via-paper/90 text-black [&_:focus-visible]:outline-black' : 'from-black via-black/90'
      } ${clear ? '!bg-none' : ''}`}
    >
      <a href="#top" className="pointer-events-auto flex min-h-11 items-center" aria-label="ASSAY, back to top">
        <Logo />
      </a>
      <div className={`pointer-events-auto flex border backdrop-blur-sm ${onPaper ? 'border-[#777] bg-white/50' : 'border-[#444] bg-black/60'}`}>
        <a href="#demo" className="hidden min-h-14 items-center border-r border-inherit px-3 text-sm whitespace-nowrap hover:underline min-[360px]:flex sm:px-7">
          try the demo
        </a>
        <button className="grid h-14 w-14 place-content-center gap-1.5" aria-label="Open menu" aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(true)}>
          <span className="block h-px w-5 bg-current" />
          <span className="block h-px w-5 bg-current" />
        </button>
      </div>
      <div className="pointer-events-auto contents text-white">
        <Modal open={open} onClose={() => setOpen(false)} label="Menu">
          <nav className="p-6 sm:p-8">
            <div className="flex items-center justify-between">
              <Logo />
              <button className="box-btn !min-h-11 !px-4" onClick={() => setOpen(false)}>
                close
              </button>
            </div>
            <ul className="mt-6">
              {[...SECTIONS, ['#demo', 'try the demo']].map(([href, label]) => (
                <li key={label} className="border-t border-line">
                  <a href={href} className="flex min-h-14 items-center font-serif text-3xl hover:text-amber" onClick={() => setOpen(false)}>
                    {label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        </Modal>
      </div>
    </header>
  )
}

const STORY =
  "a valuation is only as good as its comparables. ASSAY finds the right peers, shows why they fit, and traces every number back to the filing."

function Story() {
  const ref = useRef<HTMLElement>(null)
  useGSAP(
    () => {
      gsap.matchMedia().add('(prefers-reduced-motion: no-preference)', () => {
        gsap.fromTo(
          '.word',
          { color: '#333333' },
          { color: '#ffffff', stagger: 0.1, ease: 'none', scrollTrigger: { trigger: 'p', start: 'top 75%', end: 'bottom 45%', scrub: 0.6 } },
        )
      })
    },
    { scope: ref },
  )
  return (
    <section id="story" ref={ref} className="flex min-h-svh items-center justify-center px-6 py-32">
      <p className="max-w-4xl font-serif text-[clamp(2.5rem,6vw,5.5rem)] leading-[1.22] tracking-[-0.015em]">
        {STORY.split(' ').map((w, i) => (
          <span key={i}>
            <span className="word">{w}</span>{' '}
          </span>
        ))}
      </p>
    </section>
  )
}

const panel = 'screen flex min-w-0 flex-col border border-[#333] bg-gradient-to-b from-[#121212] to-[#060606] p-5 text-left'

function Product() {
  const ref = useRef<HTMLElement>(null)
  const open = useSource()
  const [focus, setFocus] = useState(2)
  const peer = peers[focus]
  useGSAP(
    () => {
      gsap.matchMedia().add('(prefers-reduced-motion: no-preference) and (min-width: 1280px)', () => {
        const at = { trigger: '.screens', start: 'top 90%', end: 'top 25%', scrub: 0.8 }
        gsap.fromTo('.screen-l', { rotationY: 34, y: 60 }, { rotationY: 17, y: 0, scrollTrigger: at })
        gsap.fromTo('.screen-c', { rotationX: 16, y: 90 }, { rotationX: 0, y: 0, scrollTrigger: at })
        gsap.fromTo('.screen-r', { rotationY: -34, y: 60 }, { rotationY: -17, y: 0, scrollTrigger: at })
      })
    },
    { scope: ref },
  )
  return (
    <section id="product" ref={ref} className="px-4 py-36 text-center sm:px-10">
      <h2 className="display mx-auto">
        <span className="block">the whole comps page.</span> <span className="block">already checked.</span>
      </h2>
      <p className="lede">The peers, the table and the filing sit side by side. Choose a company to see why it is there.</p>
      <p className="sample mt-8">Sample data</p>
      <div className="screens mx-auto mt-10 grid grid-cols-1 max-w-7xl items-start gap-5 xl:grid-cols-[1fr_1.35fr_1fr] xl:[perspective:1600px]">
        <article className={`${panel} screen-l xl:[transform:rotateY(17deg)]`}>
          <h3 className="sample">Peer list</h3>
          <ul className="mt-3">
            {peers.map((p, i) => (
              <li key={p.name} className="border-b border-line">
                <button
                  className={`flex min-h-11 w-full items-center justify-between text-left text-sm ${i === focus ? 'text-amber' : 'text-neutral-300'}`}
                  aria-pressed={i === focus}
                  onClick={() => setFocus(i)}
                >
                  {p.name}
                  <span aria-hidden="true">{i === focus ? '●' : '○'}</span>
                </button>
              </li>
            ))}
          </ul>
          <div className="pt-4" aria-live="polite">
            <p className="sample">Why this peer</p>
            <p className="mt-2 text-sm leading-relaxed text-soft">{peer.why}</p>
          </div>
        </article>

        <article className={`${panel} screen-c`}>
          <h3 className="sample">Comps table</h3>
          <div className="scroll-x mt-3" tabIndex={0} role="region" aria-label="Comps table">
            {/* narrower padding where the three panels squeeze this one, so its right edge is not cut off */}
            <table className="sheet fit !text-xs xl:max-[1365px]:[&_td]:!px-2 xl:max-[1365px]:[&_th]:!px-2">
              <thead>
                <tr>
                  <th scope="col">Company</th>
                  <th scope="col" className="max-sm:hidden">EV $m</th>
                  {METRICS.map((m) => (
                    <th key={m.id} scope="col">{m.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {peers.map((p, i) => (
                  <tr key={p.name} className={i === focus ? 'bg-amber/10' : ''}>
                    <th scope="row" className="!text-neutral-200">{p.name.split(' ')[0]}</th>
                    <td className="max-sm:hidden">{Math.round(companyEv(p)).toLocaleString('en-US')}</td>
                    {METRICS.map((m) => (
                      <td key={m.id}>{x(companyMultiple(p, m.id))}</td>
                    ))}
                  </tr>
                ))}
                <tr>
                  <th scope="row" className="!text-amber">Harmonic mean</th>
                  <td className="max-sm:hidden" />
                  {METRICS.map((m) => (
                    <td key={m.id} className="text-amber">{x(valuation(peers, subject, m.id, 'harmonic').multiple)}</td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
          <p className="pt-4 text-sm leading-relaxed text-soft">
            On EV/EBITDA, {subject.name} is implied at {usdm(valuation(peers, subject, 'evEbitda', 'harmonic').ev)}, or{' '}
            {usd(valuation(peers, subject, 'evEbitda', 'harmonic').perShare)} a share.
          </p>
        </article>

        <article className={`${panel} screen-r xl:[transform:rotateY(-17deg)]`}>
          <h3 className="sample mb-3">Source filing</h3>
          <div className="mb-4 [&_blockquote]:!text-base" role="region" aria-label={`Source passage for ${peer.name}`}>
            <FilingPassage source={companySource(peer, 'evEbitda')} />
          </div>
          <button className="box-btn !min-h-11 w-full" onClick={() => open(companySource(peer, 'evEbitda'))}>
            open this source
          </button>
        </article>
      </div>
    </section>
  )
}

function Deals() {
  const open = useSource()
  return (
    <section id="deals">
      <div className="relative flex min-h-svh items-center justify-center overflow-hidden px-5 text-center">
        <Scene name="deals" />
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_65%_40%_at_50%_50%,rgb(0_0_0/0.82),rgb(0_0_0/0.1)_80%),linear-gradient(to_bottom,#000,transparent_18%,transparent_80%,#000)]" />
        <div className="relative isolate">
          {/* dims the filing cards behind the words, at any width */}
          <div aria-hidden="true" className="pointer-events-none absolute -inset-x-12 -inset-y-10 -z-10 bg-black/95 blur-2xl" />
          <h2 className="display mx-auto max-w-[8em]">every deal leaves a trail.</h2>
          <p className="lede !text-neutral-200">Past M&amp;A deals, read from the filings. Each multiple opens the passage it came from.</p>
        </div>
      </div>
      <div className="mx-auto max-w-5xl px-4 pb-36">
        <p className="sample mb-4">Sample data · select a multiple to read its source</p>
        <div className="scroll-x" tabIndex={0} role="region" aria-label="Precedent deals">
          <table className="sheet fit">
            <thead>
              <tr>
                {['Target', 'Acquirer', 'Announced', 'EV', ...METRICS.map((m) => m.label)].map((h) => (
                  <th key={h} scope="col" className={h === 'Acquirer' || h === 'Announced' ? '!text-left max-lg:hidden' : h === 'EV' ? 'max-lg:hidden' : ''}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {deals.map((d) => (
                <tr key={d.target}>
                  <th scope="row" className="!text-white">
                    {d.target}
                    <span className="block text-[0.6875rem] leading-snug text-soft lg:hidden">
                      {d.acquirer} · {d.announced} · EV {usdm(dealEv(d))}
                    </span>
                  </th>
                  <td className="!text-left text-soft max-lg:hidden">{d.acquirer}</td>
                  <td className="!text-left text-soft max-lg:hidden">{d.announced}</td>
                  <td className="max-lg:hidden">{usdm(dealEv(d))}</td>
                  {METRICS.map((m) => (
                    <td key={m.id}>
                      <button className="src-btn" aria-label={`${d.target} ${m.label} ${multipleText(dealMultiple(d, m.id))}, open source`} onClick={() => open(dealSource(d, m.id))}>
                        {multipleText(dealMultiple(d, m.id))}
                      </button>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  )
}

function Excel() {
  const v = valuation(peers, subject, 'evEbitda', 'harmonic')
  const netDebt = subject.debt - subject.cash
  const rows = [
    ['EBITDA', usdm(subject.ebitda), `Operating income ${usdm(subject.operatingIncome)} + D&A ${usdm(subject.da)}, page 3`],
    ['EV/EBITDA, harmonic mean', x(v.multiple, 2), `10-K filings of ${peers.length} sample peers`],
    ['Enterprise value', usdm(v.ev, 1), '= B2 × B3'],
    ['Net debt', usdm(netDebt), 'Sample balance sheet, page 5'],
    ['Equity value', usdm(v.equity, 1), '= B4 − B5'],
    ['Diluted shares', `${subject.shares}m`, 'Sample cap table, page 1'],
    ['Implied value per share', usd(v.perShare), '= B6 ÷ B7'],
  ]
  return (
    <div className="mx-auto max-w-3xl border border-[#333] text-left">
      <div className="flex justify-between gap-3 border-b border-[#333] px-4 py-3">
        <span className="text-sm">tamsin-gauge-comps.xlsx</span>
        <span className="sample">Sample data</span>
      </div>
      <div className="scroll-x" tabIndex={0} role="region" aria-label="Excel export preview">
        <table className="sheet fit">
          <thead>
            <tr>
              <th scope="col">A · Figure</th>
              <th scope="col">B · Value</th>
              <th scope="col" className="!text-left max-sm:hidden">C · Source</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([a, b, c]) => (
              <tr key={a}>
                <th scope="row" className="!text-neutral-200">
                  {a}
                  <span className="block text-[0.6875rem] text-soft sm:hidden">{c}</span>
                </th>
                <td>{b}</td>
                <td className="!text-left text-soft max-sm:hidden">{c}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

const FAQ = [
  ['Is ASSAY ready to use?', 'Not yet. This page is a demo that runs on sample data. Nothing you select is sent anywhere.'],
  ['Are these real companies?', 'No. Every company, deal and filing on this page is fictional.'],
  ['Why is the harmonic mean the default?', 'A single very high multiple pulls it less than it pulls the mean. The median and the mean are one click away, so you can see the difference.'],
  ['How is the range worked out?', 'It applies the first and third quartile peer multiples, the middle half of the peers, so changing the average does not move it. Sensitivity is shown separately: each peer is left out in turn.'],
  ['Which filings will it cover?', 'The plan is US companies and SEC filings first, then India.'],
]

function Closing() {
  return (
    <>
      <section id="export" className="px-4 py-36 text-center">
        <h2 className="mx-auto max-w-[10em] text-[clamp(2.6rem,5.5vw,5rem)]">take it to excel. sources included.</h2>
        <p className="lede mb-14">A preview of the export. Each figure keeps its source. Shown rounded, calculated at full precision.</p>
        <Excel />
      </section>
      <section id="faq" className="mx-auto max-w-2xl px-5 py-24">
        <h2 className="mb-10 text-center text-6xl">questions</h2>
        {FAQ.map(([q, a]) => (
          <details key={q} className="group border-t border-line last:border-b">
            <summary className="flex min-h-16 list-none items-center justify-between gap-4 py-3 [&::-webkit-details-marker]:hidden">
              {q}
              <span aria-hidden="true" className="text-2xl font-light text-soft group-open:rotate-45">+</span>
            </summary>
            <p className="pb-6 text-sm leading-relaxed text-soft">{a}</p>
          </details>
        ))}
      </section>
      <section className="flex min-h-[80svh] flex-col items-center justify-center px-5 text-center">
        <h2 className="display max-w-[8em]">put it to the test.</h2>
        <a href="#demo" className="box-btn mt-12 !px-10">
          try the demo
        </a>
      </section>
      <footer className="flex flex-col items-center justify-between gap-5 border-t border-line px-5 py-10 text-center text-sm text-soft sm:flex-row sm:px-10 sm:text-left">
        <Logo />
        <p>know what it’s really worth.</p>
        <p>All companies and figures are sample data. Not investment advice.</p>
      </footer>
    </>
  )
}

export default function App() {
  return (
    <SourceProvider>
      <Header />
      <main>
        <Opening />
        <Story />
        <Product />
        <Deals />
        <Demo />
        <Closing />
      </main>
    </SourceProvider>
  )
}
