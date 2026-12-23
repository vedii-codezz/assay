# Short descriptions instead of the full 10-K

Written and committed before scoring.

- **Question:** what does a user get who types 2-3 sentences instead of starting from a company?
- **Descriptions:** `peer-short.csv`, one for each of the 17 development targets, written by Claude from the opening of the target's Item 1 (the 10-K used at its proxy date): what it sells, to whom and how. No company names and no peers.
- **Not blind:** Claude had seen these targets' peer lists when building the answer key. The lists were not reopened while writing.
- **Scoring:** the frozen settings, the same dates, pool and counted peers; `scripts/research/peer_short.py`. Run once; nothing is tuned and the descriptions are not edited afterwards.
- **Headline:** words only, because a typed description has no SIC code, so this is what the app does. Words plus the target's SIC is secondary.
- **Full 10-K figures on the same targets are flattered:** these targets were used for tuning.
