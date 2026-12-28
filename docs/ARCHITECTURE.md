# Architecture

## Exists now

A static landing page with no network calls for data, and the Peer Finder at `/app`, which talks to a local FastAPI server with a SQLite database. Separately, `api/` returns a company's LTM financials from SEC data on the command line (Python standard library only).

| Library | Why |
| --- | --- |
| React 19 + TypeScript | UI |
| Vite 8 | Dev server and build |
| Tailwind CSS 4 | Styling and theme tokens |
| three + React Three Fiber | The two 3D scenes |
| GSAP + ScrollTrigger (`@gsap/react`) | Scroll motion |
| Fontsource (Instrument Serif, Inter) | Self-hosted fonts |
| `node --test` | Valuation maths tests |
| FastAPI, uvicorn | Peer Finder API (`api/requirements.txt`) |
| SQLite (standard library) | Companies, screens, selections |
| httpx | Test client for the API |
| playwright-core | Browser checks and still captures |

- `src/valuation.ts` holds demo maths only. The app's numbers will come from Python.

## Planned

### Frontend choice

**Decided: Vite + React, with a FastAPI backend.**

- FastAPI is the only server.
- Theme tokens and components carry over from the landing page.
- No login in the MVP: single user, run locally. Add login before anyone else gets access.

### Overview

```
Browser (React)
    │ JSON / xlsx
    ▼
FastAPI ── pandas (calculations) ── openpyxl (workbook)
    │
    ▼
SQLite     ◄── scheduled ingestion jobs ◄── SEC EDGAR
                                        ◄── user-entered prices (provider: TODO)
                      extraction (AI: text and citations only)
```

| Part | Why |
| --- | --- |
| FastAPI | Typed Python API next to the calculation code |
| pandas | Multiples, averages, quartiles |
| SQLite | Relational data with citations, in one local file. Replaces the planned PostgreSQL for the single-user version |
| Scheduled jobs (cron to start) | Pull filings |
| AI provider | TODO, after the merger proxy sample |
| openpyxl | Writes formulas and source columns |
| httpx (proposed) | EDGAR requests with rate limiting |
| pytest (proposed) | Tests for calculations and parsers |
| Hosting | TODO |

### Data flow: filing to exported cell

```
Precedent Deals: deal terms from merger proxies, target financials from SEC company data.

1. Job lists new filings        data.sec.gov submissions API
2. Fetch document and XBRL      ≤ 10 requests/second, declared User-Agent
3. Store the filing             filings
4. Read raw values              XBRL company facts; AI extraction for deal text
5. Find and store the passage   citations
6. Store value + citation       financial_facts / deal_metrics
                                (no value → na_reason)
7. User builds a screen         screens, selected_peers, selected_deals
8. API calculates on request    pandas; nothing calculated is stored
9. openpyxl writes the workbook raw value + source beside it; formulas for the rest
```

- AI output is accepted only with a passage that exists in the filing and contains the value.
- XBRL gives an accession number and tag, not a passage, so step 5 is separate work.
- The User-Agent contact comes from an environment variable, never from source code.

## Folder structure

### Now

```
index.html
public/          mark, scene stills
src/
  App.tsx        page sections
  Demo.tsx       valuation demo
  Scene.tsx      lazy 3D loading with still fallback
  scenes/        Deals, Stage, light
  ui.tsx         logo, dialog, source views
  sampleData.ts  all sample data
  valuation.ts   demo maths (+ valuation.test.ts)
scripts/         check, stills, contact sheets
docs/
```

### Peer Finder (built)

```
app.html            second page, served at /app; no router
src/app/            screens (no 3D)
api/
  main.py           FastAPI routes; also serves the built site
  load.py           python3 -m api.load: downloaded 10-Ks into SQLite
  peers.py          ranking and "why this peer"
  research.py       imports the frozen ranking from scripts/research/
  db.py
db/schema.sql
```

The ranking is imported from the research code that tested it, not copied.

### Built earlier in `api/`

```
api/
  __main__.py    python3 -m api TICKER_OR_CIK [--as-of YYYY-MM-DD]
  calc.py        LTM, EBITDA, net debt and the other EV items
  lines.py       which statement lines are D&A, debt, leases, preferred, minority interest
  ingest/        EDGAR client; reads statements from inline XBRL
  tests/
```

`.vercelignore` keeps `api/` and the database out of the site deployment, so the public site has no API.

### Online demo

`/demo` (`demo/index.html`) is the app's own screens on saved API answers, read only. `src/app/api.ts` hands every call under `/demo` to `src/app/demo.ts`, which reads `public/demo/`. The server calculated every number there: one saved valuation for each multiple, average and set of included peers (1,152 for seven peers). `vercel.json` sends `/app` and `/app.html` to `/demo` on the public site only.

To refresh it, export the screen to Excel in the app, then run `.venv/bin/python -m scripts.export_demo data/assay.db that-file.xlsx`, and update the figures in `src/app/demo.test.ts`, `scripts/check-demo.mjs` and the download's label. The script reads a copy of the database, needs the SEC data on disk, and stops if it finds a name, email, contact or file path. The price date in the banner is fixed text.

### Planned additions

```
api/
  export.py      Excel Export
  ingest/        EDGAR jobs, extraction
```

## Related

[SPEC.md](SPEC.md) · [DATA_MODEL.md](DATA_MODEL.md) · [API.md](API.md) · [TASKS.md](TASKS.md)
