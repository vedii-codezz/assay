# SEC data gap test: rules

Written before any SEC data was downloaded.

## Question
For the 20 operating-company targets, how many of EV/Revenue, EV/EBITDA and P/E have every input, with the proxy alone and with SEC data added?

## Inputs
- LTM revenue, operating income, D&A and net income: FY from the last 10-K filed before the proxy, plus the current year-to-date, minus the prior year-to-date, from the latest 10-Q. Record each part's accession number.
- Only facts filed before the proxy date. Match periods by start and end dates (a few days' tolerance for 52/53-week years), not by `fy` or `fp`.
- XBRL company facts first, then the 10-K and 10-Q documents. Separate depreciation and amortization lines may be added.
- Net debt: debt and finance leases, plus preferred stock and minority interests, less cash. Not operating leases. A missing XBRL tag does not prove zero; record zero only if the balance sheet supports it.
- Equity value: a value stated in the proxy, or offer price times latest shares outstanding plus disclosed dilution. Flag missing dilution.
- Anything not found is missing. Nothing is estimated.

## Counting
- A multiple counts only when every input is found. EV multiples need equity value, net debt and the denominator; P/E needs equity value and net income.
- The same test applies before (proxy only) and after. The earlier 35% / 30% / 15% did not require net debt, so it is shown alongside.
- Gaps are split into "input not found" and "found, but zero or negative".

## Special cases
- Tall Oak: private; use the audited statements and interims in the proxy.
- Sporting Products (Vista): a segment. Use segment figures only, never the parent's company facts. Net debt is missing unless given for the segment.
- SKNY: no revenue.

## Added after download
These were decided with the data in view.
- Stock and mixed deals: the fixed ratio or per-share value printed in the proxy, at its stated date. Banker ranges and ratios set at closing do not count.
- Disclosed RSUs and PSUs are added to shares. Options are added by the treasury stock method only where an exercise price was read (Iteris, MoneyLion); otherwise they are left out and the row says so.
- Stock values are those at announcement. SunLink is the exception (20 June 2025).
- Where the price includes repaying the target's debt (Tall Oak), equity value is the price less that debt plus the cash the seller keeps.
- Marketable securities are not subtracted as cash, so net debt is overstated where a company holds them.
- A preferred holder's claim sits in net debt at carrying value; equity value is the common only.
- Zero debt means the balance sheet has no debt line.
