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
