"""Download the 10-Ks for the Peer Finder ranking test.

    SEC_USER_AGENT="Your Name you@example.com" python3 scripts/research/peer_download.py

Pool: every target and matched peer in peer-key.csv, plus 500 random US operating companies.
For each company, the latest 10-K (or 10-KT) filed before each eligible target's proxy, if it was
under 550 days old. Safe to rerun: cached files are not downloaded again. Files are kept gzipped in
~/.cache/assay-sec. At the end it writes docs/research/peer-pool*.csv. `--self-test` needs no network.
"""
import csv, gzip, json, random, sys, tempfile, time, urllib.error, urllib.request, zlib
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/research"))
from api.ingest.edgar import Edgar, EdgarError, rows
from peer_key import ANNUAL, CACHE, index_rows, read

SEED, EXTRA, MAX_AGE = 20261224, 500, 550
QUARTERS = ["2022/QTR4", "2023/QTR1", "2023/QTR2", "2023/QTR3"]  # the later ones are already cached
US = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "
         "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split())


def gzip_open(request, timeout):
    request.add_header("Accept-Encoding", "gzip")
    return urllib.request.urlopen(request, timeout=timeout)


def body(response):
    data = response.read()
    return gzip.decompress(data) if response.headers.get("Content-Encoding") == "gzip" else data


class Store:
    def __init__(self, edgar, cache, sleep=time.sleep):
        self.edgar, self.cache, self.sleep, self.missing = edgar, cache, sleep, []

    def fetch(self, url):
        """The bytes at url, or None on 404. Everything else is retried, then stops the run."""
        for attempt in range(5):
            try:
                return self.edgar.get(url, body)
            except (EdgarError, EOFError, zlib.error) as e:
                if "HTTP 404" in str(e):
                    self.missing.append(url)
                    return None
                if attempt == 4:
                    sys.exit(f"{e}\nStopped. Wait ten minutes and rerun; finished files are kept.")
                self.sleep(10 * (attempt + 1))

    def get(self, path, url):
        """The file at url, kept gzipped at path and downloaded once. A cut-off reply fails in fetch()."""
        if not path.exists():
            data = self.fetch(url)
            if data is None:
                return None
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_name(path.name + ".part")
            part.write_bytes(gzip.compress(data))
            part.replace(path)
        return gzip.decompress(path.read_bytes())

    def company(self, cik, since):
        """(details, 10-K filing rows) from SEC's filing list, reading older pages back to `since`."""
        folder = self.cache / "companies" / str(cik)
        text = self.get(folder / "list.json.gz", f"https://data.sec.gov/submissions/CIK{cik:010}.json")
        if text is None:
            return None, []
        subs = json.loads(text)
        found = rows(subs["filings"]["recent"])
        for page in subs["filings"].get("files", []):
            if page["filingTo"] >= since:
                older = self.get(folder / f"{page['name']}.gz", f"https://data.sec.gov/submissions/{page['name']}")
                found += rows(json.loads(older)) if older else []
        return subs, [r for r in found if r["form"] in ANNUAL and r["primaryDocument"]]


def versions(filings, dates):
    """The 10-Ks to fetch: for each date, the latest one filed before it and not over MAX_AGE days old."""
    picked = {}
    for day in dates:
        oldest = str(date.fromisoformat(day) - timedelta(MAX_AGE))
        before = [f for f in filings if oldest <= f["filingDate"] < day]
        if before:
            f = max(before, key=lambda f: (f["reportDate"], f["filingDate"]))
            picked[f["accessionNumber"]] = f
    return list(picked.values())


def operating_us(subs):
    sic = str(subs.get("sic") or "")
    state = ((subs.get("addresses") or {}).get("business") or {}).get("stateOrCountry")
    return bool(sic) and sic[0] != "6" and sic != "9995" and state in US


def pool(store, required, candidates, dates, extra):
    """[(cik, role, details, 10-Ks)]: the required companies, then random ones until `extra` qualify."""
    since = str(date.fromisoformat(min(dates)) - timedelta(MAX_AGE))
    out, drawn = [], 0
    for i, (cik, role) in enumerate(sorted(required.items()), 1):
        subs, filings = store.company(cik, since)
        out.append((cik, role, subs or {}, versions(filings, dates)))
        print(f"\rfiling lists, targets and peers: {i}/{len(required)}", end="", flush=True)
    print()
    order = sorted(set(candidates) - set(required))
    random.Random(SEED).shuffle(order)
    for cik in order:
        if drawn == extra:
            break
        subs, filings = store.company(cik, since)
        if not subs or not operating_us(subs):
            continue
        found = versions(filings, dates)
        if found:
            out.append((cik, "random", subs, found))
            drawn += 1
            print(f"\rfiling lists, random companies: {drawn}/{extra}", end="", flush=True)
    print()
    return out


def documents(store, companies):
    todo = [(cik, f) for cik, _, _, found in companies for f in found]
    for i, (cik, f) in enumerate(todo, 1):
        folder = store.cache / "companies" / str(cik)
        path = folder / f"10K_{f['reportDate']}_{f['accessionNumber']}.htm.gz"
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{f['accessionNumber'].replace('-', '')}/{f['primaryDocument']}"
        store.get(path, url)
        print(f"\r10-K documents: {i}/{len(todo)}", end="", flush=True)
    print()


def available(companies, dates):
    """[(proxy date, random companies with a usable 10-K on it)]."""
    return [(d, sum(role == "random" and bool(versions(found, [d])) for _, role, _, found in companies)) for d in dates]


def write(out, companies):
    with open(out / "peer-pool.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cik", "role", "name", "former_names", "sic"])
        for cik, role, subs, _ in companies:
            former = "; ".join(n["name"] for n in subs.get("formerNames") or [])
            w.writerow([cik, role, subs.get("name", ""), former, subs.get("sic", "")])
    with open(out / "peer-pool-filings.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cik", "accession", "form", "report_date", "filed", "document"])
        for cik, _, _, found in companies:
            w.writerows([cik, x["accessionNumber"], x["form"], x["reportDate"], x["filingDate"], x["primaryDocument"]] for x in found)


def indexes(store):
    """SEC's quarterly filing indexes. The first thing written, so it creates the cache folder."""
    store.cache.mkdir(parents=True, exist_ok=True)
    for q in QUARTERS:
        name = store.cache / f"{q.replace('/', '-')}.idx"
        if not name.exists():
            data = store.fetch(f"https://www.sec.gov/Archives/edgar/full-index/{q}/form.idx")
            if data is None:
                sys.exit(f"No index for {q}.")
            name.with_suffix(".part").write_bytes(data)
            name.with_suffix(".part").replace(name)


def main():
    try:
        edgar = Edgar(opener=gzip_open)
    except EdgarError as e:
        sys.exit(str(e))
    store = Store(edgar, CACHE)
    indexes(store)
    with open(ROOT / "docs/research/peer-key.csv", newline="") as f:
        key = list(csv.DictReader(f))
    eligible = {r["accession"] for r in read("peer-split.csv")}  # frozen; never recalculated here
    dates = sorted({r["proxy_date"] for r in key if r["accession"] in eligible})
    required = {int(r["peer_cik"]): "peer" for r in key if r["peer_cik"]}
    required.update({int(r["target_cik"]): "target" for r in key})
    annual = {cik for form, _, cik, _ in index_rows(CACHE) if form in ANNUAL}
    companies = pool(store, required, annual, dates, EXTRA)
    documents(store, companies)
    write(ROOT / "docs/research", companies)
    print(f"Done. {len(companies)} companies.")
    for day, n in available(companies, dates):
        print(f"  {day}: {n} random companies have a usable 10-K{'  <-- under 300' if n < 300 else ''}")
    print("Not found (404):", *store.missing or ["none"], sep="\n  ")


def self_test():
    f = lambda acc, filed: {"accessionNumber": acc, "filingDate": filed, "reportDate": filed, "form": "10-K", "primaryDocument": "d.htm"}
    got = versions([f("a", "2023-02-01"), f("b", "2024-02-01")], ["2024-01-01", "2024-03-01", "2026-01-01"])
    assert sorted(x["accessionNumber"] for x in got) == ["a", "b"]  # nothing from the future, nothing stale
    assert available([(1, "random", {}, got), (2, "peer", {}, got)], ["2024-03-01", "2030-01-01"]) == [("2024-03-01", 1), ("2030-01-01", 0)]
    subs = {"sic": "3571", "addresses": {"business": {"stateOrCountry": "CA"}}}
    assert operating_us(subs) and not operating_us({**subs, "sic": "6022"}) and not operating_us({**subs, "sic": ""})
    assert not operating_us({**subs, "addresses": {"business": {"stateOrCountry": "X0"}}})

    class Reply:
        headers = {"Content-Encoding": "gzip"}
        def __init__(self, data): self.data = data
        def read(self): return gzip.compress(self.data)
        def __enter__(self): return self
        def __exit__(self, *a): pass

    calls = []
    def opener(request, timeout):
        calls.append(request.full_url)
        if len(calls) == 1:
            raise TimeoutError
        if request.full_url.endswith("gone"):
            raise urllib.error.HTTPError(request.full_url, 404, "", None, None)
        return Reply(b"<html></html>")

    with tempfile.TemporaryDirectory() as tmp:
        store = Store(Edgar("Test a@example.com", opener, sleep=lambda s: None), Path(tmp), sleep=lambda s: None)
        path = Path(tmp) / "x.gz"
        assert store.get(path, "https://x/y") == b"<html></html>" and len(calls) == 2  # retried
        assert store.get(path, "https://x/y") == b"<html></html>" and len(calls) == 2  # cached
        assert store.get(Path(tmp) / "z.gz", "https://x/gone") is None and store.missing
    print("ok")


if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
