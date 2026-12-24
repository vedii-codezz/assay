"""Score api/ against docs/research/valuation-hand-truth.csv. No network; needs the filing cache.

    python3 scripts/research/score_valuation.py [--original] [out.csv]

--original scores as the first run did: a flag about restricted stock or cash-only awards is not a warning.

The share price is a made-up TEST price, used only to compare enterprise values.
"""
import csv
import json
import sys
from collections import Counter

from fresh_sample import CACHE, ROOT
from api.calc import financials, multiples, price
from api.ingest.edgar import merge_pages

TEST_PRICE, AS_OF = 10, "2026-12-23"
# Varex and Valaris filed again after their documents were cached: score the filings that were read by hand.
READ_AS_OF = {1681622: "2026-11-01", 314808: "2026-11-01"}
ITEMS = {"shares": "shares_outstanding", "options": "options_outstanding", "exercise_price": "option_exercise_price",
         "unit_awards": "rsus_outstanding", "finance_leases": "finance_lease_liabilities", "preferred": "preferred_equity",
         "noncontrolling": "noncontrolling_interest", "debt": "total_debt", "cash": "cash"}
# These describe a value; they do not warn that it may be wrong.
NOT_WARNINGS = {"includes_finance_leases", "already_in_total_debt", "no_finance_leases_reported",
                "ev_item_not_reported", "no_debt_reported"}
# Became warnings after the first results were seen.
LATER_WARNINGS = {"restricted_stock_excluded", "restricted_stock_counted", "restricted_stock_unclear",
                  "cash_settled_excluded", "cash_settled_unclear"}


def run(cik):
    folder = CACHE / "companies" / str(cik)
    read = lambda name: json.loads((folder / name).read_text())

    def document(filing):
        found = next(folder.glob(f"*_{filing['accessionNumber']}.htm"), None)
        return found.read_text(errors="replace") if found else None

    day = READ_AS_OF.get(cik, AS_OF)
    return financials(cik, merge_pages(read("submissions.json"), read, day), read("facts.json"), document, "company", day)


def verdict(want, got, flags):
    if got is None:
        return "NA"  # "could not tell" is its own result, also where the true value is zero
    if abs(got - want) <= max(abs(want) * 0.0015, 0.005):  # the filings round to thousands or 0.1m
        return "correct"
    return "flagged wrong" if set(flags) - NOT_WARNINGS else "unflagged wrong"


def enterprise_value(t):
    """By hand: price x (shares + units + options by treasury stock) + debt - cash + preferred + minority + leases."""
    n = lambda key: float(t[key] or 0) if t[key] != "inside debt" else 0
    options = n("options") * max(TEST_PRICE - n("exercise_price"), 0) / TEST_PRICE
    return (TEST_PRICE * (n("shares") + n("unit_awards") + options)
            + n("debt") - n("cash") + n("preferred") + n("noncontrolling") + n("finance_leases"))


def main():
    if "--original" in sys.argv:
        sys.argv.remove("--original")
        NOT_WARNINGS.update(LATER_WARNINGS)
    else:
        NOT_WARNINGS.update({"restricted_stock_counted"})  # the filing supports the count
    rows = []
    for t in csv.DictReader(open(ROOT / "docs/research/valuation-hand-truth.csv")):
        ours = run(int(t["cik"]))
        for item, name in ITEMS.items():
            if t[item] in ("", "inside debt") and item == "exercise_price":
                continue
            want = 0 if t[item] == "inside debt" else float(t[item])  # inside debt: nothing further to add
            f = ours[name]
            rows.append((t["company"], item, t[item], f["value"], verdict(want, f["value"], f["flags"]), " ".join(f["flags"])))
        out = multiples(ours, price(TEST_PRICE, AS_OF, "TEST price, made up"))
        ev = out["enterprise_value"]
        rows.append((t["company"], "enterprise_value_at_test_price", round(enterprise_value(t)), ev["value"],
                     verdict(enterprise_value(t), ev["value"], ev["flags"]), " ".join(ev["flags"])))
    with open(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs/research/valuation-hand-results.csv", "w") as f:
        csv.writer(f, lineterminator="\n").writerows([("company", "item", "by_hand", "code", "verdict", "flags"), *rows])
    for item in [*ITEMS, "enterprise_value_at_test_price"]:
        print(f"{item:32}", dict(Counter(r[4] for r in rows if r[1] == item)))
    print("all", dict(Counter(r[4] for r in rows)))
    for r in rows:
        if r[4] != "correct":
            print(r)


if __name__ == "__main__":
    main()
