"""Pick fresh companies and download their SEC data. Round 1: 15 and Apple. Round 2 (argument 2): 20.

    SEC_USER_AGENT="Your Name you@example.com" python3 scripts/research/fresh_sample.py 2

Safe to rerun: cached files are not downloaded again. `--self-test` needs no network.
The pick depends only on the seed, the cached 2026 filing indexes and SEC's filing lists, never on
whether the parser can read a company. It prints no figures for the sample.
"""
import csv, json, random, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from api.calc import financials
from api.ingest.edgar import Edgar, EdgarError, latest_reports, merge_pages

SEED = 20261223
AS_OF = "2026-12-23"
WANTED, PER_INDUSTRY = 15, 3  # industry = two-digit SIC group, so 15 companies span at least 5
EXCHANGES = {"Nasdaq", "NYSE", "CBOE"}
APPLE = 320193
CACHE = Path.home() / ".cache/assay-sec"
OUT = ROOT / "docs/research/sec-fresh-sample.csv"


def candidates(cache, exclude):
    """CIKs that filed a 10-K in the cached 2026 indexes, in seeded order."""
    indexes = sorted(cache.glob("2026-QTR*.idx"))
    if not indexes:
        sys.exit(f"No 2026 filing indexes in {cache}. Run scripts/research/sample_proxies.py first.")
    ciks = set()
    for path in indexes:
        for line in path.read_text(encoding="latin-1").splitlines():
            if line.startswith("10-K "):
                ciks.add(int(line.split()[-3]))  # the line ends: CIK, date filed, file name
    order = sorted(ciks - exclude)
    random.Random(SEED).shuffle(order)
    return order


def refusal(subs, industries):
    sic = str(subs.get("sic") or "")
    if not EXCHANGES & set(subs.get("exchanges") or []):
        return "not on a US exchange"
    if not sic or sic.startswith("6") or sic == "9995":
        return "financial, shell or no SIC code"
    if industries[sic[:2]] >= PER_INDUSTRY:
        return f"already {PER_INDUSTRY} from SIC group {sic[:2]}"
    return None


class Store:
    def __init__(self, edgar, cache):
        self.edgar, self.cache, self.missing = edgar, cache, []

    def get(self, cik, name, url, check=None):
        """The file's text, downloaded once. None if SEC has no such file."""
        path = self.cache / "companies" / str(cik) / name
        if not path.exists():
            try:
                data = self.edgar.get(url, lambda r: r.read().decode("utf-8", "replace"))
            except EdgarError as e:
                if "HTTP 404" not in str(e):
                    raise
                self.missing.append(url)
                return None
            if check and check not in data[-2000:].lower():
                raise EdgarError(f"download cut off: {url}")
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_suffix(".part")
            part.write_text(data)
            part.replace(path)
        return path.read_text(errors="replace")

    def submissions(self, cik):
        text = self.get(cik, "submissions.json", f"https://data.sec.gov/submissions/CIK{cik:010}.json", "}")
        return json.loads(text) if text else None

    def company(self, cik, subs):
        """Facts, the 10-K and the latest 10-Q. Returns the arguments financials() takes."""
        page = lambda name: json.loads(self.get(cik, name, f"https://data.sec.gov/submissions/{name}", "}") or "{}")
        filings = merge_pages(subs, page, AS_OF)
        facts = self.get(cik, "facts.json", f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json", "}")
        documents = {}
        for r in filter(None, latest_reports(filings, AS_OF)):
            acc = r["accessionNumber"]
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{r['primaryDocument']}"
            documents[acc] = self.get(cik, f"{r['form'].replace('-', '')}_{r['reportDate']}_{acc}.htm", url, "</html>")
        return filings, json.loads(facts) if facts else {}, lambda f: documents.get(f["accessionNumber"])


def run(edgar, cache, out, exclude, apple=True):
    store = Store(edgar, cache)
    if apple:
        download_apple(store, cache)
    return pick(store, cache, out, exclude)


def download_apple(store, cache):
    filings, facts, documents = store.company(APPLE, store.submissions(APPLE))
    result = financials(APPLE, filings, facts, documents, "company", AS_OF)
    (cache / "aapl-live.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print("Apple: downloaded", flush=True)


def pick(store, cache, out, exclude):
    rows, industries, picked = [], Counter(), 0
    for cik in candidates(cache, exclude | {APPLE}):
        if picked == WANTED:
            break
        subs = store.submissions(cik)
        why = "no filing list" if not subs else refusal(subs, industries)
        if not why and not latest_reports(merge_pages(subs, lambda n: json.loads(
                store.get(cik, n, f"https://data.sec.gov/submissions/{n}", "}") or "{}"), AS_OF), AS_OF)[0]:
            why = "no 10-K in the filing list"
        row = {"order": len(rows) + 1, "cik": cik, "name": (subs or {}).get("name", ""), "sic": (subs or {}).get("sic", ""),
               "picked": "no" if why else "yes", "reason_skipped": why or ""}
        rows.append(row)
        if why:
            continue
        store.company(cik, subs)
        industries[str(subs["sic"])[:2]] += 1
        picked += 1
        print(f"{picked:2}/{WANTED}  {subs['name']} (SIC {subs['sic']})", flush=True)

    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, ["order", "cik", "name", "sic", "picked", "reason_skipped"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"Done: {picked} companies in {len(industries)} industries, {len(rows) - picked} skipped. List: {out}")
    print("Not found (404):", *store.missing or ["none"], sep="\n  ")
    return rows


def used_before():
    """Round 2 leaves out every company seen so far: the proxy sample, round 1's picks and Apple."""
    with open(CACHE / "manifest.csv", newline="") as f:
        ciks = {int(r["cik"]) for r in csv.DictReader(f)}
    with open(OUT, newline="") as f:
        return ciks | {int(r["cik"]) for r in csv.DictReader(f) if r["picked"] == "yes"} | {APPLE}


def excluded():
    """The companies the rules were built on."""
    names = ("merger-proxy-checks.csv",)
    with open(CACHE / "manifest.csv", newline="") as f:
        manifest = {r["accession"]: r for r in csv.DictReader(f)}
    with open(ROOT / "docs/research" / names[0], newline="") as f:
        return {int(manifest[r["accession"]]["cik"]) for r in csv.DictReader(f) if r["hand_deal_type"] == "op"}


def self_test():
    import io, tempfile, urllib.error

    def opener(request, timeout):
        url = request.full_url
        cik = int(url.split("CIK")[1][:10]) if "CIK" in url else int(url.split("/data/")[1].split("/")[0])
        if "companyfacts" in url and cik % 10 == 1:
            raise urllib.error.HTTPError(url, 404, "no", None, None)
        if url.endswith(".htm"):
            return io.BytesIO(b"<html></html>")
        if "companyfacts" in url:
            return io.BytesIO(b'{"facts": {}}')
        recent = {"form": ["10-K"], "filingDate": ["2026-02-01"], "accessionNumber": [f"{cik}-26-1"],
                  "reportDate": ["2025-12-31"], "primaryDocument": ["x.htm"]}
        subs = {"name": f"Co {cik}", "sic": "6022" if cik % 10 == 2 else f"{20 + cik % 5}00",
                "exchanges": ["OTC"] if cik % 10 == 3 else ["NYSE"], "filings": {"recent": recent}}
        return io.BytesIO(json.dumps(subs).encode())

    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp)
        lines = [f"10-K        Co {n}                 {n}     2026-02-01  edgar/data/{n}/a.txt   " for n in range(1, 60)]
        lines.append("10-K/A      Co 99                  99     2026-02-01  edgar/data/99/a.txt")
        (cache / "2026-QTR1.idx").write_text("\n".join(lines))
        edgar = Edgar("Test a@example.com", opener, sleep=lambda s: None)
        first = run(edgar, cache, cache / "out.csv", {4})

        def offline(request, timeout):  # a rerun may ask again only for what SEC does not have
            assert "companyfacts" in request.full_url, request.full_url
            return opener(request, timeout)

        again = run(Edgar("Test a@example.com", offline, sleep=lambda s: None), cache, cache / "out.csv", {4})
        chosen = [r for r in first if r["picked"] == "yes"]
        assert first == again and len(chosen) == WANTED
        assert not {r["cik"] for r in first} & {4, 99, APPLE}
        assert all(r["cik"] % 10 not in (2, 3) for r in chosen)
        reasons = " ".join(r["reason_skipped"] for r in first)
        assert all(w in reasons for w in ("exchange", "financial", "already 3")), reasons
        assert any(r["cik"] % 10 == 1 for r in chosen)  # a 404 on facts does not drop a company
        assert max(Counter(str(r["sic"])[:2] for r in chosen).values()) <= PER_INDUSTRY
    print("ok")


def main():
    global SEED, WANTED
    if "--self-test" in sys.argv:
        return self_test()
    try:
        if "2" in sys.argv[1:]:
            SEED, WANTED = 20261224, 20
            run(Edgar(), CACHE, OUT.with_name("sec-fresh2-sample.csv"), used_before() | excluded(), apple=False)
        else:
            run(Edgar(), CACHE, OUT, excluded())
    except EdgarError as e:
        sys.exit(f"{e}\nStopped. Run the same command again; finished files are kept.")


if __name__ == "__main__":
    main()
