"""Download SEC data for the 20 operating-company targets in the merger proxy sample.

    SEC_USER_AGENT="Your Name you@example.com" python3 scripts/research/sec_gap.py

For each target: company facts, the filing list, the last 10-K filed before the proxy and the
10-Qs filed after it. Safe to rerun: cached files are not downloaded again. `--self-test` needs no network.
"""
import csv, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path

from sample_proxies import CACHE, fetch

ROOT = Path(__file__).resolve().parents[2]
DATA = CACHE / "companies"
# The target is not the filer and files nothing with the SEC.
NO_FILINGS = {"0001213900-24-092761": "Tall Oak Midstream is private", "0001641172-25-022816": "SKNY is private"}


def targets():
    with open(CACHE / "manifest.csv", newline="") as f:
        manifest = {r["accession"]: r for r in csv.DictReader(f)}
    with open(ROOT / "docs" / "research" / "merger-proxy-checks.csv", newline="") as f:
        return [manifest[r["accession"]] for r in csv.DictReader(f) if r["hand_deal_type"] == "op"]


def reports(recent, before):
    """The last 10-K filed before the proxy, and every 10-Q filed after it and before the proxy."""
    keys = ("form", "filingDate", "accessionNumber", "primaryDocument", "reportDate")
    rows = [dict(zip(keys, v)) for v in zip(*(recent[k] for k in keys))]
    rows = sorted((r for r in rows if r["filingDate"] < before), key=lambda r: r["filingDate"])
    annual = [r for r in rows if r["form"] == "10-K"]
    if not annual:
        return []
    k = annual[-1]
    return [k] + [r for r in rows if r["form"] == "10-Q" and r["reportDate"] > k["reportDate"]]


def get(url, dest, agent, missing):
    """fetch(), but a 404 is noted and the run goes on. 403 and 429 still stop it."""
    if not dest.exists():
        try:
            time.sleep(0.2)
            urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent}, method="HEAD"), timeout=60).close()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                missing.append(url)
                return None
    return fetch(url, dest, agent)


def filing_list(subs, folder, agent, before, missing):
    """The recent filings, plus older pages only if no 10-K is among the recent ones."""
    recent = subs["filings"]["recent"]
    if reports(recent, before):
        return recent
    for page in subs["filings"].get("files", []):
        got = get(f"https://data.sec.gov/submissions/{page['name']}", folder / page["name"], agent, missing)
        if got:
            older = json.loads(got.read_text())
            recent = {k: recent[k] + older[k] for k in recent}
    return recent


def main():
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if "@" not in agent:
        sys.exit('Set SEC_USER_AGENT to a name and contact email, e.g. "Your Name you@example.com".')
    missing = []
    for t in targets():
        if t["accession"] in NO_FILINGS:
            continue
        cik = int(t["cik"])
        folder = DATA / str(cik)
        folder.mkdir(parents=True, exist_ok=True)
        subs = get(f"https://data.sec.gov/submissions/CIK{cik:010}.json", folder / "submissions.json", agent, missing)
        get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json", folder / "facts.json", agent, missing)
        if not subs:
            continue
        found = reports(filing_list(json.loads(subs.read_text()), folder, agent, t["date"], missing), t["date"])
        for r in found:
            acc = r["accessionNumber"]
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{r['primaryDocument']}"
            get(url, folder / f"{r['form'].replace('-', '')}_{r['reportDate']}_{acc}.htm", agent, missing)
        print(f"{t['company']}: {', '.join(r['form'] + ' ' + r['reportDate'] for r in found) or 'NO 10-K FOUND'}", flush=True)
    print(f"Done. Cache: {DATA}")
    print("Not found (404):", *missing or ["none"], sep="\n  ")


def self_test():
    recent = {
        "form": ["10-Q", "10-K", "10-Q", "10-Q", "10-K"],
        "filingDate": ["2025-08-01", "2025-02-01", "2024-11-01", "2025-05-01", "2024-02-01"],
        "accessionNumber": list("abcde"),
        "primaryDocument": list("abcde"),
        "reportDate": ["2025-06-30", "2024-12-31", "2024-09-30", "2025-03-31", "2023-12-31"],
    }
    assert [r["accessionNumber"] for r in reports(recent, "2025-06-01")] == ["b", "d"]
    assert reports(recent, "2024-01-01") == []
    print("ok")


if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
