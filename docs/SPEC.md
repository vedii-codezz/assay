# Spec

## Users

- **Analyst**: builds comps and precedents.
- **Associate**: reviews them.
- Both at boutique banks and small deal teams.

## Problem

- Comps and precedents take hours to build by hand.
- They are hard to reproduce or audit.
- Full data seats cost about $12k+ a year.

## Status

Built: the landing page, on sample data; company financials from SEC data in `api/`; a local Peer Finder (no size filter yet), a read-only Precedent Deals screen (20 researched deals, date filter only), a Valuation screen for peers with Excel Export and a Source Trail panel, with a FastAPI server and SQLite.

## MVP features

### 1. Peer Finder
Matches US public companies by the business description in their 10-K, filtered by industry, geography and size, with a "why this peer" note.

**Story:** As an analyst, I describe a company and get a shortlist of peers I can defend.

- [ ] I create a screen with a description, filters and the subject's figures.
- [ ] Candidates are ranked, and each shows a "why this peer" note that cites a 10-K passage.
- [ ] Filters for industry (SIC), geography (US state) and size (revenue) narrow the list.
- [ ] I can include or exclude any candidate, and the choice is saved.
- [ ] I can enter a share price, with a note saying where it came from if I like.

### 2. Precedent Deals
Deals from merger proxies, with the target's financials from SEC company data (10-K and 10-Q), filtered by date, size and type. EV/Revenue leads; EV/EBITDA and P/E appear where available. See the [data gap test](research/sec-gap-results.md).

**Story:** As an analyst, I find past deals and check where each term came from.

- [ ] I filter by announcement date, deal size and deal type.
- [ ] Each deal shows EV and EV/Revenue first, then EV/EBITDA and P/E where available. "NM" with a reason when the denominator is zero or negative; "NA" with a reason when data is missing.
- [ ] A called-off deal stays visible, labelled, and is left out of every average and range.
- [ ] Every deal starts as "needs review" and becomes "verified" only after a person checks it.
- [ ] I can include or exclude a deal.

### 3. Valuation
The three multiples and an implied value range. Harmonic mean by default, with median, mean and quartiles alongside.

**Story:** As an associate, I see how the answer moves with the multiple and the average.

- [ ] P/E uses net income available to common shareholders (after preferred dividends), for peers and the subject, and the Source Trail shows the subtraction.
- [ ] EV/EBITDA, EV/Revenue and P/E are available for peers, and for deals where their inputs exist. Deals lead with EV/Revenue.
- [ ] Harmonic mean is selected by default; median, mean, Q1 and Q3 are shown.
- [ ] A screen keeps its chosen multiple and average.
- [ ] The range is the implied value at the Q1 and Q3 multiples.
- [ ] "sensitivity" is shown separately: leave out one peer or deal at a time.
- [ ] When the chosen average falls outside Q1 to Q3, the screen says so.
- [ ] Near-zero denominators, mixed EBITDA bases, missing dilution and unreported EV items are flagged.
- [ ] Values are calculated at full precision and rounded only for display.
- [ ] NA and NM multiples are excluded, and "n of m used" is shown.
- [ ] With fewer than 3 usable multiples, no average or implied value is shown.
- [ ] A peer that recent SEC filings suggest is being bought is flagged with a link; I decide whether to leave it out.
- [ ] Every number is calculated by code, never by AI.

### 4. Source Trail
Every figure opens its filing, accession number and source passage.

**Story:** As an associate, I click any figure and verify it.

- [ ] A filing figure opens form, accession number, passage and a link to EDGAR.
- [ ] A calculated figure shows its formula and each input's source.
- [ ] A price or a user-entered figure shows its provider or note.
- [ ] A missing value shows NA and why.
- [ ] Every EBITDA and net debt figure starts as "needs review", lists the lines added with their sources, and only a person can mark it "verified".
- [ ] Multiples built on unverified figures are counted and shown as such.

### 5. Excel Export
A workbook with live formulas and a source beside each figure.

**Story:** As an analyst, I continue the work in Excel without retyping.

- [ ] Calculated cells are formulas, not pasted values.
- [ ] Every raw figure has its source in the next column.
- [ ] Excel results match the app at displayed precision.
- [ ] EBITDA and net debt carry their review status, with their lines and sources on a sheet.

## Known limits

The one fresh test of the SEC company financials had 2 unflagged errors in 80 figures, and the same model wrote the code and checked the answers ([results](research/sec-fresh2-results.md)). One cause was then fixed and the other is now flagged ([rerun](research/sec-round3-rerun.md)); a rerun is not a new test.

## Later

- India coverage
- PDF export
- Team workspaces
- Bias audit of peer sets

## Out of scope

- DCF and LBO models
- Investment advice
- Real-time trading data
- Scraping paid data providers

## Decisions

| Topic | Decision |
| --- | --- |
| Frontend | Vite + React, with a FastAPI backend |
| Login | None for the MVP: single user, run locally. Add login before anyone else gets access |
| Prices | User-entered until a provider is licensed, labelled "entered by you", with an optional source note |
| Precedent Deals data | Merger proxies plus SEC company data; EV/Revenue leads |
| Deal review | "needs review" until a person checks it, then "verified" |
| Range | Q1 to Q3; leave-one-out shown separately as "sensitivity" |
| Rounding | Full precision; round only for display |
| EBITDA | Operating income + D&A; company-adjusted only as a labelled fallback; flag mixed peer sets |
| EV | Adds preferred stock, minority interests and finance leases; no operating leases (US GAAP) |
| Net debt | Total debt less cash, less short-term investments and marketable securities classed as current, for peers and the subject. Customer funds, restricted cash and long-term investments are never taken off. Each part is shown in the Source Trail. Precedent Deals keeps the net debt its research recorded. Changed 2026-12-28: before this, only cash was taken off. |
| Denominators | Zero or negative is NM ("not meaningful"), a missing input is NA; EV/EBITDA and P/E are NM when EBITDA or net income is under 1% of revenue, and left out of averages; from 1% to under 2% they are flagged "near zero" (both provisional) |
| Shares | Latest shares outstanding plus disclosed dilution; flag missing dilution |
| Paid AI | No paid AI for now (2026-12-24) |

## Assumptions

- Price under about $1,500 per seat per year. **Untested.**
- US filers only for the MVP; values in USD.
- LTM figures, so 10-Q filings are ingested too.
- "Geography" means US state while coverage is US only.
- The user types in the subject's figures when it is private.
- Peer Finder calls a match weak without counting industry words: those a fifth or more of a 2-digit SIC group use, in groups of 100 companies or more. **Both cutoffs are provisional.**
- Further calculation assumptions are in [DATA_MODEL.md](DATA_MODEL.md#assumptions).

## TODO

| # | Item |
| --- | --- |
| 1 | Market price provider with a commercial display licence |
| 2 | AI provider for text matching and extraction: on hold, no paid AI for now |
