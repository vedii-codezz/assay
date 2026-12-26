# ASSAY

**know what it's really worth.**

ASSAY finds comparable public companies and precedent M&A deals, calculates EV/EBITDA, EV/Revenue and P/E, and links every number to its source filing.

**Status:** only the landing page is built. It runs on sample data: every company, deal and filing is fictional. The backend returns a company's LTM financials and share counts from SEC data and has the valuation calculations (`api/calc.py`), with no screen or endpoint for them; there is no server or database yet.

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
- **Planned:** Python, FastAPI, pandas, PostgreSQL, openpyxl, scheduled jobs. Data from SEC EDGAR.

## Setup

Needs Node.js (developed on Node 26).

```bash
npm install
npm run dev      # development server
npm test         # valuation maths
npm run build    # type-check and build
```

Backend (Python 3, no packages to install):

```bash
SEC_USER_AGENT="Your Name you@example.com" python3 -m api AAPL
python3 -m unittest discover -s api -t .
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
