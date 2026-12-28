# AGENTS.md

## Project

ASSAY finds comparable public companies and precedent M&A deals, calculates EV/EBITDA, EV/Revenue and P/E, and links every number to its source filing. Built: the landing page (on sample data); in `api/`, SEC company financials and the valuation calculations; and a local Peer Finder, Precedent Deals and Valuation screen (`/app`, FastAPI, SQLite).

Read [docs/SPEC.md](docs/SPEC.md) and [docs/TASKS.md](docs/TASKS.md) before starting work.

## Commands

| Command | Does |
| --- | --- |
| `npm install` | Install dependencies |
| `npm run dev` | Dev server |
| `npm run build` | Type-check and build |
| `npm run preview -- --port 4317` | Serve the build |
| `npm test` | Valuation maths, flag colours, the demo's saved figures |
| `.venv/bin/python -m api.load` | Downloaded 10-Ks into `data/assay.db` (venv from `api/requirements.txt`) |
| `.venv/bin/uvicorn api.main:app` | Peer Finder API, and the built site at :8000 |
| `python3 -m unittest discover -s api -t .` | Backend tests (no network); use `.venv/bin/python` to include the API tests |
| `python3 -m api TICKER_OR_CIK` | LTM financials from SEC; needs `SEC_USER_AGENT` |
| `node scripts/check.mjs` | Browser checks; screenshots in `shots/` |
| `node scripts/check-frontend.mjs` | Browser check of the app shell, Home and Valuation's states; needs the preview, not the API |
| `node scripts/check-app.mjs` | Peer Finder browser check; needs the preview and the API on a copy of the database (`ASSAY_DB`), or its test screens appear on Home |
| `node scripts/check-demo.mjs` | Browser check of `/demo`; needs the preview and no API |
| `.venv/bin/python -m scripts.export_demo DB XLSX` | Refresh the demo's saved data in `public/demo/` |
| `node scripts/check-deals.mjs` | Precedent Deals browser check; needs the built API |
| `.venv/bin/python -m scripts.check_export` | Excel Export against the app, recalculated in LibreOffice; needs `ASSAY_DB` on a copy |
| `python3 scripts/research/deals.py` | Rebuild the deals' names, dates and filing links from cached proxies |
| `node scripts/check-valuation.mjs` | Valuation browser check; needs the built API on a copy of the database, no `SEC_USER_AGENT` |
| `node scripts/stills.mjs` | Recapture `public/*.jpg` after changing a scene (then rebuild) |
| `node scripts/sheet.mjs` | Contact sheets of `shots/` |

`check.mjs` and `stills.mjs` need Google Chrome installed and the preview on port 4317.

## Coding conventions

- TypeScript strict; function components; imports keep the `.ts`/`.tsx` extension.
- Tailwind classes, with shared styles and tokens in `src/index.css`.
- Sample data lives only in `src/sampleData.ts` (landing page). Companies and filings are fictional and labelled "Sample data". The app shows only real data.
- Keep accessibility: keyboard use, visible focus, reduced motion, 44px targets.
- Match [docs/DESIGN.md](docs/DESIGN.md): one amber accent, square corners.
- Use the names in the docs for features, entities, fields and endpoints. Update the docs with the code.

## Feature names

Peer Finder · Precedent Deals · Valuation · Source Trail · Excel Export

## Calculation rules

- AI may extract and cite text. Ordinary code calculates every number.
- Store raw values with their source; calculate multiples from them.
- App calculations live in Python. `src/valuation.ts` is for the demo only.
- Calculate at full precision; round for display.
- Harmonic mean by default, with median, mean and quartiles alongside.
- Range is Q1 to Q3; leave-one-out is shown separately as "sensitivity".
- EBITDA is operating income + D&A; company-adjusted is a labelled fallback; flag mixed sets.
- Net debt is total debt less cash and current investments and marketable securities; never customer funds, restricted cash or long-term investments.
- P/E uses net income available to common shareholders, after preferred dividends.
- EV adds preferred stock, minority interests and finance leases; not operating leases (US GAAP).
- Market cap uses latest shares outstanding plus disclosed dilution, never weighted average diluted shares.

## Citation rules

- Every raw value has a citation: filing, price provider or user input.
- Filing citations keep accession number and passage.
- Accept extracted values only if the passage exists and contains the value.
- A calculated figure lists its input citations.

## Missing values

- Never fill them in silently. Show "NA" and the reason.
- Zero or negative denominators are NM ("not meaningful"), with the reason. EV/EBITDA and P/E are NM when EBITDA or net income is under 1% of revenue, and flagged under 2% (provisional).
- Leave NA and NM multiples out of averages and show how many were used.

## Rules for AI-assisted work

- Do the task asked; don't add features or dependencies without saying why.
- Mark gaps "TODO" or list them as assumptions. Don't invent data, customers, metrics, dates or legal claims.
- Run `npm test` and `npm run build` before calling a change done.
- Tick a task only when code or a check proves it.
- SEC EDGAR: at most 10 requests per second with a declared User-Agent, read from the environment.
- Don't scrape paid data providers. Don't commit secrets or personal details.
- Out of scope: DCF and LBO models, investment advice, real-time trading data.
