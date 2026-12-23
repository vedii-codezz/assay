"""Put the downloaded companies into SQLite.

    python3 -m api.load

Reads docs/research/peer-pool*.csv and the cache filled by scripts/research/peer_download.py. No network.
Safe to rerun: companies keep their ids, and screens and selections are left alone.
"""
import csv
import gzip
import json
import sys
import time
from collections import Counter

from . import db
from .research import peer_rank as R


def latest(filings):
    return max(filings, key=lambda f: (f["reportDate"], f["filingDate"]))


def save(con, companies, names, ordinary):
    """companies: dicts with cik, name, ..., text, counts and filing {accession, form, filed, period, url}."""
    for c in companies:
        fields = ("ticker", "name", "former_names", "state", "sic_code", "sic_description")
        con.execute(
            f"INSERT INTO companies (cik, {', '.join(fields)}) VALUES ({', '.join('?' * (len(fields) + 1))}) "
            f"ON CONFLICT (cik) DO UPDATE SET {', '.join(f'{f} = excluded.{f}' for f in fields)}",
            [c["cik"], *(c[f] for f in fields)])
        company_id = con.execute("SELECT id FROM companies WHERE cik = ?", [c["cik"]]).fetchone()[0]
        f = c["filing"]
        con.execute(
            "INSERT INTO filings (company_id, accession_number, form, filed_date, period_end, document_url) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (company_id, accession_number) DO NOTHING",
            [company_id, f["accession"], f["form"], f["filed"], f["period"], f["url"]])
        filing_id = con.execute("SELECT id FROM filings WHERE company_id = ? AND accession_number = ?",
                                [company_id, f["accession"]]).fetchone()[0]
        con.execute("UPDATE companies SET description_text = ?, description_filing_id = ?, word_counts = ? WHERE id = ?",
                    [c["text"], filing_id, json.dumps(c["counts"]), company_id])
    # "loaded" tells a running server to read the companies again
    for key, value in (("names", names), ("ordinary", sorted(ordinary)), ("loaded", time.time_ns())):
        con.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", [key, json.dumps(value)])
    con.commit()


def downloaded():
    pool = R.pool()
    with_10k = {cik: c for cik, c in pool.items() if c["filings"]}  # foreign listed peers file none
    if not all(R.document(cik, latest(c["filings"])).exists() for cik, c in with_10k.items()):
        sys.exit(f"No downloaded 10-Ks in {R.CACHE}. Run scripts/research/peer_download.py first.")
    if not R.texts_folder().exists():
        print("Extracting Item 1 from every 10-K (a few minutes)…")
        R.extract()
    print("Reading descriptions…")
    raw, names, ordinary = R.corpus(pool)  # all filings, as in the test
    with open(R.OUT / "peer-pool-filings.csv", newline="") as f:
        documents = {r["accession"]: r for r in csv.DictReader(f)}
    companies = []
    for cik, c in with_10k.items():
        info = json.loads(gzip.decompress((R.CACHE / "companies" / str(cik) / "list.json.gz").read_bytes()))
        filing = documents[latest(c["filings"])["accessionNumber"]]
        acc = filing["accession"]
        address = (info.get("addresses") or {}).get("business") or {}
        # US states keep their code; elsewhere SEC's code ("A6") means nothing to a reader, so keep the name
        us = address.get("stateOrCountryDescription") == address.get("stateOrCountry")
        state = address.get("stateOrCountry" if us else "stateOrCountryDescription")
        companies.append({
            "cik": str(cik), "name": c["name"], "former_names": "; ".join(c["names"][1:]),
            "ticker": (info.get("tickers") or [None])[0],
            "state": state or None,
            "sic_code": c["sic"] or None, "sic_description": info.get("sicDescription") or None,
            "text": raw[acc], "counts": Counter(R.words(raw[acc], names, ordinary)),
            "filing": {"accession": acc, "form": filing["form"], "filed": filing["filed"], "period": filing["report_date"],
                       "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{filing['document']}"},
        })
    return companies, names, ordinary


def main():
    companies, names, ordinary = downloaded()
    con = db.connect()
    save(con, companies, names, ordinary)
    print(f"{len(companies)} companies in {db.path()}; {sum(not c['text'] for c in companies)} without a readable Item 1")


if __name__ == "__main__":
    main()
