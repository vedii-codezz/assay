/** What every tool page is made of: the opening with its view of the scale, the problem, three steps beside app pictures,
    one real example, what it can't do yet and the way on. Each page file only says its own words and figures. */
import { useRef, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { useGSAP } from '@gsap/react'
import { Footer, Header, PAGES } from '../site.tsx'
import '../index.css'
import '../hero.css'
import './pages.css'
import { ScaleView, type View } from './ScaleView.tsx'

gsap.registerPlugin(ScrollTrigger, useGSAP)

// what each page is about, said on the page before it
const ABOUT: Record<string, string> = {
  '/valuation': 'What the peers’ figures imply your company is worth.',
  '/peer-finder': 'Finding the companies to compare against.',
  '/precedent-deals': 'What buyers paid in twenty announced acquisitions.',
  '/source-trail': 'Where each figure came from.',
}

/** size: what the picture is shown at, wide screens then phones, so the page does not jump as it loads. */
export type Step = { title: string; text: string; alt: string; note?: string; size: number[][] }

type Props = {
  /** the page's name in addresses and file names */
  slug: string
  view: View
  alt: string
  headline: string
  lede: string
  problem: [string, string]
  steps: Step[]
  limits: string[]
  children: ReactNode
}

function ToolPage({ slug, view, alt, headline, lede, problem, steps, limits, children }: Props) {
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
  // the pages in the menu's order, going round from this one
  const at = PAGES.findIndex(([href]) => href === `/${slug}`)
  const [next, ...others] = [...PAGES.slice(at + 1), ...PAGES.slice(0, at)]
  return (
    <>
      <Header home="/" />
      <main className="page" ref={ref}>
        <section className="opening">
          <ScaleView view={view} still={slug} alt={alt} />
          <div className="opening-words">
            <h1>{headline}</h1>
            <p className="lede">{lede}</p>
          </div>
        </section>

        <section className="page-section text-center">
          <h2 className="page-title mx-auto max-w-[11em]">{problem[0]}</h2>
          <p className="lede">{problem[1]}</p>
        </section>

        <section className="page-section" aria-labelledby="how">
          <h2 id="how" className="page-title text-center">how it works.</h2>
          <ol>
            {steps.map((step, i) => (
              <li key={step.title} className="page-step mt-24 grid items-center gap-8 lg:grid-cols-[1fr_1.7fr] lg:gap-16">
                <div className="text-center lg:text-left">
                  <p className="sample">Step {i + 1}</p>
                  <h3 className="mt-4 font-serif text-4xl text-ivory sm:text-5xl">{step.title}</h3>
                  <p className="mt-4 leading-relaxed text-soft">{step.text}</p>
                  {step.note && <p className="mt-3 text-sm text-soft">{step.note}</p>}
                </div>
                <picture>
                  <source media="(max-width: 639px)" srcSet={`/pages/${slug}-step${i + 1}-tall.webp`} width={step.size[1][0]} height={step.size[1][1]} />
                  <img className="page-shot" src={`/pages/${slug}-step${i + 1}-wide.webp`} alt={step.alt} width={step.size[0][0]} height={step.size[0][1]} loading="lazy" />
                </picture>
              </li>
            ))}
          </ol>
        </section>

        {children}

        <section className="page-section !max-w-2xl" aria-labelledby="limits">
          <h2 id="limits" className="page-title mb-12 text-center">what it can’t do yet.</h2>
          <ul>
            {limits.map((limit) => (
              <li key={limit} className="border-t border-line py-5 leading-relaxed text-soft last:border-b">{limit}</li>
            ))}
          </ul>
        </section>

        <section className="page-section flex min-h-[70svh] flex-col items-center justify-center text-center">
          {next && (
            <>
              <h2 className="page-title">
                <a href={next[0]} className="underline decoration-[#555] decoration-1 underline-offset-8 hover:text-amber">next: {next[1]}.</a>
              </h2>
              <p className="lede">{ABOUT[next[0]]}</p>
            </>
          )}
          {others.length > 0 && (
            <nav aria-label="Other tools" className="mt-6 flex flex-wrap justify-center gap-x-4">
              {others.map(([href, label]) => (
                <a key={href} href={href} className="inline-flex min-h-11 items-center px-2 font-serif text-2xl text-ivory hover:text-amber">{label}</a>
              ))}
            </nav>
          )}
          <a href="https://github.com/vedii-codezz/assay" className="box-btn mt-10 !px-10">see the code on github</a>
          <p className="lede">The app isn’t online yet. ASSAY is not investment advice.</p>
        </section>
      </main>
      <Footer />
    </>
  )
}

export function mount(page: Props) {
  createRoot(document.getElementById('root')!).render(<ToolPage {...page} />)
  document.fonts.ready.then(() => ScrollTrigger.refresh())
}
