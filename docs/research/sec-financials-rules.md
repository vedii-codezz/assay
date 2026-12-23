# SEC financials: rules

Committed before the fresh sample was chosen or downloaded. The code is `api/calc.py`, `api/lines.py` and `api/ingest/statements.py`.

## Sources

- The latest 10-K filed before the as-of date, and the latest 10-Q for a later period.
- Flow figures are LTM: FY + current year-to-date − prior year-to-date, matched by period dates. All three, or NA.
- Revenue, operating income, net income and cash: XBRL company facts.
- D&A, debt and the other EV items: the filing's own cash flow statement and balance sheet, read from inline XBRL.

## Check against the statements

- Revenue, operating income and net income come from company facts and must appear, with the same tag (any standard net income tag, for net income), period and value, on the income statement; cash on the balance sheet. Otherwise the figure is flagged `not_on_statement` or `statement_not_read`.
- Revenue below a "Total … revenue" or "Total … sales" line is flagged `larger_total_revenue_on_statement`.
- Net income is the amount attributable to the parent, before preferred dividends. If only `ProfitLoss` is tagged and there is a minority interest, it is flagged `includes_noncontrolling_interest`.

## D&A

- Lines between net income and operating cash flow whose label says depreciation, depletion or amortization. One total line, or the separate lines added.
- An amortization line is left out if its label is about debt or financing costs, discounts or premiums, deferred, contract, operating lease or right-of-use, pension, hedge, investment, grant, research, prepaid, commission, content, inventory, stock or cloud items, liabilities or accretion. Finance lease amortization is D&A.
- Discontinued operations lines are left out.
- A line with no value in one of the three periods is flagged `da_line_missing_in_a_period`.
- No such line in either filing: NA. There is no fallback to the income statement or the notes.
- EBITDA is operating income + D&A.

## Balance sheet

- The liability lines must add up to total liabilities (or, with no such line, to total liabilities and equity less equity and mezzanine equity). Otherwise debt, finance leases, preferred stock and minority interests are NA.
- Total debt: the filer's combined debt tag if present; else every liability line whose tag or label is debt, borrowings, notes, loans, debentures, mortgages, bonds, commercial paper or a credit facility. "Net of …" wording is ignored. Interest, deferred, receivable, derivative, warrant, tax and operating lease lines are not debt.
- No debt line: zero, flagged `no_debt_reported`, unless a debt balance is tagged elsewhere in the filing (then NA).
- Net debt is total debt − cash. The next three items are separate and not inside it.
- Finance leases: balance sheet lines, else the tagged amount at that date, else NA. A tagged amount equal to the operating lease lines is NA. Flagged `already_in_total_debt` when a debt line says it includes them; an amount from the notes is otherwise flagged `may_be_in_total_debt`. Operating leases are left out.
- Preferred stock (including mezzanine) and minority interests (including redeemable): balance sheet lines, else zero flagged `ev_item_not_reported`.

## Segments

`financials()` requires `scope`: `company`, `part` or `unknown`. `part` and `unknown` return NA (`segment_only`) for every figure.

## Scoring the fresh sample

- Scored figures: LTM revenue, EBITDA, net income and net debt, per company.
- Truth is read by a person or by Claude from the rendered statements in the filings, not through this parser, and committed before the comparison.
- Truth takes D&A and borrowings as the statements present them, not as the code's word lists define them. A genuine line the code dropped makes the value wrong. D&A is continuing operations, without debt-cost or operating lease amortization. Net income is attributable to the parent, before preferred dividends. Net debt is debt − cash.
- **Correct**: equal to the filing's own rounding. **NA**: no value returned. **Flagged wrong**: a wrong value with a warning flag. **Unflagged wrong**: a wrong value without one.
- `includes_finance_leases` and `already_in_total_debt` describe the value and are not warnings. Every other flag is.
- NA does not count towards a target.
- Targets on 15: no unflagged wrong value; at least 14 correct for revenue and for net income; at least 12 for EBITDA and for net debt.

## The fresh sample

Chosen by `scripts/research/fresh_sample.py`, committed before it was run.

- Candidates: every CIK with a 10-K in the 2026 EDGAR indexes, in the order given by seed 20261223, without the 20 operating-company targets and Apple.
- Kept if listed on Nasdaq, NYSE or Cboe, with a SIC code outside 6000–6999 and 9995, and a 10-K filed before 2026-12-23. At most 3 per two-digit SIC group, so the 15 span at least 5.
- Eligibility does not depend on the figures or on the parser. A pre-revenue company stays in: if its statements report no revenue, NA or zero counts as correct for revenue.
- Every skip is logged in `sec-fresh-sample.csv`.
