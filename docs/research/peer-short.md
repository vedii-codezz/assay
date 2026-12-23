# Short descriptions instead of the full 10-K

Written and committed before scoring.

- **Question:** what does a user get who types 2-3 sentences instead of starting from a company?
- **Descriptions:** `peer-short.csv`, one for each of the 17 development targets, written by Claude from the opening of the target's Item 1 (the 10-K used at its proxy date): what it sells, to whom and how. No company names and no peers.
- **Not blind:** Claude had seen these targets' peer lists when building the answer key. The lists were not reopened while writing.
- **Scoring:** the frozen settings, the same dates, pool and counted peers; `scripts/research/peer_short.py`. Run once; nothing is tuned and the descriptions are not edited afterwards.
- **Headline:** words only, because a typed description has no SIC code, so this is what the app does. Words plus the target's SIC is secondary.
- **Full 10-K figures on the same targets are flattered:** these targets were used for tuning.

## Result (17 development targets, run once)
| Query | Words only | Words plus SIC |
| --- | --- | --- |
| Full Item 1 | **75.5%** | 76.4% |
| 2-3 sentence description | **63.5%** | 72.5% |

- A short description loses about 12 points with words only, which is what the app's typed start uses. Lowest target: 26.7% full, 11.1% short.
- Words plus SIC loses much less (about 4 points). The app's typed start has no SIC code: the industry filter narrows the list but is not treated as the subject's code. Asking for a code is worth testing; it was not tuned or built here.
- **Held-out context:** on the 17 final test targets, which were not tuned on, the full 10-K with words only found **63.9%**, not 75.5% (`peer-final.json`). The 75.5% is not the product's accuracy. Short descriptions have not been scored on held-out targets.
- A few details in the descriptions (for example SunLink's "medical equipment" and NeueHealth's "primary care") are not in the opening 2,400 characters printed while writing, so the writer drew on more than that opening or on prior knowledge. They were not edited after scoring.
- Per target: `peer-short-result.json`.
- Short of a fresh test: same 17 targets the method was tuned on, and the writer had seen the peer lists.
