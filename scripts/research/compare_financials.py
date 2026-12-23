"""Compare api/calc.py with the hand-checked figures for the 18 public targets. No network.

    python3 scripts/research/compare_financials.py [out.csv]

Reads the cache filled by sec_gap.py and docs/research/sec-gap-inputs.csv. Changes neither.
"""
import csv, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from api.calc import financials
from api.ingest.edgar import merge_pages
from gap import PRIVATE, load, value
from sample_proxies import CACHE

SEGMENT = "0001628280-24-014367"  # Sporting Products is part of Vista; its CIK returns the parent
FIGURES = ["revenue", "ebitda", "net_income", "net_debt"]
PARTS = {"revenue": ["revenue"], "operating_income": ["operating_income"], "depreciation_amortization": ["da"],
         "ebitda": ["operating_income", "da"], "net_income": ["net_income"], "total_debt": ["debt"], "cash": ["cash"],
         "net_debt": ["debt", "cash"]}


def tolerance(row):
    """Half a unit of the last digit printed, for every number in the row."""
    cells = [n for c in ("fy", "ytd", "prior_ytd") for n in re.findall(r"[\d,.]+", row[c])]
    return sum(0.5 * 10 ** -(len(n.split(".")[1]) if "." in n else 0) for n in cells) * float(row["scale"])


def checked(rows, name):
    """(value or None, tolerance, accession numbers)."""
    parts = [rows.get(p) for p in PARTS[name]]
    if any(p is None or value(p) is None for p in parts):
        return None, 0, set()
    signs = [1, -1] if name == "net_debt" else [1] * len(parts)
    sources = {p[c] for p in parts for c in ("fy_source", "ytd_source", "prior_source") if p[c]}
    return sum(s * value(p) for s, p in zip(signs, parts)), sum(map(tolerance, parts)), sources


def used(figure):
    """Accession numbers cited by a figure, following calculated inputs."""
    out = set()
    for i in figure["inputs"]:
        out |= used(i["from"]) if "from" in i else {i["citation"]["accession_number"]}
    return out


def compare():
    with open(CACHE / "manifest.csv", newline="") as f:
        manifest = {r["accession"]: r for r in csv.DictReader(f)}
    inputs = {}
    for r in load():
        inputs.setdefault((r["accession"], r["company"]), {})[r["item"]] = r
    out = []
    for (acc, company), rows in inputs.items():
        if acc in PRIVATE:
            continue
        proxy = manifest[acc]
        cik = int(proxy["cik"])
        folder = CACHE / "companies" / str(cik)
        read = lambda name: json.loads((folder / name).read_text())
        filings = merge_pages(read("submissions.json"), read, proxy["date"])
        def document(filing):
            found = next(folder.glob(f"*_{filing['accessionNumber']}.htm"), None)
            return found.read_text(errors="replace") if found else None

        scope = "part" if acc == SEGMENT else "company"
        ours = financials(cik, filings, read("facts.json"), document, scope, proxy["date"])
        for name in PARTS:
            want, tol, sources = checked(rows, name)
            f = ours[name]
            got = f["value"]
            if acc == SEGMENT:
                result = "segment"  # not a company figure; reported apart
            elif want is None and got is None:
                result = "both missing"
            elif want is None or got is None or abs(got - want) > tol:
                result = "mismatch"
            else:
                result = "match"
            out.append({"accession": acc, "company": company, "figure": name, "result": result,
                        "checked_usd": "" if want is None else f"{want:.0f}", "ours_usd": "" if got is None else f"{got:.0f}",
                        "na_reason": f["na_reason"] or "", "na_detail": f["na_detail"] or "", "flags": " ".join(f["flags"]), "formula": f["formula"] or "",
                        "checked_filings": " ".join(sorted(sources)), "our_filings": " ".join(sorted(used(f)))})
    return out


def main():
    out = compare()
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/research/sec-financials-comparison.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, out[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    n = len({r["accession"] for r in out} - {SEGMENT})
    for name in PARTS:
        c = Counter(r["result"] for r in out if r["figure"] == name)
        bad = [r for r in out if r["figure"] == name and r["result"] not in ("match", "both missing", "segment")]
        na = sum(not r["ours_usd"] for r in bad)
        c["match"] += 0
        print(f"{'*' if name in FIGURES else ' '} {name:26} match {c['match']:2}/{n}  NA {na:2}  wrong value {len(bad) - na:2}")
    parent = [r for r in out if r["result"] == "segment" and r["ours_usd"]]
    print(f"segment deal: {len(parent)} figures taken from the parent (must be 0)")
    other = [r for r in out if r["result"] == "match" and r["our_filings"] != r["checked_filings"]]
    print(f"equal values citing different filings: {len(other)}", *[f"  {r['company']} {r['figure']}" for r in other], sep="\n")


main()
