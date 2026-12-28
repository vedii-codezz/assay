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

export type Citation = {
  source_type?: 'user_input'; note?: string; price_date?: string
  form?: string; filed_date?: string; accession_number?: string; document_url?: string; xbrl_tag?: string; label?: string | null
  period_start?: string | null; period_end?: string; filing_period_end?: string
}
export type Figure = {
  value: number | null; status: 'ok' | 'NA' | 'NM'; na_reason: string | null; na_detail: string | null; formula: string | null; unit?: string
  flags: string[]; review: string[]; inputs: Input[]; review_status?: string
}
export type Input = { name: string; value: number | null; unit: string; citation: Citation | null; from?: Figure }
export type Price = { price_date: string; close: number; note: string }
export type Row = {
  company: Company; fetched: boolean; data_problem: string | null; in_average: boolean; price: Price | null; period_end: string | null
  ebitda_basis: string | null; enterprise_value: Figure; ev_revenue: Figure; ev_ebitda: Figure; pe: Figure; flags: string[]; needs_review: string[]
  buyout: { form: string; filed_date: string; document_url: string } | null
}
export type Metric = 'ev_ebitda' | 'ev_revenue' | 'pe'
export type Method = 'harmonic' | 'median' | 'mean'
type Stat = 'harmonic_mean' | 'median' | 'mean' | 'q1' | 'q3' | 'multiple_without_low' | 'multiple_without_high'
type Implied = 'implied_enterprise_value' | 'implied_equity_value' | 'implied_value_per_share' | 'sensitivity_low' | 'sensitivity_high'
  | 'range_low' | 'range_low_enterprise_value' | 'range_low_equity_value' | 'range_high' | 'range_high_enterprise_value' | 'range_high_equity_value'
export type Valued = Record<Stat | Implied, Figure> & {
  metric: Metric; average_method: Method; n_used: number; n_total: number; flags: string[]; implied_flags: string[]; rows: Row[]; sec_configured: boolean
  needs_review: { ebitda: number; net_debt: number; share_count: number }; screen: { id: number; name: string }
  subject: {
    name: string; company: Company | null; fetched: boolean; data_problem: string | null; price: Price | null
    figures: Record<string, Figure>; inputs: Record<string, { value: number; note: string }>
  }
}

export type Deal = {
  deal_id: string; target_name: string; acquirer_name: string; announced_date: string; review_status: string; called_off: { date: string; document_url: string; passage: string; passage_url: string } | null; note: string | null
  proxy: { form: string; filed_date: string; document_url: string }; announcement_passage: string; buyer_passage: string
  enterprise_value: Figure; ev_revenue: Figure; ev_ebitda: Figure
}
export type DealStats = { n_used: number; n_total: number; median: Figure; harmonic_mean: Figure; q1: Figure; q3: Figure }
export type Deals = { items: Deal[]; total: number; summary: Record<'ev_revenue' | 'ev_ebitda', DealStats> }

/** True at /demo, which answers from saved files (demo.ts). */
export const DEMO = typeof location !== 'undefined' && /^\/demo(\/|$)/.test(location.pathname)

const DOWN = 'The local API is not answering. Start it with: uvicorn api.main:app'

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  if (DEMO) return (await import('./demo.ts')).demoApi<T>(path, method, body)
  let response: Response
  let data
  try {
    response = await fetch('/api/v1' + path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
    data = response.status === 204 ? undefined : await response.json()
  } catch {
    throw new Error(DOWN)
  }
  if (!response.ok) throw Object.assign(new Error(data.error?.message ?? DOWN), { code: data.error?.code as string | undefined })
  return data as T
}

/** A row of GET /screens. */
export type SavedScreen = { id: number; name: string; subject_name: string; as_of_date: string; peer_count: number }
