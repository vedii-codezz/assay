import { useRef } from 'react'
import { createRoot } from 'react-dom/client'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { useGSAP } from '@gsap/react'
import { Footer, Header } from '../site.tsx'
import '../index.css'
import '../hero.css'
import './pages.css'
import { ScaleView } from './ScaleView.tsx'

const VIEW = { shot: 'amber' as const, side: [0.55, 0.85, 0.2, 0.82] }

gsap.registerPlugin(ScrollTrigger, useGSAP)

// checked against the app's API on the saved Toast screen, and the README's "A real example"
const SUMMARY = [
  ['EV/Revenue', '1.82x', '2.57x', '3.45x'],
  ['Enterprise value', '$12,988.3m', '$18,353.2m', '$24,689.4m'],
  ['Equity value', '$14,873.3m', '$20,238.2m', '$26,574.4m'],
  ['Value per share', '$24.44', '$33.25', '$43.66'],
]

const STEPS = [
  {
    title: 'choose the peers.',
    text: 'Peer Finder ranks US public companies by how close their 10-K business description is to yours. You decide which ones to use.',
    note: 'Two of the seven are left out later. The example below says why.',
    size: [[640, 518], [350, 501]],
    alt: 'The Peer Finder: a ranked list of companies, each with an in or out button and the words from its filing that matched',
  },
  {
    title: 'pick a multiple.',
    text: 'Company figures come from SEC filings and you type each share price. Choose EV/EBITDA, EV/Revenue or P/E and how to average it, and leave out any peer that does not belong.',
    alt: 'The Valuation screen: the choice of multiple and average above a table of peers and their multiples',
    note: 'The price column is hidden in this picture.',
    size: [[640, 910], [350, 1117]],
  },
  {
    title: 'read the range.',
    text: 'The middle figure is the harmonic mean unless you pick another average. Low and high are the peers’ lower and upper quartiles. Each figure opens the working behind it.',
    alt: 'The implied value range: $24.44, $33.25 and $43.66 a share, with equity value, enterprise value and warnings',
    size: [[640, 526], [350, 669]],
  },
]

const LIMITS = [
  'It runs on your own computer, for one person, with no login.',
  'There is no price feed. You type each share price.',
  'Every EBITDA and net debt figure starts as “needs review”, and there is no way to mark one checked yet.',
  'Company figures link to their SEC filings, but don’t quote the passage yet.',
  'It covers only the companies you have downloaded: 866 with the setup steps, mostly a sample of US ones.',
  'The Excel file has been checked in LibreOffice, not in Microsoft Excel.',
  'The app has not been tested in Safari or Firefox.',
]

function Page() {
  const ref = useRef<HTMLElement>(null)
  useGSAP(
    () => {
      gsap.matchMedia().add('(prefers-reduced-motion: no-preference)', () => {
        for (const shot of gsap.utils.toArray<HTMLElement>('.page-step picture'))
          gsap.fromTo(shot, { y: 36 }, { y: -36, ease: 'none', scrollTrigger: { trigger: shot, start: 'top bottom', end: 'bottom top', scrub: 0.8 } })
      })
    },
    { scope: ref },
  )
  return (
    <>
      <Header home="/" />
      <main className="page" ref={ref}>
        <section className="opening">
          <ScaleView view={VIEW} still="valuation" alt="The amber pan of a brass balance scale, glowing in the dark" />
          <div className="opening-words">
            <h1>what is it worth?</h1>
            <p className="lede">Value a company against its peers, and see where the numbers come from.</p>
          </div>
        </section>

        <section className="page-section text-center">
          <h2 className="page-title mx-auto max-w-[11em]">one number hides a lot of choices.</h2>
          <p className="lede">Which companies it was compared with, which multiple was used and where each figure came from should be as easy to see as the answer.</p>
        </section>

        <section className="page-section" aria-labelledby="how">
          <h2 id="how" className="page-title text-center">how it works.</h2>
          <ol>
            {STEPS.map((step, i) => (
              <li key={step.title} className="page-step mt-24 grid items-center gap-8 lg:grid-cols-[1fr_1.7fr] lg:gap-16">
                <div className="text-center lg:text-left">
                  <p className="sample">Step {i + 1}</p>
                  <h3 className="mt-4 font-serif text-4xl text-ivory sm:text-5xl">{step.title}</h3>
                  <p className="mt-4 leading-relaxed text-soft">{step.text}</p>
                  {step.note && <p className="mt-3 text-sm text-soft">{step.note}</p>}
                </div>
                <picture>
                  <source media="(max-width: 639px)" srcSet={`/pages/valuation-step${i + 1}-tall.webp`} width={step.size[1][0]} height={step.size[1][1]} />
                  <img className="page-shot" src={`/pages/valuation-step${i + 1}-wide.webp`} alt={step.alt} width={step.size[0][0]} height={step.size[0][1]} loading="lazy" />
                </picture>
              </li>
            ))}
          </ol>
        </section>

        <section className="page-section text-center" aria-labelledby="example">
          <p className="sample">A real example · Toast, on EV/Revenue</p>
          <h2 id="example" className="mt-6 text-[clamp(5rem,18vw,13rem)] !text-amber">$33.25</h2>
          <p className="mt-4 font-serif text-3xl text-ivory sm:text-4xl">range $24.44 to $43.66</p>
          <p className="lede">Share prices were typed in by hand for 24 December 2026.</p>
          <p className="lede">
            Five peers were counted: Flywire, Block, Agilysys, Shift4 and PAR. BILL was left out because it is being bought, so its price follows the offer. Marqeta was
            judged by hand to be the loosest business match before any share prices were entered, although Peer Finder scored it highest of the seven. With it, the value
            would be $30.88 and the range $24.01 to $40.47.
          </p>
          <p className="lede">This is one test, not proof of accuracy. Some figures behind it carry warnings and no person has reviewed them.</p>

          <h3 className="mt-28 font-serif text-4xl text-ivory sm:text-5xl">take it to excel.</h3>
          <p className="lede">The summary from the Excel export. In the file these are live formulas, and a sheet of sources lists what went into them.</p>
          <div className="scroll-x mx-auto mt-10 max-w-3xl text-left" tabIndex={0} role="region" aria-label="Summary from the Excel export">
            <table className="sheet fit">
              <thead>
                <tr>
                  {['Implied value', 'Low (Q1)', 'Harmonic mean', 'High (Q3)'].map((h) => (
                    <th key={h} scope="col">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {SUMMARY.map(([name, low, mid, high]) => (
                  <tr key={name}>
                    <th scope="row" className="!text-neutral-200">{name}</th>
                    <td>{low}</td>
                    <td className="text-amber">{mid}</td>
                    <td>{high}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="page-section !max-w-2xl" aria-labelledby="limits">
          <h2 id="limits" className="page-title mb-12 text-center">what it can’t do yet.</h2>
          <ul>
            {LIMITS.map((limit) => (
              <li key={limit} className="border-t border-line py-5 leading-relaxed text-soft last:border-b">{limit}</li>
            ))}
          </ul>
        </section>

        <section className="page-section flex min-h-[70svh] flex-col items-center justify-center text-center">
          <h2 className="page-title">next: peer finder.</h2>
          <p className="lede">Finding the companies to compare against. Its page isn’t built yet.</p>
          <a href="https://github.com/vedii-codezz/assay" className="box-btn mt-10 !px-10">see the code on github</a>
          <p className="lede">The app isn’t online yet. ASSAY is not investment advice.</p>
        </section>
      </main>
      <Footer />
    </>
  )
}

createRoot(document.getElementById('root')!).render(<Page />)
document.fonts.ready.then(() => ScrollTrigger.refresh())
