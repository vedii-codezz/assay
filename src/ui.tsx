import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { subject, type Filing } from './sampleData.ts'
import { companyEv, dealEv, marketCap, usd, usdm, x } from './valuation.ts'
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
export function Modal({ open, onClose, label, children }: { open: boolean; onClose: () => void; label: string; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])
  return (
    <dialog ref={ref} aria-label={label} onClose={onClose} onClick={(e) => e.target === ref.current && onClose()}>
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

export function dealSource(d: Deal, m: Metric): Source {
  const ev = dealEv(d)
  const bridge = d.netDebt < 0 ? `net cash of ${usdm(-d.netDebt)}` : `net debt of ${usdm(d.netDebt)}`
  return {
    title: `${d.target}: ${m === 'pe' ? 'P / E' : m === 'evEbitda' ? 'EV / EBITDA' : 'EV / Revenue'}`,
    filing: d.filing,
    passage: (
      <p>
        {d.acquirer} agreed to acquire {d.target} for an equity value of <Hi>{usdm(d.equityValue)}</Hi>. Including {bridge}, the implied enterprise
        value is <Hi>{usdm(ev)}</Hi>. For {d.filing.period}, {d.target} reported revenue of <Hi>{usdm(d.revenue)}</Hi>, adjusted EBITDA of{' '}
        <Hi>{usdm(d.ebitda)}</Hi> and net income of <Hi>{usdm(d.netIncome)}</Hi>.
      </p>
    ),
    working:
      m === 'pe'
        ? `P / E = equity value ${usdm(d.equityValue)} ÷ net income ${usdm(d.netIncome)} = ${x(d.equityValue / d.netIncome)}`
        : `${m === 'evEbitda' ? 'EV / EBITDA' : 'EV / Revenue'} = ${usdm(ev)} ÷ ${usdm(m === 'evEbitda' ? d.ebitda : d.revenue)} = ${x(ev / (m === 'evEbitda' ? d.ebitda : d.revenue))}`,
  }
}

export function companySource(c: Company, m: Metric): Source {
  const ev = companyEv(c)
  const driver = m === 'evEbitda' ? c.ebitda : m === 'evRevenue' ? c.revenue : c.netIncome
  const top = m === 'pe' ? marketCap(c) : ev
  const label = m === 'pe' ? 'P / E' : m === 'evEbitda' ? 'EV / EBITDA' : 'EV / Revenue'
  return {
    title: `${c.name}: ${label}`,
    filing: c.filing,
    passage: (
      <p>
        For {c.filing.period}, {c.name} reported revenue of <Hi>{usdm(c.revenue)}</Hi>, adjusted EBITDA of <Hi>{usdm(c.ebitda)}</Hi> and net income of{' '}
        <Hi>{usdm(c.netIncome)}</Hi>. It had <Hi>{c.shares}m</Hi> diluted shares, total debt of <Hi>{usdm(c.debt)}</Hi> and cash of{' '}
        <Hi>{usdm(c.cash)}</Hi>.
      </p>
    ),
    working: `Sample share price ${usd(c.price)}, market cap ${usdm(marketCap(c))}. ${m === 'pe' ? '' : `EV = market cap + debt − cash = ${usdm(ev)}. `}${label} = ${usdm(top)} ÷ ${usdm(driver)} = ${x(top / driver)}`,
  }
}

export const subjectLine = `${subject.name} · revenue ${usdm(subject.revenue)} · EBITDA ${usdm(subject.ebitda)} · net income ${usdm(subject.netIncome)}`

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
