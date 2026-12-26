# Valuation screen: one example by hand

Compared with the screen by `scripts/check-valuation.mjs` on 2026-12-26. **The prices and the subject are made up.**

Flexsteel Industries (CIK 37472), price $40. Inputs are its facts in the 10-K filed 2026-08-19 and the 10-Q filed 2026-10-28.

| Step | Working | Result | On screen |
| --- | --- | --- | --- |
| Shares | 4,161,973 + 50,485 options × (40 − 12.04) ÷ 40 | 4,197,262 | |
| Market cap | 4,197,262 × 40 | $167,890,481 | |
| Enterprise value | market cap − 4,407,000 cash (no debt, preferred, minority interest or finance leases) | $163,483,481 | $163.5m |
| Revenue, twelve months | 459,178,000 + 113,966,000 − 110,439,000 | 462,705,000 | |
| EBITDA | (42,550,000 + 6,894,000 − 8,987,000) + (3,827,000 + 1,097,000 − 836,000) | 44,545,000 | |
| Net income | 33,128,000 + 5,424,000 − 7,327,000 | 31,225,000 | |
| EV/Revenue | 163,483,481 ÷ 462,705,000 | 0.353x | 0.4x |
| EV/EBITDA | 163,483,481 ÷ 44,545,000 | 3.670x | 3.7x |
| P/E | 167,890,481 ÷ 31,225,000 | 5.377x | 5.4x |

## Implied value

Only Flexsteel was worked from the filings. The other four usable EV/EBITDA multiples are the app's, at test prices: TEGNA 9.651, Apple 17.379, Riley 2.228, Varex 9.833.

Subject (made up): EBITDA 40m + 10m = 50m; net debt 100m − 20m = 80m; 20m shares + 1m dilutive.

| Step | Working | Result | On screen |
| --- | --- | --- | --- |
| Harmonic mean | 5 ÷ (1/2.228 + 1/3.670 + 1/9.651 + 1/9.833 + 1/17.379) | 5.080x | 5.1x |
| Q1, Q3 | second and fourth of the five sorted multiples | 3.670x, 9.833x | 3.7x, 9.8x |
| Enterprise value | 5.080 × 50m | $254.0m | $254.0m |
| Equity value | 254.0m − 80m | $174.0m | $174.0m |
| Value per share | 174.0m ÷ 21m | $8.29 | $8.29 |
| Range per share | (3.670 × 50m − 80m) ÷ 21m to (9.833 × 50m − 80m) ÷ 21m | $4.93 to $19.60 | $4.93 to $19.60 |
