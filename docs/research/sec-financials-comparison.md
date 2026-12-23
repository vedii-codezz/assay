# SEC financials against the checked figures

`api/calc.py` run on the 18 public targets, as of each proxy date, compared with [sec-gap-inputs.csv](sec-gap-inputs.csv). Every figure: [sec-financials-comparison.csv](sec-financials-comparison.csv). Rules: [sec-financials-rules.md](sec-financials-rules.md). The checked files were not changed.

Reproduce (needs the cache filled by `sec_gap.py`, no network): `python3 scripts/research/compare_financials.py`

## Match rate

17 companies. Sporting Products is a segment of Vista, so it is tested apart: every figure is NA (`segment_only`) and none comes from the parent.

| Figure, of 17 | Match | NA | Wrong value |
| --- | --- | --- | --- |
| LTM revenue | 17 | 0 | 0 |
| LTM net income | 17 | 0 | 0 |
| LTM EBITDA | 16 | 1 | 0 |
| Net debt | 17 | 0 | 0 |

**These rules were shaped by these 17 companies. The result shows they are consistent with them, not that they work elsewhere.** The fresh sample tests that.

The one miss is SunLink EBITDA: its 10-Q cash flow statement shows a single operating line, with no D&A. The checked figure used the income statement.

## Read with care

- No scored figure carries a `not_on_statement` flag here.

- Net debt is flagged `no_debt_reported` for Iteris, Merus, Talkspace, ElectraMeccanica and SunLink.
- Spirit total debt is flagged `balance_sheet_debt_lines_differ`: the combined debt tag (used, and matching) leaves out customer financing lines.
- Superior's finance leases (1.182) are inside its debt figure, so the checked "other claims" rightly leaves them out; the amount is flagged `may_be_in_total_debt`. SunLink tags its operating leases as finance leases, so that figure is NA.
- Apple's downloaded filing was checked later: all four figures match ([sec-fresh-results.md](sec-fresh-results.md)). The `python3 -m api` command itself has not been run against SEC.
