# Setup

The short steps for the full app are in the [README](../README.md#run-it-locally). Run every command from the repository folder.

## Landing page only

```bash
npm install
npm run dev      # development server
npm test         # valuation maths, flag colours, 3D timing
npm run build    # type-check and build
```

## One company's figures

No packages to install. Prints the last twelve months and share counts from SEC data.

```bash
SEC_USER_AGENT="Your Name you@example.com" python3 -m api AAPL
```

## The full app

`scripts/research/peer_download.py` keeps the 10-Ks in `~/.cache/assay-sec` and is safe to rerun: files already there are not downloaded again. Create that folder first; the script does not. It stays under SEC's limit of 10 requests a second. A first run on 28 December 2026 took 67 minutes and 973 MB, then `api.load` took 89 seconds and made a 69 MB database of 866 companies.

The script was written for the Peer Finder ranking test. It rewrites `docs/research/peer-pool*.csv`, which `api.load` needs: keep your versions, but don't commit them. On a new machine its random companies differ from the committed list.

`python3 -m api.load` puts the downloaded companies into `data/assay.db` without using the network. Screens and selections survive a rerun.

To fetch a peer's financials from the Valuation screen, `SEC_USER_AGENT` must be set where the server runs. Without it, only figures already in the cache are shown. Never commit your contact details.

Type each peer's share price and its date on the Valuation screen. Nothing is filled in.

After updating the code, reinstall `api/requirements.txt`, rebuild and restart the server.

While changing a screen, keep uvicorn running on port 8000, run `npm run dev` and open `/app` on the address it prints.

## Tests

```bash
npm test
python3 -m unittest discover -s api -t .          # API tests are skipped without the packages
.venv/bin/python -m unittest discover -s api -t .  # everything
```

Browser checks are listed in [AGENTS.md](../AGENTS.md#commands).
