# Does SEC data fill the gap?

Same 20 operating-company targets as [merger-proxy-sample.md](merger-proxy-sample.md). Rules, written before the download and unchanged: [sec-gap-rules.md](sec-gap-rules.md). Inputs: [proxy only](sec-gap-before.csv), [with SEC data](sec-gap-inputs.csv). Output: [sec-gap-results.csv](sec-gap-results.csv).

## Coverage

Both columns use the same test: every input found, net debt included, last twelve months. The two private targets (Tall Oak, SKNY) count as missing.

| Multiple | Proxy only: of 20 | of 18 | With SEC data: of 20 | of 18 | Target |
| --- | --- | --- | --- | --- | --- |
| EV/Revenue | 2 (10%) | 11% | **16 (80%)** | 89% | 70%: **met** |
| EV/EBITDA | 1 (5%) | 6% | **9 (45%)** | 50% | 60%: **not met** |
| P/E | 1 (5%) | 6% | **9 (45%)** | 50% | none set |

## Most common reason for each gap (with SEC data)

| Multiple | Gaps | Most common | Others |
| --- | --- | --- | --- |
| EV/Revenue | 4 | Private company: 2 | ElectraMeccanica: no equity value (ratio set at closing). Sporting Products: no equity value or net debt |
| EV/EBITDA | 11 | EBITDA zero or negative: 8 (Merus, Spirit, Vital, Alteryx, ElectraMeccanica, SunLink, Sharecare, Superior) | Private: 2. Sporting Products: 1 |
| P/E | 11 | Net loss: 8 (Merus, Spirit, Vital, Alteryx, ElectraMeccanica, Sharecare, Superior, RXO) | Private: 2. Sporting Products: 1 |

Proxy only, the usual reason is that the target's financial statements, or a prior-year interim period, are not in the proxy.

## One rule that conflicts, shown both ways

The rules file says to use the proxy's statements for Tall Oak. The table above counts both private targets as missing. Following the rules file instead:

| Multiple | Proxy only | With SEC data | Target |
| --- | --- | --- | --- |
| EV/Revenue | 3 of 20 (15%) | 17 of 20 (85%) | met either way |
| EV/EBITDA | 2 of 20 (10%) | 10 of 20 (50%) | not met either way |
| P/E | 2 of 20 (10%) | 10 of 20 (50%) | none set |

## One rule that looks wrong for one deal

"A value stated in the proxy" gives Tall Oak an equity value of $425.0M, but that price includes repaying $112.5M of Tall Oak's debt, so net debt is counted twice. This affects only the table just above, and no count.

| Tall Oak | Equity value | EV | EV/Revenue | EV/EBITDA | P/E |
| --- | --- | --- | --- | --- | --- |
| Rule as written (in the CSVs) | 425.0 | 532.2 | 5.00 | 8.72 | 14.84 |
| Price less repaid debt plus cash | 317.8 | 425.0 | 4.00 | 6.96 | 11.09 |

## The earlier figures were on a looser test

PR #4 gave 7, 6 and 3 of 20 from proxies. Those accept a full-year denominator and do not require net debt. The rules require the last twelve months, which McGrath, Valaris and RXO proxies cannot give. Do not compare 35% with 80%.

## Check against the filings
34 multiples are counted as available. Each input behind them was rechecked: company ID, period, units and scale against the tagged data inside each 10-K or 10-Q; price and share count against the proxy passage; liability lines read for missed debt.

- **Corrected: 3 multiples, all Valaris.** The share count came from the 10-Q (69,435,807); the proxy has a later one (69,443,058). No ratio changes at two decimals.
- **Citation fixed, value unchanged:** MoneyLion's debt is now cited as its two balance-sheet lines.
- The same reader entered and checked the values. It is not an independent check.

## Choices the rules did not cover
Made with the data in view.
- Stock deals: the value printed in the proxy at announcement. SunLink uses 20 June 2025.
- McGrath's $124.72 is stated by the proxy inside the banker's section.
- Options are added by the treasury stock method only where an exercise price was read; otherwise left out, and the row says so.
- Spirit's $649.4M of customer financing is not counted as debt. Counting it would raise EV/Revenue from 1.33 to about 1.43.

## Read with care
- 20 companies is a small sample: one company is 5 points.
- EV/EBITDA cannot reach 60% on reported figures here: 8 are negative and 2 are private.
- Vital and Superior are negative only because of impairment charges. Adding those back is company-adjusted EBITDA and is not counted.
- Several counted multiples are not useful (EV/EBITDA above 140x for Talkspace, P/E above 200x for Iteris). Profit under 2% of revenue is flagged and still counted: RXO on EV/EBITDA; Iteris, MoneyLion and Kaman on P/E.
- SunLink's positive net income, and so its P/E, comes from discontinued operations.
- Merus, Alteryx and Talkspace hold securities that are not deducted from net debt.
- Iteris, Merus, ElectraMeccanica, McGrath and SunLink each filed a 10-K/A before the proxy. None carries tagged financial figures, so the original 10-K is used; the amendments were not read.

## Recommendation
Precedent Deals can offer EV/Revenue if it reads the target's 10-K and 10-Qs as well as the proxy. EV/EBITDA on reported figures will often be NA. Show NA with the reason, or decide separately on a labelled adjusted-EBITDA fallback.

## Reproduce
```
SEC_USER_AGENT="Your Name you@example.com" python3 scripts/research/sec_gap.py
python3 scripts/research/gap.py --verify
python3 scripts/research/gap.py
```
