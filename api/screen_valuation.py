"""What the Valuation screen shows: calc.py's figures for a screen's peers and subject. No maths of its own."""
from datetime import date

from . import company_data
from .calc import FIGURES, combine, entered, figure, multiples, price, share_count, valuation

# The subject figures a person can type (docs/DATA_MODEL.md, subject_inputs).
INPUTS = ("revenue", "operating_income", "depreciation_amortization", "adjusted_ebitda", "net_income", "total_debt",
          "cash", "short_term_investments", "preferred_equity", "noncontrolling_interest", "finance_lease_liabilities", "shares_outstanding",
          "dilutive_shares")
SHARES = ("shares_outstanding", "dilutive_shares")
# the implied value range as the screen lays it out: each row's low, chosen and high figure
IMPLIED = {"Value per share": ("range_low", "implied_value_per_share", "range_high"),
           "Equity value": ("range_low_equity_value", "implied_equity_value", "range_high_equity_value"),
           "Enterprise value": ("range_low_enterprise_value", "implied_enterprise_value", "range_high_enterprise_value")}
SHOWN = ("revenue", "ebitda", "net_income", "short_term_investments", "net_debt", "preferred_equity", "noncontrolling_interest",
         "finance_lease_liabilities")


def sec_figures(company):
    """(figures, fetched, problem). Without data every figure is NA saying why; one bad filing stops only itself."""
    problem = None
    try:
        found = company_data.load(company["cik"])
    except Exception as e:  # parsing someone's filing: show the reason rather than lose the whole screen
        found, problem = None, f"SEC data on disk could not be read ({type(e).__name__})"
    if found:
        return {**found, "name": company["name"]}, True, None
    why = problem or "SEC financial data not downloaded"
    missing = {n: figure(na_reason="missing_input", na_detail=why) for n in FIGURES}
    return {**missing, "name": company["name"]}, False, problem


def entered_price(row, today):
    if not row:
        return figure(na_reason="no_price", na_detail="no share price entered")
    return price(row["close"], row["price_date"], row["note"], as_of=today)


def typed_subject(name, inputs):
    """A private company's figures, built as calc.py expects them."""
    f = {m: entered(*((inputs[m]["value"], inputs[m]["note"]) if m in inputs else (None, None)),
                    unit="shares" if m in SHARES else "currency") for m in INPUTS}
    f["ebitda"] = combine("operating_income + depreciation_amortization",
                          [(n, f[n]) for n in ("operating_income", "depreciation_amortization")], lambda a, b: a + b)
    if "short_term_investments" not in inputs:  # optional: none taken off, and said so
        f["short_term_investments"] = figure(0, "not entered, so none taken off", flags=["short_term_investments_not_entered"])
    f["net_debt"] = combine("total_debt − cash − short_term_investments",
                            [(n, f[n]) for n in ("total_debt", "cash", "short_term_investments")], lambda d, c, i: d - c - i)
    if "dilutive_shares" not in inputs:
        del f["dilutive_shares"]  # calc.py then flags dilution as missing
    return {**f, "name": name}


def peer_row(company, in_average, price_row, today):
    figures, fetched, problem = sec_figures(company)
    figures["price"] = entered_price(price_row, today)
    m = multiples(figures)
    shares_review = m["share_count"].get("review_status") == "needs_review"
    # which unverified figures each multiple rests on (DATA_MODEL: review of EBITDA and net debt)
    review = {"ev_revenue": ["net debt"], "ev_ebitda": ["EBITDA", "net debt"], "pe": []}
    for key, on in review.items():
        if shares_review:
            on.append("share count")
        if on and m[key]["value"] is not None:
            m[key] = {**m[key], "review_status": "needs_review"}
    shown = [m[k] for k in ("share_count", "market_cap", "enterprise_value", "ev_revenue", "ev_ebitda", "pe")]
    buyout = company_data.buyout(company["cik"], today)
    return figures, {
        "buyout": buyout,
        "company": company, "fetched": fetched, "data_problem": problem, "in_average": in_average,
        "price": price_row, "period_end": figures["revenue"]["period_end"], "ebitda_basis": m["ebitda_basis"],
        **{k: m[k] for k in ("enterprise_value", "ev_revenue", "ev_ebitda", "pe")},
        "flags": (["may_be_being_acquired"] if buyout else []) +
                 (list(dict.fromkeys(x for f in [*shown, figures["price"]] for x in f["flags"])) if fetched else
                  figures["price"]["flags"]),
        "needs_review": list(dict.fromkeys(x for on in review.values() for x in on)) if fetched else [],
    }


def slim(value, peers):
    """An average's inputs are the peers' multiples, already in their rows: send their values, not their trees."""
    if isinstance(value, list):
        return [slim(v, peers) for v in value]
    if not isinstance(value, dict):
        return value
    repeated = value.get("name") in peers or " without " in str(value.get("name"))
    return {k: slim(v, peers) for k, v in value.items() if not (k == "from" and repeated)}


def build(screen, peers, subject_company, prices, inputs, metric, average_method):
    """peers: (public company, in_average) pairs. subject_company: the public company, or None for a private one."""
    today = date.today().isoformat()
    built = [peer_row(c, in_average, prices.get(c["company_id"]), today) for c, in_average in peers]
    subject = {"name": screen["subject_name"], "company": subject_company, "inputs": inputs, "price": None,
               "fetched": True, "data_problem": None}
    if subject_company:
        figures, subject["fetched"], subject["data_problem"] = sec_figures(subject_company)
        subject["price"] = prices.get(subject_company["company_id"])
        figures["price"] = entered_price(subject["price"], today)
    else:
        figures = typed_subject(screen["subject_name"], inputs)
    subject["figures"] = {**{n: figures[n] for n in SHOWN},
                          "share_count": share_count(figures, figures.get("price") or entered_price(None, today))}
    result = valuation([f for f, row in built if row["in_average"]], figures, metric, average_method)
    result.pop("rows")  # ours also hold the peers left out of the averages
    out = {**result, "screen": {k: screen[k] for k in ("id", "name", "as_of_date")}, "subject": subject,
           "rows": [row for _, row in built], "sec_configured": company_data.configured()}
    # the warnings under the implied value range: every flag on its nine figures, in the table's order
    out["implied_flags"] = list(dict.fromkeys(x for keys in IMPLIED.values() for k in keys for x in out[k]["flags"]))
    return slim(out, {c["name"] for c, _ in peers})
