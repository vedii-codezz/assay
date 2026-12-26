/** The Valuation screen, on sample data. It looks figures up and formats them: no maths here. */
import { useCallback, useState } from 'react'
import type { Figure, Method, Metric, Row } from './api.ts'
import { Failed, Link, Loading, SampleNote, useLoad } from './parts.tsx'
import { getValuation } from './sample.ts'

const METRICS: [Metric, string][] = [['ev_ebitda', 'EV/EBITDA'], ['ev_revenue', 'EV/Revenue'], ['pe', 'P/E']]
const METHODS: [Method, string][] = [['harmonic', 'Harmonic mean'], ['median', 'Median'], ['mean', 'Mean']]
const FIELD = 'min-h-11 min-w-0 border border-[#444] bg-black px-2 text-sm text-white'
type Unit = 'money' | 'multiple' | 'per share'

const words = (code: string) => code.replaceAll('_', ' ').replace(/\bebitda\b/gi, 'EBITDA')
const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
const FLAGS: Record<string, string> = {
  old_price: 'price is over 30 days old',
  near_zero_denominator: 'near-zero denominator',
  average_outside_range: 'the chosen average is outside Q1 to Q3',
}
const flag = (code: string) => FLAGS[code] ?? words(code)

/** One plain sentence from the reason code and the input it started at ("a: b: finance_lease: …"). */
function reason(f: Figure) {
  const parts = (f.na_detail ?? '').split(': ')
  const detail = parts.pop() ?? ''
  const name = words(parts.pop() ?? 'input')
  if (f.na_reason === 'no_price') return 'No share price entered'
  if (f.na_reason === 'negative_denominator') return `${capital(name)} is negative`
  if (f.na_reason === 'zero_denominator') return `${capital(name)} is zero`
  if (f.na_reason === 'missing_input') return `No ${name}`
  return capital(words(detail))
}

/** Rounded here, for display only. */
function show(value: number, unit: Unit) {
  const to = (v: number, digits: number) => v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
  if (unit === 'multiple') return `${to(value, 1)}x`
  const sign = value < 0 ? '−' : ''
  return unit === 'per share' ? `${sign}$${to(Math.abs(value), 2)}` : `${sign}$${to(Math.abs(value) / 1e6, 1)}m`
}

function Value({ figure: f, unit, className = '' }: { figure: Figure; unit: Unit; className?: string }) {
  if (f.value !== null) return <span className={className}>{show(f.value, unit)}</span>
  return (
    <span>
      <span className={className}>{f.status}</span>
      <span className="block text-xs whitespace-normal text-amber">{reason(f)}</span>
    </span>
  )
}

function Choice<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return (
    <fieldset className="flex flex-wrap gap-1">
      <legend className="sample mb-1">{label}</legend>
      {options.map(([v, text]) => (
        <label key={v} className={`flex min-h-11 cursor-pointer items-center border px-3 text-sm has-focus-visible:outline-2 has-focus-visible:outline-amber ${value === v ? 'border-amber text-amber' : 'border-[#444]'}`}>
          <input type="radio" className="sr-only" name={label} checked={value === v} onChange={() => onChange(v)} />
          {text}
        </label>
      ))}
    </fieldset>
  )
}

function Peer({ row }: { row: Row }) {
  const [typed, setTyped] = useState(false)
  const name = row.company.name
  const cell = (label: string, figure: Figure, unit: Unit) => (
    <td role="cell" data-label={label}><Value figure={figure} unit={unit} className="text-base" /></td>
  )
  return (
    <tr role="row">
      <th role="rowheader" scope="row" className="!text-left whitespace-normal">
        <span className="block text-sm text-white">{name}</span>
        {row.flags.length > 0 && <span className="block text-xs text-amber">{capital(row.flags.map(flag).join(', '))}</span>}
        {row.needs_review.length > 0 && <span className="block text-xs">Needs review: {row.needs_review.map(words).join(' and ')} unchecked</span>}
      </th>
      <td role="cell" data-label="Share price and date" className="price">
        <span className="fields">
          <input className={FIELD} type="number" min="0" step="any" aria-label={`Share price of ${name}, US dollars`} placeholder="price $"
            defaultValue={row.price?.close.toFixed(2)} onChange={() => setTyped(true)} />
          <input className={FIELD} type="date" aria-label={`Price date for ${name}`} defaultValue={row.price?.price_date} onChange={() => setTyped(true)} />
        </span>
        <span role="status" className="block max-w-72 text-xs whitespace-normal text-amber not-empty:mt-2">
          {typed && `Not used. Results keep the sample price (${row.price ? `${show(row.price.close, 'per share')} on ${row.price.price_date}` : 'none'}) until the backend is connected.`}
        </span>
      </td>
      {cell('Enterprise value', row.enterprise_value, 'money')}
      {cell('EV/Revenue', row.ev_revenue, 'multiple')}
      {cell('EV/EBITDA', row.ev_ebitda, 'multiple')}
      {cell('P/E', row.pe, 'multiple')}
    </tr>
  )
}

export function Valuation({ id, onGo }: { id: number; onGo: (to: string) => void }) {
  const [metric, setMetric] = useState<Metric>('ev_ebitda')
  const [method, setMethod] = useState<Method>('harmonic')
  const { data, error, retry } = useLoad(useCallback(() => getValuation(id, metric, method), [id, metric, method]))

  if (error || !data) {
    return (
      <div className="max-w-5xl space-y-6">
        <SampleNote />
        {error ? <Failed message={error} onRetry={retry} /> : <Loading />}
      </div>
    )
  }
  const { screen, valuation: v } = data
  const metricName = METRICS.find(([m]) => m === data.metric)![1]
  const methodName = METHODS.find(([m]) => m === data.method)![1]

  const header = (
    <>
      <SampleNote>Typing a price does not change the results until the backend is connected.</SampleNote>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="font-serif text-5xl break-words">{screen.name}</h1>
          <p className="mt-2 text-sm text-soft">Valuation of {screen.subject_name}, as of {screen.as_of_date}</p>
        </div>
        <button className="box-btn text-[#8a8a8a] disabled:cursor-default disabled:!border-[#555] disabled:!text-[#8a8a8a]" disabled>Excel Export · coming soon</button>
      </div>
    </>
  )
  if (!v?.rows.length) {
    return (
      <div className="max-w-5xl space-y-6">
        {header}
        <div className="border border-line p-4 text-sm">
          <p>No peers selected, so there is nothing to value yet.</p>
          <Link to="?view=peers" onGo={onGo} className="box-btn mt-3 !min-h-11">go to Peer Finder</Link>
        </div>
      </div>
    )
  }

  const statistics: [string, Figure][] = [['Harmonic mean', v.harmonic_mean], ['Median', v.median], ['Mean', v.mean], ['Q1', v.q1], ['Q3', v.q3]]
  const implied: [string, Unit, Figure, Figure, Figure][] = [
    ['Value per share', 'per share', v.range_low, v.implied_value_per_share, v.range_high],
    ['Equity value', 'money', v.range_low_equity_value, v.implied_equity_value, v.range_high_equity_value],
    ['Enterprise value', 'money', v.range_low_enterprise_value, v.implied_enterprise_value, v.range_high_enterprise_value],
  ]
  const review = v.needs_review

  return (
    <div className="space-y-8">
      {header}
      <div className="flex flex-wrap gap-x-10 gap-y-3">
        <Choice label="Multiple" value={metric} options={METRICS} onChange={setMetric} />
        <Choice label="Average" value={method} options={METHODS} onChange={setMethod} />
      </div>

      <section aria-labelledby="peers" className="val-wrap">
        <h2 id="peers" className="mb-3 font-serif text-3xl">Peers</h2>
        <table role="table" className="sheet val">
          <caption className="sr-only">Peers, their share prices and multiples</caption>
          <thead role="rowgroup">
            <tr role="row">{['Company', 'Share price and date', 'Enterprise value', 'EV/Revenue', 'EV/EBITDA', 'P/E'].map((h) => <th key={h} scope="col">{h}</th>)}</tr>
          </thead>
          <tbody role="rowgroup">{v.rows.map((r) => <Peer key={r.company.company_id} row={r} />)}</tbody>
        </table>
      </section>

      <section aria-labelledby="averages">
        <h2 id="averages" className="mb-1 font-serif text-3xl">Averages of {metricName}</h2>
        <p className="mb-3 text-sm text-soft">{v.n_used} of {v.n_total} peers used. NA and NM multiples are left out.</p>
        {v.flags.length > 0 && <p className="mb-3 text-sm text-amber">{capital(v.flags.map(flag).join(', '))}.</p>}
        <dl className="grid grid-cols-2 gap-px border border-line bg-line sm:grid-cols-3 xl:grid-cols-6">
          {statistics.map(([label, figure]) => (
            <div key={label} className={`bg-black p-3 ${label === methodName ? 'text-amber' : ''}`}>
              <dt className="text-sm text-soft">{label}{label === methodName && ' (chosen)'}</dt>
              <dd className="mt-1"><Value figure={figure} unit="multiple" className="text-2xl" /></dd>
            </div>
          ))}
          <div className="bg-black p-3">
            <dt className="text-sm text-soft">Leave one out</dt>
            <dd className="mt-1 flex flex-wrap items-baseline gap-x-2">
              <Value figure={v.multiple_without_low} unit="multiple" className="text-2xl" />
              <span className="text-soft">to</span>
              <Value figure={v.multiple_without_high} unit="multiple" className="text-2xl" />
            </dd>
          </div>
        </dl>
      </section>

      <section aria-labelledby="implied" className="max-w-3xl">
        <h2 id="implied" className="mb-3 font-serif text-3xl">Implied value range</h2>
        <table role="table" className="sheet range">
          <caption className="sr-only">Implied value of {screen.subject_name} from {metricName}</caption>
          <thead role="rowgroup"><tr role="row"><th scope="col">From {metricName}</th><th scope="col">Low (Q1)</th><th scope="col" className="!text-amber">{methodName}</th><th scope="col">High (Q3)</th></tr></thead>
          <tbody role="rowgroup">
            {implied.map(([label, unit, low, chosen, high], i) => (
              <tr role="row" key={label}>
                <th role="rowheader" scope="row">{label}</th>
                {([['Low (Q1)', low], [methodName, chosen], ['High (Q3)', high]] as const).map(([at, figure]) => (
                  <td role="cell" key={at} data-label={at} className={at === methodName ? 'text-amber' : ''}>
                    <Value figure={figure} unit={unit} className={i ? '' : 'text-xl sm:text-2xl'} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-3 flex flex-wrap items-baseline gap-x-2 text-sm">
          Sensitivity, value per share leaving one peer out:
          <Value figure={v.sensitivity_low} unit="per share" /> to <Value figure={v.sensitivity_high} unit="per share" />
        </p>
        <p className="mt-2 text-sm">Needs review: no one has checked the {review.ebitda} EBITDA and {review.net_debt} net debt figures behind this result.</p>
      </section>
    </div>
  )
}
