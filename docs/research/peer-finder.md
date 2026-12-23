# Peer Finder ranking test: rules and measures

Written before any 10-K was downloaded or any ranking was run.

## Answer key
- Source: the advisers' "selected companies" lists in the 67 proxies labelled operating company.
- A list counts when it values the company being acquired or merged, and that company files with the SEC. This includes a list the buyer's adviser drew up for it. Buyer lists and precedent transactions are left out.
- All lists for one target are combined, including segment lists. 43 targets have a list; the 24 left out are in `peer-key-excluded.csv` with a reason each.
- Claude picked the lists out of the filings; `peer_key.py --verify` checks that each passage is in its filing and names its peers. It does not check that no list was missed. The adviser column is the bank named closest before the list, not checked by hand.
- Names are matched to SEC company numbers only on an exact name or a recorded hand decision. Foreign companies without a 10-K stay unmatched or are marked "no 10-K".

## Targets and split
- Eligible: at least 5 matched peers with a 10-K filed before the proxy (34 on the indexes; a few early-2024 cases are confirmed after the download).
- Halved at random with seed 20261224 (`peer-split.csv`). That file is fixed: the download and the scorer read it. A target left with fewer than 5 usable peers after the download is removed and nothing is reshuffled. Claude saw all the peer lists while extracting them, so the final half is unseen by the method's scores, not by its author.

## Company pool
- Every target and matched peer, plus 500 other companies drawn (so that at least 300 are usable at each proxy date) at random (seed 20261224) from 10-K filers in the 2022 Q4 to 2026 Q4 indexes: US business address, SIC code not financial (6000-6999), not blank-check, not empty.
- For each target, a company is searched by the latest 10-K it filed before the proxy, no more than 18 months old. 10-K/A is not used. The target is never returned.
- Every pool company's name, including former names, is removed from every description.

## Rankings
1. SIC code only (baseline): same 4 digits, then 3, then 2, then the rest.
2. Word matching on Item 1 (BM25).
3. Word matching plus SIC code.

## Measures
- **Main:** for each target, the share of its bankers' peers found in the top 20; then the mean over targets.
- Also: the pooled share, and the largest share possible (a target with more than 20 peers cannot reach 100%).
- The peers counted are those with a usable 10-K before the proxy. The unmatched share is reported beside the score.
- SIC ties are scored as the expected result over random tie orders, never broken by name or number.
- A 95% paired bootstrap interval over targets for the gain over SIC only.
- Pool size: the score again with random subsets of the added companies.

## Targets (provisional, on the final-test half)
- Main measure at least 50%.
- At least 10 percentage points above SIC only.

The method is tuned on the development half, committed and frozen, then run once on the final half. That result is committed unchanged.

## Limits known now
- The 33 proxies not labelled operating company, including 5 asset sales, were not rechecked by hand.
- SEC's filing list gives each company's SIC code today, not at the proxy date.
- The pool is rich in bankers' peers, so scores will be higher than against every listed company.

## Added before scoring
Added after the download and before any ranking was scored. The measures and targets above are unchanged.

- **Locked key:** `peer-key-locked.csv`, settled from the filing lists. 362 of 432 pairs have a usable 10-K, 52 are unmatched and 18 are companies with no 10-K. A later error is reported with results under both keys.
- **Primary ranking:** one of "word matching" or "word matching plus SIC", named from the development half before the final run. The two targets apply to it alone.
- Also reported: the lowest and highest target score; how many targets beat, tie and lose to SIC only.
- **Peers in both halves:** the number, and the final score with them removed from both the counted peers and the candidates.
- **All banker pairs:** found peers over every pair for the final-half targets, matched or not; and over all 432 pairs, where the 9 targets never searched count as not found.
- **Failed extraction:** the company stays in the pool with empty text.
- **"Why this peer" examples (seed 20261224):** Accolade, ON24, Axalta, Agile Therapeutics, PTC.

## Method freeze
Added 23 December 2026, after tuning on the development half and before the final half was scored.

- **TF-IDF cosine, not BM25** (1 + log term count; IDF from the descriptions searched for that proxy date). Ranking 3 adds `sic_weight` times the SIC match (same 4 digits 1, 3 digits 0.75, 2 digits 0.5, else 0).
- **Frozen:** words in more than 25% of descriptions ignored; `sic_weight` 0.1; primary ranking is **words plus SIC**. Chosen from the middle of the flat region, not the best cell.
- **Names:** every pool company's full name and each uncommon word of it are removed ("Wesson", "nCino"). This also removes some place names.
- **Item 1:** a line saying only "Business" is used when no "Item 1" heading gives any text. 20 random companies were correct before this change and a fresh 20 after it. 31 of 2,923 extractions are empty.

Development grid, mean share found in the top 20 (17 targets). SIC only: 0.464.

| Words ignored above | Words only | + SIC 0.05 | + SIC 0.1 | + SIC 0.2 | + SIC 0.4 |
| --- | --- | --- | --- | --- | --- |
| 10% | 0.737 | 0.778 | 0.770 | 0.697 | 0.627 |
| 25% | 0.755 | 0.766 | 0.764 | 0.695 | 0.632 |
| 50% | 0.742 | 0.754 | 0.768 | 0.696 | 0.623 |

Before the name fix the best cell was 0.773 and the chosen one 0.764.
