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


PRIVATE = {"0001213900-24-092761", "0001641172-25-022816"}  # no SEC filings of their own


def load(name="sec-gap-inputs.csv"):
    with open(RESEARCH / name, newline="") as f:
        return list(csv.DictReader(f))


def results(rows):
    companies = {}
    for r in rows:
        c = companies.setdefault((r["accession"], r["company"]), {})
        if value(r) is not None:
            c[r["item"]] = value(r)
    return {k: score(v) for k, v in companies.items()}


def full_year_labels():
    """The earlier proxy-only figure: full-year denominator accepted, net debt not required."""
    with open(RESEARCH / "merger-proxy-checks.csv", newline="") as f:
        op = [r for r in csv.DictReader(f) if r["hand_deal_type"] == "op"]
    return {m: sum(r["hand_" + m] in ("stated", "calculable") for r in op) for m in MULTIPLES}


def full_year_with_net_debt():
    """Same labels, private targets missing and net debt required (Sharecare's proxy shows no debt line)."""
    with open(RESEARCH / "merger-proxy-checks.csv", newline="") as f:
        op = [r for r in csv.DictReader(f) if r["hand_deal_type"] == "op" and r["accession"] not in PRIVATE]
    return {m: sum(r["hand_" + m] in ("stated", "calculable") and (m == "pe" or r["accession"] != "0001104659-24-100688")
                   for r in op) for m in MULTIPLES}


def count(res, m, companies, private_missing=True):
    return sum(res.get(k, {}).get(m) is not None for k in companies if not (private_missing and k[0] in PRIVATE))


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
    proxy, earlier = results(load("sec-gap-before.csv")), full_year_labels()
    for m in MULTIPLES:
        need = f", target {TARGET[m]:.0%}" if m in TARGET else ""
        print(f"{m}{need}")
        for label, r in (("proxy only", proxy), ("with SEC data", res)):
            got = count(r, m, res)
            print(f"  {label}: {got}/{n} ({got / n:.0%}), {got}/{n - len(PRIVATE)} ({got / (n - len(PRIVATE)):.0%})")
        print(f"  if private targets count from the proxy (rules file): proxy {count(proxy, m, res, False)}/{n}, "
              f"SEC {count(res, m, res, False)}/{n}")
        print(f"  earlier full-year labels: {earlier[m]}/{n}")
        print(f"  full year accepted, net debt required, private missing: {full_year_with_net_debt()[m]}/{n}")
        flagged = [k[1] for k in res if k[0] not in PRIVATE and res[k][m] is not None and res[k][m + "_flag"]]
        if flagged:
            print(f"  flagged, under 2% of revenue: {', '.join(flagged)}")
        gaps = {}
        for (acc, name), r in res.items():
            gap = "private company" if acc in PRIVATE else r[m + "_gap"]
            if acc in PRIVATE or r[m] is None:
                gaps.setdefault(gap, []).append(name.split()[0].strip(","))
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
    k = ("0001641172-25-022816", "x")
    assert count({k: {"pe": 1}}, "pe", [k]) == 0 and count({k: {"pe": 1}}, "pe", [k], False) == 1
    print("ok")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    elif "--verify" in sys.argv:
        sys.exit(1 if verify(load() + load("sec-gap-before.csv")) else 0)
    else:
        report()
