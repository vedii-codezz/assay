# Hand check: shares, dilution, leases and enterprise value

Ten companies drawn at random (seed 20261224) from the 54 cached, excluding the ten read while designing the award rules. Values were read by Claude from the filings as plain text and committed before the comparison ([truth](valuation-hand-truth.csv)). Enterprise value uses a **made-up test price of $10**.

Limits: the same model wrote the code and read the filings; the lease survey had already shown sentences from a few of these; and the cached companies are the ones the rules were written around. This is not a test on new companies.

A missing value scores NA, also where the true value is zero.

| Run | Correct | NA | Flagged wrong | Unflagged wrong | File |
| --- | ---: | ---: | ---: | ---: | --- |
| First run | 67 | 19 | 6 | 6 | [csv](valuation-hand-results-first.csv) |
| Same code, on the filings that were read | 82 | 11 | 3 | 2 | |
| After the fixes | 82 | 11 | 5 | 0 | [csv](valuation-hand-results.csv) |

The last row's "0 unflagged" comes from changing what counts as a warning after seeing the results. **Scored the original way, 2 are still unflagged and wrong.** An earlier version of this page counted some NAs as correct.

- **First run:** Varex and Valaris had filed again after their documents were cached, so the code used filings that were not read and not on disk. They are now scored as of 2026-11-01.
- **The two unflagged errors** are still wrong values. They now carry a warning because excluding restricted stock became a warning:
  - Village Farms: 2,357,030 restricted share grants are not issued yet, but were left out as if they were.
  - Vital Energy: 403,000 cash-settled performance units were counted. The tags do not say they are cash-settled, so no general rule catches it, and the flag it now has is about something else.
- **Fixed:** Valaris tags 781 million unit awards where the table means 781 thousand. A count above the share count is now NA.

Other misses after the fixes:

| Company | What | Verdict | Why |
| --- | --- | --- | --- |
| Valaris | unit awards | NA | the scale error above |
| Valaris | enterprise value $1,238m against $1,251m | flagged wrong | the units are missing |
| Flexsteel | unit awards | NA | two breakdowns that cannot be shown to be separate |
| Flexsteel | enterprise value $37.2m against $39.1m | flagged wrong | the units are missing |
| Paradium.AI | options 3,081,612 against 2,996,449 | flagged wrong | the 10-Q gives no options table, so the 10-K's is used |
| Vital, Quantum Computing, Village Farms | enterprise value | NA | a lease amount is tagged in the filings (two in acquisitions) or mentioned without an amount |

Enterprise value: 5 correct, 3 NA, 2 flagged wrong. Finance leases: 7 correct, 3 NA (Vital, Quantum Computing, Village Farms), none wrong. Shares, preferred stock, minority interests, debt and cash were correct for all ten. Options and unit awards are also NA where Vital, Valaris and Paradium.AI have none to count.

## Coverage on the 54 cached companies

| | Before | After |
| --- | ---: | ---: |
| Enterprise value | 13 | 28 |
| Market cap | 48 | 49 |
| Finance leases NA | 40 | 22 |
| `dilution_missing` | 52 | 28 |
| `basic_shares_only` | 27 | 5 |

The 26 without an enterprise value: finance leases mentioned or tagged without a usable amount (12), a needed filing not downloaded (9), share count missing because of several share classes (5). With the filings present it is 28 of 45.

Revenue, operating income, D&A, EBITDA, net income, debt, preferred stock, minority interests, cash, net debt and share counts are identical before and after for all 54.

Found after the scoring, outside the ten: CVR Partners holds the long-term part of its finance lease in debt and the current part ($847,000) outside it, which was being left out. Fixed.

`python3 scripts/research/score_valuation.py` (needs the filing cache).
