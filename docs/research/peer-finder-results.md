# Peer Finder ranking test: results

Rules and measures: [peer-finder.md](peer-finder.md). Raw result: `peer-final.json`, committed once and unchanged. Examples: [peer-finder-examples.md](peer-finder-examples.md).

## Verdict
The frozen ranking (words plus SIC code) found on average **63.9%** of the bankers' matched peers in its top 20, on 17 targets it had not been scored on.

| Target (provisional) | Result | Met |
| --- | --- | --- |
| Main measure at least 50% | 63.9% | Yes |
| At least 10 points above SIC only | +34.1 points (95% interval 24.1 to 44.7) | Yes |

It is an average: 6 of the 17 targets are below 50%.

## Final half (17 targets, 197 counted pairs)
| Ranking | Mean | Lowest | Highest | Pooled | Targets beating / tying / losing to SIC |
| --- | --- | --- | --- | --- | --- |
| SIC code only | 29.8% | 2.5% | 74.1% | 31.0% | baseline |
| Words only | 63.9% | 27.8% | 100% | 58.9% | 15 / 0 / 2 |
| **Words plus SIC (primary)** | **63.9%** | 28.6% | 100% | 59.4% | 17 / 0 / 0 |

- The largest mean possible is 98.6%.
- **SIC added almost nothing to the mean over words alone** (less than 0.1 point). It did remove both losses against SIC only.
- The development half scored 76.4% (SIC 46.4%). SIC is not tuned and also fell, by about 17 points, which suggests the final half is a harder mix. Tuning may explain part of the 12.5-point drop; this was not tested.
- One company moves the mean by up to about 6 points (100% / 17).

### By target
| Target | Peers counted / named | Words + SIC | Words | SIC only |
| --- | --- | --- | --- | --- |
| Varex Imaging | 7 / 11 | 29% | 57% | 14% |
| Agile Therapeutics | 16 / 18 | 31% | 31% | 21% |
| Sharecare | 13 / 14 | 38% | 38% | 9% |
| MoneyLion | 18 / 20 | 39% | 28% | 34% |
| Primo Water | 14 / 17 | 43% | 50% | 29% |
| Avangrid | 26 / 30 | 46% | 54% | 44% |
| PTC | 7 / 11 | 57% | 71% | 22% |
| Accolade | 10 / 10 | 60% | 30% | 11% |
| ON24 | 10 / 10 | 60% | 70% | 20% |
| BM Technologies | 10 / 11 | 70% | 60% | 41% |
| Alteryx | 14 / 14 | 71% | 64% | 31% |
| American Woodmark | 7 / 7 | 71% | 71% | 3% |
| Shyft Group | 10 / 11 | 80% | 90% | 10% |
| Paragon 28 | 10 / 12 | 90% | 70% | 72% |
| Fathom Digital | 9 / 12 | 100% | 100% | 34% |
| Axalta | 7 / 8 | 100% | 100% | 37% |
| SilverBow Resources | 9 / 10 | 100% | 100% | 74% |

## All banker-chosen pairs, including those not matched
The score above counts only peers that are SEC 10-K filers. Over every pair the bankers named, foreign peers count as not found.

| Pairs | SIC only | Words | Words plus SIC |
| --- | --- | --- | --- |
| Final-half targets (226) | 27.0% | 51.3% | **51.8%** |
| All 432: development, final, and 43 for targets never searched | 28.4% | 50.7% | **51.9%** |

By half, for the primary ranking: development found 107 of 163 pairs, final 117 of 226. About half of what bankers chose is found in a top 20. What happened to all 432 pairs:

| Outcome | Pairs |
| --- | --- |
| Found in the top 20 | 224 |
| Searched but ranked too low (the largest gap) | 116 |
| No usable 10-K: foreign, not filing or not matched | 49 |
| Never searched (targets with under 5 usable peers) | 43 |

## Peers in both halves
11 peers are on lists in both halves. With them removed from the counted peers and the candidates, the final-half mean is 65.1% (words only 67.2%, SIC 30.6%). The result holds.

## The one error found after the key was locked
"Atlantica" (on Avangrid's list) was matched by name to ATLANTICA INC, an unrelated blank-check shell. The company the bankers meant files no 10-K.

| | Locked key | Without the wrong pair |
| --- | --- | --- |
| Words plus SIC | 63.9% | 64.0% |
| Words only | 63.9% | 64.0% |
| SIC only | 29.8% | 29.9% |

Every other matched name and SIC code was looked over once and no other wrong company was seen.

## Biggest misses and causes
80 of the 197 counted peers were more likely outside the top 20 than in it: 42 ranked 21 to 50, 28 ranked 51 to 200 and 10 below 200. The causes below are Claude's reading of the lists, not a measured split.

| Cause | Where | Examples (rank) |
| --- | --- | --- |
| More near-identical peers than 20 places | Avangrid: 13 utilities at ranks 21 to 44 | Avista (21), Xcel (22), FirstEnergy (23) |
| List built on a business model, not on what the company does | Primo Water, "route-based services" | Cintas (525), UniFirst (752), Chemed (417), Brink's (216) |
| Very large or diversified companies, described in broad terms | MoneyLion, PTC | Apple (491), Alphabet (265), Netflix (207), Emerson (201) |
| Peers chosen for the customer or end market | Varex (parts for medical imaging; ranking found electronics makers), Sharecare | Orthofix (109), Definitive Healthcare (131), Alight (127) |
| Peers picked among many same-industry companies, perhaps by size or stage (the ranking uses neither) | Agile Therapeutics | 11 drug, diagnostics and device companies at ranks 21 to 98 |
| Item 1 came out empty | PTC | Honeywell: no usable heading in any of its 10-Ks |

## Pool size
Mean share found when only some of the 500 randomly drawn companies are included (5 draws averaged for 100 to 400). Every column also includes the targets and bankers' peers, and only companies with a usable 10-K at the proxy date are searched: a typical search covers about 360 companies at 0 and 775 at 500 (382 to 455 of the 500 are usable on a given date).

| Random companies drawn | 0 | 100 | 200 | 300 | 400 | 500 |
| --- | --- | --- | --- | --- | --- | --- |
| Words plus SIC | 75.6% | 72.8% | 69.0% | 67.2% | 65.4% | 63.9% |
| SIC only | 44.3% | 39.4% | 36.3% | 33.3% | 31.3% | 29.8% |

The score is still falling at 500 drawn. Against every SEC filer it would likely be lower; how much lower was not measured. The random companies include shells and very small firms, which are probably easier to rank below real peers than a pool of similar-sized companies would be.

## Is a paid AI provider worth testing?
Worth one small test, though both targets are met without it.
- **For:** 80.7% of counted peers are already in the top 50, against 59.4% in the top 20. Having a model re-order the top 50 is where it could help.
- **Against:** it cannot reach the theme-based peers far down the list, or more than 20 peers.
- **Care needed:** a model may have seen these proxies and their peer lists in training, which would flatter it. The final half is now used, so a fair claim of improvement needs new targets.
- Tune it on the development half and compare on targets filed after the model's training data ends.

## Data checks
- 2,923 10-Ks downloaded, all whole, no 404s. At least 382 usable random companies at every proxy date.
- Item 1: 20 random companies were correct (right heading, ends at Item 1A). A fallback for a bare "Business" heading was then added and a fresh 20 were correct. 31 extractions are still empty and 19 are under 5,000 characters.
- Every target and counted peer text (356) was checked for being cut short: none was. Honeywell's is empty. Rollins' runs on into its risk factors, because it numbers them "1.A". Short texts such as Exxon Mobil (7,380 characters) and Rockwell (8,465) are really that short.
- One of the 20 hand-checked companies, Alabama Power, files jointly: its Item 1 opens with its parent, Southern Company.
- Freeze commit `9197ea7`, pushed before the final run; result commit `87b98a9`.

## Limits
- Claude extracted the answer key and saw every peer list, so the final half was unseen by the method's scores, not by its author.
- A missed list in a proxy cannot be ruled out; one was found and added before the lock.
- SIC codes are today's, not those at the proxy date.
- At least one blank-check company (Chi Special Acquisition) and some shells are in the random pool.
- Names are removed by rule. Brand and product names that differ from company names remain.

## A change tried and dropped (28 December 2026)
Nothing in the app or the ranking changed. The figures above still hold.

### Cause
Why the ranking put Toast's restaurant-software rivals low, on the app's 866 companies (`max_df` 0.25, SIC weight 0.1):

- **Marqeta, 2nd:** it shares card and compliance words with Toast (AML, BSA, PCI, interchange), and its SIC code earns a larger bonus than Flywire's, which beats it on words alone.
- **Shift4, 16th:** mostly words (15th on words alone). Its few restaurant terms are diluted by general payments text.
- **PAR, 27th:** its SIC code. It is 8th on words, but 3578 shares nothing with Toast's 7374, so it gets no bonus.

### Three versions
Chosen on the 17 development targets, by a rule fixed before scoring: highest mean, within 1 point a tie for the simplest, then PAR in Toast's top 20 with Shift4 no lower, then no drop on the final 17.

| Version | Development mean |
| --- | --- |
| Current | 76.4% |
| A: SIC weight 0.05 | 76.6% |
| B: only the first 15,000 characters of each Item 1 | **77.8%** |
| C: A and B | 75.3% |

B was chosen. Its gain was weak: 5 targets better, 5 worse.

### Toast, current to B
| Peer | Rank |
| --- | --- |
| Agilysys | 7 to 1 |
| PAR | 27 to 3 |
| Block | 6 to 6 |
| Shift4 | 16 to 8 |
| Marqeta | 2 to 10 |
| Flywire | 4 to 84 |

### The 17 final targets with B
Run once. Mean **61.9%** against 63.9% (pooled 58.4% against 59.4%).

| Target | Current to B |
| --- | --- |
| Fathom Digital | 100% to 56% |
| Sharecare | 38% to 23% |
| PTC | 57% to 43% |
| Accolade | 60% to 50% |
| Primo Water | 43% to 36% |
| Agile Therapeutics | 31% to 56% |
| American Woodmark | 71% to 86% |
| Varex Imaging | 29% to 43% |
| Avangrid | 46% to 50% |

The other eight did not change.

### Why it was dropped
It lowered the 17-company mean. Cutting the later text removes compliance words, but for some companies it evidently also removes words that find their peers; which words was not looked into. The change is kept in [peer-ranking-opening.patch](peer-ranking-opening.patch).

**Another attempt needs new test companies.** The 17 final targets have now been used twice, and the development set did not predict the drop.
