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

Only the landing page is built, on sample data. No backend.

## MVP features

### 1. Peer Finder
Matches US public companies by the business description in their 10-K, filtered by industry, geography and size, with a "why this peer" note.

**Story:** As an analyst, I describe a company and get a shortlist of peers I can defend.

- [ ] I create a screen with a description, filters and the subject's figures.
- [ ] Candidates are ranked, and each shows a "why this peer" note that cites a 10-K passage.
- [ ] Filters for industry (SIC), geography (US state) and size (revenue) narrow the list.
- [ ] I can include or exclude any candidate, and the choice is saved.

### 2. Precedent Deals
Deal terms extracted from DEFM14A, S-4 and 8-K filings, filtered by date, size and type.

**Story:** As an analyst, I find past deals and check where each term came from.

- [ ] I filter by announcement date, deal size and deal type.
- [ ] Each deal shows EV and the three multiples, or NA with a reason.
- [ ] Extracted terms are marked unreviewed until a person confirms them (proposed).
- [ ] I can include or exclude a deal.

### 3. Valuation
The three multiples and an implied value range. Harmonic mean by default, with median, mean and quartiles alongside.

**Story:** As an associate, I see how the answer moves with the multiple and the average.

- [ ] EV/EBITDA, EV/Revenue and P/E are available for peers and for deals.
- [ ] Harmonic mean is selected by default; median, mean, Q1 and Q3 are shown.
- [ ] The range comes from leaving out one peer or deal at a time, and says so.
- [ ] NA and negative multiples are excluded, and "n of m used" is shown.
- [ ] Every number is calculated by code, never by AI.

### 4. Source Trail
Every figure opens its filing, accession number and source passage.

**Story:** As an associate, I click any figure and verify it.

- [ ] A filing figure opens form, accession number, passage and a link to EDGAR.
- [ ] A calculated figure shows its formula and each input's source.
- [ ] A price or a user-entered figure shows its provider or note.
- [ ] A missing value shows NA and why.

### 5. Excel Export
A workbook with live formulas and a source beside each figure.

**Story:** As an analyst, I continue the work in Excel without retyping.

- [ ] Calculated cells are formulas, not pasted values.
- [ ] Every raw figure has its source in the next column.
- [ ] Excel results match the app at displayed precision.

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

## Assumptions

- Price under about $1,500 per seat per year. **Untested.**
- US filers only for the MVP; values in USD.
- LTM figures, so 10-Q filings are ingested too.
- Weighted diluted shares.
- "Geography" means US state while coverage is US only.
- The user types in the subject's figures when it is private.

## Open questions

| # | Question |
| --- | --- |
| 1 | App frontend: stay on Vite (recommended) or move to Next.js? See [ARCHITECTURE.md](ARCHITECTURE.md#frontend-choice). |
| 2 | Is login needed for the MVP? Saved screens imply an owner. |
| 3 | Which market price provider, with a commercial display licence? TODO |
| 4 | Is the range leave-one-out (as on the landing page) or Q1 to Q3? |
| 5 | The demo rounds the averaged multiple to 2 decimals before use. The app plan keeps full precision, so results can differ by cents. Which wins? |
| 6 | EBITDA: calculated first (assumed), or company-adjusted first? |
| 7 | Should EV include preferred stock, minority interests and leases? |
| 8 | How near zero is "near-zero" for a denominator? TODO |
| 9 | Which model or provider does text matching and extraction? TODO |
