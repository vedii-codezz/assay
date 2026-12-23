"""Score the SEC gap test from docs/research/sec-gap-inputs.csv.

python3 scripts/research/gap.py              LTM, multiples and coverage
python3 scripts/research/gap.py --verify     every number appears in the cached filing it cites
python3 scripts/research/gap.py --self-test
"""
import csv, html, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "docs/research"
CACHE = Path.home() / ".cache/assay-sec"
MULTIPLES = {"ev_revenue": "revenue", "ev_ebitda": "ebitda", "pe": "net_income"}
TARGET = {"ev_revenue": 0.7, "ev_ebitda": 0.6}


def total(cell):
    """'1,200+35-2' -> 1233.0; blank -> None."""
    parts = re.findall(r"[+-]?[\d,.]+", cell)
    return sum(float(p.replace(",", "")) for p in parts) if parts else None


def value(r):
    """LTM (FY + current YTD - prior YTD) or the single value, in USD."""
    fy, ytd, py = (total(r[k]) for k in ("fy", "ytd", "prior_ytd"))
    if fy is None:
        return None
    if (ytd is None) != (py is None):
        sys.exit(f"{r['company']} {r['item']}: one interim period without the other")
    return (fy + (ytd or 0) - (py or 0)) * float(r["scale"])


def score(v):
    """v: item -> USD (or per-share price, share count), missing items absent."""
    equity = v.get("equity_value")
    if equity is None and "price" in v and "shares" in v:
        # Treasury stock method for options, only where the exercise price is known.
        options = v.get("options", 0) * max(0, 1 - v.get("strike", v["price"]) / v["price"])
        equity = v["price"] * (v["shares"] + v.get("dilution", 0) + options)
    net_debt = v["debt"] + v.get("other_claims", 0) - v["cash"] if "cash" in v and "debt" in v else None
    ev = None if equity is None or net_debt is None else equity + net_debt
    ebitda = v["operating_income"] + v["da"] if "operating_income" in v and "da" in v else None
    out = {"equity_value": equity, "net_debt": net_debt, "enterprise_value": ev, "ebitda": ebitda}
    revenue = v.get("revenue")
    for m, base in MULTIPLES.items():
        profit = {**v, "ebitda": ebitda}.get(base)
        out[m + "_flag"] = "under 2% of revenue" if base != "revenue" and revenue and profit and 0 < profit < 0.02 * revenue else ""
        top, bottom = (equity if m == "pe" else ev), {**v, "ebitda": ebitda}.get(base)
        if bottom is not None and bottom <= 0:
            out[m], out[m + "_gap"] = None, f"{base} zero or negative"
        elif top is None or bottom is None:
            missing = ["equity value"] * (equity is None) + ["net debt"] * (m != "pe" and net_debt is None) + [base] * (bottom is None)
            out[m], out[m + "_gap"] = None, "not found: " + ", ".join(missing)
        else:
            out[m], out[m + "_gap"] = top / bottom, ""
    return out


def load():
    with open(RESEARCH / "sec-gap-inputs.csv", newline="") as f:
        return list(csv.DictReader(f))


def results(rows):
    companies = {}
    for r in rows:
        c = companies.setdefault((r["accession"], r["company"]), {})
        if value(r) is not None:
            c[r["item"]] = value(r)
    return {k: score(v) for k, v in companies.items()}


def before():
    """Proxy-only counts: the earlier hand labels, then the same with net debt required."""
    with open(RESEARCH / "merger-proxy-checks.csv", newline="") as f:
        op = [r for r in csv.DictReader(f) if r["hand_deal_type"] == "op"]
    # Sharecare's proxy has only a summary balance sheet with no debt line, so net debt is not found.
    no_net_debt = {"0001104659-24-100688"}
    for m in MULTIPLES:
        had = [r for r in op if r["hand_" + m] in ("stated", "calculable")]
        yield m, len(had), len([r for r in had if m == "pe" or r["accession"] not in no_net_debt]), len(op)


def verify(rows):
    from label_proxies import to_text
    texts, bad = {}, 0

    def text(acc):
        if acc not in texts:
            paths = [CACHE / "filings" / f"{acc}.txt", *CACHE.glob(f"companies/*/*_{acc}.htm")]
            path = next((p for p in paths if p.exists()), None)
            if not path:
                sys.exit(f"not in cache: {acc}")
            raw = path.read_text("utf-8", "replace")
            if path.suffix == ".htm":
                raw = f"<DOCUMENT>\n<TYPE>DEFM14A\n{raw}</DOCUMENT>"
            texts[acc] = re.sub(r"\s+", " ", html.unescape(to_text(raw)))
        return texts[acc]

    for r in rows:
        for col, src in (("fy", "fy_source"), ("ytd", "ytd_source"), ("prior_ytd", "prior_source")):
            for part in re.findall(r"[\d,.]+", r[col]):
                if part != "0" and not re.search(rf"(?<![\d,.]){re.escape(part)}(?:\.0)?(?![\d]|[,.]\d)", text(r[src])):
                    print(f"NOT IN {r[src]}: {r['company']} {r['item']} {part}")
                    bad += 1
    print(f"verify: {bad} values not found")
    return bad


def report():
    res = results(load())
    n = len(res)
    fmt = lambda x: "NA" if x is None else f"{x / 1e6:,.1f}"
    with open(RESEARCH / "sec-gap-results.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        money = ["equity_value", "net_debt", "enterprise_value", "ebitda"]
        w.writerow(["accession", "company"] + [k + "_usd_m" for k in money] + [c for m in MULTIPLES for c in (m, m + "_gap", m + "_flag")])
        for (acc, name), r in res.items():
            w.writerow([acc, name] + [fmt(r[k]) for k in money]
                       + [c for m in MULTIPLES for c in ("NA" if r[m] is None else f"{r[m]:.2f}", r[m + "_gap"], r[m + "_flag"])])
    for m, labels, strict, op in before():
        got = sum(r[m] is not None for r in res.values())
        need = f", target {TARGET[m]:.0%}" if m in TARGET else ""
        print(f"{m}: proxy labels {labels}/{op} ({labels / op:.0%}), proxy strict {strict}/{op} ({strict / op:.0%}), "
              f"with SEC data {got}/{n} ({got / n:.0%}){need}")
        flagged = [name for (_, name), r in res.items() if r[m] is not None and r[m + "_flag"]]
        if flagged:
            print(f"    flagged, under 2% of revenue: {', '.join(flagged)}")
        gaps = {}
        for (_, name), r in res.items():
            if r[m] is None:
                gaps.setdefault(r[m + "_gap"], []).append(name.split()[0].strip(","))
        for gap, names in sorted(gaps.items(), key=lambda g: -len(g[1])):
            print(f"    {len(names)}  {gap}: {', '.join(names)}")


def self_test():
    assert total("1,200+35-2") == 1233 and total("") is None
    assert value({"fy": "10", "ytd": "4", "prior_ytd": "3", "scale": "1000", "company": "x", "item": "y"}) == 11000
    r = score({"price": 10, "shares": 5, "cash": 10, "debt": 30, "revenue": 35, "operating_income": -8, "da": 3})
    assert r["enterprise_value"] == 70 and r["ev_revenue"] == 2
    assert r["ev_ebitda"] is None and r["ev_ebitda_gap"] == "ebitda zero or negative"
    assert r["pe_gap"] == "not found: net_income"
    r = score({"price": 2, "shares": 5, "dilution": 1, "revenue": 100, "net_income": 1})
    assert r["equity_value"] == 12 and r["pe_flag"] == "under 2% of revenue"
    assert score({"price": 10, "shares": 5, "options": 2, "strike": 5})["equity_value"] == 60
    assert score({"equity_value": 5, "revenue": 1})["ev_revenue_gap"] == "not found: net debt"
    print("ok")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    elif "--verify" in sys.argv:
        sys.exit(1 if verify(load()) else 0)
    else:
        report()
