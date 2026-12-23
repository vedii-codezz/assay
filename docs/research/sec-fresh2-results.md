# Round 2: fresh 20

20 companies chosen by seed ([sec-fresh2-sample.csv](sec-fresh2-sample.csv); 33 skipped), run with the rules frozen at `916d49c`. Correct answers were read from the statements and debt notes and committed at `cecb6ad`, before the code ran ([sec-fresh2-truth.csv](sec-fresh2-truth.csv), [lines, periods and debt notes](sec-fresh2-truth-lines.md)). The first result is committed unchanged at `328641d` ([sec-fresh2-results-first.csv](sec-fresh2-results-first.csv)). Nothing was corrected afterwards, so it is also the final result.

Reproduce (needs the cache, no network): check out `916d49c` for `api/`, then `python3 scripts/research/score_fresh.py 2`.

| Figure, of 20 | Correct | NA | Flagged wrong | Unflagged wrong | Target | Met |
| --- | --- | --- | --- | --- | --- | --- |
| LTM revenue | 19 | 0 | 1 | 0 | 19 correct | Yes |
| LTM net income | 20 | 0 | 0 | 0 | 19 correct | Yes |
| LTM EBITDA | 16 | 2 | 1 | 1 | 16 correct | Yes |
| Net debt | 16 | 0 | 3 | 1 | 16 correct | Yes |

- No unflagged wrong value: **not met**. There are two: Westinghouse EBITDA and Cytek net debt.
- Flags on correct values: 7 of 71 (10%). Target of at most 1 in 5: met. Five are `no_debt_reported`, one `da_line_missing_in_a_period`, one `cash_includes_restricted_cash`.
- Three of the four counts meet their target exactly, with no margin.

## Misses

| Company | Figure | Result | Checked | Code | Cause |
| --- | --- | --- | --- | --- | --- |
| Westinghouse | EBITDA | unflagged wrong | 2,658m | 2,697m | "Below market intangible amortization", a non-cash credit, is added to D&A as an expense |
| Cytek | net debt | unflagged wrong | -58.4m | -66.7m | The 8.4m current portion of loan and line of credit sits inside "Other current liabilities". The safety check did not fire |
| Wayfair | net debt | flagged wrong | 1,761m | 1,534m | 227m of short-term notes sits inside "Other current liabilities" (`debt_note_exceeds_balance_sheet`; flagged, but the line is not named) |
| TREASURE GLOBAL | net debt | flagged wrong | -1.48m | -1.49m | "Insurance loan" is not recognised as debt (`uncounted_borrowing_line`) |
| Twin Vee | net debt | flagged wrong | -1.12m | -1.33m | The tagged cash amount includes 0.2m of restricted cash (`not_on_statement`) |
| Clearway | EBITDA | flagged wrong | 990m | 1,320m | Contract amortization and a derivative changes line are added to D&A (`da_lines_differ`) |
| CERUS | revenue | flagged wrong | 251.8m | 254.2m | The year-to-date figures omit government contract revenue, which the fiscal year includes (`not_on_statement`) |
| Matinas | EBITDA | NA | -6.83m | | The current year-to-date shows "—" for D&A |
| Summit | EBITDA | NA | -855.0m | | No operating income line, only total operating expenses |

## Other figures

| Figure, of 20 | Correct | NA | Wrong |
| --- | --- | --- | --- |
| Preferred stock | 20 | 0 | 0 |
| Minority interest | 20 | 0 | 0 |
| Finance leases | 4 | 16 | 0 |

All four companies with a finance lease amount recorded match. NA includes companies with none disclosed or not determined.

## Read with care

- One model wrote the code and read the statements. Both were committed in order, but they are not independent.
- Judgement calls are listed per company in the lines document. Twin Vee's net debt would match if restricted cash were counted, but the rule fixed before the download uses the cash line as printed, so it stays a miss. The floorplan reading does not change its result.
- Each of the two unflagged errors is a general gap: an amortization credit read as expense, and borrowing held inside an "other liabilities" line that the debt note table does not surface.
- Apple was not rerun here; its round 1 check stands.

## Suggested fixes, not made

1. Use the sign printed on the cash flow statement for D&A lines, and leave out contract, liability and derivative lines. Westinghouse prints (44) and Clearway (126); the code added both as positive amounts.
2. Read the breakdown tables of "other liabilities" notes for loan, note and line of credit rows; count or flag them.
3. Flag when tagged cash differs from the balance sheet cash line, and use the printed line.

A further round would need another fresh sample: these 20 are now used.
