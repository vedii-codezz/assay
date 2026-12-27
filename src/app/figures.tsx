/** Figures, their NA reasons and the dialog of inputs, shared by Valuation and Precedent Deals. No maths here. */
import { type Citation, type Figure, type Input, type Metric } from './api.ts'
import { byColour } from './flags.ts'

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

export type Open = (title: string, figure: Figure, metric?: Metric) => void

/** A figure that opens its inputs; NA and NM show why. */
export function Value({ figure: f, title, metric, onOpen, large }: { figure: Figure; title: string; metric?: Metric; onOpen: Open; large?: boolean }) {
  const text = f.value === null ? f.status : show(f.value, unitOf(f), metric)
  return (
    <span className="inline-block">
      <button className={`src-btn ${large ? 'text-xl sm:text-2xl' : ''}`} aria-label={`${title}: ${text}, show inputs`} onClick={() => onOpen(title, f, metric)}>
        {text}
      </button>
      {f.value === null && <span className={`block max-w-56 text-xs whitespace-normal ${f.na_reason === 'no_price' ? 'text-soft' : 'text-amber'}`}>{reason(f)}</span>}
    </span>
  )
}

function Source({ citation: c }: { citation: Citation }) {
  if (c.source_type === 'user_input') {
    return <span className="block text-xs text-soft">entered by you{c.price_date && ` · price of ${c.price_date}`}{c.note && c.note !== 'entered by you' && ` · ${c.note}`}</span>
  }
  return (
    <span className="block text-xs break-words text-soft">
      <a className="src-btn inline-flex items-center" href={c.document_url} target="_blank" rel="noreferrer">{c.form} filed {c.filed_date}</a>
      {' '}{c.accession_number} · {c.label ?? c.xbrl_tag}{c.period_end && ' · '}{c.period_end && `${c.period_start ? `${c.period_start} to ` : 'at '}${c.period_end}`}
    </span>
  )
}

/** The inputs of one figure. A calculated input opens its own; an average's inputs are the rows' multiples. */
export function Trail({ path, resolve, onOpen, onBack, onClose }: {
  path: { title: string; figure: Figure; metric?: Metric }[]; resolve: (i: Input) => Figure | undefined; onOpen: Open; onBack: () => void; onClose: () => void
}) {
  const { metric } = path[0] // the figure first opened: every ratio under it is the same multiple
  const { title, figure: f } = path[path.length - 1]
  return (
    <div className="p-4 sm:p-6">
      <div className="flex items-start justify-between gap-3">
        <h2 className="font-serif text-3xl break-words">{title}</h2>
        <span className="flex gap-2">
          {path.length > 1 && <button className={BTN} onClick={onBack}>back</button>}
          <button className={BTN} onClick={onClose}>close</button>
        </span>
      </div>
      <p className="mt-3 text-xl">{f.value === null ? f.status : show(f.value, unitOf(f), metric)}</p>
      {f.na_detail && <p className="text-sm break-words text-amber">{words(f.na_detail)}</p>}
      {f.formula && <p className="mt-1 text-sm break-words text-soft">= {words(f.formula)}</p>}
      {f.review_status === 'needs_review' && <p className="mt-2 text-sm text-soft">Needs review: no person has checked this</p>}
      <Flags codes={f.flags} className="mt-2 text-sm" />
      {f.review.length > 0 && <ul className="mt-1 list-disc pl-5 text-xs text-soft">{f.review.map((r) => <li key={r}>{r}</li>)}</ul>}
      {f.inputs.length > 0 && (
        <ul className="mt-4 border-t border-line" aria-label="Inputs">
          {f.inputs.map((i, n) => {
            const from = resolve(i)
            return (
              <li key={n} className="border-b border-line py-2 text-sm">
                <span className="flex items-center justify-between gap-3">
                  <span className="min-w-0 break-words">{words(i.name)}</span>
                  {from
                    ? <button className="src-btn" aria-label={`Inputs of ${words(i.name)}`} onClick={() => onOpen(words(i.name), from)}>{from.value === null ? from.status : show(from.value, i.unit, metric)}</button>
                    : <span>{show(i.value, i.unit, metric)}</span>}
                </span>
                {i.citation && <Source citation={i.citation} />}
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
