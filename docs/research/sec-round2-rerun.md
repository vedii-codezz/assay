# Rerun of the 32 companies after the round 2 changes

The same 32 companies used so far, plus Apple. **These 32 shaped the rules, so this says nothing about new companies.**

**No figure got worse.** No value that was correct changed, and no correct value became wrong or NA.

| Set | Revenue | Net income | EBITDA | Net debt |
| --- | --- | --- | --- | --- |
| 17 proxy targets, correct of 17 | 17 → 17 | 17 → 17 | 16 → 16 | 17 → 17 |
| 15 round 1, correct of 15 | 15 → 15 | 15 → 15 | 10 → 13 | 11 → 14 |

"Before" is the code frozen at `f994c75` against the corrected answers. The 17's figures are identical to [sec-financials-comparison.csv](sec-financials-comparison.csv), flags included. Every round 1 figure: [sec-round2-rerun.csv](sec-round2-rerun.csv). Apple is unchanged.

## What changed

| Company | Figure | Before | After |
| --- | --- | --- | --- |
| T Stamp | EBITDA | NA | correct |
| T Stamp | net debt | unflagged wrong | correct |
| Atomera | EBITDA | flagged wrong | correct |
| Atomera | net debt | NA | correct, flagged `cash_includes_restricted_cash` |
| CVR Partners | net debt | NA | correct |
| Village Farms | EBITDA | NA | correct, flagged `operating_income_calculated` |
| Spero | net debt | unflagged wrong | flagged wrong: the 103.0m royalty liability is flagged and named, not added |
| Village Farms | finance leases | unflagged wrong | NA: the balance sheet adds operating and finance leases together |

The last row is not one of the six suggested fixes. It was added because it was a wrong value with no flag.

## Still NA

- Alliance and SunLink EBITDA: the 10-Q cash flow statement is condensed to totals.
- Spero EBITDA: the 10-Q cash flow statement has no D&A line.

## Flags

14 of 124 correct scored values carry a flag (11%): 7 of 67 on the 17, 7 of 57 on round 1.

## Safety check

With the "includes accrued interest" fix switched off, T Stamp's 1,123,931 notes payable line is flagged and named. With the royalty rule switched off, Spero's two royalty liability lines (50,756,000 and 52,283,000) are flagged and named.
