"""Score api/ on the fresh sample against sec-fresh-truth.csv. No network.

    python3 scripts/research/score_fresh.py [2] [out.csv]

Needs the cache filled by fresh_sample.py. Round 1 reads sec-fresh-*; 2 reads sec-fresh2-*.
Writes <round>-results.csv unless out.csv is given.
"""
import csv, json, sys
from collections import Counter

from fresh_sample import APPLE, AS_OF, CACHE, ROOT
from api.calc import financials
from api.ingest.edgar import merge_pages

SCORED = ["revenue", "ebitda", "net_income", "net_debt"]
NOT_WARNINGS = {"includes_finance_leases", "already_in_total_debt"}


def run(cik):
    folder = CACHE / "companies" / str(cik)
    read = lambda name: json.loads((folder / name).read_text())

    def document(filing):
        found = next(folder.glob(f"*_{filing['accessionNumber']}.htm"), None)
        return found.read_text(errors="replace") if found else None

    filings = merge_pages(read("submissions.json"), read, AS_OF)
    return financials(cik, filings, read("facts.json"), document, "company", AS_OF)


def score(name, figure, ours):
    """correct, NA, flagged wrong or unflagged wrong."""
    want, got = None if figure["usd"] == "" else float(figure["usd"]), ours["value"]
    if name == "revenue" and want == 0 and got in (None, 0):
        return "correct"
    if got is None:
        return "NA"
    # Half a unit of the last printed digit for each of the up to six numbers added.
    if want is not None and abs(got - want) <= 3 * float(figure["unit"]):
        return "correct"
    return "flagged wrong" if set(ours["flags"]) - NOT_WARNINGS else "unflagged wrong"


def main():
    research = ROOT / "docs/research"
    args = sys.argv[1:]
    second = args[:1] == ["2"]
    args = args[second:]
    prefix = "sec-fresh2" if second else "sec-fresh"
    path = research / (args[0] if args else f"{prefix}-results.csv")
    with open(research / f"{prefix}-sample.csv", newline="") as f:
        sample = [r for r in csv.DictReader(f) if r["picked"] == "yes"]
    with open(research / f"{prefix}-truth.csv", newline="") as f:
        truth = {(r["company"], r["figure"]): r for r in csv.DictReader(f)}
    out = []
    for cik, full in [(int(r["cik"]), r["name"]) for r in sample] + ([] if second else [(APPLE, "Apple Inc.")]):
        company = max((n for n, _ in truth if full.startswith(n)), key=len)  # "KeyError" here means no truth rows
        ours = run(cik)
        for (n, figure), row in truth.items():
            if n != company:
                continue
            f = ours[figure]
            out.append({"company": company, "figure": figure, "result": score(figure, row, f), "checked_usd": row["usd"],
                        "ours_usd": "" if f["value"] is None else f"{f['value']:.0f}", "flags": " ".join(f["flags"]),
                        "na_detail": f["na_detail"] or "", "period_start": f["period_start"] or "", "period_end": f["period_end"] or "",
                        "filings": " ".join(ours["filings"])})
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, out[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    for figure in SCORED:
        c = Counter(r["result"] for r in out if r["figure"] == figure and r["company"] != "Apple")
        print(f"{figure:12}", {k: c[k] for k in ("correct", "NA", "flagged wrong", "unflagged wrong")})
    right = [r for r in out if r["result"] == "correct" and r["figure"] in SCORED and r["company"] != "Apple"]
    flagged = sum(bool(set(r["flags"].split()) - NOT_WARNINGS) for r in right)
    print(f"flags on correct values: {flagged} of {len(right)}")
    for r in out:
        if r["result"] != "correct":
            print(f"{r['company'][:11]:11} {r['figure'][:14]:14} {r['result']:15} {r['checked_usd']:>13} {r['ours_usd']:>13} {r['flags']} | {r['na_detail'][:110]}")
    print("APPLE", [(r["figure"], r["result"], r["ours_usd"], r["flags"], r["period_start"], r["period_end"], r["filings"]) for r in out if r["company"] == "Apple" and r["figure"] in SCORED])
    print("warnings on correct scored:", [(r["company"], r["figure"], r["flags"]) for r in out if r["result"] == "correct" and r["figure"] in SCORED and r["flags"]])


if __name__ == "__main__":
    main()
