/** Figures, their NA reasons and the Source Trail panel, shared by Valuation and Precedent Deals. No maths here. */
import { Fragment } from 'react'
import { type Citation, type Figure, type Input, type Metric } from './api.ts'
import { byColour, REASONS } from './flags.ts'

export const BTN = 'min-h-11 border border-[#555] px-3 text-xs hover:border-amber hover:text-amber disabled:text-[#8a8a8a]'
export const words = (code: string) => code.replaceAll('_', ' ').replace(/\bebitda\b/gi, 'EBITDA').replace(/\bev\b/gi, 'EV')
export const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
const FLAGS: Record<string, string> = {
  old_price: 'price is over 30 days old',
  near_zero_denominator: 'near-zero denominator',
  stretches_range: 'stretches the range: thin EBITDA',
  average_outside_range: 'the chosen average is outside Q1 to Q3',
}

/** Flags in words: the ones that could change a value in amber, the routine ones in grey. */
export function Flags({ codes, className, end = '' }: { codes: string[]; className: string; end?: string }) {
  return byColour(codes).map((group, routine) => group.length > 0 && (
    <span key={routine} data-flags={routine ? 'routine' : 'warning'} className={`block ${className} ${routine ? 'text-soft' : 'text-amber'}`}>
      {capital(group.map((c) => FLAGS[c] ?? words(c)).join(', '))}{end}
    </span>
  ))
}

/** One plain sentence from the backend's reason ("a: b: finance_lease: …"); the dialog shows it in full. */
export function reason(f: Figure) {
  const parts = (f.na_detail ?? '').split(': ')
  const detail = parts.pop() ?? ''
  const name = words(parts.pop() ?? '')
  if (f.na_reason === 'no_price') return 'No share price entered'
  if (f.na_reason === 'negative_denominator') return `${capital(name)} is negative`
  if (f.na_reason === 'zero_denominator') return `${capital(name)} is zero`
  if (f.na_reason === 'denominator_under_1pct') return `${capital(name)} is under 1% of revenue`
  const short = /^(\d+) usable, (\d+) needed$/.exec(detail)
  if (short) return short[1] === '0' ? 'No peer has a usable multiple' : `Needs ${short[2]} usable multiples, has ${short[1]}`
  if (detail === 'not entered') return name ? `No ${name}` : 'Not entered'
  return capital(words(detail))
}
const number = (v: number, digits = 0) => v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })

/** Rounded here, for display only. A ratio does not say which multiple it is: the caller does. */
export function show(value: number | null, unit = 'currency', metric?: Metric) {
  if (value === null) return 'NA'
  if (unit === 'ratio') return `${number(value, metric === 'ev_revenue' ? 2 : 1)}x`
  if (unit === 'shares') return number(value)
  const sign = value < 0 ? '−' : ''
  const size = Math.abs(value)
  if (unit === 'USD/shares') return `${sign}$${number(size, 2)}`
  return size >= 1e6 ? `${sign}$${number(size / 1e6, 1)}m` : `${sign}$${number(size)}`
}
const unitOf = (f: Figure) => f.unit ?? f.inputs[0]?.unit ?? 'currency'

/** What the panel shows: a figure, or a fact with the passage it was read from. */
export type Item = {
  title: string; company?: string; metric?: Metric; figure?: Figure
  fact?: { value: string; quote: string; filing: { form: string; filed_date: string; document_url: string } }
}
export type Open = (title: string, figure: Figure, metric?: Metric, company?: string) => void

/** A figure that opens its source; NA and NM show why. */
export function Value({ figure: f, title, metric, company, onOpen, large }: { figure: Figure; title: string; metric?: Metric; company?: string; onOpen: Open; large?: boolean }) {
  const text = f.value === null ? f.status : show(f.value, unitOf(f), metric)
  return (
    <span className="inline-block">
      <button className={`src-btn ${large ? 'text-xl sm:text-2xl' : ''}`} aria-label={`${title}: ${text}, show source`} onClick={() => onOpen(title, f, metric, company)}>
        {text}
      </button>
      {f.value === null && <span className={`block max-w-56 text-xs whitespace-normal ${f.na_reason === 'no_price' ? 'text-soft' : 'text-amber'}`}>{reason(f)}</span>}
    </span>
  )
}

const MISSING = 'source detail not available'

/** The stored details of one source. What is not stored says so; nothing is worked out or guessed. */
function Source({ citation: c, company }: { citation: Citation; company?: string }) {
  const typed = c.source_type === 'user_input'
  const period = c.period_end ? `${c.period_start ? `${c.period_start} to ` : 'at '}${c.period_end}`
    : c.filing_period_end ? `the filing’s period ends ${c.filing_period_end}` : MISSING
  const rows: [string, string][] = typed
    ? [['Source', 'entered by you'], ['Date', c.price_date ?? MISSING], ['Note', c.note ?? MISSING]]
    : [['Company', company ?? MISSING], ['Period', period], ['Filing', c.form ? `${c.form} filed ${c.filed_date}` : MISSING],
       ['Tag or quote', [c.xbrl_tag, c.label].filter(Boolean).join(' · ') || MISSING], ['Accession number', c.accession_number ?? MISSING]]
  return (
    <div className="mt-1 text-xs text-soft">
      <dl className="grid grid-cols-[7rem_minmax(0,1fr)] gap-x-2 gap-y-0.5 break-words">
        {rows.map(([name, value]) => <Fragment key={name}><dt>{name}</dt><dd className="text-neutral-200">{value}</dd></Fragment>)}
      </dl>
      {!typed && (c.document_url
        ? <a className="src-btn inline-flex items-center" href={c.document_url} target="_blank" rel="noreferrer">open the filing</a>
        : <p>Filing link: {MISSING}</p>)}
    </div>
  )
}

/** Several lines under one name are one term of the formula. */
const bracketed = (v: string[]) => (v.length > 1 ? `(${v.join(' + ')})` : v[0])

const PERIOD = /(full year|year to date a year earlier|year to date|FY|current YTD|prior YTD)$/

/** The calculations under a figure, deepest first, each with the numbers put into its formula. */
function steps(f: Figure, name: string, metric?: Metric, seen = new Set<string>()): { name: string; formula: string; numbers: string; result: string }[] {
  if (!f.formula || f.formula === 'entered') return []
  const before = f.inputs.flatMap((i) => (i.from ? steps(i.from, words(i.name), metric, seen) : []))
  const formula = words(f.formula)
  // inputs under the same name are added together
  const values = new Map<string, string[]>()
  for (const i of f.inputs) {
    // a twelve months’ part is named after its figure and its period; the formula names the period alone
    const name_ = words(i.name).replaceAll(', ', ' ')
    const key = PERIOD.exec(name_)?.[0] ?? name_
    const value = i.value === null ? i.from?.status ?? 'NA' : show(i.value, i.unit, metric)
    values.set(key, [...(values.get(key) ?? []), value])
  }
  // longest name first, so "year to date" does not swallow "year to date a year earlier"
  const names = [...values.keys()].sort((a, b) => b.length - a.length)
  let numbers = formula
  const all = names.map((key, n) => {
    const there = numbers.includes(key)
    numbers = numbers.replaceAll(key, `{${n}}`)
    return there
  }).every(Boolean)
  numbers = all ? numbers.replace(/\{(\d+)\}/g, (_, n) => bracketed(values.get(names[Number(n)])!))
    : f.inputs.map((i) => (i.value === null ? i.from?.status ?? 'NA' : show(i.value, i.unit, metric))).join(formula.startsWith('sum') || (formula.includes(' + ') && !/[−×÷]/.test(formula)) ? ' + ' : ', ')
  const step = { name, formula, numbers, result: f.value === null ? f.status : show(f.value, unitOf(f), metric) }
  if (seen.has(name + numbers)) return before
  seen.add(name + numbers)
  return [...before, step]
}

/** Source Trail: the panel behind a figure. A calculated input opens its own; an average's inputs are the rows' multiples. */
export function SourceTrail({ path, resolve, onOpen, onBack, onClose }: {
  path: Item[]; resolve: (i: Input) => Figure | undefined; onOpen: Open; onBack: () => void; onClose: () => void
}) {
  const { metric } = path[0] // the figure first opened: every ratio under it is the same multiple
  const { title, company, figure: f, fact } = path[path.length - 1]
  const worked = f ? steps(f, words(title.split(': ').pop()!), metric) : []
  return (
    <div className="p-4 sm:p-6">
      <div className="flex items-start justify-between gap-3">
        <h2 className="min-w-0 font-serif text-3xl break-words">{title}</h2>
        <span className="flex gap-2">
          {path.length > 1 && <button className={BTN} onClick={onBack}>back</button>}
          <button className={BTN} autoFocus onClick={onClose}>close</button>
        </span>
      </div>
      {fact && (
        <>
          <p className="mt-3 text-xl">{fact.value}</p>
          <blockquote className="mt-3 border-l border-amber pl-4 font-serif text-lg leading-relaxed text-neutral-200">{fact.quote}</blockquote>
          <p className="mt-2 text-sm text-soft">{company} · {fact.filing.form} filed {fact.filing.filed_date}</p>
          <a className="src-btn inline-flex items-center text-sm" href={fact.filing.document_url} target="_blank" rel="noreferrer">open the filing</a>
          <p className="mt-2 text-sm text-soft">Needs review: no person has checked this</p>
        </>
      )}
      {f && (
        <>
          <p className="mt-3 text-xl">{f.value === null ? f.status : show(f.value, unitOf(f), metric)}</p>
          {f.value === null && <p className="text-sm break-words text-amber">{f.na_detail ? words(f.na_detail) : MISSING}</p>}
          {f.review_status === 'needs_review' && <p className="mt-2 text-sm text-soft">Needs review: no person has checked this</p>}
          {f.flags.map((c) => (
            <p key={c} className="mt-2 text-sm">
              <Flags codes={[c]} className="" />
              <span className="block text-xs text-soft">{REASONS[c] ?? MISSING}</span>
            </p>
          ))}
          {f.review.length > 0 && <ul className="mt-1 list-disc pl-5 text-xs text-soft">{f.review.map((r) => <li key={r}>{r}</li>)}</ul>}
          {worked.length > 0 && (
            <section className="mt-4">
              <h3 className="sample">How it is worked out</h3>
              <ol className="mt-1 list-decimal pl-5 text-sm">
                {worked.map((s, n) => (
                  <li key={n} className="mt-1 break-words">
                    {s.name} = {s.formula}
                    <span className="block text-soft">{s.numbers} → <span className="text-white">{s.result}</span></span>
                  </li>
                ))}
              </ol>
            </section>
          )}
          {f.inputs.length > 0 && (
            <ul className="mt-4 border-t border-line" aria-label="Inputs">
              {f.inputs.map((i, n) => {
                const from = resolve(i)
                return (
                  <li key={n} className="border-b border-line py-2 text-sm">
                    <span className="flex items-center justify-between gap-3">
                      <span className="min-w-0 break-words">{words(i.name)}</span>
                      {from
                        ? <button className="src-btn" aria-label={`Source of ${words(i.name)}`}
                            onClick={() => onOpen(words(i.name), from, metric, f.formula?.includes('multiples') ? i.name : company)}>
                            {from.value === null ? from.status : show(from.value, i.unit, metric)}
                          </button>
                        : <span>{show(i.value, i.unit, metric)}</span>}
                    </span>
                    {i.citation ? <Source citation={i.citation} company={company} /> : !from && <p className="mt-1 text-xs text-soft">{MISSING}</p>}
                  </li>
                )
              })}
            </ul>
          )}
        </>
      )}
    </div>
  )
}
