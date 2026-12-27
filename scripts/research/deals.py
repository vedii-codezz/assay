"""Build docs/research/deals.csv and deal-filings.csv from the cached proxies. No network.

    python3 scripts/research/deals.py

A date or buyer is written only if its passage is in the proxy and contains it.
"""
import csv, html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "docs/research"
CACHE = Path.home() / ".cache/assay-sec"
SOURCE_COLUMNS = ("fy_source", "ytd_source", "prior_source")

# accession: target, buyer, date, (start, end) of the passage with the date, (start, end) for the buyer if not in it,
# a reason the figures are not used (the research counts private targets as missing), and what to read with care.
DEALS = {
    "0001140361-24-041589": ("Iteris", "Almaviva", "2024-08-09", ("Prior to the opening of trading in Iteris", "on August 8, 2024"),
                             ("Agreement and Plan of Merger, dated August 8, 2024", "Almaviva S"), "", ""),
    "0001193125-25-276008": ("Merus", "Genmab", "2025-09-29", ("Prior to the opening of trading on September 29, 2025", "Transaction Agreement"),
                             None, "", "Marketable securities are not deducted from net debt."),
    "0001193125-24-283241": ("Spirit AeroSystems", "Boeing", "2024-07-01", ("The Boeing Transaction and the Airbus Transaction were announced", "New York and Europe"),
                             None, "", "Customer financing of $649.4M is not counted as debt."),
    "0001628280-25-051261": ("Vital Energy", "Crescent", "2025-08-25", ("On the morning of August 25, 2025", "announcing the Mergers"),
                             ("Agreement and Plan of Merger, dated August 24, 2025", "by and among Crescent"), "", "Stock deal: valued at announcement."),
    "0001193125-26-163940": ("Talkspace", "Universal Health Services", "2026-03-09", ("On March 9, 2026, the Company and UHS", "announcing the execution of the merger agreement"),
                             ("Agreement and Plan of Merger, dated as of March 9, 2026", "Universal Health Services"), "",
                             "Marketable securities are not deducted from net debt."),
    "0001104659-26-109351": ("Varex Imaging", "Teledyne", "2026-08-10", ("On the morning of August 10, 2026", "execution of the Merger Agreement"),
                             None, "", ""),
    "0001193125-24-029921": ("Alteryx", "Clearlake and Insight", "2023-12-18", ("Still later on December 18, 2023, before the opening", "announced the merger"),
                             None, "", "Marketable securities are not deducted from net debt."),
    "0001140361-24-007434": ("ElectraMeccanica", "Xos", "2024-01-11", ("On January 11, 2024, ElectraMeccanica and Xos announced", "Arrangement Agreement"),
                             None, "", "The share exchange ratio is set at closing, so there is no equity value."),
    "0001140361-26-039488": ("Valaris", "Transocean", "2026-02-09", ("On February 9, 2026, prior to the opening", "Business Combination Agreement"),
                             None, "", "Stock deal: valued at signing. Restricted stock units are not added to the share count."),
    "0001140361-25-007220": ("MoneyLion", "Gen Digital", "2024-12-10", ("On the morning of December 10, 2024", "announcing the entry into the merger agreement"),
                             None, "", "Warrants are not added to the share count. The contingent value right is excluded."),
    "0001193125-24-157836": ("McGrath RentCorp", "WillScot Mobile Mini", "2024-01-29", ("McGrath and WillScot Mobile Mini issued a joint press release", "January 29, 2024"),
                             None, "", "Cash and stock deal: valued at announcement."),
    "0001140361-24-012403": ("Kaman", "Arcline", "2024-01-19", ("On the morning of January 19, 2024", "by Arcline"), None, "", ""),
    "0001104659-25-098728": ("TEGNA", "Nexstar", "2025-08-19", ("Before the opening of financial markets in New York on August 19, 2025", "announcing the transaction"),
                             None, "", ""),
    "0001140361-25-023651": ("SunLink Health Systems", "Regional Health Properties", "2025-01-06",
                             ("On January 6, 2025, the Company and SunLink", "dated as of January 3, 2025"),
                             ("On April 15, 2025, the Company and Regional", "plan of merger"), "",
                             "Terms amended and announced again on 15 April 2025. Net income comes from discontinued operations. "
                             "Value is the unrisked one at 20 June 2025."),
    "0001104659-24-100688": ("Sharecare", "Altaris", "2024-06-21", ("Before the opening of the market on June 21, 2024", "announcing the transaction"),
                             ("Parent and Merger Sub are affiliates of Altaris", "healthcare investment firm"), "", ""),
    "0001140361-25-031532": ("Superior Industries", "SUP Parent Holdings (term loan lenders)", "2025-07-08",
                             ("In the morning of July 8, 2025", "Merger Agreement and related agreements"),
                             ("Parent is an affiliate of the lenders", "Term Loan Credit Agreement"), "",
                             "Share awards were not read, so dilution is not added."),
    "0001140361-26-047703": ("RXO", "C.H. Robinson", "2026-10-05", ("On October 5, 2026, RXO and C.H. Robinson", "announcing the transaction"),
                             None, "", "Cash and stock deal: valued at announcement."),
    "0001213900-24-092761": ("Tall Oak Midstream", "Summit Midstream", "2024-10-01", ("which the Company announced on October 1, 2024", "October 1, 2024"),
                             ("Summit Midstream Partners, LP, a Delaware limited partnership", "Tall Oak Midstream Holdings"),
                             "private target; its stated $425.0M price includes repaying its debt, which the research rule would count twice",
                             "A contribution of Tall Oak to the buyer's group, announced in the buyer's proxy."),
    "0001628280-24-014367": ("Sporting Products (Vista Outdoor)", "CSG", "2023-10-16", ("On the morning of October 16, 2023", "entry into the transaction documents"),
                             ("On October 4, 2023, following discussions", "$1.9 billion"), "",
                             "A segment sale. The proxy states a $1,910M cash-free, debt-free price, before adjustments; "
                             "the recorded rule does not use it, as there is no equity value."),
    "0001641172-25-022816": ("SKNY", "MIRA", "2025-03-19", ("the trading day immediately prior to the public announcement of the Merger", "March 19, 2025"),
                             ("Agreement and Plan of Merger and Reorganization, dated June 16, 2025", "merge with and into SKNY"), "",
                             "Private target with no revenue. Announced before the agreement was signed on 16 June 2025."),
}
# Deals called off, from the filings: date, the 8-K that reports it (item 1.02), and a later 10-K with the sentence.
CALLED_OFF = {
    "0001193125-24-157836": ("2024-09-17", "0001193125-24-221095", "companies/752714/10K_2025-12-31_0001193125-26-071463.htm",
                             "0001193125-26-071463", ("On September 17, 2024, the Company and WillScot Mobile Mini mutually agreed",
                                                      "received on September 20, 2024.")),
}
# Named by the user: EV/EBITDA that widens the range although EBITDA is above the near-zero line (RXO, below it, is flagged by rule).
STRETCHES = {"0001140361-24-041589", "0001193125-26-163940"}  # Iteris, Talkspace
# how each buyer must appear in its passage, where the name shown is not a plain substring
PROOF = {"Clearlake and Insight": "Clearlake and Insight", "SUP Parent Holdings (term loan lenders)": "affiliate of the lenders",
         "Summit Midstream": "Summit Midstream Partners", "MIRA": "MIRA", "WillScot Mobile Mini": "WillScot Mobile Mini"}


def text(accession, name=None):
    raw = (CACHE / (name or f"filings/{accession}.txt")).read_text("utf-8", "replace")
    body = re.search(r"<TEXT>(.*?)</TEXT>", raw, re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body.group(1) if body else raw)))


def passage(body, anchors, must):
    start, end = anchors
    for found in re.finditer(re.escape(start), body):
        stop = body.find(end, found.start())
        if 0 <= stop - found.start() < 700:
            out = body[found.start():stop + len(end)]
            if must in out:
                return out
    raise SystemExit(f"passage not found: {start!r} … {end!r} with {must!r}")


def filing(accession, cik):
    """Form, filed date and link, from SEC's filing list on disk (the manifest for proxies not in it)."""
    for path in sorted((CACHE / "companies" / str(cik)).glob("*.json")):
        data = json.loads(path.read_text())
        recent = data.get("filings", {}).get("recent", data)
        if accession in recent.get("accessionNumber", []):
            i = recent["accessionNumber"].index(accession)
            base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/"
            form = recent["form"][i]
            period = recent["reportDate"][i] if form in ("10-K", "10-Q") else ""
            return form, recent["filingDate"][i], base + (recent["primaryDocument"][i] or f"{accession}-index.htm"), period
    return None


def main():
    with open(CACHE / "manifest.csv", newline="") as f:
        manifest = {r["accession"]: r for r in csv.DictReader(f)}
    with open(RESEARCH / "sec-gap-inputs.csv", newline="") as f:
        inputs = list(csv.DictReader(f))
    deals, filings = [], {}
    for accession, (target, buyer, announced, when, who, not_used, note) in DEALS.items():
        cik = int(manifest[accession]["cik"])
        body = text(accession)
        day = f"{announced[8:].lstrip('0')}, {announced[:4]}"
        dated = passage(body, when, day)
        proof = PROOF.get(buyer, buyer)
        named = passage(body, who, proof) if who else dated
        assert proof in named, (target, proof)
        proxy = filing(accession, cik) or ("DEFM14A", manifest[accession]["date"],
                                            f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index.htm", "")
        filings[accession] = (cik, *proxy)
        for r in inputs:
            if r["accession"] != accession:
                continue
            for source in (r[c] for c in SOURCE_COLUMNS):
                if source and source not in filings:
                    found = filing(source, cik)
                    assert found, f"{target}: no filing list entry for {source}"
                    filings[source] = (cik, *found)
        off = dict.fromkeys(("called_off", "called_off_url", "called_off_passage", "called_off_passage_url"), "")
        if accession in CALLED_OFF:
            when_off, report, later, later_accession, anchors = CALLED_OFF[accession]
            for cited in (report, later_accession):  # both are cited, so both go in deal-filings.csv
                filings[cited] = (cik, *filing(cited, cik))
            off["called_off_url"], off["called_off_passage_url"] = filings[report][3], filings[later_accession][3]
            off["called_off"] = when_off
            off["called_off_passage"] = passage(text(later_accession, later), anchors, "terminate the Merger Agreement")
        deals.append({"accession": accession, "target": target, "buyer": buyer, "announced": announced,
                      "date_passage": dated, "buyer_passage": named, "not_used": not_used, "note": note, **off,
                      "stretches_range": "yes" if accession in STRETCHES else ""})
    for name, rows in (("deals.csv", deals), ("deal-filings.csv", [
            dict(zip(("accession", "cik", "form", "filed_date", "document_url", "period_end"), (a, *v))) for a, v in filings.items()])):
        with open(RESEARCH / name, "w", newline="") as f:
            writer = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(f"{len(deals)} deals, {len(filings)} filings")


if __name__ == "__main__":
    main()
