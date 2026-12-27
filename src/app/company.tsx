import type { Company } from './api.ts'
import { warning } from './flags.ts'

export { warning }

/** The new ticker of a company that was replaced, with the filing that says so. */
export function Successor({ company: c, className }: { company: Company; className?: string }) {
  return c.successor && (
    <span className={`block text-soft ${className ?? ''}`}>
      {c.ticker} · now {c.successor.name}, per{' '}
      <a className="src-btn inline-flex items-center" href={c.successor.document_url} target="_blank" rel="noreferrer">8-K12B filed {c.successor.filed_date}</a>
    </span>
  )
}
