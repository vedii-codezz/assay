<p align="center">
  <a href="https://assay-tan.vercel.app"><img src="docs/readme/scale.gif" width="100%" alt="A brass balance scale in a dark stone hall, turning slowly. One pan holds a piece of amber, the other a stack of paper. Opens the ASSAY landing page."></a>
</p>

<h1 align="center">ASSAY</h1>

<p align="center">Value a company against its peers, and see where the numbers come from.</p>

<p align="center">
  <a href="https://assay-tan.vercel.app">Landing page</a> ·
  <a href="#a-real-example">Example</a> ·
  <a href="#run-it-locally">Run it locally</a> ·
  <a href="#limits">Limits</a> ·
  <a href="docs/SPEC.md">Spec</a>
</p>

The app runs on your own computer. Online there are the landing page, which uses fictional sample data, and pages about [Valuation](https://assay-tan.vercel.app/valuation), [Peer Finder](https://assay-tan.vercel.app/peer-finder), [Precedent Deals](https://assay-tan.vercel.app/precedent-deals) and [Source Trail](https://assay-tan.vercel.app/source-trail).

<table>
  <tr>
    <td width="33%"><img src="docs/readme/source.jpg" alt="A fictional sample filing page lying on one pan of the scale, with the operating income line lit amber"></td>
    <td width="33%"><img src="docs/readme/weigh.jpg" alt="The scale level, with three brass weights named after fictional sample companies"></td>
    <td width="33%"><img src="docs/readme/value.jpg" alt="The piece of amber glowing on its pan"></td>
  </tr>
  <tr>
    <td align="center"><b>Source</b><br>See where a number comes from.</td>
    <td align="center"><b>Weigh</b><br>Compare it with companies like it.</td>
    <td align="center"><b>Value</b><br>Read off a range.</td>
  </tr>
</table>

<p align="center"><sub>Stills from the landing page. Companies and figures shown in them are sample data.</sub></p>

## What it does

- **Peer Finder:** ranks US public companies by how close their 10-K business description is to yours.
- **Valuation:** works out EV/Revenue, EV/EBITDA and P/E for the peers, and what they imply for your company.
- **Precedent Deals:** shows 20 researched acquisitions and their multiples.
- **Source Trail:** click a figure to see how it was worked out and which SEC filings it used.
- **Excel Export:** downloads the valuation with live formulas and a sheet of sources.

<p align="center">
  <img src="docs/readme/valuation.png" width="100%" alt="The app's implied value range for Toast from EV/Revenue: $24.44, $33.25 and $43.66 per share, with equity value, enterprise value and warnings">
  <br><sub>Toast, valued on EV/Revenue</sub>
</p>

<p align="center">
  <img src="docs/readme/source-trail.png" width="420" alt="The Source Trail panel for Block's revenue: the last-twelve-months sum and the two SEC filings behind it">
  <br><sub>Source Trail for Block's revenue</sub>
</p>

## A real example

Toast's value per share on EV/Revenue, with share prices typed in for 24 December 2026:

| Low | Harmonic mean | High |
| ---: | ---: | ---: |
| $24.44 | **$33.25** | $43.66 |

The range runs from the peers' lower quartile to their upper quartile. Five peers were counted: Flywire, Block, Agilysys, Shift4 and PAR. Two more on the list were left out. BILL is being bought, so its price follows the offer. Marqeta mainly provides card issuing technology, while Toast sells point of sale, software and payments to restaurants. It was judged by hand to be the loosest business match before any share prices were entered, although the Peer Finder scored it highest of the seven. With Marqeta included, the value would be $30.88 and the range $24.01 to $40.47.

**This is one test, not proof of accuracy.** Some figures behind it still carry warnings and no person has reviewed them.

## How it works

SEC filings give you peers and their figures; you choose the peers, value the company and export to Excel.

```mermaid
flowchart TD
  A[SEC filings] --> B[Peer Finder]
  B --> C[Peers you<br>choose]
  A --> D[Company<br>financials]
  C --> E[Valuation]
  D --> E
  E --> F[Excel Export]
  classDef box fill:#0a0a0a,stroke:#f0a23c,color:#f4ecdc
  class A,B,C,D,E,F box
```

You type the share prices. Ordinary code calculates every number. A figure it cannot work out shows as NA, with the reason.

## Evidence

On 17 test companies, the Peer Finder put **63.9%** of the bankers' matched peers in its top 20, against **29.8%** using industry codes alone.

That is an average: 6 of the 17 scored below 50%. "Matched" means the peers that could be tied to an SEC filer with a usable 10-K. [Full results](docs/research/peer-finder-results.md).

## Run it locally

You need Git, Node.js (tested on 26) and Python 3 (tested on 3.14).

```bash
git clone https://github.com/vedii-codezz/assay.git && cd assay
npm install
python3 -m venv .venv && .venv/bin/pip install -r api/requirements.txt

export SEC_USER_AGENT="Your Name you@example.com"   # SEC asks for a contact
python3 scripts/research/peer_download.py           # about 70 minutes, 1 GB, once
.venv/bin/python -m api.load
npm run build
.venv/bin/uvicorn api.main:app                      # open http://127.0.0.1:8000/app
```

In the app, pick peers, open Valuation, press **fetch all from SEC**, then type the share prices.

The download rewrites two lists in `docs/research/`. `api.load` needs them, so keep them, but don't commit them.

Only want the landing page, or one company's figures? See [Setup](docs/SETUP.md).

## Built with

React, TypeScript, Vite, Tailwind CSS, Three.js and GSAP on the front. Python, FastAPI, SQLite and openpyxl behind it. Data from SEC EDGAR.

## Limits

- It covers only the companies you have downloaded: 866 with the steps above, mostly a sample of US ones.
- There is no price feed. You type each share price.
- Every EBITDA and net debt figure starts as "needs review", and there is no way to mark one checked yet.
- Company and deal figures have no quoted filing passage yet.
- Precedent Deals is a fixed, read-only set. Its net debt does not subtract short-term investments, unlike Valuation.
- Single user, no login. Do not put it on a shared network.
- The Excel file has been checked in LibreOffice, not in Microsoft Excel.
- Not tested in Safari or Firefox.

**ASSAY is not investment advice.**

This repository has no licence yet.

## More

[Setup](docs/SETUP.md) · [Spec](docs/SPEC.md) · [Design](docs/DESIGN.md) · [Architecture](docs/ARCHITECTURE.md) · [Data model](docs/DATA_MODEL.md) · [API](docs/API.md) · [Tasks](docs/TASKS.md) · [Notes for AI agents](AGENTS.md)
