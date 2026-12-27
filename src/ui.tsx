import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { subject, type Filing } from './sampleData.ts'
import { METRICS, companyEv, dealEv, dealMultiple, marketCap, usd, usdm, x } from './valuation.ts'
import type { Company, Deal } from './sampleData.ts'
import type { Metric } from './valuation.ts'

export function Mark({ className = 'h-7 w-7' }) {
  return (
    <svg viewBox="0 0 32 32" className={className} fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden="true">
      <rect x="1" y="1" width="30" height="30" />
      <path d="M10 5.5h12l4.500 4.500v12l-4.500 4.500H10L5.500 22V10z" />
      <path d="M11 22l5-12 5 12M13 18h6" />
    </svg>
  )
}

export const Logo = () => (
  <span className="flex items-center gap-3">
    <Mark />
    <span className="text-base font-medium tracking-[0.5em]">ASSAY</span>
  </span>
)

/** Native modal: Escape closes it and focus returns to the opener. */
export function Modal({ open, onClose, label, className, children }: { open: boolean; onClose: () => void; label: string; className?: string; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])
  // The close event arrives a frame late. Escape is told at once (cancel), and a late close event from a panel
  // already reopened is ignored: either could otherwise shut the panel just opened.
  return (
    <dialog ref={ref} className={className} aria-label={label} onCancel={onClose} onClose={() => ref.current?.open || onClose()}
      onClick={(e) => e.target === ref.current && onClose()}>
      {open && children}
    </dialog>
  )
}

export type Source = { title: string; filing: Filing; passage: ReactNode; working: string }

export const Hi = ({ children }: { children: ReactNode }) => <mark className="bg-transparent text-amber underline underline-offset-4">{children}</mark>

export function FilingPassage({ source }: { source: Source }) {
  const f = source.filing
  return (
    <>
      <p className="sample">Sample data · fictional filing</p>
      <p className="mt-3 text-sm text-soft">
        {f.form} · accession {f.accession} · page {f.page}
      </p>
      <blockquote className="mt-5 border-l border-amber pl-5 font-serif text-xl leading-relaxed text-neutral-200">{source.passage}</blockquote>
      <p className="mt-5 border-t border-line pt-4 text-sm text-soft">{source.working}</p>
    </>
  )
}

const metricLabel = (m: Metric) => METRICS.find((k) => k.id === m)!.label

type Figures = { operatingIncome: number; da: number; ebitda: number }
const ebitdaParts = (f: Figures) =>
  `EBITDA = operating ${f.operatingIncome < 0 ? 'loss' : 'income'} ${usdm(f.operatingIncome)} + D&A ${usdm(f.da)} = ${usdm(f.ebitda)}`

/** "operating income of $45m", or "an operating loss of $14m". */
const earned = (n: number, what: 'operating' | 'net') => (
  <>
    {n < 0 ? (what === 'net' ? 'a net loss of ' : 'an operating loss of ') : `${what} income of `}
    <Hi>{usdm(Math.abs(n))}</Hi>
  </>
)

export function dealSource(d: Deal, m: Metric): Source {
  const ev = dealEv(d)
  const bridge = d.netDebt < 0 ? `net cash of ${usdm(-d.netDebt)}` : `net debt of ${usdm(d.netDebt)}`
  const label = metricLabel(m)
  const value = dealMultiple(d, m)
  const top = m === 'pe' ? d.equityValue : ev
  const driver = m === 'pe' ? d.netIncome : m === 'evEbitda' ? d.ebitda : d.revenue
  const parts = m === 'evEbitda' ? `${ebitdaParts(d)}. ` : ''
  return {
    title: `${d.target}: ${label}`,
    filing: d.filing,
    passage: (
      <p>
        {d.acquirer} agreed to acquire {d.target} for an equity value of <Hi>{usdm(d.equityValue)}</Hi>. Including {bridge}, the implied enterprise
        value is <Hi>{usdm(ev)}</Hi>. For {d.filing.period}, {d.target} reported revenue of <Hi>{usdm(d.revenue)}</Hi>, {earned(d.operatingIncome, 'operating')},
        depreciation and amortization of <Hi>{usdm(d.da)}</Hi> and {earned(d.netIncome, 'net')}.
      </p>
    ),
    working:
      value === null
        ? `${parts}${label} is NM (not meaningful): ${m === 'pe' ? `net income is ${usdm(driver)}, a net loss` : `EBITDA is ${usdm(driver)}`}, and a multiple of zero or negative earnings means nothing.`
        : `${parts}${label} = ${m === 'pe' ? `equity value ${usdm(top)} ÷ net income ${usdm(driver)}` : `${usdm(top)} ÷ ${usdm(driver)}`} = ${x(value)}`,
  }
}

export function companySource(c: Company, m: Metric): Source {
  const ev = companyEv(c)
  const driver = m === 'evEbitda' ? c.ebitda : m === 'evRevenue' ? c.revenue : c.netIncome
  const top = m === 'pe' ? marketCap(c) : ev
  const label = metricLabel(m)
  return {
    title: `${c.name}: ${label}`,
    filing: c.filing,
    passage: (
      <p>
        For {c.filing.period}, {c.name} reported revenue of <Hi>{usdm(c.revenue)}</Hi>, {earned(c.operatingIncome, 'operating')}, depreciation and
        amortization of <Hi>{usdm(c.da)}</Hi> and {earned(c.netIncome, 'net')}. It had <Hi>{c.shares}m</Hi> diluted shares, total debt of{' '}
        <Hi>{usdm(c.debt)}</Hi> and cash of <Hi>{usdm(c.cash)}</Hi>.
      </p>
    ),
    working: `Sample share price ${usd(c.price)}, market cap ${usdm(marketCap(c))}. ${m === 'pe' ? '' : `EV = market cap + debt − cash = ${usdm(ev)}. `}${m === 'evEbitda' ? `${ebitdaParts(c)}. ` : ''}${label} = ${usdm(top)} ÷ ${usdm(driver)} = ${x(top / driver)}`,
  }
}

export const subjectLine = `${subject.name} · revenue ${usdm(subject.revenue)} · EBITDA ${usdm(subject.ebitda)} (operating income ${usdm(subject.operatingIncome)} + D&A ${usdm(subject.da)}) · net income ${usdm(subject.netIncome)}`

const SourceContext = createContext<(s: Source) => void>(() => {})
export const useSource = () => useContext(SourceContext)

export function SourceProvider({ children }: { children: ReactNode }) {
  const [source, setSource] = useState<Source | null>(null)
  return (
    <SourceContext.Provider value={setSource}>
      {children}
      <Modal open={!!source} onClose={() => setSource(null)} label={source?.title ?? 'Source'}>
        {source && (
          <div className="p-6 sm:p-8">
            <div className="mb-4 flex items-start justify-between gap-4">
              <h3 className="text-base font-medium">{source.title}</h3>
              <button className="box-btn !min-h-11 !px-4" onClick={() => setSource(null)}>
                close
              </button>
            </div>
            <FilingPassage source={source} />
          </div>
        )}
      </Modal>
    </SourceContext.Provider>
  )
}
