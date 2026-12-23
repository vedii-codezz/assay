# SEC financials against the checked figures

`api/calc.py` run on the 18 public targets, as of each proxy date, compared with [sec-gap-inputs.csv](sec-gap-inputs.csv). Every figure: [sec-financials-comparison.csv](sec-financials-comparison.csv). The checked files were not changed.

Reproduce (needs the cache filled by `sec_gap.py`, no network): `python3 scripts/research/compare_financials.py`

## Match rate

A match is the same value, to the filing's own rounding. Both runs cite the same filings as the checked figures wherever the values match.

| Figure | First run, rules fixed beforehand | After two general fixes |
| --- | --- | --- |
| LTM revenue | 17 of 18 | 17 of 18 |
| LTM net income | 17 of 18 | 17 of 18 |
| LTM EBITDA | 12 of 18 | 13 of 18 |
| Net debt | 8 of 18 | 9 of 18 |

Net debt here is debt less cash, as in DATA_MODEL.md. `sec-gap-results.csv` also adds finance leases, preferred stock and minority interests, which this code does not return yet.

The two fixes, made after seeing the first run: use the largest combined D&A tag (Alteryx), and count a current debt line tagged twice only once (Superior). Later changes alter no match count: D&A summed from two tags is flagged, unused debt tags are flagged, and debt is NA when only current debt is tagged or a current tag may or may not be inside `LongTermDebt`.

| Figure, of 18 | Match | NA | Wrong value |
| --- | --- | --- | --- |
| LTM revenue | 17 | 0 | 1 |
| LTM net income | 17 | 1 | 0 |
| LTM EBITDA | 13 | 2 | 3 |
| Net debt | 9 | 8 | 1 |

Four of the 18 EBITDA figures carry `da_summed_from_two_tags`; two of the four are wrong.

## Every mismatch

| Company | Figure | Checked $m | Code $m | Cause |
| --- | --- | --- | --- | --- |
| Sporting Products | all four | revenue 1,504.4, EBITDA 446.3 | parent's: 2,793.1, -204.7, net debt 772.0 | A segment of Vista. The CIK returns the parent, and nothing warns of it. Net income is NA in both, still counted as a mismatch |
| Iteris | EBITDA | 5.1 | 4.3 | **Wrong value, flagged.** The amortization tag (2.6) is narrower than the cash flow line (3.3) |
| Spirit AeroSystems | EBITDA | -682.4 | -667.2 | **Wrong value, flagged.** The D&A total is tagged `Depreciation`, so amortization (15.2) is counted twice |
| Merus | EBITDA | -368.8 | NA | The 10-K and 10-Q tag depreciation differently; one tag must cover all three periods |
| Valaris | EBITDA | 406.0 | NA | The 10-Q uses `DepreciationNonproduction`, and no amortization tag exists to pair with it |
| Alteryx | net debt | 708.0 | NA | `ConvertibleDebtCurrent` (399) sits beside `LongTermDebt` (839) |
| McGrath | net debt | 796.6 | NA | Debt is tagged `NotesPayable`, which is not in the rules |
| MoneyLion | net debt | -21.4 | NA | Debt is tagged `SecuredDebt` and `OtherLongTermDebt`, not in the rules |
| Iteris, Merus, Talkspace, ElectraMeccanica, SunLink | net debt | cash only | NA | The balance sheet has no debt line. A person can record zero; a missing tag does not prove it |

## Read with care

- The rules were written by the same reader who checked the figures, after seeing those filings. This is not an independent test.
- Both wrong values come from adding two D&A tags. Treat that flag as "check the cash flow statement".
- 18 companies is a small sample: one company is about 6 points.
- The live download path has not been run: the comparison reads cached copies.
