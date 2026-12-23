# Does SEC data fill the gap?

Same 20 operating-company targets as [merger-proxy-sample.md](merger-proxy-sample.md). Rules: [sec-gap-rules.md](sec-gap-rules.md). Inputs with accession numbers: [sec-gap-inputs.csv](sec-gap-inputs.csv). Output: [sec-gap-results.csv](sec-gap-results.csv).

## Coverage

| Multiple | Proxy, earlier labels (full year accepted) | Same, net debt required | With SEC data | Target |
| --- | --- | --- | --- | --- |
| EV/Revenue | 7 (35%) | 6 (30%) | **17 (85%)** | 70%: met |
| EV/EBITDA | 6 (30%) | 5 (25%) | **10 (50%)** | 60%: not met |
| P/E | 3 (15%) | 3 (15%) | **10 (50%)** | none set |

The first two columns accept a full-year denominator; the last requires the last twelve months, so they are not like for like. Vital counted for EV/EBITDA from its proxy and is a gap on the last twelve months, so that line moves 5 − 1 + 6 = 10.

## Why gaps remain

| Multiple | Most common reason | Others |
| --- | --- | --- |
| EV/Revenue (3 gaps) | No equity value (all 3): ElectraMeccanica's exchange ratio is set at closing, Vista states only an enterprise value, SKNY is private | SKNY also has no revenue |
| EV/EBITDA (10 gaps) | EBITDA is zero or negative: 8 (Merus, Spirit, Vital, Alteryx, ElectraMeccanica, SunLink, Sharecare, Superior) | Vista and SKNY: inputs not found |
| P/E (10 gaps) | Net loss: 8 (Merus, Spirit, Vital, Alteryx, ElectraMeccanica, Sharecare, Superior, RXO) | Vista and SKNY: inputs not found |

- **More filings will not reach 60% for EV/EBITDA.** With 8 negative, at most 12 companies could count, and only if both Vista and SKNY did.
- **Impairments decide two.** Vital and Superior are negative only because of impairment charges. Adding them back would give 12 of 20 (60%). That is company-adjusted EBITDA, so it is not counted here.
- **Vista is a gap by rule.** Its price is on a cash-free, debt-free basis, so EV/EBITDA could be computed from the stated enterprise value. The test requires net debt and equity value, which the segment does not have. Tall Oak's price is similar, but its own balance sheet gives the net debt.

## Read with care
- 20 companies is a small sample: one company is 5 points.
- A counted multiple is not necessarily a useful one. Several are very high (EV/EBITDA above 140x for Talkspace, P/E above 200x for Iteris). Profit under 2% of revenue is flagged but still counted: RXO on EV/EBITDA; Iteris, MoneyLion and Kaman on P/E.
- Values were read by hand. `gap.py --verify` confirms that each number appears in the filing it cites, not that it is the right line.
- Dilution is incomplete: several option counts have no exercise price and are left out (see each row's note).
- SunLink's value counts its new preferred shares at liquidation preference. Its positive LTM net income, and so its P/E, comes from discontinued operations; operations lose money.
- Merus, Alteryx and Talkspace hold securities that are not deducted from net debt.

## Recommendation
EV/Revenue is workable if Precedent Deals reads the target's 10-K and 10-Qs as well as the proxy. EV/EBITDA on reported figures will be NA for many targets whatever the source. Decide whether to show NA with the reason, or to add a labelled adjusted-EBITDA fallback.

## Reproduce
```
SEC_USER_AGENT="Your Name you@example.com" python3 scripts/research/sec_gap.py
python3 scripts/research/gap.py --verify
python3 scripts/research/gap.py
```
