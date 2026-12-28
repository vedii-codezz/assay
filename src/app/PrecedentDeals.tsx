/** The Precedent Deals screen: the researched deals, read only. It only shows what the API calculated. */
import { useCallback, useState } from 'react'
import { Modal } from '../ui.tsx'
import { api, DEMO, type Deal, type Deals, type Figure, type Metric } from './api.ts'
import { BTN, Flags, SourceTrail, Value, type Item, type Open } from './figures.tsx'
import { Failed, Loading, useLoad } from './parts.tsx'

const FIELD = 'min-h-11 border border-[#444] bg-black px-2 text-sm text-white disabled:opacity-50'
const MULTIPLES = [['ev_revenue', 'EV/Revenue'], ['ev_ebitda', 'EV/EBITDA']] as const
const day = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })

const Filing = ({ href, children }: { href: string; children: string }) => (
  <a className="src-btn inline-flex items-center" href={href} target="_blank" rel="noreferrer">{children}</a>
)

export function PrecedentDeals() {
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const load = useCallback(() => {
    const query = new URLSearchParams()
    if (from) query.set('date_from', from)
    if (to) query.set('date_to', to)
    return api<Deals>(`/deals?${query}`)
  }, [from, to])
  const { data, error, retry } = useLoad(load)
  const [path, setPath] = useState<Item[]>([])
  const open: Open = (title, figure, metric, company) => setPath([{ title, figure, metric, company }])
  const fact = (d: Deal, label: string, value: string, quote: string) =>
    setPath([{ title: `${d.target_name}: ${label}`, company: d.target_name, fact: { value, quote, filing: d.proxy } }])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-serif text-5xl">Precedent Deals</h1>
        <p className="mt-2 max-w-3xl text-sm text-soft">
          Announced acquisitions taken from a random sample of merger proxies, with the target’s last twelve months from SEC filings.
          Every deal <strong className="font-normal text-white">needs review</strong>: no person has checked it.
          A deal marked called off is shown but left out of every average and range.
          EBITDA is operating income plus depreciation and amortisation.
          Net debt here does not subtract short-term investments or marketable securities, unlike Valuation,
          so a target that held them has a higher enterprise value and multiples than on Valuation’s basis.
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-3 text-sm">
        <label className="grid gap-1"><span className="sample">Announced from</span>
          <input type="date" className={FIELD} value={from} disabled={DEMO} onChange={(e) => setFrom(e.target.value)} />
        </label>
        <label className="grid gap-1"><span className="sample">to</span>
          <input type="date" className={FIELD} value={to} disabled={DEMO} onChange={(e) => setTo(e.target.value)} />
        </label>
        {DEMO && <p className="text-soft">Date filters are off: the demo can’t recalculate the averages.</p>}
        {(from || to) && <button className={BTN} onClick={() => { setFrom(''); setTo('') }}>show all dates</button>}
      </div>

      {error ? <Failed message={error} onRetry={retry} />
        : !data ? <Loading />
        : !data.items.length ? (
          <p className="border border-line p-4 text-sm">{data.total ? `No deal was announced in these dates. There are ${data.total} in all.` : 'No deals yet.'}</p>
        ) : (
          <>
            <section aria-labelledby="deal-averages" className="val-wrap">
              <h2 id="deal-averages" className="mb-3 font-serif text-3xl">Across these deals</h2>
              <table role="table" className="sheet val">
                <thead role="rowgroup">
                  <tr role="row">{['Multiple', 'Median', 'Range (Q1 to Q3)', 'Harmonic mean', 'Deals counted'].map((h) => <th key={h} scope="col">{h}</th>)}</tr>
                </thead>
                <tbody role="rowgroup">
                  {MULTIPLES.map(([metric, name]) => {
                    const s = data.summary[metric]
                    const value = (label: string, figure: Figure) => <Value figure={figure} title={`${label} ${name}`} metric={metric} onOpen={open} />
                    return (
                      <tr role="row" key={metric} data-testid={metric}>
                        <th role="rowheader" scope="row" className="!text-left">{name}</th>
                        <td role="cell" data-label="Median">{value('Median', s.median)}</td>
                        <td role="cell" data-label="Range (Q1 to Q3)">{value('Quartile 1', s.q1)} to {value('Quartile 3', s.q3)}</td>
                        <td role="cell" data-label="Harmonic mean">{value('Harmonic mean', s.harmonic_mean)}</td>
                        <td role="cell" data-label="Deals counted">{s.n_used} of {s.n_total}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
              <p className="mt-2 text-sm text-soft">NA and NM multiples and called-off deals are left out. EV/EBITDA and P/E are NM when EBITDA or net income is under 1% of revenue; other thin EBITDA is flagged and still counted.</p>
            </section>

            <section aria-labelledby="deals" className="val-wrap">
              <h2 id="deals" className="mb-3 font-serif text-3xl">{data.items.length} {data.items.length === 1 ? 'deal' : 'deals'}, newest first</h2>
              <table role="table" className="sheet val">
                <caption className="sr-only">Deals and their multiples</caption>
                <thead role="rowgroup">
                  <tr role="row">{['Target', 'Buyer', 'Announced', 'Enterprise value', 'EV/Revenue', 'EV/EBITDA', 'Review'].map((h) => <th key={h} scope="col">{h}</th>)}</tr>
                </thead>
                <tbody role="rowgroup">
                  {data.items.map((d: Deal) => {
                    const cell = (label: string, figure: Figure, metric?: Metric) => (
                      <td role="cell" data-label={label}>
                        <Value figure={figure} title={`${d.target_name}: ${label}`} company={d.target_name} metric={metric} onOpen={open} />
                        <Flags codes={figure.flags} className="text-xs" />
                      </td>
                    )
                    return (
                      <tr role="row" key={d.deal_id} data-testid="deal">
                        <th role="rowheader" scope="row" className="!text-left whitespace-normal">
                          <span className="block text-sm text-white">{d.target_name}</span>
                          <span className="block text-xs">Proxy: <Filing href={d.proxy.document_url}>{`${d.proxy.form} filed ${d.proxy.filed_date}`}</Filing></span>
                          {d.called_off && (
                            <span className="block text-xs text-amber" title={d.called_off.passage}>
                              <span className="block">Called off {day(d.called_off.date)}: <Filing href={d.called_off.document_url}>8-K</Filing>{' '}
                                <Filing href={d.called_off.passage_url}>10-K quoted</Filing></span>
                              <span className="block">Left out of averages</span>
                            </span>
                          )}
                          {d.note && <span className="block max-w-72 text-xs text-soft">{d.note}</span>}
                        </th>
                        <td role="cell" data-label="Buyer" className="whitespace-normal">
                          <button className="src-btn" aria-label={`${d.target_name}: buyer ${d.acquirer_name}, show source`} onClick={() => fact(d, 'buyer', d.acquirer_name, d.buyer_passage)}>{d.acquirer_name}</button>
                        </td>
                        <td role="cell" data-label="Announced">
                          <button className="src-btn" aria-label={`${d.target_name}: announced ${day(d.announced_date)}, show source`} onClick={() => fact(d, 'announced', day(d.announced_date), d.announcement_passage)}>{day(d.announced_date)}</button>
                        </td>
                        {cell('Enterprise value', d.enterprise_value)}
                        {cell('EV/Revenue', d.ev_revenue, 'ev_revenue')}
                        {cell('EV/EBITDA', d.ev_ebitda, 'ev_ebitda')}
                        <td role="cell" data-label="Review" className="text-soft">needs review</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </section>
          </>
        )}

      <Modal className="panel" open={path.length > 0} onClose={() => setPath([])} label="Source Trail">
        {path.length > 0 && <SourceTrail key={path.length} path={path} resolve={(i) => i.from ?? data?.items.find((d) => d.target_name === i.name)?.[path[0].metric === 'ev_ebitda' ? 'ev_ebitda' : 'ev_revenue']}
          onOpen={(title, figure, metric, company) => setPath([...path, { title, figure, metric, company }])} onBack={() => setPath(path.slice(0, -1))} onClose={() => setPath([])} />}
      </Modal>
    </div>
  )
}
