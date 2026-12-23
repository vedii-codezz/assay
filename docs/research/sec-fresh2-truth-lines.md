# Round 2: correct answers, read from the filings

Recorded before the code was run on these 20 companies. Numbers are in `sec-fresh2-truth.csv`.
"CF" means the line is taken from the cash flow statement. LTM = fiscal year + current year to date - prior year to date.
EBITDA = operating income + D&A. Net debt = debt - the cash line as printed.
A blank finance lease figure means it was not determined (it is not one of the four scored figures).

## TREASURE GLOBAL INC

- Periods: FY to 2026-06-30 10-K + quarter to 2026-09-30 - quarter to 2025-09-30. Units: dollars.
- Revenue: Revenues
- Operating income: Loss from operations
- D&A: CF depreciation + amortization of intangible assets
- Net income: Net income (loss) attributable to the company
- Debt: Insurance loan
- Debt note check: note 12: only the insurance loans; the related party auto loan is 0; other payables (note 13) hold no borrowing; derivative liabilities are not debt.
- Note: operating lease right-of-use amortization left out.

## Riley Exploration Permian, Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: Total revenues
- Operating income: Income from operations
- D&A: Depletion, depreciation, amortization and accretion
- Net income: Net income
- Debt: Current portion of long-term debt; Long-term debt
- Debt note check: note: credit facility 115,000 + senior notes 125,316 = 240,316, ties.
- Note: accretion is inside the D&A line as presented. Senior notes repaid 2026-10-05, after the balance sheet date.

## ON SEMICONDUCTOR CORP

- Periods: FY2025 10-K + 9 months to 2026-10-02 - 9 months to 2025-10-03. Units: millions.
- Revenue: Revenue
- Operating income: Operating income (loss)
- D&A: Depreciation and amortization
- Net income: Net income attributable to onsemi
- Debt: Current portion of long-term debt; Long-term debt
- Debt note check: note: net long-term debt including current maturities 4,463.0, ties.
- Note: financing lease liabilities (0.6 + 22.3) are separate lines, not added.

## Twin Vee PowerCats, Co.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: dollars.
- Revenue: Net sales
- Operating income: Loss from operations
- D&A: Depreciation and amortization
- Net income: Net loss attributable to Twin Vee
- Debt: Economic Injury Disaster Loan
- Debt note check: notes: EIDL 499,900. Motor floorplan lines (58,966 + 97,692) are carried in accounts payable.
- Note: judgement: the floorplan lines bear interest, but the company puts the balance (156,658) in accounts payable and its notes do not label it debt, unlike the amounts Cytek and Wayfair hold inside other liabilities. Counting it would make debt 656,558 and net debt -963,915. Restricted cash excluded.

## Matinas BioPharma Holdings, Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: no revenue line
- Operating income: Loss from operations
- D&A: Depreciation and amortization
- Net income: Net loss
- Debt: none
- Debt note check: no borrowing on the balance sheet or in the notes.
- Note: net loss before preferred dividends.

## WESTINGHOUSE AIR BRAKE TECHNOLOGIES CORP

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: millions.
- Revenue: Net sales
- Operating income: Income from operations
- D&A: CF Depreciation and amortization
- Net income: Net income attributable to Wabtec shareholders
- Debt: Current portion of long-term debt; Long-term debt
- Debt note check: note 8: total 6,379 including revolving receivables 427 and other borrowings 42, ties.
- Note: below-market intangible amortization (a credit) left out of D&A; the cash line includes restricted cash as printed.

## Paradium.AI, Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: Revenue
- Operating income: Income from operations
- D&A: CF depreciation + amortization of platform development and intangibles
- Net income: Net income (loss)
- Debt: Current portion of term debt; Term debt
- Debt note check: note: 2026 term loan 97,418 carrying, ties; Simplify loan repaid; other long-term 949 is contingent consideration.
- Note: debt cost amortization left out.

## Summit Therapeutics Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: no revenue line
- Operating income: Total operating expenses (no operating income line)
- D&A: Depreciation
- Net income: Net loss
- Debt: none
- Debt note check: no borrowing on the balance sheet.
- Note: operating income is revenue (none) less total operating expenses; short-term investments are not cash.

## BEYOND MEAT, INC.

- Periods: FY2025 10-K + 9 months to 2026-09-26 - 9 months to 2025-09-27 (restated column). Units: thousands.
- Revenue: Net revenues / Total net revenues
- Operating income: Loss from operations
- D&A: CF Depreciation and amortization
- Net income: Net income (loss)
- Debt: 2027 Notes; 2030 Notes, net; Delayed draw term loans, net
- Debt note check: note: total debt outstanding 313,892, ties.
- Note: warrant and derivative liabilities are not debt; finance leases (4,422 + 51,551) separate; restricted cash excluded.

## FLEXSTEEL INDUSTRIES INC

- Periods: FY to 2026-06-30 10-K + quarter to 2026-09-30 - quarter to 2025-09-30. Units: thousands.
- Revenue: Net sales
- Operating income: Operating income
- D&A: Depreciation
- Net income: Net income
- Debt: none
- Debt note check: note: no borrowings outstanding under the credit agreement at 2026-09-30.

## Unicycive Therapeutics, Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: no revenue line
- Operating income: Loss from operations
- D&A: Depreciation expense
- Net income: Net loss
- Debt: none
- Debt note check: no borrowing on the balance sheet.
- Note: 10-Q prints the earlier period in the left column; right-of-use amortization left out.

## Versant Media Group, Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: millions.
- Revenue: Revenue
- Operating income: Operating income
- D&A: Depreciation and amortization
- Net income: Net income attributable to Versant
- Debt: Current portion of long-term debt; Long-term debt
- Debt note check: note 7: total 2,927 (rounding) on notes, term loans A and B, ties.

## CERUS CORP

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: Product revenue + Government contract revenue
- Operating income: (Loss) from operations
- D&A: Depreciation and amortization
- Net income: Net loss attributable to Cerus Corporation
- Debt: Debt - current; Debt - non-current
- Debt note check: note: term loan 34,846 + revolver 28,504 = 63,350, ties.
- Note: judgement: government contract revenue is included, the statement prints no total revenue line.

## Genie Energy Ltd.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: Total revenues
- Operating income: Income from operations
- D&A: Depreciation and amortization
- Net income: Net income attributable to Genie
- Debt: Current debt, net; Noncurrent debt, net
- Debt note check: note: term loan 6,889 gross, 6,715 net of costs.
- Note: the 10-K restates 2024, 2023 and the 2025 interim quarters; the 10-Q prior-year column matches the restated quarters. Net income includes discontinued operations.

## SMITH MICRO SOFTWARE, INC.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: Revenues
- Operating income: Operating loss
- D&A: CF Depreciation and amortization
- Net income: Net loss
- Debt: Convertible notes payable, net of discount
- Debt note check: note: 2026 convertible notes, carried net of discount.
- Note: net loss before the deemed dividend.

## Cytek Biosciences, Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: Total revenue, net
- Operating income: Loss from operations
- D&A: CF Depreciation and amortization
- Net income: Net loss
- Debt: Long-term debt; current portion of loan and line of credit inside Other current liabilities
- Debt note check: note: other current liabilities table shows 8,353 of loan and line of credit.
- Note: right-of-use amortization left out.

## Wayfair Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: millions.
- Revenue: Net revenue
- Operating income: Income (loss) from operations
- D&A: Depreciation and amortization
- Net income: Net income (loss)
- Debt: short-term debt inside Other current liabilities; Long-term debt
- Debt note check: note 4: total debt 2,799 = 227 short-term + 2,572, ties.

## ROCKY BRANDS, INC.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: Net sales
- Operating income: Income from operations
- D&A: CF Depreciation and amortization
- Net income: Net income
- Debt: Current portion of long-term debt; Long-term debt
- Debt note check: note: total debt net of issuance costs 116,028, ties.

## Clearway Energy, Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: millions.
- Revenue: Total operating revenues
- Operating income: Operating Income
- D&A: Depreciation, amortization and accretion
- Net income: Net Income Attributable to Clearway Energy, Inc.
- Debt: Current portion of long-term debt; Long-term debt
- Debt note check: note: total debt 9,510 - 539 current - 78 costs + 4 premiums = 8,897 long-term, ties; the three 2026 wind financing obligations are inside: the debt note describes them as additions to long-term debt, under facility-level debt.
- Note: contract intangible amortization left out of D&A; restricted cash excluded; NCI includes redeemable 123.

## Quantum Computing Inc.

- Periods: FY2025 10-K + 9 months to 2026-09-30 - 9 months to 2025-09-30. Units: thousands.
- Revenue: Revenue
- Operating income: Loss from operations
- D&A: CF Depreciation and intangibles amortization
- Net income: Net loss
- Debt: none
- Debt note check: no borrowing on the balance sheet.
- Note: derivative and contingent liabilities are not debt; the other current and non-current liabilities assumed with NHanced are not labelled as borrowing.
