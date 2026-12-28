import { mount, type Step } from './ToolPage.tsx'

const TEN_K = 'https://www.sec.gov/Archives/edgar/data/1512673/000162828026012254/xyz-20251231.htm'
const TEN_Q = 'https://www.sec.gov/Archives/edgar/data/1512673/000162828026069524/xyz-20260930.htm'
// Block’s revenue as the app’s Source Trail shows it on the saved Toast screen: two filings, three figures
const PARTS = [
  ['', 'Year to 31 December 2025', '$24,193.7m', '10-K filed 26 February 2026', '0001628280-26-012254', TEN_K],
  ['plus', 'Nine months to 30 September 2026', '$19,393.9m', '10-Q filed 3 November 2026', '0001628280-26-069524', TEN_Q],
  ['less', 'Nine months to 30 September 2025', '$17,941.2m', 'the same 10-Q', '0001628280-26-069524', TEN_Q],
]

const STEPS: Step[] = [
  {
    title: 'click a figure.',
    text: 'On Valuation and Precedent Deals the underlined figures open a panel beside the table. On Peer Finder, a company opens the passages that matched.',
    note: 'The price column is hidden in this picture.',
    alt: 'Block’s row on the Valuation screen, with its enterprise value and multiples underlined',
    size: [[640, 366], [350, 444]],
  },
  {
    title: 'read the working.',
    text: 'The panel shows the formula, the numbers put into it and the result. A figure that was itself calculated opens in turn.',
    alt: 'The Source Trail panel for revenue: $25,646.4m, worked out as the full year plus this year to date less the year before to date',
    size: [[640, 222], [350, 205]],
  },
  {
    title: 'open the filing.',
    text: 'Each input lists its period, filing, tag and accession number, with a link to the document on the SEC’s site. Ordinary code does every sum.',
    alt: 'The three inputs of the revenue figure, each with its period, filing, accession number and a link to open the filing',
    size: [[640, 684], [350, 604]],
  },
]

mount({
  slug: 'source-trail',
  view: { shot: 'paper', side: [0.54, 0.92, 0.16, 0.86] },
  alt: 'A stack of paper on one pan of a balance scale, seen close up',
  headline: 'where did it come from?',
  lede: 'Click a figure to see how it was worked out and which SEC filings it used.',
  problem: ['a number alone asks for trust.', 'To check it, you need the sum it came from and the filing behind each part of that sum.'],
  steps: STEPS,
  limits: [
    'Company and deal figures link to their filings, but don’t quote the passage yet.',
    'A share price you typed shows as a line of text in the working. It has no filing behind it.',
    'Every EBITDA and net debt figure starts as “needs review”, and there is no way to mark one checked yet.',
    'The app has not been tested in Safari or Firefox.',
  ],
  children: (
    <section className="page-section text-center" aria-labelledby="example">
      <p className="sample">A real example · Block’s revenue, twelve months to 30 September 2026</p>
      <h2 id="example" className="mt-6 text-[clamp(3.6rem,13vw,10rem)] !text-amber">$25,646.4m</h2>
      <p className="lede">Block is one of the peers Toast is valued against. No filing states this figure: it is added up from two filings.</p>
      <ol className="mx-auto mt-12 max-w-2xl text-left">
        {PARTS.map(([sign, period, value, filing, accession, href]) => (
          <li key={period} className="border-t border-line py-5 last:border-b">
            <p className="flex flex-wrap items-baseline justify-between gap-x-4 font-serif text-3xl text-ivory">
              <span><span className="text-soft">{sign}</span> {value}</span>
              <span className="text-xl text-soft">{period}</span>
            </p>
            <a href={href} className="inline-flex min-h-11 items-center break-all underline underline-offset-4 hover:text-amber">
              {filing} · {accession}
            </a>
          </li>
        ))}
      </ol>
    </section>
  ),
})
