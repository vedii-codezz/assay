export type Filing = { accession_number: string; form: string; filed_date: string; period_end: string; document_url: string }
export type Company = {
  company_id: number; cik: string; ticker: string | null; cover_ticker: string | null; name: string; state: string | null
  sic_code: string | null; sic_description: string | null; filing: Filing; old_filing: boolean; unlisted: boolean
  successor: { name: string; filed_date: string; accession_number: string; document_url: string; passage: string } | null
}
export type Passage = { citation_id: number; passage: string; locator: string }
export type Why = { terms: string[]; forms: string[]; weak: boolean; peer: Passage | null; subject: Passage | null }
export type Peer = Company & { why: Why; why_note: string | null; why_citation_id: number | null }
export type Selected = Peer & { included: boolean }
export type Screen = {
  id: number; name: string; subject_name: string; subject_company_id: number | null; business_description: string
  sic_codes: string[]; states: string[]; subject_company: Company | null; selected_peers: Selected[]
}
export type Candidates = { items: Peer[]; searched: number; downloaded: number; unreadable: number; same_filing: number; filtered_out: number; basis: 'company_10k' | 'typed_description'; problem: string | null }
export type Filters = { sic: { code: string; description: string | null; count: number }[]; states: { code: string; count: number }[]; companies: number }

const DOWN = 'The local API is not answering. Start it with: uvicorn api.main:app'

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  let data
  try {
    response = await fetch('/api/v1' + path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
    data = await response.json()
  } catch {
    throw new Error(DOWN)
  }
  if (!response.ok) throw new Error(data.error?.message ?? DOWN)
  return data as T
}

/** A row of the saved-screens list. docs/API.md has no such endpoint yet. */
export type SavedScreen = { id: number; name: string; subject_name: string; as_of_date: string; peer_count: number }

export type Metric = 'ev_ebitda' | 'ev_revenue' | 'pe'
export type Method = 'harmonic' | 'median' | 'mean'
/** A number that may be missing (docs/API.md, Figure), without its inputs. */
export type Figure = { value: number | null; status: 'ok' | 'NA' | 'NM'; na_reason: string | null; na_detail: string | null; flags: string[] }
export type Row = {
  company: { company_id: number; name: string }; price: { close: number; price_date: string } | null
  enterprise_value: Figure; ev_revenue: Figure; ev_ebitda: Figure; pe: Figure; flags: string[]; needs_review: string[]
}
type Summary = 'harmonic_mean' | 'median' | 'mean' | 'q1' | 'q3' | 'multiple_without_low' | 'multiple_without_high'
  | 'implied_enterprise_value' | 'implied_equity_value' | 'implied_value_per_share' | 'sensitivity_low' | 'sensitivity_high'
  | 'range_low' | 'range_low_enterprise_value' | 'range_low_equity_value' | 'range_high' | 'range_high_enterprise_value' | 'range_high_equity_value'
/** GET /screens/{id}/valuation, as the Valuation backend (pull request 11) returns it. */
export type Valued = Record<Summary, Figure> & {
  rows: Row[]; n_used: number; n_total: number; flags: string[]; needs_review: { ebitda: number; net_debt: number; share_count: number }
}
