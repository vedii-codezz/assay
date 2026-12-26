"""Put the downloaded companies into SQLite.

    python3 -m api.load

Reads docs/research/peer-pool*.csv and the cache filled by scripts/research/peer_download.py. No network.
Safe to rerun: companies keep their ids, and screens and selections are left alone.
"""
import csv
import gzip
import html
import json
import re
import sys
import time
from collections import Counter

from . import db
from .research import peer_rank as R


COMMON_STOCK = re.compile(r"(?i)common (stock|share|unit)|ordinary share|capital stock|limited partner")
NOT_COMMON_STOCK = re.compile(r"(?i)consisting of|^\W*(redeemable )?(warrant|right)|warrants? to|preferred (stock|unit)|depositary|notes? due")


def cover_ticker(document):
    """The common stock's trading symbol from the 10-K cover page, or None if it is not clear."""
    facts = {}
    for name, context, value in (
            (m.group(2), m.group(1), m.group(3)) for m in re.finditer(
                r'(?s)<ix:nonNumeric\b(?=[^>]*?\bcontextRef="([^"]+)")(?=[^>]*?\bname="dei:'
                r'(EntityCentralIndexKey|Security12bTitle|TradingSymbol)")[^>]*>(.*?)</ix:nonNumeric>', document)):
        text = " ".join(re.sub(r"<[^>]+>", "", value).replace("&#160;", " ").split())
        facts.setdefault(name, {}).setdefault(context, text)
    if len(set(facts.get("EntityCentralIndexKey", {}).values())) > 1:
        return None  # a combined filing: the symbols may be another registrant's
    titles = facts.get("Security12bTitle", {})
    symbols = {context: s for context, s in facts.get("TradingSymbol", {}).items()
               if re.fullmatch(r"[A-Za-z][A-Za-z0-9.\- ]{0,6}", s) and s.upper() not in ("NONE", "NA")}
    common = {s for context, s in symbols.items()
              if COMMON_STOCK.search(titles.get(context, "")) and not NOT_COMMON_STOCK.search(titles[context])}
    if not common and len(set(symbols.values())) == 1 and not any(titles.get(c) for c in symbols):
        common = set(symbols.values())
    return common.pop() if len(common) == 1 else None


def symbol_key(symbol):
    return symbol.upper().replace(".", "-").replace(" ", "-")


def settle_tickers(companies, listed):
    """Set "ticker", "cover_ticker" and "unlisted" (the symbol is not in the downloaded list). listed: {symbol: cik} from SEC's company_tickers.json, if downloaded.

    A cover symbol becomes the ticker only when that list gives it to the same company. It is dropped
    when the list, another company's SEC ticker or a newer cover page gives it to someone else.
    """
    listed = {symbol_key(s): cik for s, cik in listed.items()}
    owner = {symbol_key(c["ticker"]): c["cik"] for c in companies if c["ticker"]}
    owner.update(listed)
    covers = {}
    for c in sorted(companies, key=lambda c: c["filing"]["filed"]):
        if not c["ticker"] and c["cover"]:
            covers[symbol_key(c["cover"])] = c["cik"]  # the newest wins
    for c in companies:
        symbol, c["cover_ticker"] = c.pop("cover"), None
        if c.get("successor"):  # proven by the successor's own filing
            c["ticker"], c["unlisted"] = c["successor"]["ticker"], False
            continue
        if symbol and not c["ticker"]:
            key = symbol_key(symbol)
            if listed.get(key) == c["cik"]:
                c["ticker"] = symbol
            elif owner.get(key, c["cik"]) == c["cik"] and covers[key] == c["cik"]:
                c["cover_ticker"] = symbol
        shown = c["ticker"] or c["cover_ticker"]
        c["unlisted"] = bool(listed and shown and symbol_key(shown) not in listed)


def successor(submission, passages, old_name, listed):
    """The company that replaced old_name, as an 8-K12B says it, or None if that is not proven.

    Every passage must be in the filing, together they must name old_name, and SEC's ticker list
    must give the filing's cover symbol to the company that filed it. An untagged cover page (Exxon's)
    must show a symbol the list gives that company.
    """
    def head(key):
        found = re.search(rf"{key}:\s*(.+)", submission)
        return found.group(1).strip() if found else ""

    main = re.search(r"(?s)<FILENAME>(\S+).*?<TEXT>(.*?)</TEXT>", submission)
    if head("CONFORMED SUBMISSION TYPE") != "8-K12B" or not main or not passages:
        return None
    squash = lambda text: re.sub(r"[^a-z0-9]", "", text.lower())
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", main.group(2))).split())
    if not all(" ".join(p.split()) in text for p in passages) or squash(old_name) not in squash(" ".join(passages)):
        return None
    cik, tagged = str(int(head("CENTRAL INDEX KEY") or 0)), cover_ticker(main.group(2))
    symbol = next((s for s, c in listed.items() if c == cik and (
        symbol_key(s) == symbol_key(tagged) if tagged else re.search(rf"\b{re.escape(s)}\b", text))), None)
    if not symbol:
        return None
    accession, filed = head("ACCESSION NUMBER"), head("FILED AS OF DATE")
    return {"ticker": symbol, "name": head("COMPANY CONFORMED NAME"), "filed_date": f"{filed[:4]}-{filed[4:6]}-{filed[6:]}",
            "accession_number": accession, "passage": " … ".join(passages),
            "document_url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{main.group(1)}"}


def successors(names, listed):
    """{old CIK: link} from docs/research/successors.csv, for the filings that are downloaded."""
    with open(R.OUT / "successors.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    out = {}
    for row in rows:
        path = R.CACHE / "successors" / f"{row['accession']}.txt"
        link = path.exists() and row["old_cik"] in names and successor(
            path.read_text(errors="replace"), row["passages"].split(" || "), names[row["old_cik"]], listed)
        if link:
            out[row["old_cik"]] = link
        else:
            print(f"No successor link for CIK {row['old_cik']}: filing missing or not proven")
    return out


def listed_tickers():
    """SEC's current ticker list, {} until someone downloads it (docs/API.md)."""
    path = R.CACHE / "company_tickers.json"
    if not path.exists():
        return {}
    return {row["ticker"]: str(row["cik_str"]) for row in json.loads(path.read_text()).values()}


def proper_nouns(texts):
    """Names, brands and places: hardly ever lowercase, not an acronym, and in few filings."""
    seen, lower, acronym, filings = Counter(), Counter(), Counter(), Counter()
    for text in texts:
        words = [w for w in R.tokens(text) if w.isalpha() and len(w) > 2]
        for w in words:
            seen[w.lower()] += 1
            lower[w.lower()] += w.islower()
            acronym[w.lower()] += w.isupper()
        filings.update({w.lower() for w in words})
    few = max(3, len(texts) // 20)
    return {w for w, n in seen.items() if lower[w] < 0.2 * n and acronym[w] < 0.5 * n and filings[w] <= few}


def latest(filings):
    return max(filings, key=lambda f: (f["reportDate"], f["filingDate"]))


def save(con, companies, names, ordinary):
    """companies: dicts with cik, name, ..., text, counts and filing {accession, form, filed, period, url}."""
    for c in companies:
        fields = ("ticker", "cover_ticker", "unlisted", "successor", "name", "former_names", "state", "sic_code", "sic_description")
        con.execute(
            f"INSERT INTO companies (cik, {', '.join(fields)}) VALUES ({', '.join('?' * (len(fields) + 1))}) "
            f"ON CONFLICT (cik) DO UPDATE SET {', '.join(f'{f} = excluded.{f}' for f in fields)}",
            [c["cik"], *(json.dumps(c[f]) if f == "successor" and c.get(f) else c.get(f) for f in fields)])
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
    proper = sorted(proper_nouns([c["text"] for c in companies]))
    for key, value in (("names", names), ("ordinary", sorted(ordinary)), ("proper", proper), ("loaded", time.time_ns())):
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
        newest = latest(c["filings"])
        filing = documents[newest["accessionNumber"]]
        acc = filing["accession"]
        address = (info.get("addresses") or {}).get("business") or {}
        # US states keep their code; elsewhere SEC's code ("A6") means nothing to a reader, so keep the name
        us = address.get("stateOrCountryDescription") == address.get("stateOrCountry")
        state = address.get("stateOrCountry" if us else "stateOrCountryDescription")
        companies.append({
            "cik": str(cik), "name": c["name"], "former_names": "; ".join(c["names"][1:]),
            "ticker": (info.get("tickers") or [None])[0],
            # SEC's company file lists none for some listed companies (Sysco); the 10-K's cover page does
            "cover": None if info.get("tickers") else cover_ticker(gzip.decompress(R.document(cik, newest).read_bytes()).decode("utf-8", "replace")),
            "state": state or None,
            "sic_code": c["sic"] or None, "sic_description": info.get("sicDescription") or None,
            "text": raw[acc], "counts": Counter(R.words(raw[acc], names, ordinary)),
            "filing": {"accession": acc, "form": filing["form"], "filed": filing["filed"], "period": filing["report_date"],
                       "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{filing['document']}"},
        })
    listed = listed_tickers()
    links = successors({c["cik"]: c["name"] for c in companies}, listed)
    for c in companies:
        c["successor"] = links.get(c["cik"])
    settle_tickers(companies, listed)
    return companies, names, ordinary


def main():
    companies, names, ordinary = downloaded()
    con = db.connect()
    save(con, companies, names, ordinary)
    print(f"{len(companies)} companies in {db.path()}; {sum(not c['text'] for c in companies)} without a readable Item 1")


if __name__ == "__main__":
    main()
