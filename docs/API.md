# API (planned)

No endpoint exists yet. Base path: `/api/v1`. JSON in and out. Fields are defined in [DATA_MODEL.md](DATA_MODEL.md).

- Authentication: none in the MVP (single user, bind to localhost). Add it before anyone else gets access.
- Money is in whole currency units.
- `calc` marks a calculated field.

## Endpoints

| Feature | Method | Path |
| --- | --- | --- |
| Peer Finder | GET | `/companies` |
| Peer Finder | POST | `/screens` |
| Peer Finder | GET | `/screens/{screen_id}` |
| Peer Finder | PATCH | `/screens/{screen_id}` |
| Peer Finder | GET | `/screens/{screen_id}/peer-candidates` |
| Peer Finder | PUT | `/screens/{screen_id}/peers` |
| Peer Finder | POST | `/companies/{company_id}/prices` |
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

A missing or meaningless figure is not an error: it is a Figure with `status: "NA"` or `"NM"` and a `na_reason`.

## Peer Finder

### GET /companies
Find a public company to use as the subject.

- Query: `q` (name or ticker).
- 200: `{ "items": [{ "id": 1, "cik": "…", "ticker": "…", "name": "…", "sic_code": "…", "state": "…" }] }`
- Errors: 400.

### POST /screens

```json
{
  "name": "Project Gauge",
  "subject_name": "Tamsin Gauge Co.",
  "subject_company_id": null,
  "business_description": "Makes calibrated pressure gauges…",
  "currency": "USD",
  "sic_codes": ["3823"],
  "states": [],
  "revenue_min": 100000000,
  "revenue_max": 1000000000,
  "as_of_date": "2026-12-22",
  "subject_inputs": [
    { "metric": "adjusted_ebitda", "value": 78000000, "unit": "currency", "currency": "USD",
      "period_end": "2026-09-30", "note": "Management accounts, page 3" }
  ]
}
```

- 201: the screen, with `id`, `average_method`, `created_at`, `updated_at`.
- Each subject input is saved with a `user_input` citation holding `note`.
- Errors: 400.

### GET /screens/{screen_id}
- 200: the screen, `subject_inputs`, `selected_peers`, `selected_deals`.
- Errors: 404.

### PATCH /screens/{screen_id}
- Body: any field from `POST /screens`, plus `average_method`, `near_zero_threshold`, `deal_date_from`, `deal_date_to`, `deal_type`, `deal_size_min`, `deal_size_max`.
- 200: the updated screen. Errors: 400, 404.

### GET /screens/{screen_id}/peer-candidates
- Query: `limit` (default 20).
- Uses the screen's description and filters.

```json
{ "items": [{
  "company_id": 12, "name": "…", "ticker": "…",
  "match_score": 0.82,
  "why_note": "Sells calibrated instruments to process plants.",
  "why_citation_id": 310,
  "enterprise_value": { "value": 1400000000, "status": "ok", "na_reason": null, "citation_ids": [1, 2] }
}] }
```

- `match_score` is calculated by the matcher; `enterprise_value` is `calc`.
- Errors: 404.

### PUT /screens/{screen_id}/peers
Replaces the selection.

```json
{ "items": [{ "company_id": 12, "included": true, "why_note": "…", "why_citation_id": 310 }] }
```

- 200: the saved items. Errors: 400, 404.

### POST /companies/{company_id}/prices
Enter a share price until a provider is licensed.

```json
{ "price_date": "2026-12-22", "close": 42.0, "currency": "USD", "note": "Closing price, exchange website" }
```

- 201: the price with its `citation_id` (a `user_input` citation holding `note`).
- A second entry for the same date replaces the first.
- Errors: 400 (including a missing `note`), 404.

## Precedent Deals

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
- Query: `metric` (`ev_ebitda`, `ev_revenue`, `pe`; default `ev_ebitda` for peers and `ev_revenue` for deals), `basis` (`peers` default, `deals`), `average_method` (default: the screen's).

```json
{
  "metric": "ev_ebitda", "basis": "peers", "average_method": "harmonic",
  "as_of_date": "2026-12-22", "currency": "USD",
  "rows": [{ "company_id": 12, "deal_id": null, "name": "…", "included": true, "ebitda_basis": "calculated",
             "multiple": { "value": 12.2, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] } }],
  "harmonic_mean": { "value": 12.73, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "median": { "value": 12.54, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "mean": { "value": 15.86, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "q1": { "value": 10.64, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "q3": { "value": 14.21, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "n_used": 10, "n_total": 10, "flags": [],
  "needs_review": { "ebitda": 11, "net_debt": 11, "share_count": 2 },
  "implied_enterprise_value": { "value": 993200000, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "implied_equity_value": { "value": 928200000, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "implied_value_per_share": { "value": 37.13, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "range_low": { "value": 30.59, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "range_high": { "value": 41.74, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "sensitivity_low": { "value": 34.09, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] },
  "sensitivity_high": { "value": 38.83, "status": "ok", "na_reason": null, "citation_ids": [1, 2, 3] }
}
```

- Everything from `rows[].multiple` down is `calc`. Example numbers are illustrative.
- `range_low`/`range_high` are at Q1 and Q3; the chosen average can fall outside them.
- `needs_review` counts the EBITDA and net debt figures behind this result (peers used and the subject) that no person has verified, and the share counts flagged for review.
- The top-level `flags` holds set-wide warnings such as `mixed_ebitda_basis`.
- `rows[].name` is `companies.name` or `deals.target_name`.
- Errors: 400, 404, 422.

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

Each EBITDA and net debt cell has its `review_status` beside it, and a sheet lists their `lines` with sources. A multiple is marked unverified while any status it uses is `needs_review`.

### GET /screens/{screen_id}/export.xlsx
- Query: `metric`, `basis`, `average_method` as for Valuation.
- 200: `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`.
- Errors: 400, 404, 422.

| Sheet | Contents |
| --- | --- |
| Summary | Subject inputs, chosen multiple, implied values, range and sensitivity (live formulas) |
| Peers | Raw values, calculated columns as formulas, source beside each figure |
| Deals | Same, for selected deals |
| Sources | Citation list: form, accession number, passage, URL |

- The range uses `QUARTILE.INC`. Sensitivity is written as formulas over one row per left-out peer or deal.
- Flags are written beside the figures they apply to.
- NA and NM cells hold the text `NA` or `NM` with the reason beside it, so Excel averages skip them.
