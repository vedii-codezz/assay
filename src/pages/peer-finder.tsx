import { mount, type Step } from './ToolPage.tsx'

const STEPS: Step[] = [
  {
    title: 'start from a company.',
    text: 'Pick a US public company, and its 10-K describes it. Or type a description of your own. You can narrow the search by industry and state.',
    alt: 'The new screen form: start from a company or a typed description, with Toast chosen and filters for industry and state',
    size: [[640, 716], [350, 824]],
  },
  {
    title: 'read the ranked list.',
    text: 'Companies are ranked by how close the words in their 10-K business description are to yours, together with their industry code. Ordinary code does it: no AI.',
    alt: 'The ranked list for Toast: each company with the terms it shares and its industry',
    size: [[640, 450], [350, 666]],
  },
  {
    title: 'see why, then choose.',
    text: 'Each company opens the passages from both 10-Ks that share its words, with a link to each filing. You decide who is in.',
    alt: 'The Why this peer panel: the shared terms and a quoted passage from each company’s 10-K',
    size: [[640, 588], [350, 748]],
  },
]

mount({
  slug: 'peer-finder',
  view: { shot: 'weights', side: [0.55, 0.9, 0.18, 0.8] },
  alt: 'Three blank brass weights on one pan of a balance scale',
  headline: 'who is it like?',
  lede: 'Rank US public companies by how close their 10-K business description is to yours.',
  problem: ['the peers decide the answer.', 'Add or drop one company and the value moves. An industry code alone is a blunt way to choose them.'],
  steps: STEPS,
  limits: [
    'It covers only the companies you have downloaded: 866 with the setup steps, mostly a sample of US ones.',
    'It reads 10-K filers only, so a company that files none is never found.',
    'It does not use a company’s size or stage, and there is no size filter yet.',
    'The score was still falling as more companies were added to the test. Against every SEC filer it would likely be lower; how much was not measured.',
    'The test’s answer key was picked out of the filings by an AI, which saw every peer list. No outside person has checked it.',
    'The app has not been tested in Safari or Firefox.',
  ],
  children: (
    <section className="page-section text-center" aria-labelledby="example">
      <p className="sample">A real test of the ranking</p>
      <h2 id="example" className="mt-6 text-[clamp(5rem,18vw,13rem)] !text-amber">63.9%</h2>
      <p className="mt-4 font-serif text-3xl text-ivory sm:text-4xl">against 29.8% for industry codes alone</p>
      <p className="lede">
        On 17 test companies it had not been scored on, this is the share of the bankers’ matched peers that Peer Finder put in its top 20. It is an average: 6 of the 17 scored below 50%.
      </p>
      <p className="lede">
        “Matched” means the peers that could be tied to an SEC filer with a usable 10-K. The bankers’ lists come from merger proxies, where their advisers name comparable companies.
      </p>
      <p className="lede">
        <a href="https://github.com/vedii-codezz/assay/blob/main/docs/research/peer-finder-results.md" className="inline-flex min-h-11 items-center underline underline-offset-4 hover:text-amber">Read the full results on GitHub</a>
      </p>
    </section>
  ),
})
