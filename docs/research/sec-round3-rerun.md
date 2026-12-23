# Rerun after the round 2 fixes

**This is a rerun, not a fresh test.** Every company here has been used before, and the 20 from round 2 shaped these rules. It shows that the known misses are dealt with and nothing else moved. It says nothing about new companies. The [round 2 results](sec-fresh2-results.md) stand as the only test of the rules on unseen companies.

Every company tested so far: the 18 public proxy targets (17 and one segment), the 15 of round 1, Apple and the 20 of round 2. All from the cache, no downloads.

**No figure got worse.** "Worse" means correct → wrong or NA, NA → wrong, or flagged wrong → unflagged wrong. No figure in the rerun is wrong without a flag.

| Set | Revenue | Net income | EBITDA | Net debt |
| --- | --- | --- | --- | --- |
| 17 proxy targets, correct of 17 | 17 → 17 | 17 → 17 | 16 → 16 | 17 → 17 |
| 15 round 1, correct of 15 | 15 → 15 | 15 → 15 | 13 → 13 | 14 → 14 |
| 20 round 2, correct of 20 | 19 → 19 | 20 → 20 | 16 → 18 | 16 → 18 |

Apple and the segment deal are unchanged. Every figure: [proxy targets](sec-round3-rerun-proxy.csv), [round 1](sec-round3-rerun-round1.csv), [round 2 companies](sec-round3-rerun-fresh2.csv).

## What changed

| Company | Figure | Round 2 | Rerun |
| --- | --- | --- | --- |
| Westinghouse | EBITDA | unflagged wrong | correct: the amortization credit is left out |
| Cytek | net debt | unflagged wrong | flagged wrong: the 8.4m loan inside "Other current liabilities" is named, not added |
| Clearway | EBITDA | flagged wrong | correct: contract amortization and derivative changes are left out |
| TREASURE GLOBAL | net debt | flagged wrong | correct: the insurance loan is debt |
| Twin Vee | net debt | flagged wrong | correct: restricted cash shown separately is left out |
| CERUS | revenue | flagged wrong | NA: the year-to-date total leaves out government contract revenue |
| Wayfair | net debt | flagged wrong | flagged wrong: the 227m gap is now named, not added |

## Still wrong or NA

- Flagged wrong: Cytek, Wayfair and Spero net debt. The code flags borrowing it cannot place; it does not add it.
- NA: Alliance, SunLink and Spero EBITDA (round 1 and proxy causes), Matinas EBITDA (year-to-date D&A shows a dash), Summit EBITDA (no operating income line), CERUS revenue.

## Flags on correct scored values

| Set | Before | After |
| --- | --- | --- |
| 17 proxy targets | 7 of 67 | 8 of 67 |
| 15 round 1 | 7 of 57 | 7 of 57 |
| 20 round 2 | 7 of 71 | 8 of 75 (four values became correct) |

The new one on the proxy targets is Kaman's debt: its note total is 372,000 above the balance sheet and no disclosed discount or issuance cost explains it.

While the checks were being written, correct values were also flagged for ON Semiconductor and Vital Energy (gaps that their disclosed discounts, issuance costs and premiums add up to exactly), Riley Exploration (advances from joint interest owners) and Paradium.AI (debentures listed inside "Liquidated damages payable"). The checks were then narrowed: a gap is explained only by a matching disclosed amount or sum, only "other" or "accrued" liability lines are broken down, and joint interest advances are excluded. **That is tuning on companies already used.**

## Known limits

- The fresh test had **2 unflagged errors in 80 figures** (4 figures for 20 companies). Fixing those two does not show that the rate is now zero.
- **The same model wrote the code and checked the answers.** Committing the answers first fixes the order, not the independence.
- A new accuracy claim needs a new random sample, ideally checked by a person.
- The new debt checks were narrowed after seeing what they flagged on these companies.
- Two new rules match words in labels (which lines are credits or contract items, which note rows are borrowing), so wording not seen yet can slip past them. This is why every EBITDA and net debt figure starts as "needs review".
