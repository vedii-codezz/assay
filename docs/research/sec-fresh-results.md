# Fresh sample: first result

15 companies chosen by seed ([sec-fresh-sample.csv](sec-fresh-sample.csv), 19 skipped: 12 not on a US exchange, 5 financial, shell or without a SIC code, 2 over the industry cap), run with the rules frozen at `f994c75`. Correct figures were read from the statements ([sec-fresh-truth.csv](sec-fresh-truth.csv), committed at `10974fe` before the code ran). Lines and periods: [sec-fresh-truth-lines.md](sec-fresh-truth-lines.md). Every figure: [sec-fresh-results.csv](sec-fresh-results.csv).

Reproduce (needs the cache, no network): check out `f994c75` for `api/`, then `python3 scripts/research/score_fresh.py`. These results describe that version; what changed since is in [sec-round2-rerun.md](sec-round2-rerun.md).

## First result, unchanged

Truth file as committed before the run ([sec-fresh-results-first.csv](sec-fresh-results-first.csv)). Its blank finance lease entries show there as wrong.

| Figure, of 15 | Correct | NA | Flagged wrong | Unflagged wrong | Target | Met |
| --- | --- | --- | --- | --- | --- | --- |
| LTM revenue | 15 | 0 | 0 | 0 | 14 correct | Yes |
| LTM net income | 15 | 0 | 0 | 0 | 14 correct | Yes |
| LTM EBITDA | 10 | 4 | 1 | 0 | 12 correct | **No** |
| Net debt | 12 | 2 | 0 | 1 | 12 correct | Yes |

No unflagged wrong value: **not met**. Of 52 correct scored values, 19 carried a flag.

## After correcting the truth file

| Figure, of 15 | Correct | NA | Flagged wrong | Unflagged wrong | Target | Met |
| --- | --- | --- | --- | --- | --- | --- |
| LTM revenue | 15 | 0 | 0 | 0 | 14 correct | Yes |
| LTM net income | 15 | 0 | 0 | 0 | 14 correct | Yes |
| LTM EBITDA | 10 | 4 | 1 | 0 | 12 correct | **No** |
| Net debt | 11 | 2 | 0 | 2 | 12 correct | **No** |

Revenue's 15 includes Dakota Gold, which reports no revenue: the code returned NA, which the rules committed in advance count as correct.

The target of no unflagged wrong value is **not met**: two net debt figures. With the truth file as first committed, Spero was read as not debt and net debt scored 12, meeting its target. Spero's 10-Q then showed the company accounts for the liability as debt, so it is 11 and a miss.

## Misses

| Company | Figure | Result | Checked | Code | Cause |
| --- | --- | --- | --- | --- | --- |
| Spero | net debt | unflagged wrong | -4.9m | -107.9m | A 103.0m royalty sale liability that the company accounts for as debt is not labelled as debt on the balance sheet. A zero-value line tagged as debt also suppressed the `no_debt_reported` flag |
| T Stamp | net debt | unflagged wrong | 3.24m | 2.12m | "Notes payable (includes accrued interest of …)" is dropped because the label says "interest" |
| Atomera | EBITDA | flagged wrong | -22.89m | -23.99m | "Financing lease right of use asset amortization" is left out: the code knows "finance lease", not "financing lease". The only flag, `statement_not_read`, is unrelated, so this was not really caught |
| Alliance | EBITDA | NA | 684.4m | | The 10-Q cash flow statement is condensed to one line |
| Spero | EBITDA | NA | -28.0m | | The 10-K has no financing activities line, which the code needs to find the cash flow statement |
| T Stamp | EBITDA | NA | -7.79m | | The 10-Q cash flow statement starts from a net loss tag the code does not know |
| Village Farms | EBITDA | NA | 50.7m | | No operating income line. The checked figure is gross profit less SG&A and other impairments: a judgement |
| CVR Partners | net debt | NA | 410.7m | | No total liabilities line, and "partners' capital" is not recognised as equity |
| Atomera | net debt | NA | -23.3m | | The cash line is tagged as cash including restricted cash |

## Other figures

| Figure, of 15 | Correct | NA | Unflagged wrong |
| --- | --- | --- | --- |
| Preferred stock | 14 | 1 | 0 |
| Minority interest | 14 | 1 | 0 |
| Finance leases | 5 | 9 | 1 |

Finance leases: Village Farms returns 5.96m, which is its operating leases. NA includes companies with none disclosed.

## Apple

Revenue 478,834m, net income 132,175m, EBITDA 171,486m and net debt 43,806m all match the 10-K for 2025-09-28 to 2026-09-26, accession `0000320193-26-000026`. There is no later 10-Q. Debt includes commercial paper. The 1,456m of finance leases matches the lease note.

## Read with care

- `statement_not_read` appears on correct revenue and net income for several companies: the income statement is often not located. As a warning it is mostly noise.
- One person or model read both the statements and wrote the code.
- Corrected after the run: Spero debt and net debt (first read as not debt, which scored 12 correct), and finance leases for CVR and Apple (first left blank). Village Farms' finance lease amount is not determined: its 10-K says such obligations sit inside debt and gives no amount.
- CVR's finance leases are only partly inside its debt line (20.0m of 20.9m), so `already_in_total_debt` overstates the overlap there.
- 19 of 51 correct scored values carry a flag: 13 `statement_not_read`, 4 `no_debt_reported`, 1 `da_lines_differ`, 1 `not_on_statement`.
