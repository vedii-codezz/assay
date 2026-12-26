import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Logo, Modal } from '../ui.tsx'
import { api, type Candidates, type Company, type Filters, type Peer, type Screen, type Selected } from './api.ts'
import { Successor, warning } from './company.tsx'
import { Valuation } from './Valuation.tsx'

const FIELD = 'min-h-11 w-full border border-[#444] bg-black px-3 text-sm'
const SMALL = 'min-h-8 border px-2 text-xs pointer-coarse:min-h-11 pointer-coarse:min-w-11'

const replacedBy = (c: Company) => c.successor && `${c.ticker} · now ${c.successor.name}, per 8-K12B filed ${c.successor.filed_date}`

/** A symbol read from a cover page is shown as such: it has not been checked. */
const coverTicker = (c: Company) => c.cover_ticker && `${c.cover_ticker} · ticker from 10-K filed ${c.filing.filed_date}`

const readId = () => Number(new URLSearchParams(location.search).get('screen')) || null
const readView = () => new URLSearchParams(location.search).get('view') === 'valuation' ? 'valuation' : 'peers'

export function PeerFinder() {
  const [id, setId] = useState(readId)
  const [view, setView] = useState(readView)
  const [filters, setFilters] = useState<Filters>()
  const [error, setError] = useState('')

  useEffect(() => {
    api<Filters>('/filters').then(setFilters, (e: Error) => setError(e.message))
    const back = () => { setError(''); setId(readId()); setView(readView()) }
    addEventListener('popstate', back)
    return () => removeEventListener('popstate', back)
  }, [])

  const open = (next: number | null, nextView: 'peers' | 'valuation' = 'peers') => {
    history.pushState(null, '', next ? `?screen=${next}${nextView === 'valuation' ? '&view=valuation' : ''}` : location.pathname)
    setError('')
    setId(next)
    setView(nextView)
  }
  const valuing = !!id && view === 'valuation'
  useEffect(() => { document.title = `${valuing ? 'Valuation' : 'Peer Finder'} | ASSAY` }, [valuing])

  return (
    <div className="min-h-dvh md:grid md:grid-cols-[13rem_minmax(0,1fr)]">
      <header className="border-line px-4 py-3 md:border-r md:py-6">
        <a href="/" className="flex min-h-11 items-center" aria-label="ASSAY home"><Logo /></a>
        <nav aria-label="Screens" className="mt-2 flex flex-wrap gap-x-5 text-sm md:mt-8 md:flex-col">
          <button className="flex min-h-11 items-center text-left hover:text-amber" onClick={() => open(null)}>New screen</button>
          {valuing
            ? <button className="flex min-h-11 items-center text-left hover:text-amber" onClick={() => open(id)}>Peer Finder</button>
            : <span aria-current="page" className="flex min-h-11 items-center text-amber">Peer Finder</span>}
          <span className="flex min-h-11 items-center text-[#8a8a8a]">Precedent Deals (not built)</span>
          {valuing
            ? <span aria-current="page" className="flex min-h-11 items-center text-amber">Valuation</span>
            : <span className="flex min-h-11 items-center text-[#8a8a8a]">Valuation (open from a screen)</span>}
        </nav>
      </header>
      <main className="min-w-0 px-4 py-6">
        {error && <p role="alert" className="mb-4 border border-amber p-3 text-sm text-amber">{error}</p>}
        {valuing ? <Valuation key={id} id={id} onError={setError} />
          : id ? <Finder key={id} id={id} filters={filters} onError={setError} onValue={() => open(id, 'valuation')} />
          : <Setup filters={filters} onCreated={open} onError={setError} />}
        <p className="mt-10 max-w-3xl border-t border-line pt-4 text-xs leading-relaxed text-soft">
          Searches only the {filters?.companies ?? ''} companies downloaded to this computer, not every US company. Not built
          yet: size filter, Precedent Deals, the Source Trail panel with passages, and Excel Export.
        </p>
      </main>
    </div>
  )
}

/** A company search box; each result is a button. */
function CompanySearch({ label, onPick, onError }: { label: string; onPick: (c: Company) => void; onError: (m: string) => void }) {
  const [q, setQ] = useState('')
  const [items, setItems] = useState<(Company & { id: number })[]>()

  useEffect(() => {
    setItems(undefined)
    if (!q.trim()) return
    let stale = false
    const timer = setTimeout(() => {
      api<{ items: (Company & { id: number })[] }>(`/companies?q=${encodeURIComponent(q.trim())}&limit=8`).then(
        (r) => !stale && setItems(r.items), (e: Error) => !stale && onError(e.message))
    }, 200)
    return () => { stale = true; clearTimeout(timer) }
  }, [q, onError])

  return (
    <div>
      <label className="sample block">
        {label}
        <input type="search" className={`${FIELD} mt-2 tracking-normal normal-case text-white`} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Name or ticker" />
      </label>
      {items && (
        <ul className="border border-t-0 border-line" aria-label="Matching companies">
          {items.length === 0 && <li className="p-3 text-sm text-soft">No downloaded company matches.</li>}
          {items.map((c) => (
            <li key={c.id}>
              <button type="button" className="min-h-11 w-full px-3 py-1 text-left text-sm hover:text-amber" onClick={() => { onPick(c); setQ('') }}>
                {c.name} <span className="text-soft">{[replacedBy(c) ?? c.ticker ?? coverTicker(c), c.state, `10-K filed ${c.filing.filed_date}`].filter(Boolean).join(' · ')}</span>
                {warning(c) && <span className="text-amber"> · {warning(c)}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function Pick({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (v: string) => void }) {
  return (
    <label className="sample block min-w-0">
      {label}
      <select aria-label={label} className={`${FIELD} mt-2 tracking-normal normal-case text-white`} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Any</option>
        {options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
      </select>
    </label>
  )
}

function FilterFields({ filters, sic, state, onSic, onState }: { filters?: Filters; sic: string; state: string; onSic: (v: string) => void; onState: (v: string) => void }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Pick label="Industry (SIC)" value={sic} onChange={onSic}
        options={(filters?.sic ?? []).map((s) => [s.code, `${s.description ?? 'SIC'} (${s.code}) · ${s.count}`])} />
      <Pick label="State or country" value={state} onChange={onState} options={(filters?.states ?? []).map((s) => [s.code, `${s.code} · ${s.count}`])} />
    </div>
  )
}

function Setup({ filters, onCreated, onError }: { filters?: Filters; onCreated: (id: number) => void; onError: (m: string) => void }) {
  const [mode, setMode] = useState<'company' | 'text'>('company')
  const [subject, setSubject] = useState<Company & { id: number }>()
  const [text, setText] = useState('')
  const [name, setName] = useState('')
  const [sic, setSic] = useState('')
  const [state, setState] = useState('')
  const [busy, setBusy] = useState(false)
  const ready = mode === 'company' ? !!subject : !!text.trim()

  const create = (e: FormEvent) => {
    e.preventDefault()
    if (!ready || busy) return
    setBusy(true)
    const subjectName = mode === 'company' ? subject!.name : name.trim() || 'Typed description'
    api<Screen>('/screens', 'POST', {
      name: name.trim() || (mode === 'company' ? `Peers of ${subjectName}` : 'Peers of a typed description'),
      subject_name: subjectName,
      subject_company_id: mode === 'company' ? subject!.id : null,
      business_description: mode === 'text' ? text : '',
      sic_codes: sic ? [sic] : [],
      states: state ? [state] : [],
    }).then((s) => onCreated(s.id), (e: Error) => { setBusy(false); onError(e.message) })
  }

  return (
    <form onSubmit={create} className="max-w-2xl space-y-5">
      <h1 className="font-serif text-5xl">New screen</h1>
      <fieldset className="flex flex-wrap gap-x-6 text-sm">
        <legend className="sample mb-1">Start from</legend>
        {([['company', 'A company'], ['text', 'A typed description']] as const).map(([v, label]) => (
          <label key={v} className="flex min-h-11 items-center gap-2">
            <input type="radio" name="mode" className="accent-amber" checked={mode === v} onChange={() => setMode(v)} />
            {label}
          </label>
        ))}
      </fieldset>
      {mode === 'company' ? (
        <>
          <CompanySearch label="Company" onPick={(c) => setSubject(c as Company & { id: number })} onError={onError} />
          {subject && (
            <p className="text-sm">
              Subject: <span className="text-amber">{subject.name}</span>{' '}
              <span className="text-soft">described by its 10-K filed {subject.filing.filed_date}</span>
              {warning(subject) && <span className="text-amber"> · {warning(subject)}</span>}
            </p>
          )}
        </>
      ) : (
        <label className="sample block">
          Business description
          <textarea className={`${FIELD} mt-2 min-h-28 py-2 tracking-normal normal-case text-white`} maxLength={5000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder="What the company sells, to whom and how" />
          <span className="mt-2 block text-xs tracking-normal normal-case text-soft">
            Two or three sentences work, but starting from a company’s full 10-K usually finds more of the peers bankers chose.
          </span>
        </label>
      )}
      <label className="sample block">
        {mode === 'company' ? 'Screen name (optional)' : 'Name of the company you describe (optional)'}
        <input className={`${FIELD} mt-2 tracking-normal normal-case text-white`} maxLength={200} value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <FilterFields filters={filters} sic={sic} state={state} onSic={setSic} onState={setState} />
      <button className="box-btn disabled:text-[#8a8a8a]" disabled={!ready || busy}>{busy ? 'searching…' : 'find peers'}</button>
    </form>
  )
}

type Pickable = Peer & { included?: boolean }

function Finder({ id, filters, onError, onValue }: { id: number; filters?: Filters; onError: (m: string) => void; onValue: () => void }) {
  const [screen, setScreen] = useState<Screen>()
  const [found, setFound] = useState<Candidates>()
  const [picks, setPicks] = useState<Record<number, Selected>>({})
  const [why, setWhy] = useState<Peer>()
  const [saved, setSaved] = useState('')
  const picksRef = useRef<Record<number, Selected>>({})
  const queue = useRef(Promise.resolve())
  const latest = useRef(0)
  const pending = useRef(0)

  const keep = (next: Record<number, Selected>) => { picksRef.current = next; setPicks(next) }

  const search = useCallback(() => {
    const call = ++latest.current
    setFound(undefined)
    return api<Candidates>(`/screens/${id}/peer-candidates`).then((c) => call === latest.current && setFound(c))
  }, [id])

  useEffect(() => {
    api<Screen>(`/screens/${id}`).then((s) => {
      setScreen(s)
      keep(Object.fromEntries(s.selected_peers.map((p) => [p.company_id, p])))
      return search()
    }).catch((e: Error) => onError(e.message))
  }, [id, search, onError])

  /** The selection is sent whole, one save at a time, so hidden rows are never dropped or overwritten. */
  const save = () => {
    setSaved('Saving…')
    pending.current++
    queue.current = queue.current.then(async () => {
      const items = Object.values(picksRef.current).map((p) => ({
        company_id: p.company_id, included: p.included, why_note: p.why_note, why_citation_id: p.why_citation_id,
      }))
      try {
        const r = await api<{ items: Selected[] }>(`/screens/${id}/peers`, 'PUT', { items })
        const now = { ...picksRef.current }
        for (const p of r.items) if (now[p.company_id]) now[p.company_id] = { ...p, included: now[p.company_id].included }
        keep(now)
        if (pending.current === 1) setSaved('Saved')  // not while a later click is still queued
      } catch (e) {
        setSaved('Not saved')
        onError((e as Error).message)
      } finally {
        pending.current--
      }
    })
  }

  /** Clicking the pressed button again takes the company out of the selection. */
  const choose = (p: Pickable, included: boolean) => {
    const next = { ...picksRef.current }
    if (next[p.company_id]?.included === included) delete next[p.company_id]
    else next[p.company_id] = { ...p, included }
    keep(next)
    save()
  }

  const addByHand = (c: Company & { id?: number }) => {
    const companyId = c.id ?? c.company_id
    if (companyId === screen?.subject_company_id) return onError('The subject cannot be its own peer.')
    keep({ ...picksRef.current, [companyId]: { ...c, company_id: companyId, included: true, why: { terms: [], forms: [], weak: false, peer: null, subject: null }, why_note: null, why_citation_id: null } })
    save()
  }

  const filter = (key: 'sic_codes' | 'states', value: string) => {
    const change = { [key]: value ? [value] : [] }
    setScreen((s) => s && { ...s, ...change })
    setFound(undefined)
    api<Screen>(`/screens/${id}`, 'PATCH', change).then(search).catch((e: Error) => onError(e.message))
  }

  if (!screen) return <p className="text-sm text-soft">Loading…</p>

  const shown = new Set(found?.items.map((p) => p.company_id))
  const others = Object.values(picks).filter((p) => !shown.has(p.company_id))
  const included = Object.values(picks).filter((p) => p.included).length
  const subject = screen.subject_company

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-serif text-4xl break-words sm:text-5xl">{screen.name}</h1>
        <p className="mt-2 max-w-3xl text-sm text-soft">
          {subject ? (
            <>
              Ranked against {subject.name}’s <a className="src-btn inline-flex items-center" href={subject.filing.document_url} target="_blank" rel="noreferrer">{subject.filing.form} filed {subject.filing.filed_date}</a>
            </>
          ) : <>Typed description: “{screen.business_description}”</>}
          {subject && warning(subject) && <span className="text-amber"> · {warning(subject)}</span>}
        </p>
        {subject && <Successor company={subject} className="mt-1 text-sm" />}
      </div>
      <FilterFields filters={filters} sic={screen.sic_codes[0] ?? ''} state={screen.states[0] ?? ''}
        onSic={(v) => filter('sic_codes', v)} onState={(v) => filter('states', v)} />
      <p className="flex flex-wrap justify-between gap-2 text-sm" aria-live="polite">
        <span data-testid="searched">{found ? `Searching ${found.searched} companies` : 'Searching…'}</span>
        <span><span data-testid="selected">{included} included</span> <span className="text-soft">{saved}</span></span>
      </p>
      <button className="box-btn disabled:text-[#8a8a8a]" disabled={!included || saved === 'Saving…' || saved === 'Not saved'} onClick={onValue}>
        {included ? `open Valuation with ${included} ${included === 1 ? 'peer' : 'peers'}` : 'include a peer to open Valuation'}
      </button>
      {found && found.searched < found.downloaded && <p className="text-xs text-soft" data-testid="not-searched">{notSearched(found)}</p>}
      {!subject && (
        <p className="border border-line p-3 text-sm">
          Starting from a company usually works better than a typed description. To narrow these results, try the industry filter.
        </p>
      )}
      {found?.problem && <p className="border border-amber p-3 text-sm text-amber">{found.problem}</p>}
      {found && !found.problem && found.items.length === 0 && <p className="text-sm text-soft">No company matches these filters.</p>}
      {!!found?.items.length && <PeerTable caption="Top candidates" rows={found.items} ranked picks={picks} onChoose={choose} onWhy={setWhy} />}
      {others.length > 0 && (
        <section>
          <h2 className="sample mb-2 font-sans">Your picks not in the list above</h2>
          <PeerTable caption="Your other picks" rows={others} picks={picks} onChoose={choose} onWhy={setWhy} />
        </section>
      )}
      <div className="max-w-xl">
        <CompanySearch label="Add a peer by hand" onPick={addByHand} onError={onError} />
      </div>
      <Modal open={!!why} onClose={() => setWhy(undefined)} label="Why this peer">
        {why && <WhyPanel peer={why} subject={subject} onClose={() => setWhy(undefined)} />}
      </Modal>
    </div>
  )
}

/** Why fewer companies are searched than were downloaded, in one line. */
function notSearched({ downloaded, unreadable, same_filing, filtered_out }: Candidates) {
  const reasons = [
    unreadable && `${unreadable} with no readable business description`,
    same_filing && (same_filing === 1 ? 'the company you started from' : `${same_filing} sharing the starting company’s filing`),
    filtered_out && `${filtered_out} outside your filters`,
  ].filter(Boolean)
  return `${downloaded} downloaded. Not searched: ${reasons.join(', ')}.`
}

function PeerTable({ caption, rows, ranked, picks, onChoose, onWhy }: {
  caption: string; rows: Pickable[]; ranked?: boolean; picks: Record<number, Selected>
  onChoose: (p: Pickable, included: boolean) => void; onWhy: (p: Peer) => void
}) {
  return (
    <div className="scroll-x" role="region" aria-label={caption} tabIndex={0}>
      {/* roles spelled out: the phone layout changes display, which can drop table semantics */}
      <table role="table" className="sheet peers !text-[13px]">
        <caption className="sr-only">{caption}</caption>
        <thead role="rowgroup">
          <tr role="row"><th scope="col">Use</th><th scope="col" className="!text-left">Company</th><th scope="col" className="!text-left">Why this peer</th><th scope="col" className="!text-left">Industry</th><th scope="col">State</th><th scope="col">10-K filed</th></tr>
        </thead>
        <tbody role="rowgroup">
          {rows.map((p, i) => {
            const pick = picks[p.company_id]?.included
            return (
              <tr role="row" key={p.company_id} className={pick === false ? 'text-[#8a8a8a]' : ''}>
                <td role="cell" className="!py-0.5">
                  <span className="flex items-center gap-1">
                    {ranked && <span className="w-6 text-soft">{i + 1}</span>}
                    {([[true, 'in', 'Include'], [false, 'out', 'Exclude']] as const).map(([value, text, label]) => (
                      <button key={text} className={`${SMALL} ${pick === value ? 'border-amber text-amber' : 'border-[#555]'}`}
                        aria-pressed={pick === value} aria-label={`${label} ${p.name}`} onClick={() => onChoose(p, value)}>
                        {text}
                      </button>
                    ))}
                  </span>
                </td>
                <th role="rowheader" scope="row" className="!text-left !text-white">
                  {p.name}{p.ticker && !p.successor && <span className="text-soft"> {p.ticker}</span>}
                  <Successor company={p} className="text-xs" />
                  {p.cover_ticker && <span className="block text-xs text-soft">{coverTicker(p)}</span>}
                  {warning(p) && <span className="block text-xs text-amber">{warning(p)}</span>}
                </th>
                <td role="cell" className="!py-0.5 !text-left">
                  {p.why.terms.length || p.why.weak ? (
                    <>
                      {p.why.weak && <span className="mr-2 text-amber">weak match</span>}
                      <button className="min-h-8 text-left underline decoration-[#555] underline-offset-4 pointer-coarse:min-h-11 hover:text-amber" aria-label={`Why this peer: ${p.name}`} onClick={() => onWhy(p)}>
                        <span className="max-sm:hidden">{p.why.terms.slice(0, 3).join(', ') || 'see quote'}</span>
                        <span className="sm:hidden">Why this peer</span>
                      </button>
                    </>
                  ) : <span className="text-soft">added by hand</span>}
                </td>
                <td role="cell" className="extra !text-left">{p.sic_description ?? 'NA'}</td>
                <td role="cell" className="extra">{p.state ?? 'NA'}</td>
                <td role="cell" className="extra">{p.filing.filed_date}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

/** The words as quoted, shared ones marked. */
function marked(text: string, terms: string[]): ReactNode {
  const wanted = new Set(terms)
  return text.split(/([A-Za-z]+)/).map((part, i) =>
    wanted.has(part.toLowerCase()) ? <mark key={i} className="bg-transparent text-amber underline underline-offset-4">{part}</mark> : part)
}

function WhyPanel({ peer, subject, onClose }: { peer: Peer; subject: Company | null; onClose: () => void }) {
  const quote = (company: Company, passage: Peer['why']['peer']) => (
    <section className="mt-5">
      <h3 className="sample">{company.name}</h3>
      {passage
        ? <blockquote className="mt-2 border-l border-amber pl-4 font-serif text-xl leading-relaxed text-neutral-200">{marked(passage.passage, peer.why.forms)}</blockquote>
        : <p className="mt-2 text-sm text-soft">No passage found with the shared terms.</p>}
      <a className="src-btn mt-1 inline-flex items-center text-sm" href={company.filing.document_url} target="_blank" rel="noreferrer">
        {company.filing.form} filed {company.filing.filed_date} · {passage?.locator ?? 'Item 1'} · {company.filing.accession_number}
      </a>
    </section>
  )
  return (
    <div className="p-6">
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-serif text-3xl">Why this peer</h2>
        <button className="box-btn !min-h-11 !px-4" onClick={onClose}>close</button>
      </div>
      {peer.why.weak && <p className="mt-4 text-sm text-amber">Weak match: fewer than two useful terms are shared.</p>}
      <Successor company={peer} className="mt-2 text-sm" />
      {warning(peer) && <p className="mt-2 text-sm text-amber">{peer.name}: {warning(peer)}.</p>}
      {peer.why.terms.length > 0 && <p className="mt-4 text-sm text-soft">Main shared terms: <span className="text-white">{peer.why.terms.join(', ')}</span></p>}
      {subject ? quote(subject, peer.why.subject) : <p className="mt-3 text-xs text-soft">You typed the description, so only the peer's 10-K is quoted.</p>}
      {quote(peer, peer.why.peer)}
    </div>
  )
}
