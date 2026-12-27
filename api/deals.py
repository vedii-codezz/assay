"""Precedent Deals: the researched deals and their multiples (docs/API.md, GET /deals).

Figures come from docs/research/sec-gap-inputs.csv, entered from the filings; deals.csv and deal-filings.csv
(scripts/research/deals.py) add the names, announcement dates and links. Code does every sum, with the rules of
docs/research/sec-gap-rules.md. Every deal is "needs_review": no person has checked one, and there is no write path.
"""
import csv
import re
from pathlib import Path

from .calc import MIN_FOR_RANGE, average, figure, near_zero, quantile, ratio, statistic, term

RESEARCH = Path(__file__).resolve().parents[1] / "docs/research"
NAMES = {"revenue": "revenue", "operating_income": "operating income", "da": "depreciation and amortisation",
         "net_income": "net income", "cash": "cash", "debt": "debt", "other_claims": "preferred, minority interests and leases",
         "price": "offer price per share", "shares": "shares outstanding", "dilution": "disclosed dilution",
         "options": "options", "strike": "average exercise price", "equity_value": "equity value"}


def read(name):
    with open(RESEARCH / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def numbers(cell):
    """'1,200+35-2' -> [1200.0, 35.0, -2.0]; blank -> []."""
    return [float(n.replace(",", "")) for n in re.findall(r"[+-]?[\d,.]+", cell)]


def raw(row, filings):
    """One input row: a single value, a sum of reported lines, or the last twelve months from three figures."""
    item, scale = row["item"], float(row["scale"])
    unit = "shares" if item in ("shares", "dilution", "options") else "USD/shares" if item in ("price", "strike") else "currency"
    terms = []
    for column, source, when in (("fy", "fy_source", "full year"), ("ytd", "ytd_source", "year to date"),
                                 ("prior_ytd", "prior_source", "year to date, a year earlier")):
        filed = filings.get(row[source])
        label = NAMES[item] if not row["ytd"] else f"{NAMES[item]}, {when}"
        for n in numbers(row[column]):
            # the report date is the filing's own period; the year-earlier comparative's period is not stored
            cited = filed and {k: v for k, v in filed.items() if column != "prior_ytd" or k != "filing_period_end"}
            terms.append(term(label, n * scale, cited, unit))
    if not terms:
        return figure(na_reason="missing_input", na_detail=f"{NAMES[item]} not found" + (f", {row['note']}" if row["note"] else ""))
    value = sum(t["value"] for t in terms if not t["name"].endswith("a year earlier")) - \
        sum(t["value"] for t in terms if t["name"].endswith("a year earlier"))
    formula = "full year + year to date − year to date a year earlier" if row["ytd"] else \
        "sum of the reported lines" if len(terms) > 1 else None
    return figure(value, formula, terms, review=[row["note"]] if row["note"] else [])


def total(formula, parts, calculate, unit="currency"):
    """A figure from named figures: NA saying which is missing, else calculate(values)."""
    inputs = [{**term(name, f["value"], None, f["inputs"][0]["unit"] if f["inputs"] else unit), "from": f} for name, f in parts]
    missing = [name for name, f in parts if f["value"] is None]
    if missing:
        return figure(formula=formula, inputs=inputs, na_reason="missing_input", na_detail="no " + " or ".join(missing))
    return {**figure(calculate(*(f["value"] for _, f in parts)), formula, inputs), "unit": unit}


def one(deal, rows, filings):
    """The public record of one deal."""
    v = {r["item"]: raw(r, filings) for r in rows}
    absent = lambda item: v.get(item) or figure(na_reason="missing_input", na_detail=f"{NAMES[item]} not found")
    if deal["not_used"]:
        equity = ev = figure(na_reason="missing_input", na_detail=deal["not_used"])
        v = {}
    else:
        if "equity_value" in v:
            equity = v["equity_value"]
        else:
            parts = [("offer price", absent("price")), ("shares outstanding", absent("shares"))]
            extra = [(NAMES[n], v[n]) for n in ("dilution", "options", "strike") if n in v and v[n]["value"] is not None]

            def value(price, shares, *rest):
                got = dict(zip((n for n, _ in extra), rest))
                options = got.get("options", 0) * max(0, 1 - got.get(NAMES["strike"], price) / price)  # treasury stock method
                return price * (shares + got.get(NAMES["dilution"], 0) + options)
            # the formula names only what this deal has, as its inputs are named
            names = dict(extra)
            added = [NAMES["dilution"]] * (NAMES["dilution"] in names)
            if "options" in names:
                added.append(f"options × (1 − {NAMES['strike']} ÷ offer price)" if NAMES["strike"] in names else "options")
            formula = "offer price × " + (f"({' + '.join(['shares outstanding', *added])})" if added else "shares outstanding")
            equity = total(formula, parts + extra, value)
        parts = [("equity value", equity), ("debt", absent("debt")), ("cash", absent("cash"))]
        if "other_claims" in v:
            ev = total("equity value + debt + other claims − cash", parts + [("other claims", v["other_claims"])],
                       lambda e, d, c, o: e + d + o - c)
        else:  # nothing recorded is not a filed zero: leave it out of the sum and say so
            ev = total("equity value + debt − cash", parts, lambda e, d, c: e + d - c)
            ev["review"] = ["The research recorded no preferred stock, minority interests or leases outside debt."]
    revenue, income = (v.get(n) or figure(na_reason="missing_input", na_detail=deal["not_used"] or f"{n} not found")
                       for n in ("revenue", "net_income"))
    ebitda = total("operating income + depreciation and amortisation",
                   [("operating income", absent("operating_income")), (NAMES["da"], absent("da"))], lambda a, b: a + b)
    multiples = {
        "ev_revenue": ratio("ev_revenue", "enterprise_value", ev, "revenue", revenue, []),
        "ev_ebitda": ratio("ev_ebitda", "enterprise_value", ev, "ebitda", ebitda, near_zero("ebitda", ebitda, revenue), revenue),
        "pe": ratio("pe", "equity_value", equity, "net_income", income, near_zero("net_income", income, revenue), revenue),
    }
    for f in (equity, ev, revenue, ebitda, income, *multiples.values()):
        f["review_status"] = "needs_review"
    if deal["stretches_range"] and multiples["ev_ebitda"]["value"] is not None:
        margin = ebitda["value"] / revenue["value"]
        m = multiples["ev_ebitda"]
        m["flags"] = [*m["flags"], "stretches_range"]
        m["review"] = [*m["review"], f"EBITDA is {margin:.1%} of revenue, so this multiple widens the EV/EBITDA range."]
    off = None
    if deal["called_off"]:
        off = {"date": deal["called_off"], "document_url": deal["called_off_url"],
               "passage": deal["called_off_passage"], "passage_url": deal["called_off_passage_url"],
               "passage_filing": next(f for f in filings.values() if f["document_url"] == deal["called_off_passage_url"])}
        for f in (ev, equity, *multiples.values()):
            f["review"] = [*f["review"], f"Deal called off on {off['date']}: left out of every average and range."]
    proxy = filings[deal["accession"]]
    return {
        "deal_id": deal["accession"], "target_name": deal["target"], "acquirer_name": deal["buyer"],
        "announced_date": deal["announced"], "currency": "USD", "review_status": "needs_review", "called_off": off,
        "ebitda_basis": "calculated", "note": deal["note"] or None, "proxy": proxy,
        "announcement_passage": deal["date_passage"], "buyer_passage": deal["buyer_passage"],
        "enterprise_value": ev, "equity_value": equity, **multiples,
    }


def load():
    """Every deal, newest first."""
    filings = {r["accession"]: {"accession_number": r["accession"], "form": r["form"], "filed_date": r["filed_date"],
                                "document_url": r["document_url"],
                                **({"filing_period_end": r["period_end"]} if r["period_end"] else {})} for r in read("deal-filings.csv")}
    rows = {}
    for r in read("sec-gap-inputs.csv"):
        rows.setdefault(r["accession"], []).append(r)
    deals = [one(d, rows[d["accession"]], filings) for d in read("deals.csv")]
    return sorted(deals, key=lambda d: (d["announced_date"], d["target_name"]), reverse=True)


def summary(deals, metric):
    """Median, harmonic mean and Q1 to Q3 over the deals that have the multiple."""
    used = [(d["target_name"], d[metric]) for d in deals if d[metric]["value"] is not None and not d["called_off"]]
    over = lambda formula, needed, calculate: statistic(formula, used, needed, calculate)
    return {
        "n_used": len(used), "n_total": len(deals),
        "median": over("median of the usable multiples", 1, lambda v: average(v, "median")),
        "harmonic_mean": over("harmonic mean of the usable multiples", 1, lambda v: average(v, "harmonic")),
        "q1": over("quartile 0.25 (inclusive)", MIN_FOR_RANGE, lambda v: quantile(v, 0.25)),
        "q3": over("quartile 0.75 (inclusive)", MIN_FOR_RANGE, lambda v: quantile(v, 0.75)),
    }


def listing(deals, date_from=None, date_to=None):
    shown = [d for d in deals if (not date_from or d["announced_date"] >= date_from) and (not date_to or d["announced_date"] <= date_to)]
    return {"items": shown, "total": len(deals), "summary": {m: summary(shown, m) for m in ("ev_revenue", "ev_ebitda")}}
