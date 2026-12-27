# Data model

**Store: SQLite**, one file (`data/assay.db`, not committed). This replaces the PostgreSQL planned earlier: the single-user version runs locally and needs no database server. Revisit when more than one person uses it. pgvector is not used.

Built: the Peer Finder tables, and `prices`, `subject_inputs` and `valuation_left_out` for Valuation, in [`db/schema.sql`](../db/schema.sql). `python3 -m api.load` fills `companies` and `filings` from the downloaded 10-Ks. The rest of this page is planned and written with PostgreSQL types; SQLite versions use `integer`, `real` and `text`.

Where the built tables differ:

- `screens.sic_codes` and `states` are JSON lists in `text`.
- `companies` adds `former_names`, `sic_description` and `word_counts` (for the ranking), and has no `country`; `state` holds a country or province name outside the US.
- `selected_peers.why_note` and `why_citation_id` may be null: a peer added by hand can have nothing in common to quote.
- `citations` has only the filing columns, one row per filing and passage.
- `prices` holds one current price per company (`company_id`, `price_date`, `close`, `note`, `entered_at`), in USD, with its note in the row instead of a citation.
- `subject_inputs` holds `screen_id`, `metric`, `value` and `note`.
- `valuation_left_out` (`screen_id`, `company_id`) lists peers shown on Valuation but left out of its averages.
- A `meta` table holds the company names and common words removed from typed descriptions.

The landing page uses `src/sampleData.ts`. The LTM financials in `api/` are calculated on request and not stored ([rules](research/sec-financials-rules.md)).

## Conventions

| Topic | Rule |
| --- | --- |
| Money | Stored in whole currency units (`numeric`), shown in millions. The sample data is already in millions. |
| Shares | Stored as a count, in `unit = 'shares'`. |
| Currency | ISO 4217 code on every money value. MVP is `USD` only; mixed currencies give NA. |
| Fiscal period | `period_type` (`FY`, `YTD`, `instant`; `LTM` only in `deal_metrics`, when a filing states it), `fiscal_year`, `fiscal_period` (`FY`, `Q1`-`Q4`), `period_start`, `period_end`. |
| Missing values | `value` is null and `na_reason` says why. Never zero, never guessed. |
| Calculated values | Not stored. Computed from raw values on request. |
| Citations | Every raw value has a `citation_id`. |
| Precision | Stored and calculated at full precision; rounded only for display. |

## Relationships

```
companies 1─* filings 1─* citations
companies 1─* financial_facts *─1 citations
companies 1─* prices *─1 citations
deals 1─* deal_metrics *─1 citations
screens 1─* subject_inputs *─1 citations
screens 1─* selected_peers *─1 companies
screens 1─* selected_deals *─1 deals
```

## Entities

| Table | Holds |
| --- | --- |
| `companies` | US public companies and their 10-K business description |
| `filings` | 10-K, 10-Q, 8-K, DEFM14A and S-4 filings |
| `citations` | Where a value came from: filing, price provider or user input |
| `financial_facts` | Raw company figures |
| `prices` | Closing share prices |
| `deals` | Precedent M&A deals, from merger proxies; the target's financials come from SEC company data |
| `deal_metrics` | Raw figures for a deal |
| `screens` | One valuation job: subject, filters, settings |
| `subject_inputs` | Figures the user enters for the company being valued |
| `selected_peers` | Peers chosen for a screen, with "why this peer" |
| `selected_deals` | Deals chosen for a screen |

## Schema

```sql
CREATE TABLE companies (
  id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cik                   text NOT NULL UNIQUE,
  ticker                text,
  cover_ticker          text,  -- from a 10-K cover page, unchecked: shown, never used to search, match or price
  unlisted              boolean NOT NULL DEFAULT false,  -- the symbol is not in SEC's current ticker list
  successor             jsonb,  -- the company an 8-K12B shows replaced this one: name, filed_date, accession_number, document_url, passage
  name                  text NOT NULL,
  country               char(2) NOT NULL DEFAULT 'US',
  state                 text,
  sic_code              text,
  description_text      text,
  description_filing_id bigint
);

CREATE TABLE filings (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  company_id       bigint NOT NULL REFERENCES companies,
  accession_number text NOT NULL,
  form             text NOT NULL,
  filed_date       date NOT NULL,
  period_end       date,
  document_url     text NOT NULL,
  UNIQUE (company_id, accession_number)
);

ALTER TABLE companies
  ADD FOREIGN KEY (description_filing_id) REFERENCES filings;

CREATE TABLE citations (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  source_type  text NOT NULL CHECK (source_type IN ('filing','price_provider','user_input')),
  filing_id    bigint REFERENCES filings,
  passage      text,
  locator      text,           -- section heading, table id or character offsets
  page         integer,        -- often unknown: EDGAR HTML has no fixed pages
  xbrl_tag     text,
  provider     text,
  note         text,           -- where a user-entered figure came from
  retrieved_at timestamptz NOT NULL DEFAULT now(),
  CHECK (source_type <> 'filing' OR filing_id IS NOT NULL)
);

CREATE TABLE financial_facts (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  company_id    bigint NOT NULL REFERENCES companies,
  metric        text NOT NULL CHECK (metric IN ('revenue','operating_income',
                  'depreciation_amortization','adjusted_ebitda','net_income',
                  'total_debt','cash','preferred_equity','noncontrolling_interest',
                  'finance_lease_liabilities','shares_outstanding','options_outstanding',
                  'option_exercise_price','rsus_outstanding')),
  value         numeric,
  unit          text NOT NULL CHECK (unit IN ('currency','shares')),
  currency      char(3),
  period_type   text NOT NULL CHECK (period_type IN ('FY','YTD','instant')),
  fiscal_year   integer NOT NULL,
  fiscal_period text NOT NULL,
  period_start  date,
  period_end    date NOT NULL,
  citation_id   bigint REFERENCES citations,
  na_reason     text,
  CHECK ((value IS NULL) = (na_reason IS NOT NULL)),
  CHECK (value IS NULL OR citation_id IS NOT NULL),
  UNIQUE (company_id, metric, period_type, period_end, citation_id)
);

CREATE TABLE prices (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  company_id  bigint NOT NULL REFERENCES companies,
  price_date  date NOT NULL,
  close       numeric NOT NULL,
  currency    char(3) NOT NULL,
  citation_id bigint NOT NULL REFERENCES citations,
  UNIQUE (company_id, price_date)
);

CREATE TABLE deals (
  id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  target_company_id   bigint REFERENCES companies,
  acquirer_company_id bigint REFERENCES companies,
  target_name         text NOT NULL,
  acquirer_name       text NOT NULL,
  announced_date      date NOT NULL,
  deal_type           text,     -- TODO: fix the list after the proxy sample
  target_scope        text NOT NULL DEFAULT 'unknown'
                        CHECK (target_scope IN ('company','part','unknown')),
  target_sic_code     text,
  currency            char(3) NOT NULL,
  filing_id           bigint NOT NULL REFERENCES filings,  -- the merger proxy
  review_status       text NOT NULL DEFAULT 'needs_review'
                        CHECK (review_status IN ('needs_review','verified'))
);

CREATE TABLE deal_metrics (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  deal_id       bigint NOT NULL REFERENCES deals,
  metric        text NOT NULL CHECK (metric IN ('equity_value','net_debt','total_debt','cash',
                  'preferred_equity','noncontrolling_interest','finance_lease_liabilities',
                  'revenue','operating_income','depreciation_amortization',
                  'adjusted_ebitda','net_income')),
  value         numeric,
  unit          text NOT NULL DEFAULT 'currency',
  currency      char(3),
  period_type   text,
  fiscal_year   integer,
  fiscal_period text,
  period_start  date,
  period_end    date,
  citation_id   bigint REFERENCES citations,
  na_reason     text,
  review_status text NOT NULL DEFAULT 'needs_review'
                  CHECK (review_status IN ('needs_review','verified','rejected')),
  CHECK ((value IS NULL) = (na_reason IS NOT NULL)),
  CHECK (value IS NULL OR citation_id IS NOT NULL)
);

CREATE TABLE screens (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name             text NOT NULL,
  subject_name     text NOT NULL,
  subject_company_id bigint REFERENCES companies,
  business_description text NOT NULL,
  currency         char(3) NOT NULL DEFAULT 'USD',
  sic_codes        text[],
  states           text[],     -- geography filter; MVP is US only
  revenue_min      numeric,
  revenue_max      numeric,
  deal_date_from   date,
  deal_date_to     date,
  deal_type        text,
  deal_size_min    numeric,
  deal_size_max    numeric,
  as_of_date       date NOT NULL,
  average_method   text NOT NULL DEFAULT 'harmonic'
                     CHECK (average_method IN ('harmonic','median','mean')),
  metric           text NOT NULL DEFAULT 'ev_ebitda'  -- the multiple Valuation shows
                     CHECK (metric IN ('ev_ebitda','ev_revenue','pe')),
  near_zero_threshold numeric NOT NULL DEFAULT 0.02,  -- provisional
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE subject_inputs (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  screen_id   bigint NOT NULL REFERENCES screens ON DELETE CASCADE,
  metric      text NOT NULL CHECK (metric IN ('revenue','operating_income','depreciation_amortization',
                'adjusted_ebitda','net_income','total_debt','cash','preferred_equity',
                'noncontrolling_interest','finance_lease_liabilities',
                'shares_outstanding','dilutive_shares')),
  value       numeric,
  unit        text NOT NULL CHECK (unit IN ('currency','shares')),
  currency    char(3),
  period_end  date,
  citation_id bigint REFERENCES citations,
  na_reason   text,
  CHECK ((value IS NULL) = (na_reason IS NOT NULL)),
  CHECK (value IS NULL OR citation_id IS NOT NULL),
  UNIQUE (screen_id, metric)
);

CREATE TABLE selected_peers (
  screen_id       bigint NOT NULL REFERENCES screens ON DELETE CASCADE,
  company_id      bigint NOT NULL REFERENCES companies,
  why_note        text NOT NULL,
  why_citation_id bigint NOT NULL REFERENCES citations,
  match_score     numeric,
  included        boolean NOT NULL DEFAULT true,
  PRIMARY KEY (screen_id, company_id)
);

CREATE TABLE selected_deals (
  screen_id bigint NOT NULL REFERENCES screens ON DELETE CASCADE,
  deal_id   bigint NOT NULL REFERENCES deals,
  included  boolean NOT NULL DEFAULT true,
  PRIMARY KEY (screen_id, deal_id)
);
```

## Deal review

Every deal and deal figure starts as `needs_review`. Only a person sets `verified`; code never does. A deal can be `verified` only when every figure is `verified` or `rejected`.

## Review of EBITDA and net debt

Every EBITDA and net debt figure has a `review_status`, separate from `flags`: a flag says the code saw something odd, the status says whether a person has checked. A figure with no flag still needs review.

| `review_status` | Meaning |
| --- | --- |
| `needs_review` | The starting state, including NA figures. The only value `api/` ever returns |
| `verified` | A person checked the lines against the filing. Only a person can set it |

Each figure carries `lines`: `name`, `label`, `xbrl_tag`, signed `value`, `period_start`, `period_end`, `accession_number` and `document_url`. The values sum to the figure. An NA figure has none; a zero debt has one line saying none was found.

Planned (not stored yet):

- Figures are calculated on request, so a verification is stored as its own record: who, when, and the value, filings and lines that were checked. If any of those differ, the figure is `needs_review` again.
- Multiples: EV/EBITDA uses both statuses (EBITDA, and net debt through EV); EV/Revenue uses net debt's. A multiple is `verified` only when the statuses it uses are. P/E uses neither. Unverified multiples stay in averages, and the screen shows how many are unverified.
- Excel Export: each EBITDA and net debt cell has its status beside it, and a sheet lists the lines with their sources. Unverified figures do not block the export.

## Calculated values

Computed in Python at full precision, rounded only for display (`api/calc.py`: `multiples()` and `valuation()`, for companies; deals are not built).

- **Shares:** the latest filing's cover-page count, never an older filing's; else its balance sheet count, flagged. Several different counts, or none, give NA. Several share classes: the cover page's per-class counts are added (`share_classes_added`), each cited, only if a sentence in the 10-Q or 10-K says those classes have identical dividend and liquidation (economic) rights; otherwise NA with the reason. A class with no shares needs no such sentence. A cover count more than 10% (provisional) from the balance sheet count is flagged `share_count_gap`.
- **Stock splits:** a tagged split ratio, a sentence saying a split took effect, or a share count restated by 1.5 times or more flags `possible_split`. Options and RSUs found only in the earlier 10-K are then not used.
- **Dilution:** options and RSUs are read from the filing itself (company facts leave out values tagged by award type or plan). Amounts are added only when the tags show they cannot overlap; otherwise NA. Two plan totals where one is the other rounded are one count. An award count above the share count is NA. Options disclosed without a price give NA. With neither options nor RSUs the count is `basic_shares_only`. Any missing dilution, gap, split, unclear restricted stock or possibly cash-only award makes `share_count` `needs_review`.
- **Restricted stock:** what the filing says decides, from the latest 10-K and 10-Q. Not yet issued (issued on vesting): counted. Already issued or outstanding: left out. Both or neither: left out, `restricted_stock_unclear`, needs review, with the number and its effect on the share count. A part of a restricted stock total (a performance-based row) is restricted stock too, as is a count the text calls "performance restricted stock"; unless the filing says those are not yet issued, they are unclear.
- **Cash-only awards:** left out when the tag or member says cash. When the text speaks of cash-only awards but the tags do not show which, they are kept, `cash_settled_unclear`, needs review. "May be settled in cash" does not count.
- **Enterprise value** is always `needs_review`.
- **Finance leases:** the balance sheet line, else the tagged amount (total, or current plus long-term). Where the filer tags which balance sheet line holds it, an amount inside a debt line is not added again. With no amount at the balance sheet date (and both filings read): zero (`no_finance_leases_reported`) if they state there are none, or never mention finance leases and tag no lease amount; else the latest earlier amount (`finance_leases_earlier_date`, dated, from company facts or the 10-K's comparatives); else zero (`finance_leases_not_found`). A later statement of none beats an older amount. An amount at the date that cannot be used (one part of two, or unaddable) stays NA.
- **Entered values** need a source note, and are not used without one. A price typed with no note gets the note "entered by you".
- **Too few:** an average and its implied value need 3 usable multiples; leaving one out needs 4, so that 3 are left; the Q1 to Q3 range needs 4 (provisional). Precedent Deals' averages are not limited this way.
- **Possible buyout:** a peer is flagged `may_be_being_acquired`, with a link, when SEC's filing list shows, within the last year, a merger proxy (`DEFM14A`, `PREM14A`, `DEFM14C`, `PREM14C`), a tender offer reply (`SC 14D9`) or a going-private statement (`SC 13E3`); or, before any of those, an 8-K item 1.01 with a `DEFA14A` the same day. A company that filed an S-4 in that year is taken to be the buyer. It stays in the averages until a person leaves it out. The list is as old as the download.

| Field | Formula |
| --- | --- |
| `ltm` | company flow metrics: latest `FY + current YTD − prior YTD`, citing all three |
| `formula`, `inputs` | how a calculated figure was built (API response only) |
| `dilutive_shares` | companies: `rsus_outstanding` + options by the treasury stock method at the price used; subject: entered |
| `share_count` | `shares_outstanding + dilutive_shares` |
| `market_cap` | `close × share_count` |
| `ebitda` | `operating_income + depreciation_amortization`; else `adjusted_ebitda` |
| `ebitda_basis` | `calculated` or `company_adjusted`, matching the line above |
| `short_term_investments` | current investments and marketable securities: balance sheet lines, or a row of a note that breaks down an “other” or “prepaid” current asset line. Never customer funds, restricted cash, loans or long-term investments |
| `net_debt` | `total_debt − cash − short_term_investments` (deals: the disclosed value if present, else `total_debt − cash` from the research) |
| `ev_bridge` | `net_debt + preferred_equity + noncontrolling_interest + finance_lease_liabilities` |
| `enterprise_value` | company: `market_cap + ev_bridge`; deal: `equity_value + ev_bridge` |
| `ev_ebitda`, `ev_revenue` | `enterprise_value ÷ ebitda` or `revenue` |
| `net_income` (company) | available to common shareholders: net income attributable to the parent − preferred dividends |
| `pe` | company: `market_cap ÷ net_income`; deal: `equity_value ÷ net_income` |
| `harmonic_mean`, `median`, `mean` | over the usable multiples only |
| `q1`, `q3` | inclusive quartiles (Excel `QUARTILE.INC`, pandas default) |
| `n_used`, `n_total` | usable multiples out of included rows |
| `implied_enterprise_value` | EV multiples: `multiple × subject driver`; P/E: `implied_equity_value + ev_bridge` |
| `implied_equity_value` | EV multiples: `implied_enterprise_value − ev_bridge`; P/E: `multiple × net_income` |
| `implied_value_per_share` | `implied_equity_value ÷ share_count` |
| `range_low`, `range_high` | implied value per share at `q1` and `q3` |
| `sensitivity_low`, `sensitivity_high` | min and max per-share value, leaving out one peer or deal at a time |
| `flags` | warnings on a calculated figure (see below) |

## NA and NM reasons

`NM` (not meaningful): the denominator, or enterprise value, is zero or negative. `NA`: data is missing. Both carry one of the codes below in `na_reason`; `api/` adds what was missing in `na_detail`.

| `na_reason` | When |
| --- | --- |
| `missing_input` | A required value is not in the source |
| `not_extracted` | Text exists but no value could be extracted and cited |
| `zero_denominator` | Denominator is zero |
| `negative_denominator` | Denominator below zero |
| `denominator_under_1pct` | EV/EBITDA or P/E: EBITDA or net income is above zero but under 1% of revenue |
| `negative_numerator` | Enterprise value is zero or negative: the multiple means nothing |
| `currency_mismatch` | Inputs are in different currencies |
| `no_price` | No licensed price for the date |
| `segment_only` | The target is part of a company, or that is not yet known: the parent's figures are not used |
| `rejected_in_review` | A reviewer rejected the extracted value |
| `too_few_values` | Not enough usable multiples for an average or range |

- NA and NM multiples are left out of averages, and `n_used` shows it.
- `zero_denominator`, `negative_denominator`, `negative_numerator` and `denominator_under_1pct` give status `NM`; every other reason gives `NA`. A missing input is reported before a meaningless one.

## Flags

A flagged figure still has a value and stays in averages.

| `flags` value | When |
| --- | --- |
| `near_zero_denominator` | EBITDA or net income is below `near_zero_threshold × revenue` but at least 1% of revenue: the multiple is shown (a subject under 1% keeps this flag on its implied value) |
| `stretches_range` | A deal's EV/EBITDA that widens the deals' range on thin EBITDA above that line. A recorded choice (Iteris, Talkspace), not a threshold |
| `mixed_ebitda_basis` | The included set mixes `calculated` and `company_adjusted` EBITDA |
| `dilution_missing` | Options or RSUs not found: `share_count` leaves them out |
| `basic_shares_only` | Neither options nor RSUs found: the count is basic shares |
| `da_line_missing_in_a_period` | A D&A line has no value in one of the three periods |
| `not_on_statement`, `statement_not_read` | The tagged figure is not shown on the statement, or the statement was not found |
| `larger_total_revenue_on_statement` | A total revenue or sales line is larger than the figure |
| `includes_noncontrolling_interest` | Net income includes the share of minority holders |
| `may_be_in_total_debt` | A finance lease amount from the notes that debt lines may already hold |
| `da_line_sign_to_review` | A D&A line that was added is printed in brackets in some period |
| `da_lines_differ` | The 10-K and 10-Q split D&A into a different number of lines |
| `da_tags_exceed_cash_flow` | A tagged D&A total is larger than the cash flow lines: one may be missed |
| `includes_finance_leases` | A debt line used already includes finance leases |
| `already_in_total_debt` | The finance lease amount may be inside `total_debt`: do not add it twice |
| `no_debt_reported` | The balance sheet adds up and has no debt line |
| `balance_sheet_debt_lines_differ` | The filer's combined debt tag differs from the sum of the debt lines |
| `debt_note_exceeds_balance_sheet` | A debt tag in the filing exceeds total debt, and the gap is not a disclosed discount, issuance cost or premium |
| `preferred_dividends_not_found` | Preferred stock (or a dividend tag) without a twelve months' dividend figure; nothing is taken off net income |
| `short_term_investments_from_notes` | A current investment taken from a note that breaks down an “other” asset line |
| `short_term_investments_not_placed` | Current securities are tagged but no balance sheet line or breakdown holds them: not taken off |
| `short_term_investments_not_entered` | A typed subject without short-term investments: none taken off |
| `ev_item_not_reported` | No preferred stock or minority interest line on a balance sheet that adds up, counted as zero |
| `financing_liability_to_review` | A royalty, milestone, revenue-sale or financing-obligation liability. It is not added to debt; a person decides |
| `uncounted_borrowing_line` | The balance sheet, a note, or the breakdown of an "other liabilities" line shows a borrowing the rules did not count |
| `cash_includes_restricted_cash` | The only cash line on the balance sheet includes restricted cash |
| `operating_income_calculated` | No operating income line: worked out from the statement's lines, which add up to pretax income |
| `shares_from_balance_sheet` | No cover-page share count: the balance sheet's is used |
| `dilution_from_annual_report` | Options or RSUs are from the 10-K, not the later 10-Q |
| `near_zero_not_checked` | Revenue is missing, so the near-zero test could not run |
| `negative_equity` | Implied equity value is below zero |
| `no_finance_leases_reported` | The filings show no finance leases, counted as zero |
| `finance_leases_earlier_date` | No amount at the balance sheet date: the latest earlier reported one is used |
| `finance_leases_not_found` | No finance lease amount was ever reported and the filings do not say there are none: counted as zero |
| `share_classes_added` | The share count is the sum of the common classes on the cover page |
| `may_be_being_acquired` | Recent SEC filings suggest the company is being bought |
| `partly_in_total_debt` | Only the part of the finance lease outside the debt lines is counted |
| `share_count_gap` | The cover-page count differs from the balance sheet count by more than 10% |
| `possible_split` | The filing shows or suggests a stock split |
| `restricted_stock_excluded` | The filing says restricted stock is issued, so it is not counted again |
| `restricted_stock_counted` | The filing says restricted stock is not yet issued, so it is counted |
| `restricted_stock_unclear` | The filing does not settle it; restricted stock is left out |
| `cash_settled_excluded` | Awards tagged as cash-settled are left out |
| `cash_settled_unclear` | Counted awards may include cash-only ones |
| `average_outside_range` | The chosen average is outside Q1 to Q3 |
| `old_price` | The price is dated more than 30 days before today (provisional) |

A calculated figure also carries `review`: the label and amount of each line that the last few flags are about.

## Assumptions

- Financials use the last twelve months (LTM), built from 10-K and 10-Q filings.
- Shares outstanding come from the latest filing's cover page or balance sheet. Weighted average diluted shares are not used for market cap.
- Dilution: RSUs count in full; options use the treasury stock method; convertible securities are TODO.
- Some debt tags already include finance leases; those must not be added twice.
- `total_debt` may need several XBRL tags. Store each part as its own `total_debt` row with its citation, and sum them on request.
- Operating leases are left out of EV for US GAAP companies.
- Preferred stock or a minority interest not on the balance sheet counts as zero and is flagged. Finance leases never reported count as zero and are flagged (see above).
- Cash is the printed cash and cash equivalents line; current investments are taken off separately (`short_term_investments`).
- The landing page's sample companies have no preferred stock, minority interests or finance leases.
