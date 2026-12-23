# Merger proxy sample: labelling rules

Written before any filing was read.

## Sample
- 100 DEFM14A filings dated 2023-12-22 to 2026-12-21, seed 20261222, one per deal.
- Script: `scripts/research/sample_proxies.py`. Downloads stay in `~/.cache/assay-sec/`, outside git.

## The deal's own multiples
For EV/Revenue, EV/EBITDA and P/E, one label each:

| Label | Rule |
| --- | --- |
| `stated` | The filing gives the multiple implied by **this deal's** price. Note whether it is historical or forward |
| `calculable` | Price or deal value **and** the target's historical denominator are both in the filing |
| `missing` | Neither. Give one reason |

Reasons for `missing`:
- `financials_not_in_filing`: would need the target's 10-K
- `no_share_count_or_value`
- `no_cash_price`: stock consideration needs a market price
- `negative_denominator`
- `not_meaningful`: no operating target (for example a blank-check company with no revenue)

Forward (projected) figures alone do not make a multiple `calculable`.

**Not** the deal's own multiple: banker reference ranges, peer or precedent tables, DCF terminal multiples.

## Also recorded
- Whether equity value and enterprise value are given.
- Deal type: operating company, bank or insurer, REIT, SPAC, asset sale, other.
- Whether the banker's analysis has a peer table and a precedent table.
- The source passage for every `stated` and `calculable` result.

## Check
- 20 filings, chosen with the same seed, rechecked against the original.
- Error rates per field, counted before any correction.

## Viability threshold (the author's judgement, not a user requirement)
Among acquisitions of operating companies, counting `stated` or `calculable`:

| Result | Verdict |
| --- | --- |
| EV/Revenue ≥ 70% and EV/EBITDA ≥ 60% | Viable as planned |
| Below that, but reachable by adding the target's 10-K data | Viable with a wider scope |
| Otherwise | Change the scope |
