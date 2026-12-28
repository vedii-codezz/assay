import { mount, type Step } from './ToolPage.tsx'

// checked against the app's GET /deals, with no date filter
const AVERAGES = [
  ['EV/Revenue', '1.81x', '1.31x to 2.65x', '1.44x', '15 of 20'],
  ['EV/EBITDA', '18.6x', '13.3x to 40.5x', '16.6x', '7 of 20'],
]

const STEPS: Step[] = [
  {
    title: 'read the averages.',
    text: 'EV/Revenue and EV/EBITDA across the deals, each with its median, range, harmonic mean and how many deals it counts. You can narrow them by the date announced.',
    alt: 'Across these deals: the median, range and harmonic mean of EV/Revenue and EV/EBITDA, with the number of deals counted',
    size: [[640, 488], [350, 672]],
  },
  {
    title: 'look down the list.',
    text: 'Each deal shows its target, buyer, date, enterprise value and multiples, newest first. A figure that can’t be worked out says NA or NM, with the reason.',
    alt: 'Two deals from the list, TEGNA and McGrath RentCorp, the second marked as called off and left out of averages',
    size: [[640, 711], [350, 897]],
  },
  {
    title: 'check the source.',
    text: 'The buyer and the date each open a quoted passage from the merger filing. A figure opens its working and links to its filings.',
    alt: 'The Source Trail panel for the date TEGNA’s acquisition was announced: the quoted passage and the filing',
    size: [[640, 326], [350, 337]],
  },
]

mount({
  slug: 'precedent-deals',
  view: { shot: 'beam', side: [0.52, 0.93, 0.14, 0.88] },
  alt: 'A brass balance scale with its beam level, seen from further back with both pans in view',
  headline: 'what did buyers pay?',
  lede: 'Twenty researched acquisitions, each set against the target’s last twelve months.',
  problem: ['a price says little on its own.', 'Set against a year’s revenue or earnings it can be compared, as long as you can see which deals were counted.'],
  steps: STEPS,
  limits: [
    'Every deal is marked “needs review”: no person has checked one.',
    'It is a fixed set of 20 deals. You can read them and filter them by date, not add or change them.',
    'Company and deal figures link to their filings, but don’t quote the passage yet.',
    'Net debt here does not subtract short-term investments or marketable securities, unlike Valuation, so a target that held them has a higher enterprise value and multiples than on Valuation’s basis.',
    'The deals don’t feed the Valuation screen: it values a company against listed peers only.',
    'The app has not been tested in Safari or Firefox.',
  ],
  children: (
    <section className="page-section text-center" aria-labelledby="example">
      <p className="sample">The 20 deals · EV/Revenue, harmonic mean</p>
      <h2 id="example" className="mt-6 text-[clamp(5rem,18vw,13rem)] !text-amber">1.44x</h2>
      <p className="mt-4 font-serif text-3xl text-ivory sm:text-4xl">range 1.31x to 2.65x, from 15 of the 20</p>
      <p className="lede">
        The other five are left out: McGrath RentCorp, whose sale was called off, and four with no figure. EV/EBITDA can be counted for only 7 of the 20, so read it with care.
      </p>
      <div className="scroll-x mx-auto mt-10 max-w-3xl text-left" tabIndex={0} role="region" aria-label="Averages across the deals">
        <table className="sheet fit">
          <thead>
            <tr>
              {['Multiple', 'Median', 'Range (Q1 to Q3)', 'Harmonic mean', 'Deals counted'].map((h) => (
                <th key={h} scope="col">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {AVERAGES.map(([name, ...cells]) => (
              <tr key={name}>
                <th scope="row" className="!text-neutral-200">{name}</th>
                {cells.map((cell, i) => <td key={i}>{cell}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  ),
})
