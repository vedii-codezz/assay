# Tasks

One sitting each. Ticked only where code or checks prove it.

## 1. Landing page

- [x] Page sections built. *Done when:* every section renders from `src/App.tsx` and `src/Demo.tsx`.
- [x] Sample data in one file. *Done when:* figures come from `src/sampleData.ts`.
- [x] Demo maths tested. *Done when:* `npm test` passes.
- [x] 3D scenes with still fallbacks. *Done when:* reduced-motion and no-WebGL checks pass.
- [x] Browser checks. *Done when:* `node scripts/check.mjs` passes (desktop Chrome, emulated sizes).
- [ ] Test on real phones. *Done when:* one iOS and one Android device are checked.
- [ ] Test Safari and Firefox. *Done when:* the page works in both.
- [ ] Screen reader pass. *Done when:* menu, demo and dialogs are usable.
- [x] Deploy. *Done when:* a public URL serves the build. https://assay-tan.vercel.app serves the landing page; `check.mjs` passed against it on 28 Dec 2026. The app screens do not work there: there is no API, `/app` is a 404 and `/app.html` says the local API is not answering.

## 2. Data ingestion

- [x] Sample 100 merger proxies. *Done when:* a table records how many give usable EV/Revenue, EV/EBITDA and P/E, and why others fail. See [summary](research/merger-proxy-sample.md).
- [x] Project skeleton for `api/` and `db/schema.sql`. *Done when:* the schema loads into an empty SQLite database (PostgreSQL until the single-user change). Peer Finder tables only.
- [x] EDGAR client. *Done when:* it sends the configured User-Agent and a test shows ≤ 10 requests/second.
- [x] Load companies and filings. *Done when:* a chosen set of CIKs is in `companies` and `filings`. `python3 -m api.load`: the downloaded pool, latest 10-K each.
- [ ] Load XBRL facts. *Done when:* `financial_facts` rows have period, unit, currency and citation or `na_reason`.
- [x] Calculate LTM. *Done when:* tests cover FY plus current YTD minus prior YTD, with all three cited and nothing stored.
- [ ] Find source passages. *Done when:* each loaded fact's citation has a passage containing the value, or is flagged.
- [ ] Store user-entered prices. *Done when:* each `prices` row has a `user_input` citation with its note. Prices are saved with their note and date; no `citations` row yet.
- [ ] Schedule the jobs. *Done when:* they run unattended and failures are visible.

## 3. Peer Finder

- [ ] Extract 10-K business descriptions. *Done when:* `companies.description_text` is filled with its filing. 858 of 866; 8 Item 1s could not be read.
- [x] Rank by description. *Done when:* a hand-labelled test set is scored. See [results](research/peer-finder-results.md).
- [ ] Filters for industry, geography and size. *Done when:* tests cover each. Industry and state are built and tested; size is not.
- [ ] "why this peer" note. *Done when:* every note cites a passage. Built; 2 of 2,000 sampled candidates had no passage with a shared term and say so.
- [x] Company search and screen endpoints. *Done when:* they match [API.md](API.md).
- [x] Peer candidate and selection endpoints. *Done when:* they match API.md.
- [x] Setup and Peer Finder screens. *Done when:* a selection survives reload. `node scripts/check-app.mjs`.

## 4. Valuation with Source Trail

- [x] `calc.py` multiples. *Done when:* tests cover missing, zero, negative and near-zero denominators.
- [x] `calc.py` EV and share count. *Done when:* tests cover preferred, minority interest, finance leases, dilution and their flags.
- [x] EBITDA basis. *Done when:* the fallback is labelled and mixed sets are flagged.
- [x] Averages, Q1 to Q3 range and sensitivity. *Done when:* tests match hand-worked values.
- [ ] Review of EBITDA and net debt. *Done when:* a person can mark a figure "verified", a changed value or source resets it, and multiples show how many are unverified.
- [x] Valuation endpoint. *Done when:* it matches API.md, including `n_used`. Peers only; `api/tests/test_valuation_api.py`.
- [ ] Test enterprise value on fresh companies. *Done when:* companies not used to write the rules are checked by hand, and correct, NA, flagged wrong and unflagged wrong are recorded.
- [x] Several share classes. *Done when:* a company with more than one class gets a share count with each class cited, or NA with the reason. Cover-page classes are added only with a stated equal-rights sentence; `api/tests/test_valuation.py`.
- [x] No finance lease amount at the balance sheet date. *Done when:* it is zero or an earlier dated amount, flagged; `api/tests/test_notes.py`.
- [x] Fewer than 3 usable multiples. *Done when:* no average or implied value is shown and the number needed is; `api/tests/test_valuation.py`.
- [x] Possible buyout flag. *Done when:* a peer with a merger proxy is flagged with a link and a buyer is not; `api/tests/test_valuation.py`.
- [ ] Citation endpoint. *Done when:* all three source types return correctly.
- [ ] Valuation screen. *Done when:* multiple, basis and average switch correctly. Multiple and average do (`scripts/check-valuation.mjs`); the Deals basis needs Precedent Deals.

  Coverage on 27 Dec 2026, before any live fetching: 24 of 866 companies have SEC data on disk, and 14 of them have every input for all three multiples. An earlier count said 13: it asked Clearway Energy for a separate finance lease figure, but its debt already includes its leases.
- [ ] Source Trail panel. *Done when:* every figure on screen opens its source or formula. Built: a side panel (bottom sheet on phones) on Valuation and Precedent Deals with the formula, steps and each input’s filing, and on Peer Finder with the quoted passages. Open: deal and company figures have no passage, and a typed price is a line of text, not a figure that opens.
- [ ] Open issue: Flexsteel's share count leaves out unit awards. The 10-Q tags about 178,000 long-term incentive units and 11,000 restricted stock and RSUs only by plan or award type, so they are not added and it is flagged "dilution missing" ([details](research/valuation-screen-example.md)). *Done when:* the units are counted without double counting, or a person records why they should not be.

## 5. Precedent Deals

A first screen is built: 20 researched operating-company deals, read-only, every one "needs review", with a date filter; a called-off deal (McGrath RentCorp) is shown and left out of the averages (`GET /deals`, `api/deals.py`, from CSVs in `docs/research/`, not the database). The boxes below stay open until the parts they name exist.

- [ ] Ingest merger proxies. *Done when:* `deals` rows link to filings.
- [ ] Join each deal to SEC company data as of the proxy date. *Done when:* revenue, EBITDA, net income and net debt are cited.
- [ ] Extract deal terms. *Done when:* each value in `deal_metrics` has a verified passage.
- [ ] Review step. *Done when:* every deal starts as "needs review" and only a person can mark it "verified".
- [ ] Deal endpoints with filters. *Done when:* they match API.md.
- [ ] Precedent Deals screen. *Done when:* date, size and type filters work.
- [ ] Net debt on the same basis as Valuation. *Done when:* each deal subtracts its cited short-term investments and marketable securities. Today it takes off cash only, and the screen says so.

## 6. Excel Export

Built: Summary, Peers, Valuation, Precedent Deals and Sources sheets, live formulas and the button on Valuation; recalculated in LibreOffice by `scripts/check_export.py`. Not opened in Microsoft Excel.

- [x] Workbook writer. *Done when:* Summary, Peers, Deals and Sources sheets are produced.
- [x] Live formulas. *Done when:* recalculated results match the API at displayed precision.
- [ ] Source beside each figure. *Done when:* no raw figure lacks one. Sources are on their own sheet, not beside each figure.
- [x] Export endpoint and button. *Done when:* a file downloads from the Valuation screen.

## 7. Launch

- [ ] Add login before anyone else gets access. *Done when:* no screen or endpoint works without signing in.
- [ ] Choose a price provider. *Done when:* commercial display terms are confirmed in writing.
- [ ] Hosting and backups. *Done when:* a restore has been tried.
- [ ] Legal review of data terms and disclaimers. *Done when:* a qualified person signs off.
- [ ] Test the price assumption. *Done when:* target users have responded to the price.
- [ ] Replace sample claims on the landing page. *Done when:* copy matches what the product does.
