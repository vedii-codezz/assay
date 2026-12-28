/** The Valuation screen. It only shows what the API calculated: no maths here. */
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { Modal } from '../ui.tsx'
import { api, DEMO, type Figure, type Input, type Method, type Metric, type Price, type Row, type Valued } from './api.ts'
import { Successor, warning } from './company.tsx'
import { BTN, capital, Flags, reason, show, SourceTrail, Value, words, type Item, type Open } from './figures.tsx'
import { Failed, Link, Loading } from './parts.tsx'

const FIELD = 'min-h-11 w-full min-w-0 border border-[#444] bg-black px-2 text-sm text-white'
const METRICS: [Metric, string][] = [['ev_ebitda', 'EV/EBITDA'], ['ev_revenue', 'EV/Revenue'], ['pe', 'P/E']]
const METHODS: [Method, string][] = [['harmonic', 'Harmonic mean'], ['median', 'Median'], ['mean', 'Mean']]
const RUN = 'SEC_USER_AGENT="Your Name you@example.com" .venv/bin/uvicorn api.main:app'
const INPUTS: [string, string][] = [
  ['revenue', 'Revenue'], ['operating_income', 'Operating income'], ['depreciation_amortization', 'Depreciation and amortization'],
  ['adjusted_ebitda', 'Adjusted EBITDA (used only without the two above)'], ['net_income', 'Net income to common shareholders (after preferred dividends)'], ['total_debt', 'Total debt'],
  ['cash', 'Cash'], ['short_term_investments', 'Short-term investments and current marketable securities'], ['preferred_equity', 'Preferred stock'], ['noncontrolling_interest', 'Minority interests'],
  ['finance_lease_liabilities', 'Finance leases'], ['shares_outstanding', 'Shares outstanding'], ['dilutive_shares', 'Dilutive shares'],
]

/** A typed price and its date: a form to enter it, then one line. Nothing is ever filled in for the person. */
function PriceEntry({ companyId, name, price, labelled, onSaved, onError }: {
  companyId: number; name: string; price: Price | null; labelled?: boolean; onSaved: () => void; onError: (m: string) => void
}) {
  const [today] = useState(() => new Date().toLocaleDateString('en-CA'))
  const [editing, setEditing] = useState(false)
  const edit = useRef<HTMLButtonElement>(null)
  const refocus = useRef(false)
  // focus goes back to “edit” when the form it was in closes
  useEffect(() => {
    if (!editing && refocus.current && edit.current) {
      edit.current.focus()
      refocus.current = false
    }
  }, [editing, price])

  const close = () => { refocus.current = true; setEditing(false) }
  const send = (method: string, body?: unknown) =>
    api(`/companies/${companyId}/prices`, method, body).then(() => {
      onError('')
      if (method === 'POST') close()
      else setEditing(false)
      onSaved()
    }, (e: Error) => onError(e.message))
  const save = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const data = new FormData(e.currentTarget)
    void send('POST', { price_date: data.get('date'), close: Number(data.get('close')), note: data.get('note') })
  }

  if (DEMO) {
    return <p className="text-left text-sm whitespace-nowrap">{price ? <>{show(price.close, 'USD/shares')} · {price.price_date}{labelled && <span className="text-soft"> · typed by hand</span>}</> : 'no price saved'}</p>
  }
  if (price && !editing) {
    return (
      <p className="flex items-center gap-2 text-left text-sm whitespace-nowrap">
        <span>{show(price.close, 'USD/shares')} · {price.price_date}{labelled && <span className="text-soft"> · entered by you</span>}</span>
        <button ref={edit} type="button" className={BTN} aria-label={`Edit price for ${name}`} onClick={() => setEditing(true)}>edit</button>
      </p>
    )
  }
  const note = price && price.note !== 'entered by you' ? price.note : ''
  return (
    <form onSubmit={save} onKeyDown={(e) => price && e.key === 'Escape' && close()} className="grid w-full gap-1 text-left">
      <span className="fields">
        <input className={FIELD} name="close" type="number" step="any" min="0.000001" required autoFocus={editing}
          aria-label={`Share price of ${name}, US dollars`} placeholder="price $" defaultValue={price?.close} />
        <input className={FIELD} name="date" type="date" max={today} required aria-label={`Price date for ${name}`} defaultValue={price?.price_date} />
      </span>
      <input className={FIELD} name="note" maxLength={500} aria-label={`Where the price of ${name} came from (optional)`} placeholder="source (optional)" defaultValue={note} />
      <span className="flex gap-1">
        <button className={`${BTN} flex-1`} aria-label={`Save price for ${name}`}>save price</button>
        {price && <button type="button" className={BTN} aria-label={`Cancel editing the price of ${name}`} onClick={close}>cancel</button>}
        {price && <button type="button" className={BTN} aria-label={`Remove price for ${name}`} onClick={() => void send('DELETE')}>remove</button>}
      </span>
    </form>
  )
}

/** The peers without SEC data, fetched one at a time: the server takes one anyway, and SEC limits the rate. */
function FetchAll({ rows, subjectMissing, configured, busy, onBusy, onFetched }: { rows: Row[]; subjectMissing: boolean; configured: boolean; busy: boolean; onBusy: (b: boolean) => void; onFetched: () => void }) {
  const [progress, setProgress] = useState('')
  const [failed, setFailed] = useState<{ id: number; name: string; message: string }[]>([])
  const stopped = useRef(false)
  useEffect(() => {
    stopped.current = false
    return () => { stopped.current = true }
  }, [])
  const missing = rows.filter((r) => !r.fetched && !r.data_problem)
  const unreadable = rows.filter((r) => !r.fetched && r.data_problem).length
  // a company fetched since, from its own row, is no longer a failure
  const errors = failed.filter((e) => missing.some((r) => r.company.company_id === e.id))

  const run = async () => {
    onBusy(true)
    setFailed([])
    let done = 0
    for (const [n, { company: c }] of missing.entries()) {
      if (stopped.current) return
      setProgress(`Fetching ${n + 1} of ${missing.length}: ${c.name}`)
      try {
        await api(`/companies/${c.company_id}/financials`, 'POST')
        done++
        onFetched()
      } catch (e) {
        setFailed((all) => [...all, { id: c.company_id, name: c.name, message: (e as Error).message }])
      }
    }
    setProgress(`Fetched ${done} of ${missing.length}.`)
    onBusy(false)
  }

  // without a name and email, the subject's own button is replaced by a link to this note
  const setup = !configured && (missing.length > 0 || subjectMissing)
  if (!missing.length && !unreadable && !setup && !progress) return null
  return (
    <div id="sec-setup" className="border border-line p-3 text-sm">
      {missing.length > 0 && <p>{missing.length} of {rows.length} included peers still {missing.length === 1 ? 'needs' : 'need'} SEC data.</p>}
      {unreadable > 0 && <p className="text-amber">{unreadable} {unreadable === 1 ? 'peer has' : 'peers have'} SEC data on disk that could not be read: see {unreadable === 1 ? 'its row' : 'their rows'}. Fetching again does not replace it.</p>}
      {configured && missing.length > 0 && <button className={`${BTN} mt-2`} disabled={busy} onClick={() => void run()}>{busy ? 'fetching…' : 'fetch all from SEC'}</button>}
      {setup && (
        <>
          <p className="mt-2 text-amber">To fetch missing financials, SEC asks every program to say who is calling.</p>
          <p className="mt-2">Stop the server, then start it with your own name and email:</p>
          <code className="mt-2 block text-xs break-all">{RUN}</code>
          <p className="mt-2 text-xs text-soft">The value stays in your shell. ASSAY does not store it.</p>
        </>
      )}
      <p role="status" className="mt-2 break-words empty:hidden">{progress}</p>
      {errors.length > 0 && (
        <div role="alert" className="mt-2 text-amber">
          <p>Could not fetch:</p>
          <ul className="list-disc pl-5 break-words">{errors.map((e) => <li key={e.id}>{e.name}: {e.message}</li>)}</ul>
        </div>
      )}
    </div>
  )
}

function Fetch({ companyId, name, configured, problem, disabled, onSaved, onError }: { companyId: number; name: string; configured: boolean; problem: string | null; disabled: boolean; onSaved: () => void; onError: (m: string) => void }) {
  const [busy, setBusy] = useState(false)
  const fetch_ = () => {
    setBusy(true)
    api(`/companies/${companyId}/financials`, 'POST').then(() => { onError(''); onSaved() }, (e: Error) => onError(`${name}: ${e.message}`)).finally(() => setBusy(false))
  }
  if (problem) return <p className="text-xs text-amber">{problem}</p>
  return (
    <p className="text-xs text-amber">
      SEC financial data not downloaded.{' '}
      {configured
        ? <button className={BTN} disabled={busy || disabled} aria-label={`Fetch SEC data for ${name}`} onClick={fetch_}>{busy ? 'fetching…' : 'fetch from SEC'}</button>
        : <a className="underline underline-offset-4" href="#sec-setup">See how to turn fetching on</a>}
    </p>
  )
}

function Choice<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return (
    <fieldset className="flex flex-wrap items-center gap-1">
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

export function Valuation({ id, onGo }: { id: number; onGo: (to: string) => void }) {
  const [error, setError] = useState('')
  const [empty, setEmpty] = useState(false)
  const onError = setError
  const [out, setOut] = useState<Valued>()
  const [path, setPath] = useState<Item[]>([])
  const latest = useRef(0)
  const [fetching, setFetching] = useState(false)
  // bumped after each fetch, so the reload asks for the multiple on screen now, not the one when the run began
  const [fetched, setFetched] = useState(0)

  const load = useCallback(() => {
    const call = ++latest.current
    api<Valued>(`/screens/${id}/valuation`).then(
      (r) => {
        if (call !== latest.current) return
        setOut(r)
        setEmpty(false)
        setError('')
      },
      (e: Error & { code?: string }) => {
        if (call !== latest.current) return
        if (e.code === 'no_peers_selected') setEmpty(true)
        else setError(e.message)
      })
  }, [id])
  useEffect(load, [load, fetched])

  if (empty) {
    return (
      <div className="max-w-3xl space-y-6">
        <h1 className="font-serif text-5xl">Valuation</h1>
        <div className="border border-line p-4 text-sm">
          <p>No peers selected, so there is nothing to value yet.</p>
          <Link to={`?screen=${id}`} onGo={onGo} className="box-btn mt-3 !min-h-11">go to Peer Finder</Link>
        </div>
      </div>
    )
  }
  if (!out) {
    return error ? <Failed message={error} onRetry={() => { setError(''); load() }} /> : (
      <>
        <Loading />
        <p className="text-sm text-soft">The first time, each company’s filings are read.</p>
      </>
    )
  }

  const open: Open = (title, figure, metric, company) => setPath([{ title, figure, metric, company }])
  const change = (path_: string, method: string, body: unknown) =>
    api(path_, method, body).then(() => { onError(''); load() }, (e: Error) => onError(e.message))
  const resolve = (i: Input) => i.from ?? out.rows.find((r) => r.company.name === i.name)?.[out.metric]
  const method = METHODS.find(([m]) => m === out.average_method)![1]
  const metricName = METRICS.find(([m]) => m === out.metric)![1]
  const { subject } = out

  const statistics: [string, Figure][] = [['Harmonic mean', out.harmonic_mean], ['Median', out.median], ['Mean', out.mean], ['Q1', out.q1], ['Q3', out.q3]]
  const used = `${out.n_used} of ${out.n_total}`
  const withoutOne = out.multiple_without_low.value !== null ? `${out.n_used - 1} of ${out.n_total} in each of ${out.n_used} runs` : used

  const implied: [string, Figure, Figure, Figure][] = [
    ['Value per share', out.range_low, out.implied_value_per_share, out.range_high],
    ['Equity value', out.range_low_equity_value, out.implied_equity_value, out.range_high_equity_value],
    ['Enterprise value', out.range_low_enterprise_value, out.implied_enterprise_value, out.range_high_enterprise_value],
  ]
  const blocked = [...new Set(implied.flatMap(([label, ...fs]) => fs.filter((f) => f.value === null).map((f) => `${label}: ${reason(f)}`)))]
  const review = out.needs_review

  return (
    <div className="space-y-8">
      {error && <p role="alert" className="border border-amber p-3 text-sm text-amber">{error}</p>}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="font-serif text-5xl break-words">{out.screen.name}</h1>
          <p className="mt-2 max-w-3xl text-sm text-soft">
            Valuation of {subject.name.replace(/\.$/, '')}. Financials are the last twelve months from SEC filings; share prices {DEMO ? 'were typed in by hand' : 'are the ones you type'}.
            Every figure built from them needs review until a person checks it.
          </p>
        </div>
        {DEMO ? <a className="box-btn" href="/demo/assay-toast-valuation.xlsx" download>Download Excel (saved $33.25 version)</a>
          : <a className="box-btn" href={`/api/v1/screens/${id}/export.xlsx?metric=${out.metric}&average_method=${out.average_method}`} download>Export to Excel</a>}
      </div>
      {DEMO && (
        <div className="border border-line p-3">
          <p className="text-sm text-soft">Value per share from {metricName}, {method.toLowerCase()}</p>
          <p data-testid="headline" className="flex flex-wrap items-baseline gap-x-4">
            <span className="font-serif text-4xl text-amber">{show(out.implied_value_per_share.value, 'USD/shares')}</span>
            <span>range {show(out.range_low.value, 'USD/shares')} to {show(out.range_high.value, 'USD/shares')}</span>
          </p>
          <p className="mt-1 text-xs text-soft">You can change the multiple, the average and which peers count. Editing prices and fetching from SEC are off: the demo has no server.</p>
        </div>
      )}
      <div className="flex flex-wrap gap-x-10 gap-y-3">
        <Choice label="Multiple" value={out.metric} options={METRICS} onChange={(v) => void change(`/screens/${id}`, 'PATCH', { metric: v })} />
        <Choice label="Average" value={out.average_method} options={METHODS} onChange={(v) => void change(`/screens/${id}`, 'PATCH', { average_method: v })} />
      </div>
      <FetchAll rows={out.rows} subjectMissing={!subject.fetched && !subject.data_problem} configured={out.sec_configured} busy={fetching} onBusy={setFetching} onFetched={() => setFetched((n) => n + 1)} />

      <section aria-labelledby="peers" className="val-wrap">
        <h2 id="peers" className="mb-3 font-serif text-3xl">Peers</h2>
        <table role="table" className="sheet val">
          <caption className="sr-only">Peers, their share prices and multiples</caption>
          <thead role="rowgroup">
            <tr role="row">{['Company', DEMO ? 'Price, typed by hand' : 'Price, entered by you', 'Enterprise value', 'EV/Revenue', 'EV/EBITDA', 'P/E'].map((h) => <th key={h} scope="col">{h}</th>)}</tr>
          </thead>
          <tbody role="rowgroup">
            {out.rows.map((r: Row) => {
              const c = r.company
              const cell = (label: string, figure: Figure, metric?: Metric) => (
                <td role="cell" data-label={label}><Value figure={figure} title={`${c.name}: ${label}`} company={c.name} metric={metric} onOpen={open} /></td>
              )
              return (
                <tr role="row" key={c.company_id} data-testid="peer">
                  <th role="rowheader" scope="row" className="!text-left whitespace-normal">
                    <span className="block text-sm text-white">{c.name}{c.ticker && !c.successor && <span className="text-soft"> {c.ticker}</span>}</span>
                    <Successor company={c} className="text-xs" />
                    {warning(c) && <span className="block text-xs text-amber">{capital(warning(c)!)}</span>}
                    <Flags codes={r.flags} className="text-xs" />
                    {r.enterprise_value.review.filter((l) => l.startsWith('finance leases are')).map((l) => <span key={l} className="block text-xs text-amber">{capital(l)}</span>)}
                    {r.buyout && (
                      <a className="src-btn inline-flex items-center text-xs" href={r.buyout.document_url} target="_blank" rel="noreferrer">
                        {r.buyout.form} filed {r.buyout.filed_date}
                      </a>
                    )}
                    <label className="flex min-h-11 items-center gap-2 text-xs">
                      <input type="checkbox" className="size-4 accent-amber" checked={r.in_average} aria-label={`Use ${c.name} in averages`}
                        onChange={(e) => void change(`/screens/${id}/valuation-peers/${c.company_id}`, 'PUT', { in_average: e.target.checked })} />
                      {r.in_average ? 'in averages' : 'left out of averages'}
                    </label>
                    {r.period_end && <span className="block text-xs">Twelve months to {r.period_end}</span>}
                    {r.ebitda_basis && <span className="block text-xs">EBITDA: {words(r.ebitda_basis)}</span>}
                    {r.needs_review.length > 0 && <span className="block text-xs">Needs review: {r.needs_review.map(words).join(', ')} unchecked</span>}
                    {!r.fetched && <Fetch companyId={c.company_id} name={c.name} configured={out.sec_configured} problem={r.data_problem} disabled={fetching} onSaved={load} onError={onError} />}
                  </th>
                  <td role="cell" data-label={DEMO ? 'Price' : 'Price, entered by you'} className="price"><PriceEntry companyId={c.company_id} name={c.name} price={r.price} onSaved={load} onError={onError} /></td>
                  {cell('Enterprise value', r.enterprise_value)}
                  {cell('EV/Revenue', r.ev_revenue, 'ev_revenue')}
                  {cell('EV/EBITDA', r.ev_ebitda)}
                  {cell('P/E', r.pe)}
                </tr>
              )
            })}
          </tbody>
        </table>
      </section>

      <section aria-labelledby="averages">
        <h2 id="averages" className="mb-1 font-serif text-3xl">Averages of {metricName}</h2>
        <p className="mb-3 text-sm text-soft">{used} peers used. NA and NM multiples, and peers you left out, are not counted.</p>
        <div className="mb-3 empty:hidden"><Flags codes={out.flags} className="text-sm" end="." /></div>
        <dl data-testid="summary" className="grid grid-cols-2 gap-px border border-line bg-line sm:grid-cols-3 xl:grid-cols-6">
          {statistics.map(([label, figure]) => (
            <div key={label} className={`bg-black p-3 ${label === method ? 'text-amber' : ''}`}>
              <dt className="text-sm text-soft">{label}{label === method && ' (chosen)'}</dt>
              <dd className="mt-1"><Value figure={figure} title={`${label} ${metricName}`} metric={out.metric} onOpen={open} large /></dd>
            </div>
          ))}
          <div className="bg-black p-3">
            <dt className="text-sm text-soft">Leave one out</dt>
            <dd className="mt-1 flex flex-wrap items-baseline gap-x-2">
              <Value figure={out.multiple_without_low} title={`Leave-one-out low ${metricName}`} metric={out.metric} onOpen={open} large />
              <span className="text-soft">to</span>
              <Value figure={out.multiple_without_high} title={`Leave-one-out high ${metricName}`} metric={out.metric} onOpen={open} large />
              <span className="block w-full text-xs text-soft">{withoutOne}</span>
            </dd>
          </div>
        </dl>
      </section>

      <section aria-labelledby="subject">
        <h2 id="subject" className="mb-3 font-serif text-3xl break-words">The subject: {subject.name}</h2>
        {subject.company ? (
          <div className="space-y-2">
            {warning(subject.company) && <p className="text-xs text-amber">{capital(warning(subject.company)!)}</p>}
            <Successor company={subject.company} className="text-xs" />
            {!subject.fetched && <Fetch companyId={subject.company.company_id} name={subject.name} configured={out.sec_configured} problem={subject.data_problem} disabled={fetching} onSaved={load} onError={onError} />}
            <p className="max-w-xl text-xs text-soft">Its own filings are used. A share price is needed only to count its options.</p>
            <div className="max-w-xs"><PriceEntry companyId={subject.company.company_id} name={subject.name} price={subject.price} labelled onSaved={load} onError={onError} /></div>
          </div>
        ) : (
          <form key={JSON.stringify(subject.inputs)} className="max-w-3xl space-y-2" onSubmit={(e) => {
            e.preventDefault()
            const data = new FormData(e.currentTarget)
            const items = INPUTS.filter(([m]) => data.get(m) !== '').map(([m]) => ({ metric: m, value: Number(data.get(m)), note: data.get(`${m}-note`) }))
            void change(`/screens/${id}/subject-inputs`, 'PUT', { items })
          }}>
            <p className="text-xs text-soft">Type the figures in US dollars in full (400000000, not 400), shares as a count, for the last twelve months. Each needs a note saying where it came from. Blank means not known; type 0 only for zero.</p>
            {INPUTS.map(([m, label]) => (
              <div key={m} className="grid items-center gap-1 sm:grid-cols-[14rem_10rem_minmax(0,1fr)]">
                <label htmlFor={`in-${m}`} className="text-sm">{label}</label>
                <input id={`in-${m}`} name={m} type="number" step="any" className={FIELD} defaultValue={subject.inputs[m]?.value} />
                <input name={`${m}-note`} className={FIELD} maxLength={500} aria-label={`Where ${label} came from`} placeholder="where it came from" defaultValue={subject.inputs[m]?.note} />
              </div>
            ))}
            <button className="box-btn">save figures</button>
          </form>
        )}
        <dl className="mt-4 grid max-w-3xl grid-cols-2 gap-x-4 sm:grid-cols-4">
          {Object.entries(subject.figures).map(([name, figure]) => (
            <div key={name} className="border-t border-line py-2">
              <dt className="text-sm text-soft">{capital(words(name))}</dt>
              <dd><Value figure={figure} title={`${subject.name}: ${words(name)}`} company={subject.name} onOpen={open} /></dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="implied" className="max-w-3xl">
        <h2 id="implied" className="mb-3 font-serif text-3xl">Implied value range</h2>
        <table role="table" className="sheet range" data-testid="implied">
          <caption className="sr-only">Implied value of {subject.name} from {metricName}</caption>
          <thead role="rowgroup"><tr role="row"><th scope="col">From {metricName}</th><th scope="col">Low (Q1)</th><th scope="col" className="!text-amber">{method}</th><th scope="col">High (Q3)</th></tr></thead>
          <tbody role="rowgroup">
            {implied.map(([label, low, mid, high], i) => (
              <tr role="row" key={label}>
                <th role="rowheader" scope="row">{label}</th>
                {([['Low (Q1)', low], [method, mid], ['High (Q3)', high]] as const).map(([at, f]) => (
                  <td role="cell" key={at} data-label={at} className={at === method ? 'text-amber' : ''}>
                    <Value figure={f} title={`${label} at ${at}`} company={subject.name} metric={out.metric} onOpen={open} large={!i} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <div className="mt-3 flex flex-wrap items-baseline gap-x-2 text-sm">
          <span>Sensitivity, value per share leaving one peer out:</span>
          <Value figure={out.sensitivity_low} company={subject.name} title="Sensitivity low" metric={out.metric} onOpen={open} />
          <span>to</span>
          <Value figure={out.sensitivity_high} company={subject.name} title="Sensitivity high" metric={out.metric} onOpen={open} />
          <span className="text-soft"> · {withoutOne}</span>
        </div>
        <div className="mt-2 empty:hidden"><Flags codes={out.implied_flags} className="text-sm" /></div>
        {blocked.length > 0 && (
          <div className="mt-3 text-sm text-amber">
            <p>Steps that can’t be done:</p>
            <ul className="list-disc pl-5 break-words">{blocked.map((b) => <li key={b}>{b}</li>)}</ul>
          </div>
        )}
        {(review.ebitda + review.net_debt + review.share_count > 0) && (
          <p className="mt-2 text-sm">Needs review: {review.ebitda} EBITDA, {review.net_debt} net debt and {review.share_count} share count figures behind this result.</p>
        )}
      </section>

      <Modal className="panel" open={path.length > 0} onClose={() => setPath([])} label="Source Trail">
        {path.length > 0 && <SourceTrail key={path.length} path={path} resolve={resolve} onOpen={(title, figure, metric, company) => setPath([...path, { title, figure, metric, company }])} onBack={() => setPath(path.slice(0, -1))} onClose={() => setPath([])} />}
      </Modal>
    </div>
  )
}
