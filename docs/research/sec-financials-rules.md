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
- Net income is what is available to common shareholders: the amount attributable to the parent, less twelve months of preferred dividends (`PreferredStockDividendsIncomeStatementImpact`, `PreferredStockDividendsAndOtherAdjustments`, `DividendsPreferredStock` or `DividendsPreferredStockCash`; one tag for all three periods). With no preferred stock and no dividend tag the dividends are zero; otherwise, with none found, zero is flagged `preferred_dividends_not_found`. If only `ProfitLoss` is tagged and there is a minority interest, it is flagged `includes_noncontrolling_interest`.

## D&A

- Lines between net income and operating cash flow whose label says depreciation, depletion or amortization. One total line, or the separate lines added.
- An amortization line is left out if its label is about debt or financing costs, discounts or premiums, deferred, contract, operating lease or right-of-use, pension, hedge, investment, grant, research, prepaid, commission, content, inventory, stock or cloud items, liabilities or accretion. Finance lease amortization is D&A.
- Discontinued operations lines are left out.
- A line with no value in one of the three periods is flagged `da_line_missing_in_a_period`.
- No such line in either filing: NA. There is no fallback to the income statement or the notes.
- "Financing lease" counts the same as "finance lease".
- EBITDA is operating income + D&A.

## Balance sheet

- The liability lines must add up to total liabilities (or, with no such line, to total liabilities and equity less equity and mezzanine equity). Otherwise debt, finance leases, preferred stock and minority interests are NA.
- Total debt: the filer's combined debt tag if present; else every liability line whose tag or label is debt, borrowings, notes, loans, debentures, mortgages, bonds, commercial paper or a credit facility. "Net of …", "including …" and "includes …" wording is ignored. Interest, deferred, receivable, derivative, warrant, tax and operating lease lines are not debt.
- No debt line: zero, flagged `no_debt_reported`, unless a debt balance is tagged elsewhere in the filing (then NA).
- Net debt is total debt − cash. The next three items are separate and not inside it.
- Finance leases: balance sheet lines, else the tagged amount at that date, else zero if the filings show none, else the latest earlier amount, else zero, each flagged (see [DATA_MODEL.md](../DATA_MODEL.md#calculated-values)). A tagged amount equal to the operating lease lines is NA, and so is any amount where the balance sheet adds operating and finance leases together. Flagged `already_in_total_debt` when a debt line says it includes them; an amount from the notes is otherwise flagged `may_be_in_total_debt`. Operating leases are left out.
- Current investments: balance sheet lines above total current assets whose label or tag says short-term investments or marketable securities, and rows of a note that breaks down an “other” or “prepaid” current asset line. Tagged but not placed: not taken off, flagged.
- Preferred stock (including mezzanine, and a separate paid-in capital line for preferred stock) and minority interests (including redeemable): balance sheet lines, else zero flagged `ev_item_not_reported`.

## Added after the first fresh sample (round 2)

Each of these applies only where the rules above find nothing, except the flags.

- Cash flow statement: with no financing activities line, or net income under the filer's own tag, it runs from the net income line to operating cash flow.
- Income statement: with no tax line, or net income under the per-common-share tag, the table with net income and operating income or expenses is used. Any revenue tag on the statement with the same value counts as shown.
- Partners' and members' capital count as equity.
- Cash: with no cash line, a balance sheet line that includes restricted cash is used, flagged `cash_includes_restricted_cash`.
- Operating income: with no operating income line, gross profit less the operating expense lines, only if that plus the other lines equals pretax income in every period. Flagged `operating_income_calculated`. Otherwise NA.
- Royalty, milestone, revenue-sale and financing-obligation liabilities are not added to debt. Net debt is flagged `financing_liability_to_review`.
- Safety check: a borrowing-like balance sheet or note amount that was not counted is flagged `uncounted_borrowing_line`, with the line named. It does not share the word lists above.

## Added after the second fresh sample

These override the rules above where they differ. Rerun: [sec-round3-rerun.md](sec-round3-rerun.md).

- D&A: an amortization line printed in brackets everywhere is a credit and is left out. One that is bracketed only in some periods is added with its sign. Either kind of kept bracketed line is flagged `da_line_sign_to_review`. Depreciation, depletion and finance lease lines are never dropped or subtracted.
- D&A: amortization lines whose label or tag names contracts, derivatives or accumulated other comprehensive income are left out.
- Debt: insurance loans and premium financing are debt.
- A note table that breaks down an uncounted "other" or "accrued" liabilities line is read; a borrowing row in it is named and flagged `uncounted_borrowing_line`. Not added.
- A debt tag anywhere in the filing that exceeds total debt is flagged `debt_note_exceeds_balance_sheet`, with the gap, unless the gap equals a disclosed discount, issuance cost or premium, or a sum of them. Not added. This replaces the 5% allowance.
- Cash: where the balance sheet shows restricted cash separately and the tagged cash is the printed cash line plus it, the printed line is used.
- Revenue: where the 10-K's revenue lines add up to the year's total and the 10-Q's year-to-date total leaves one out, revenue is NA.

## Review status

Every EBITDA and net debt figure carries `review_status: needs_review` and `lines`, the signed lines that sum to it, each with its accession number and document link. Code never sets `verified`. See [DATA_MODEL.md](../DATA_MODEL.md#review-of-ebitda-and-net-debt).

## Known limits

The one fresh test of the frozen rules had 2 unflagged errors in 80 figures, and the same model wrote the code and checked the answers.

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

## Round 2 sample

- `scripts/research/fresh_sample.py 2`: seed 20261224, 20 companies, at most 3 per two-digit SIC group. Same eligibility as round 1.
- Excluded: every company in the merger proxy sample and its checks, the 15 of round 1, and Apple.
- Correct answers are read from the statements and debt notes, with line names and periods, and committed before the code runs. The first result is committed unchanged.
- Conventions, fixed now: a royalty, milestone or other liability that the notes say is accounted for as debt **is** debt, so leaving it out is wrong (the code only flags it). Debt is taken from the balance sheet and checked against the debt note. Where a company prints no operating income, it is gross profit less the operating expense lines. Cash is the cash line as printed.
- Scoring: `python3 scripts/research/score_fresh.py 2`. Correct, NA, flagged wrong and unflagged wrong as above.
- Flag rate: of the correct values among the four scored figures, the share carrying any flag other than `includes_finance_leases` and `already_in_total_debt`.
- Targets on 20: no unflagged wrong value; at least 19 correct for revenue and for net income; at least 16 for EBITDA and for net debt; a flag rate of at most 1 in 5.
