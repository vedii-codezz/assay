# Hand check: shares, dilution, leases and enterprise value

Ten companies drawn at random (seed 20261224) from the 54 cached, excluding the ten read while designing the award rules. Values were read by Claude from the filings as plain text and committed before the comparison ([truth](valuation-hand-truth.csv)). Enterprise value uses a **made-up test price of $10**.

Limits: the same model wrote the code and read the filings; the lease survey had already shown sentences from a few of these; and the cached companies are the ones the rules were written around. This is not a test on new companies.

**This was not an independent test.** The wording rules for restricted stock and cash-only awards were also written after reading these filings. A missing value scores NA, also where the true value is zero.

"Original scoring" counts no flag about restricted stock or cash-only awards as a warning, as in the first run. "Later scoring" does.

| Run | Scoring | Correct | NA | Flagged wrong | Unflagged wrong | File |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| First run | original | 67 | 19 | 6 | 6 | [csv](valuation-hand-results-first.csv) |
| Same code, on the filings that were read | original | 82 | 11 | 3 | 2 | |
| Current code | original | 83 | 11 | 3 | 1 | |
| Current code | later | 83 | 11 | 4 | 0 | [csv](valuation-hand-results.csv) |

The one unflagged error under original scoring is Vital Energy's 403,000 cash-settled performance units, still counted; the tags do not say they are cash-settled. They are now flagged `cash_settled_unclear`.

- **First run:** Varex and Valaris had filed again after their documents were cached, so the code used filings that were not read and not on disk. They are now scored as of 2026-11-01.
- **Village Farms** is now correct: its filing says restricted shares are issued on vesting, so its 2,357,030 are counted.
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

| | Original | Before the nine downloads | After downloads and rules |
| --- | ---: | ---: | ---: |
| Enterprise value | 13 | 28 | 34 |
| Finance leases NA | 40 | 22 | 19 |
| `dilution_missing` | 52 | 28 | 26 |
| `basic_shares_only` | 27 | 5 | 2 |

All 34 enterprise values are marked needs review. The 20 without one: finance leases mentioned or tagged without a usable amount (17), share count missing because of several share classes (3: Genie Energy, Versant, Alteryx; some of the 17 have this too).

Every changed value is listed in [valuation-changes.md](valuation-changes.md). The nine downloads changed only those nine companies. The rules then changed:

| Company | Unit awards | Why |
| --- | --- | --- |
| Village Farms | 0 to 2,357,030 | restricted shares are issued on vesting |
| Aviat Networks | 275,000 to 620,000 | the same |
| Adeia | 1,691,000 to 0 | performance rows of its restricted stock table; issue status unclear |
| Riley | 406,470 to 0 | performance restricted stock; the filing does not say it is issued |
| Cerus | 38,556,000 to 19,256,000 | "19.3 million" in the text was added to the table's 19,256,000 |

Found after the scoring, outside the ten: CVR Partners holds the long-term part of its finance lease in debt and the current part ($847,000) outside it, which was being left out. Fixed.

`python3 scripts/research/score_valuation.py` (needs the filing cache).
