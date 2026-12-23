# Merger proxy sample: summary

100 DEFM14A filings, 2023-12-22 to 2026-12-21, seed 20261222, one per deal, labelled by the [rules](labelling-rules.md). All 100 have their end marker and full proxy document. Two (`0001193125-24-203187`, `0001641172-25-022816`) declare 2 and 1 more documents than they hold; the numbering gaps are among the XBRL data files at the end. Script labels: [merger-proxy-sample.csv](merger-proxy-sample.csv). Hand labels: [merger-proxy-checks.csv](merger-proxy-checks.csv).

**Recommendation: build Precedent Deals with a wider scope. Read the target's 10-K and 10-Q as well as the proxy.** A proxy alone is not enough. EV/EBITDA still misses its target with that wider scope: see "Measured since".

## Operating-company targets

From proxies alone: **EV/Revenue 35%, EV/EBITDA 30%**, against thresholds of 70% and 60%. **Not viable as planned.**

| 20 targets | stated | calculable | missing |
| --- | --- | --- | --- |
| EV/Revenue | 0% | 35% | 65% |
| EV/EBITDA | 0% | 30% | 70% |
| P/E | 0% | 15% | 85% |

These are hand labels on filings drawn at random; each share is only good to about ±20 points. The passage behind each of the 60 labels is in [merger-proxy-passages.csv](merger-proxy-passages.csv). One label changed when the passages were added: ElectraMeccanica's EV/Revenue is now `missing`, because its only deal values are a banker's ranges.

Of the 13 targets with no EV/Revenue, 10 are public companies whose own financials are not in the filing. The others are a target with no revenue, a segment with no separate figures and a deal with no stated value. Whether SEC data fills the gap is tested separately.

## Banks, insurers and funds

Shown separately: EBITDA does not apply to them. 7 of the 40 checked filings (six banks or insurers, one business development company).

| 7 targets | stated | calculable | missing |
| --- | --- | --- | --- |
| EV/Revenue | 0 | 5 | 2 |
| EV/EBITDA | 0 | 0 | 7 |
| P/E | 3 | 3 | 1 |

The other 13 checked filings are 11 blank-check mergers, 1 asset sale and 1 redomiciliation.

## Measured since
The 10-K and 10-Q test has been run on these 20 companies, in `sec-gap-results.md` ([PR #5](https://github.com/vedii-codezz/assay/pull/5), not yet merged): EV/Revenue 80% (met), EV/EBITDA 45% (not met), against targets of 70% and 60%, with the two private targets counted as missing.
## The script is not accurate enough

The bar was at most 2 wrong filings in 20. A filing is wrong if any of its three labels is wrong.

| Check | Wrong filings | False positives (values) | Missed (values) |
| --- | --- | --- | --- |
| First 20 | 8 | 4 | 7 |
| After fixes, 20 different filings | **9** | 2 | 9 |

- **False positives:** acquirer or blank-check figures read as the target's; "other operating income" read as operating income.
- **Missed:** the target's column in two-company pro forma tables; implied per-share value in stock mergers; a multiple stated in a banker's table column.
- One further label in the second set was right but cited the parent company's column, so **do not trust the CSV's passages without reading them**.

Text patterns cannot reliably tell whose figures a table shows. Extraction in the app needs to read table headings and entity names, with a person confirming each value.

## Script labels, all 100

For reference only, given the error rate. Types: 67 operating company, 16 SPAC, 10 bank or insurer, 5 asset sale, 2 REIT.

| | stated | calculable | missing | Most common reasons missing |
| --- | --- | --- | --- | --- |
| EV/Revenue | 0 | 38 | 62 | not in filing 41, no cash price 15 |
| EV/EBITDA | 0 | 18 | 82 | not in filing 48, negative 20 |
| P/E | 2 | 24 | 74 | not in filing 33, negative 27 |
| Operating (67): EV/Revenue | 0 | 24 | 43 | not in filing 31 |
| Operating (67): EV/EBITDA | 0 | 12 | 55 | not in filing 37 |
| Operating (67): P/E | 0 | 13 | 54 | not in filing 29 |

## Limits

- `calculable` follows the written rule (price or deal value plus the denominator). It does not confirm that the filing gives enterprise value or net debt, so the EV shares are upper bounds.
- The first set's `script_*` columns in the checks CSV come from the script before the fixes, so they differ from the sample CSV.
- Source passages are recorded for the 20 operating companies only. A passage cannot prove that a figure is absent: "missing" rests on searching the filing.
- Claude did the hand check, not a person, by searching each original and reading the matching passages, not the whole filing.
- Only the three multiple labels were checked, not reasons, deal type, EBITDA basis or the yes/no columns.
- Stated multiples are probably undercounted: bank tables put the deal in a column that is easy to miss.
