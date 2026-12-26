import type { Company } from './api.ts'

/** One warning per company: a missing ticker says more than the age of the filing. */
export const warning = (c: Company) =>
  c.unlisted ? 'not in SEC’s current ticker list, may no longer be listed'
    : !c.old_filing ? null : c.successor ? 'old filing' : 'old filing, may no longer be listed'

/** The new ticker of a company that was replaced, with the filing that says so. */
export function Successor({ company: c, className }: { company: Company; className?: string }) {
  return c.successor && (
    <span className={`block text-soft ${className ?? ''}`}>
      {c.ticker} · now {c.successor.name}, per{' '}
      <a className="src-btn inline-flex items-center" href={c.successor.document_url} target="_blank" rel="noreferrer">8-K12B filed {c.successor.filed_date}</a>
    </span>
  )
}
