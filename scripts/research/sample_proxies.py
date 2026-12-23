"""Pick 100 DEFM14A filings from SEC EDGAR with a fixed seed and cache them outside git.

    SEC_USER_AGENT="Your Name you@example.com" python3 scripts/research/sample_proxies.py

Safe to rerun: cached files are not downloaded again. `--self-test` needs no network.
"""
import csv, os, random, re, sys, time, urllib.error, urllib.request
from pathlib import Path

START, END = "2023-12-22", "2026-12-21"
QUARTERS = [f"{y}/QTR{q}" for y in range(2023, 2027) for q in range(1, 5) if (y, q) >= (2023, 4)]
SEED, SIZE = 20261222, 100
CACHE = Path(os.environ.get("ASSAY_SEC_CACHE", Path.home() / ".cache" / "assay-sec"))
BASE = "https://www.sec.gov/Archives/"
ROW = re.compile(r"^DEFM14A +(.*?) +(\d+) +(\d{4}-\d{2}-\d{2}) +(edgar/\S+\.txt)\s*$")


def parse_index(text):
    rows = []
    for line in text.splitlines():
        m = ROW.match(line)
        if m:
            name, cik, date, path = m.groups()
            rows.append({"company": name, "cik": cik, "date": date, "path": path,
                         "accession": path.rsplit("/", 1)[1][:-4]})
    return rows


def one_per_deal(rows):
    """One filing per deal: drop repeat listings, then later filings that share a company."""
    filings = {}
    for r in sorted(rows, key=lambda r: (r["date"], r["accession"], int(r["cik"]))):
        f = filings.setdefault(r["accession"], {**r, "ciks": set()})
        f["ciks"].add(r["cik"])
    seen, kept, skipped = set(), [], []
    for f in filings.values():
        (skipped if f["ciks"] & seen else kept).append(f)
        seen |= f["ciks"]
    return kept, skipped


def pick(kept, size=SIZE, seed=SEED):
    pool = sorted(kept, key=lambda f: f["accession"])
    random.Random(seed).shuffle(pool)
    return pool[:size]


def fetch(url, dest, agent):
    if dest.exists():
        return dest
    for attempt in range(4):
        time.sleep(0.2)  # 5 requests a second at most; the SEC limit is 10
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent}), timeout=60) as r:
                data = r.read()
            break
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429, 503) or attempt == 3:
                sys.exit(f"HTTP {e.code} for {url}. Wait ten minutes and rerun.")
            time.sleep(10 * (attempt + 1))
    part = dest.with_suffix(".part")
    part.write_bytes(data)
    part.rename(dest)
    return dest


def main():
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if "@" not in agent:
        sys.exit('Set SEC_USER_AGENT to a name and contact email, e.g. "Your Name you@example.com".')
    (CACHE / "filings").mkdir(parents=True, exist_ok=True)
    rows = []
    for q in QUARTERS:
        idx = fetch(f"{BASE}edgar/full-index/{q}/form.idx", CACHE / f"{q.replace('/', '-')}.idx", agent)
        rows += parse_index(idx.read_text("latin-1"))
    rows = [r for r in rows if START <= r["date"] <= END]
    kept, skipped = one_per_deal(rows)
    sample = pick(kept)
    print(f"{len(rows)} DEFM14A rows, {len(kept)} distinct deals, {len(skipped)} repeats skipped; sampling {len(sample)}")
    with open(CACHE / "manifest.csv", "w", newline="") as out:
        w = csv.DictWriter(out, ["company", "cik", "date", "accession", "path"], extrasaction="ignore")
        w.writeheader()
        w.writerows(sample)
    for i, f in enumerate(sample, 1):
        fetch(BASE + f["path"], CACHE / "filings" / f"{f['accession']}.txt", agent)
        print(f"{i}/{len(sample)} {f['accession']}")
    print(f"Done. Cache: {CACHE}")


def self_test():
    idx = "\n".join([
        "DEFM14A     Alpha Corp                      111         2024-01-05  edgar/data/111/0000000001-24-000001.txt",
        "DEFM14A     Alpha Holdings                  222         2024-01-05  edgar/data/222/0000000001-24-000001.txt",
        "DEFM14A     Alpha Corp                      111         2024-03-05  edgar/data/111/0000000001-24-000002.txt",
        "DEFM14A     Beta, Inc. /DE/ 2               333         2024-02-01  edgar/data/333/0000000001-24-000003.txt",
        "DEFM14C     Gamma                           444         2024-02-01  edgar/data/444/0000000001-24-000004.txt",
    ])
    rows = parse_index(idx)
    assert len(rows) == 4 and rows[3]["company"] == "Beta, Inc. /DE/ 2"
    kept, skipped = one_per_deal(rows)
    assert [f["accession"][-1] for f in kept] == ["1", "3"] and len(skipped) == 1
    assert pick(kept, 2) == pick(list(reversed(kept)), 2)
    print("ok")


if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
