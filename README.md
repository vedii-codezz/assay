# ASSAY

**know what it's really worth.**

ASSAY finds comparable public companies and precedent M&A deals, calculates EV/EBITDA, EV/Revenue and P/E, and links every number to its source filing.

**Status:** the landing page (on sample data: every company, deal and filing there is fictional), a first local Peer Finder on real 10-Ks, a command that returns a company's LTM financials and share counts from SEC data, and a first Valuation screen for the peers you include. The app’s Home lists your saved screens.

## Users

Analysts who build comps, and associates who review them, at boutique banks and small deal teams.

## Problem

Comps and precedents take hours to build by hand, are hard to reproduce or audit, and full data seats cost about $12k+ a year.

## Planned MVP

| Feature | What it does |
| --- | --- |
| Peer Finder | Matches US public companies by 10-K description, with a "why this peer" note |
| Precedent Deals | Deals from merger proxies plus SEC company data; EV/Revenue leads |
| Valuation | Three multiples and an implied value range |
| Source Trail | Every figure opens its filing and passage |
| Excel Export | Live formulas with a source beside each figure |

## Tech stack

- **Now:** React, TypeScript, Vite, Tailwind CSS, React Three Fiber, GSAP.
- **Planned:** Python, FastAPI, pandas, SQLite, openpyxl, scheduled jobs. Data from SEC EDGAR.

## Setup

Needs Node.js (developed on Node 26).

```bash
npm install
npm run dev      # development server
npm test         # valuation maths, flag colours
npm run build    # type-check and build
```

## Peer Finder (local)

Needs Python 3, and the 10-Ks already downloaded to `~/.cache/assay-sec` by `scripts/research/peer_download.py`.

```bash
python3 -m venv .venv && .venv/bin/pip install -r api/requirements.txt
.venv/bin/python -m api.load          # downloaded 10-Ks into data/assay.db; no network
npm run build
.venv/bin/uvicorn api.main:app        # then open http://127.0.0.1:8000/app
```

While changing the screen, keep uvicorn running, run `npm run dev` and open `/app` on the address it prints.

Built: company search, screens from a company or a typed description, industry and state filters, top 20, include, exclude, add by hand, "why this peer" with quoted 10-K passages.

**Valuation:** from a saved screen, "open Valuation". Type each peer's share price and date (nothing is filled in; there is no price provider). It shows enterprise value and the three multiples, their averages and the implied value of the subject, and each number opens the Source Trail panel: the formula, the steps and each input’s filing.

Only companies whose SEC data is in the cache have financials. To fetch a peer's on request, start the server with your own name and email:

```bash
SEC_USER_AGENT="Your Name you@example.com" .venv/bin/uvicorn api.main:app
```

**Excel Export:** “Export to Excel” on Valuation downloads a workbook with live formulas and a source for each input. Reinstall the requirements (`api/requirements.txt`) after updating.

Precedent Deals: 20 operating-company deals from merger proxies, each "needs review", with EV/Revenue, EV/EBITDA and a date filter. One was called off and is left out of the averages.

**Not built:** size filter, passages for company and deal figures in the Source Trail panel, verifying a figure, login. It searches only the downloaded companies.

## LTM financials

No packages to install:

```bash
SEC_USER_AGENT="Your Name you@example.com" python3 -m api AAPL
python3 -m unittest discover -s api -t .   # API tests are skipped without the packages above
```

## Docs

- [Spec](docs/SPEC.md)
- [Design](docs/DESIGN.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Data model](docs/DATA_MODEL.md)
- [API](docs/API.md)
- [Tasks](docs/TASKS.md)
- [Notes for AI agents](AGENTS.md)

## Assumptions

- A price under about $1,500 per seat per year works. This is **untested**.
- Market price provider: TODO; it needs a commercial display licence. Until then the user enters prices.
- The MVP is single-user with no login.
- License for this repository: TODO.
