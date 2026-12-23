# SEC financials: rules

Committed before the fresh sample was chosen or downloaded. The code is `api/calc.py`, `api/lines.py` and `api/ingest/statements.py`.

## Sources

- The latest 10-K filed before the as-of date, and the latest 10-Q for a later period.
- Flow figures are LTM: FY + current year-to-date − prior year-to-date, matched by period dates. All three, or NA.
- Revenue, operating income, net income and cash: XBRL company facts.
- D&A, debt and the other EV items: the filing's own cash flow statement and balance sheet, read from inline XBRL.

## D&A

- Lines between net income and operating cash flow whose label says depreciation, depletion or amortization. One total line, or the separate lines added.
- An amortization line is left out if its label is about debt or financing costs, discounts or premiums, deferred, contract, lease, investment, grant, research, prepaid, commission, content, inventory, stock or cloud items, liabilities or accretion.
- No such line in either filing: NA. There is no fallback to the income statement or the notes.
- EBITDA is operating income + D&A.

## Balance sheet

- The liability lines must add up to total liabilities (or, with no such line, to total liabilities and equity less equity and mezzanine equity). Otherwise debt, finance leases, preferred stock and minority interests are NA.
- Total debt: the filer's combined debt tag if present; else every liability line whose tag or label is debt, borrowings, notes, loans, debentures, mortgages, bonds, commercial paper or a credit facility. "Net of …" wording is ignored. Interest, deferred, receivable, derivative, warrant, tax and operating lease lines are not debt.
- No debt line: zero, flagged `no_debt_reported`, unless a debt balance is tagged elsewhere in the filing (then NA).
- Net debt is total debt − cash. The next three items are separate and not inside it.
- Finance leases: balance sheet lines, else the tagged amount at that date, else NA. Flagged `already_in_total_debt` when a debt line includes them. Operating leases are left out.
- Preferred stock (including mezzanine) and minority interests (including redeemable): balance sheet lines, else zero flagged `ev_item_not_reported`.

## Segments

`financials()` requires `scope`: `company`, `part` or `unknown`. `part` and `unknown` return NA (`segment_only`) for every figure.

## Scoring the fresh sample

- Scored figures: LTM revenue, EBITDA, net income and net debt, per company.
- Truth is read by a person or by Claude from the rendered statements in the filings, not through this parser, and committed before the comparison.
- Truth follows the same definitions (D&A as above; debt includes lines the company reports as borrowings; net debt is debt − cash).
- **Correct**: equal to the filing's own rounding. **NA**: no value returned. **Flagged wrong**: a wrong value with a warning flag. **Unflagged wrong**: a wrong value without one.
- `includes_finance_leases` and `already_in_total_debt` describe the value and are not warnings. Every other flag is.
- NA does not count towards a target.
- Targets on 15: no unflagged wrong value; at least 14 correct for revenue and for net income; at least 12 for EBITDA and for net debt.
