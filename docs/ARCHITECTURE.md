# Architecture

## Exists now

A static, single-page landing site. No backend, database or network calls for data.

| Library | Why |
| --- | --- |
| React 19 + TypeScript | UI |
| Vite 8 | Dev server and build |
| Tailwind CSS 4 | Styling and theme tokens |
| three + React Three Fiber | The two 3D scenes |
| GSAP + ScrollTrigger (`@gsap/react`) | Scroll motion |
| Fontsource (Instrument Serif, Inter) | Self-hosted fonts |
| `node --test` | Valuation maths tests |
| playwright-core | Browser checks and still captures |

- `src/valuation.ts` holds demo maths only. The app's numbers will come from Python.

## Planned

### Frontend choice

The brief proposes Next.js; the repo is a Vite single-page app.

**Recommendation: stay on Vite + React.**

- FastAPI is already the server, so Next.js server features would duplicate it.
- The app sits behind a screen setup and does not need server rendering.
- Theme tokens and components carry over with no migration.

Next.js would be the better choice if public, search-indexed company pages become part of the product. **Needs your decision.**

### Overview

```
Browser (React)
    │ JSON / xlsx
    ▼
FastAPI ── pandas (calculations) ── openpyxl (workbook)
    │
    ▼
PostgreSQL ◄── scheduled ingestion jobs ◄── SEC EDGAR
                                        ◄── price provider (TODO)
                      extraction (AI: text and citations only)
```

| Part | Why |
| --- | --- |
| FastAPI | Typed Python API next to the calculation code |
| pandas | Multiples, averages, quartiles |
| PostgreSQL | Relational data with citations |
| pgvector (proposed) | Stores description embeddings for Peer Finder |
| Scheduled jobs (cron to start) | Pull filings and prices |
| openpyxl | Writes formulas and source columns |
| httpx (proposed) | EDGAR requests with rate limiting |
| pytest (proposed) | Tests for calculations and parsers |
| React Router (proposed) | App screens beside the landing page |
| Hosting | TODO |

### Data flow: filing to exported cell

```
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
  scenes/        Hero, Deals, Stage, light
  ui.tsx         logo, dialog, source views
  sampleData.ts  all sample data
  valuation.ts   demo maths (+ valuation.test.ts)
scripts/         check, stills, contact sheets
docs/
```

### Planned additions

```
src/app/         app screens (no 3D)
api/
  main.py        FastAPI routes
  calc.py        all calculations
  export.py      Excel Export
  ingest/        EDGAR and price jobs, extraction
  tests/
db/schema.sql    from DATA_MODEL.md
```

## Related

[SPEC.md](SPEC.md) · [DATA_MODEL.md](DATA_MODEL.md) · [API.md](API.md) · [TASKS.md](TASKS.md)
