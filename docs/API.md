# API

The Peer Finder and Valuation endpoints below, and `GET /deals`, are built (`api/main.py`). Everything else is planned. Base path: `/api/v1`. JSON in and out. Fields are defined in [DATA_MODEL.md](DATA_MODEL.md).

- Authentication: none in the MVP (single user, bind to localhost). Add it before anyone else gets access.
- Money is in whole currency units.
- `calc` marks a calculated field.

## Endpoints

| Feature | Method | Path |
| --- | --- | --- |
| Peer Finder | GET | `/companies` |
| Peer Finder | GET | `/filters` |
| Peer Finder | GET | `/screens` |
| Peer Finder | POST | `/screens` |
| Peer Finder | GET | `/screens/{screen_id}` |
| Peer Finder | PATCH | `/screens/{screen_id}` |
| Peer Finder | GET | `/screens/{screen_id}/peer-candidates` |
| Peer Finder | PUT | `/screens/{screen_id}/peers` |
| Valuation | POST, DELETE | `/companies/{company_id}/prices` |
| Valuation | POST | `/companies/{company_id}/financials` |
| Valuation | PUT | `/screens/{screen_id}/valuation-peers/{company_id}` |
| Valuation | PUT | `/screens/{screen_id}/subject-inputs` |
| Precedent Deals | GET | `/deals` |
| Precedent Deals | GET | `/screens/{screen_id}/deal-candidates` |
| Precedent Deals | PUT | `/screens/{screen_id}/deals` |
| Precedent Deals | PATCH | `/deal-metrics/{deal_metric_id}` |
| Valuation | GET | `/screens/{screen_id}/valuation` |
| Source Trail | GET | `/citations/{citation_id}` |
| Excel Export | GET | `/screens/{screen_id}/export.xlsx` |

## Shared shapes

**Figure**: every number that may be missing.

```json
{
  "value": 12.2, "status": "ok", "na_reason": null, "citation_ids": [101, 102], "flags": [],
  "formula": "enterprise_value ÷ ebitda",
  "inputs": [
    { "name": "enterprise_value", "value": 1400000000, "unit": "currency", "citation_id": null },
    { "name": "total_debt", "value": 220000000, "unit": "currency", "citation_id": 101 }
  ]
}
```

- EBITDA and net debt Figures also carry `review_status` (`needs_review` or `verified`) and `lines`, the signed lines that sum to the value, each with its source ([DATA_MODEL.md](DATA_MODEL.md#review-of-ebitda-and-net-debt)). No endpoint to set `verified` for company figures is defined yet (TODO).
- `flags` lists warnings (see [DATA_MODEL.md](DATA_MODEL.md#flags)); it may be empty.
- `status` is `ok`, `NM` (zero or negative denominator or enterprise value) or `NA` (data missing). `citation_ids` lists the citations of all raw inputs, including indirect ones.
- `formula` and `inputs` are null and empty for a raw value. An input with `citation_id: null` is itself calculated.
- Examples below leave out `formula`, `inputs` and empty `flags`, and shorten `citation_ids`, to save space. Real responses always include them in full.

**Error**

```json
{ "error": { "code": "not_found", "message": "Screen 7 does not exist." } }
```

| HTTP | `code` | Meaning |
| --- | --- | --- |
| 400 | `invalid_request` | Bad or missing field |
| 404 | `not_found` | Unknown id |
| 422 | `no_peers_selected` | Valuation or export with nothing selected |
| 500 | `internal_error` | Unexpected failure |
| 502 | `sec_unavailable` | SEC could not be read (400 when `SEC_USER_AGENT` is not set) |

A missing or meaningless figure is not an error: it is a Figure with `status: "NA"` or `"NM"` and a `na_reason`.

## Peer Finder

A **company** in responses is `{ "company_id", "cik", "ticker", "name", "state", "sic_code", "sic_description", "filing": { "accession_number", "form", "filed_date", "period_end", "document_url" } }`. `filing` is the latest downloaded 10-K: the one the description comes from. `state` is a US state code, or a country or province name.

### GET /companies
- Query: `q` (part of a name or former name, or a whole ticker), `limit` (default 20).
- 200: `{ "items": [company, with "id" equal to "company_id"] }`. Errors: 400.

### GET /filters
The values the screen can filter on.

- 200: `{ "sic": [{ "code", "description", "count" }], "states": [{ "code", "count" }], "companies": 866 }`

### GET /screens
Every saved screen, newest first (by when it was created). Read-only; no paging.

- 200: `{ "items": [{ "id", "name", "subject_name", "as_of_date", "peer_count" }] }`. `peer_count` counts the included peers. No screens gives an empty list.

### POST /screens

```json
{
  "name": "Project Gauge",
  "subject_name": "Tamsin Gauge Co.",
  "subject_company_id": null,
  "business_description": "Makes calibrated pressure gauges…",
  "sic_codes": ["3823"],
  "states": [],
  "as_of_date": "2026-12-22"
}
```

- `name` and `subject_name` are required, with a `subject_company_id` or a `business_description`. With a company, its 10-K description is used and the typed one is ignored.
- `as_of_date` defaults to today. `currency` is `USD` only.
- Not built: `revenue_min` and `revenue_max` are refused with 400, not ignored. Subject figures are saved with `PUT /screens/{screen_id}/subject-inputs`, so `subject_inputs` is refused here too.
- 201: the screen, as `GET` returns it. Errors: 400.

### GET /screens/{screen_id}
- 200: the screen with `subject_company`, `selected_peers`, `subject_inputs` (`metric`, `value`, `note`) and an empty `selected_deals`. Each selected peer is a company with `included`, `why_note`, `why_citation_id`, `match_score` and `why`.
- Errors: 404.

### PATCH /screens/{screen_id}
- Body: any field from `POST /screens`, plus `average_method` (new screens: `harmonic`) and `metric`, the multiple Valuation shows (`ev_ebitda` for new screens, `ev_revenue`, `pe`).
- 200: the updated screen. Errors: 400, 404.

### GET /screens/{screen_id}/peer-candidates
- Query: `limit` (default 20, at most 100).

```json
{
  "basis": "company_10k",
  "searched": 857, "downloaded": 866, "unreadable": 8, "same_filing": 1, "filtered_out": 0,
  "problem": null,
  "items": [{
    "company_id": 12, "name": "…", "filing": { "…": "…" },
    "match_score": 0.41,
    "why_note": "Shared terms: gauges, transmitters",
    "why_citation_id": 310,
    "why": {
      "terms": ["gauges", "transmitters"], "forms": ["gauge", "gauges", "transmitters"], "weak": false,
      "peer": { "citation_id": 310, "passage": "…", "locator": "Item 1" },
      "subject": { "citation_id": 311, "passage": "…", "locator": "Item 1" }
    }
  }]
}
```

- `basis` is `company_10k` or `typed_description`; `why.subject` is null for a typed description.
- `match_score` is the ranking frozen in [research/peer-finder.md](research/peer-finder.md): TF-IDF of the descriptions, plus 0.1 × SIC closeness when starting from a company. It orders the list; it is not a probability.
- Filters narrow the list after scoring, so they never change a score. Companies with no word in common are left out, so there may be fewer than `limit`.
- `searched` counts the companies with a readable description that pass the filters. With `unreadable`, `same_filing` (the subject, and any company sharing its filing) and `filtered_out`, it adds up to `downloaded`.
- `terms` are shared words worth showing, strongest first; they do not change the score. Singular and plural are one term (`forms` lists both). Each filing must use it at least 3 times, or 10 when more than a quarter of companies use it; a typed description needs it once. Names, brands and places (hardly ever lowercase, not all capitals, in few filings) are left out.
- `weak` is true with fewer than two terms, and `why_note` starts with "Weak match".
- Each company also has `old_filing`: its 10-K was filed more than 18 months ago. A missing `ticker` says nothing about whether it is listed.
- `ticker` comes from SEC's company file. When that lists none, `cover_ticker` is the common stock symbol on the latest 10-K's cover page (not from a combined filing). It is shown as "ticker from 10-K filed <date>" and is not used to search, match or price. It is left out when another company now has the symbol.
- `unlisted` is true when the symbol shown is not in SEC's current ticker list (`company_tickers.json`, if downloaded). The screen then says "not in SEC's current ticker list, may no longer be listed", in place of the old-filing warning: one warning per company.
- **Weak match:** fewer than two useful terms, not counting industry words. An industry word is one that a fifth or more of the companies in the subject's or the peer's 2-digit SIC group use, in groups of 100 companies or more. **Both cutoffs are provisional.** A peer that is not weak shows every useful term, industry words included.
- `successor` (`name`, `filed_date`, `accession_number`, `document_url`, `passage`, or null): the company that replaced this one, from [successors.csv](research/successors.csv). The loader accepts a row only if the 8-K12B in `~/.cache/assay-sec/successors` contains each passage, the passages name the old company, and SEC's ticker list gives the filing's cover symbol to its filer (for an untagged cover page, a symbol of the filer's that the text shows). `ticker` is then that symbol, so search finds it, and the screen says "now <name>, per 8-K12B filed <date>" with the link. Its old 10-K is then marked "old filing" only, without "may no longer be listed".
- To check cover symbols against SEC's current list, download it once and run the loader again: a match becomes `ticker`, a symbol now belonging to another company is dropped. `curl --compressed -A "$SEC_USER_AGENT" https://www.sec.gov/files/company_tickers.json -o ~/.cache/assay-sec/company_tickers.json`
- Each passage is a sentence of that Item 1, chosen by code; it is null if none holds a shared word. No text is generated.
- `problem` says why nothing can be ranked (for example, the subject's Item 1 could not be read).
- `enterprise_value` is not returned here: see Valuation.
- Errors: 404.

### PUT /screens/{screen_id}/peers
Replaces the selection.

```json
{ "items": [{ "company_id": 12, "included": true, "why_note": "…", "why_citation_id": 310 }] }
```

- Leave out `why_citation_id` to have the note and citation worked out (a peer added by hand). The citation stays null when nothing is shared, and the note says "Weak match".
- 200: the saved items. Errors: 400 (unknown company, the subject, a company listed twice, or another company's citation), 404.

## Precedent Deals

### GET /deals (built)
Every researched deal, newest first. Read-only, and not tied to a screen. The other `deal` endpoints below are planned.

- Query: `date_from`, `date_to` (announcement date, inclusive).
- 200: `{ "items": [deal], "total": 20, "summary": { "ev_revenue": stats, "ev_ebitda": stats } }`. `total` counts all deals; `items` and `summary` follow the dates.
- A deal: `deal_id` (the proxy's accession number), `target_name`, `acquirer_name`, `announced_date`, `currency`, `review_status` (always `needs_review`), `called_off` (null, or `date`, `document_url` of the 8-K, `passage`, `passage_url` and `passage_filing` of the filing it is quoted from), `ebitda_basis`, `note`, `proxy` (form, filed date, link), `announcement_passage`, `buyer_passage`, and the Figures `enterprise_value`, `equity_value`, `ev_revenue`, `ev_ebitda`, `pe`.
- `stats`: `n_used`, `n_total`, and the Figures `median`, `harmonic_mean`, `q1`, `q3` (Q1 and Q3 need the same minimum number of values as Valuation).
- Figures are calculated from [research/sec-gap-inputs.csv](research/sec-gap-inputs.csv) by the [research rules](research/sec-gap-rules.md). Each input cites a filing by form, filed date, accession number and link, and for a 10-K or 10-Q figure `filing_period_end`, the report date of that filing (not for the year-earlier comparative). No XBRL tag or passage is stored for them.
- A called-off deal is in `items` but in no statistic: it is left out of `n_used`, the averages and Q1 to Q3, and `n_total` still counts it.
- Status of each deal: [research/deal-status.md](research/deal-status.md).
- Names, dates and links: [research/deals.csv](research/deals.csv) and [deal-filings.csv](research/deal-filings.csv), built by `scripts/research/deals.py`, which keeps a date or buyer only with a passage from the proxy.
- Errors: 400.

### GET /screens/{screen_id}/deal-candidates
- Query: `deal_date_from`, `deal_date_to`, `deal_type`, `deal_size_min`, `deal_size_max` (default to the screen's values).

```json
{ "items": [{
  "deal_id": 4, "target_name": "…", "acquirer_name": "…",
  "announced_date": "2026-08-14", "deal_type": null, "currency": "USD",
  "filing_id": 88, "review_status": "needs_review", "ebitda_basis": "calculated",
  "enterprise_value": { "value": 700000000, "status": "ok", "na_reason": null, "citation_ids": [5, 6] },
  "ev_ebitda": { "value": 12.5, "status": "ok", "na_reason": null, "citation_ids": [5, 6, 7] },
  "ev_revenue": { "value": 2.9, "status": "ok", "na_reason": null, "citation_ids": [5, 6, 8] },
  "pe": { "value": null, "status": "NA", "na_reason": "missing_input", "citation_ids": [5] },
  "deal_metrics": [{ "id": 41, "metric": "equity_value", "value": 612000000, "unit": "currency",
                     "currency": "USD", "citation_id": 5, "na_reason": null, "review_status": "needs_review" }]
}] }
```

- `enterprise_value`, `ebitda_basis`, `ev_ebitda`, `ev_revenue`, `pe` are `calc`.
- A deal's `review_status` is `needs_review` until a person has checked it and every figure is `verified` or `rejected`, then `verified`.
- `ev_revenue` is the lead multiple.
- Errors: 400, 404.

### PUT /screens/{screen_id}/deals
Body: `{ "items": [{ "deal_id": 4, "included": true }] }`. 200: saved items. Errors: 400, 404.

### PATCH /deal-metrics/{deal_metric_id}
Verify or reject a value after checking it.

- Body: `{ "review_status": "verified" }` (`verified`, `rejected` or `needs_review`).
- 200: the updated row, in the `deal_metrics` shape above.
- A rejected value is treated as NA with `na_reason: "rejected_in_review"`.
- Errors: 400, 404.

## Valuation

### GET /screens/{screen_id}/valuation
- Query: `metric` (`ev_ebitda`, `ev_revenue`, `pe`), `average_method` (both default to the screen's). Peers only: there is no `basis` yet.
- Peers are the screen's selected peers with `included`. Errors: 400, 404, 422.

| Field | Holds |
| --- | --- |
| `rows[]` | `company`, `fetched`, `data_problem`, `in_average`, `price` (`close`, `price_date`, `note`, `entered_at`, or null), `period_end`, `ebitda_basis`, the Figures `enterprise_value`, `ev_revenue`, `ev_ebitda`, `pe`, then `flags` and `needs_review` |
| `harmonic_mean`, `median`, `mean`, `q1`, `q3` | Figures over the peers in the averages |
| `multiple_without_low`, `multiple_without_high` | the chosen average, leaving out one peer at a time |
| `implied_enterprise_value`, `implied_equity_value`, `implied_value_per_share` | at the chosen average |
| `range_low`, `range_low_equity_value`, `range_low_enterprise_value` | value per share, equity and enterprise value at Q1; `range_high...` at Q3 |
| `implied_flags` | every flag on the nine figures of the implied value range, the warnings listed under it |
| `sensitivity_low`, `sensitivity_high` | value per share, leaving one peer out |
| `rows[].buyout` | `form`, `filed_date`, `document_url` of the filing that suggests the peer is being bought, or null (see [DATA_MODEL.md](DATA_MODEL.md#calculated-values)) |
| `n_used`, `n_total`, `flags`, `needs_review` | `n_total` counts the peers in the averages; `needs_review` as before: EBITDA, net debt and share counts no person has checked |
| `subject` | `name`, `company` (null when private), `fetched`, `price`, `inputs`, and `figures` |
| `sec_configured` | whether `SEC_USER_AGENT` is set; its value is never returned |

- An average, and everything implied from it, needs 3 usable multiples, leaving one out needs 4, else NA `too_few_values` with how many are needed.
- A Figure here has `formula` and `inputs`. A calculated input carries its own Figure in `from`; a filing input's `citation` has the form, filed date, accession number, XBRL tag, period and `document_url` (no passage yet); a typed one has `source_type: "user_input"` and `note`. There are no `citation_ids`.
- The inputs of an average leave out `from`: the peer's Figure is in its row.

### POST /companies/{company_id}/prices
The current price a person typed. A new one replaces it, whatever its date.

```json
{ "price_date": "2026-12-22", "close": 42.0, "currency": "USD", "note": "Closing price, exchange website" }
```

- `note` is optional; left out, it is stored as "entered by you".
- 201: the stored price. Errors: 400 (zero or less, a future date, not USD), 404.
- `DELETE` removes it (204).
- A price dated more than 30 days before today (provisional) is flagged `old_price`.

### POST /companies/{company_id}/financials
Downloads what is missing from SEC into the cache (`ASSAY_SEC_CACHE`, default `~/.cache/assay-sec`). Files already there are kept, so cached data is never refreshed.

- 200. Errors: 400 `sec_unavailable` when `SEC_USER_AGENT` is not set, 502 `sec_unavailable` when SEC cannot be read, 404.

### PUT /screens/{screen_id}/valuation-peers/{company_id}
Body: `{ "in_average": false }`. The peer stays on the screen and out of the averages. Errors: 404.

### PUT /screens/{screen_id}/subject-inputs
Replaces the figures of a private subject. Body: `{ "items": [{ "metric": "revenue", "value": 400000000, "note": "Management accounts" }] }`, with the metrics of [`subject_inputs`](DATA_MODEL.md). Every figure needs a note; one left out is NA.

- Errors: 400 (unknown or repeated metric, no note, a share count of zero or less, a public subject), 404.

## Source Trail

### GET /citations/{citation_id}

```json
{
  "id": 101, "source_type": "filing",
  "passage": "Total revenue was…", "locator": "Item 8, income statement",
  "page": null, "xbrl_tag": "us-gaap:Revenues", "provider": null, "note": null,
  "retrieved_at": "2026-12-22T00:00:00Z",
  "filing": { "accession_number": "…", "form": "10-K", "filed_date": "…", "document_url": "…" }
}
```

- `price_provider` and `user_input` citations have `filing: null`.
- Errors: 404.

## Excel Export

Built. Each peer row says which of its figures need review.

### GET /screens/{screen_id}/export.xlsx
- Query: `metric`, `average_method` as for Valuation. There is no `basis` yet: the value is from peers.
- 200: `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`.
- Errors: 400, 404, 422.

| Sheet | Contents |
| --- | --- |
| Summary | The subject’s share price and date, implied values, range and sensitivity with how far each value per share is above or below the price (formulas); the screen’s warnings, notes and blocked steps; what needs review |
| Peers | Price (input), share count, enterprise value, revenue, EBITDA, net income and multiples (formulas), warnings, NA/NM reasons and a link to any possible buyout filing |
| Valuation | Averages and quartiles, the subject's figures, implied value and leave-one-out (formulas) |
| Precedent Deals | Every researched deal, each “needs review”, with its multiples and their averages. A called-off deal is listed, marked “no” under “In averages” with its 8-K link, and the averages are formulas over helper columns that leave it out; a screen saves no selection of deals |
| Sources | Each input with company, period, filing, tag or line, accession number and filing link |

- Inputs are blue, formulas black. A new share price on Peers (or the subject's on Valuation) moves every result that uses it. Warnings, review marks and NA reasons are as exported.
- Every formula also stores its result (the app’s figure where it has one), so a preview or Protected View is not blank. No spreadsheet program is needed to export.
- Dollar amounts show in $ millions by number format; the cells hold full dollars.
- Warnings are worded as on screen: `api/wording.py` mirrors `src/app/flags.ts`, and a test compares them.
- The quartiles use `QUARTILE`, the same as `QUARTILE.INC`.
- NA and NM cells hold the text `NA` or `NM`, so Excel's averages skip them.
- Text is stored as text, so nothing from a filing or a person runs as a formula.
- `python -m scripts.check_export` recalculates a real workbook in LibreOffice and compares it with the app, and every stored result with the recalculation.
