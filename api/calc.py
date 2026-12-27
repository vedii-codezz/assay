"""LTM revenue, EBITDA, net income, net debt and the other EV items from SEC filings, and the valuation on them.

Revenue, operating income, net income and cash come from company facts. D&A, debt and the other EV items
come from the filing's own cash flow statement and balance sheet (api/lines.py). Everything is picked
by the accession number of one 10-K and one 10-Q and matched by period dates, never by `fy` or `fp`.
Values are whole USD, never rounded. A missing input is NA with a reason.
Rules: docs/research/sec-financials-rules.md.
"""
import re
from datetime import date
from functools import cached_property

from . import lines, notes
from .ingest import statements
from .ingest.edgar import latest_reports, rows as filing_rows

# First tag present wins. Totals come before narrower tags.
FLOWS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax",
                "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
}
# Never mixed within one twelve months.
PREFERRED_DIVIDENDS = ["PreferredStockDividendsIncomeStatementImpact", "PreferredStockDividendsAndOtherAdjustments",
                       "DividendsPreferredStock", "DividendsPreferredStockCash"]
DA_COMBINED = ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet"]
CASH = ["CashAndCashEquivalentsAtCarryingValue", "Cash"]
RESTRICTED_CASH = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
CURRENT_SECURITIES = ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
                      "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent", "DebtSecuritiesCurrent",
                      "HeldToMaturitySecuritiesCurrent"]
DEBT_TOTAL = ["DebtLongtermAndShorttermCombinedAmount"]
# Debt balances that rule out "no debt" if tagged anywhere in the filing.
DEBT_ELSEWHERE = ["LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings",
                  "NotesPayable", "LineOfCredit", "ConvertibleDebt", "ConvertibleNotesPayable", "SecuredDebt", "UnsecuredDebt",
                  "SeniorNotes", "CommercialPaper", "OtherLongTermDebt", "DebtInstrumentCarryingAmount"]
FIGURES = ["revenue", "operating_income", "depreciation_amortization", "ebitda", "preferred_dividends", "net_income", "total_debt",
           "finance_lease_liabilities", "preferred_equity", "noncontrolling_interest", "cash", "short_term_investments", "net_debt",
           "shares_outstanding", "options_outstanding", "option_exercise_price", "rsus_outstanding"]
SHARE_AWARD = "ShareBasedCompensationArrangementByShareBasedPaymentAward"
SHARE_GAP = 0.10  # cover page against balance sheet: a bigger difference is flagged (provisional)
DILUTION = {  # name: (tag, unit)
    "options_outstanding": (SHARE_AWARD + "OptionsOutstandingNumber", "shares"),
    "option_exercise_price": (SHARE_AWARD + "OptionsOutstandingWeightedAverageExercisePrice", "USD/shares"),
    "rsus_outstanding": (SHARE_AWARD + "EquityInstrumentsOtherThanOptionsNonvestedNumber", "shares"),
}
DAYS = 7  # tolerance for 52/53-week years


def near(a, b, shift=0):
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days - shift) <= DAYS


def length(f):
    return (date.fromisoformat(f["end"]) - date.fromisoformat(f["start"])).days


class Source:
    """Facts from one filing."""

    def __init__(self, facts, filing, cik, document=None):
        self.gaap = facts.get("facts", {}).get("us-gaap", {})
        self.filing, self.cik = filing, cik
        self.facts, self.document = facts, document
        tables = statements.parse(document) if document else []
        self.tables = tables
        self.sheet = statements.balance_sheet(tables)
        self.flow = statements.cash_flow(tables)
        self.income = statements.income_statement(tables)
        self.made = {}  # facts built from statement lines, keyed by a made-up tag
        self.known = {}  # accession number: every filing filed before as_of, set by financials()

    @cached_property
    def tagged(self):
        return statements.tagged(self.document) if self.document else ([], [], "")

    def company(self, taxonomy, tag, unit):
        """This filing's company facts for a tag."""
        rows = self.facts.get("facts", {}).get(taxonomy, {}).get(tag, {}).get("units", {}).get(unit, [])
        return [f for f in rows if f["accn"] == self.filing["accessionNumber"]]

    def all(self, tag):
        if tag in self.made:
            return self.made[tag]
        return [f for f in self.gaap.get(tag, {}).get("units", {}).get("USD", []) if f["accn"] == self.filing["accessionNumber"]]

    def cite(self, tag, fact, label=None):
        return self.cite_filing(self.filing, tag, fact, label)

    def cite_filing(self, filing, tag, fact, label=None):
        accession = filing["accessionNumber"]
        return {"accession_number": accession, "form": filing["form"], "filed_date": filing["filingDate"],
                "xbrl_tag": tag if ":" in tag else f"us-gaap:{tag}", "label": label, "period_start": fact.get("start"), "period_end": fact["end"],
                "document_url": f"https://www.sec.gov/Archives/edgar/data/{self.cik}/{accession.replace('-', '')}/{filing['primaryDocument']}",
                "passage": None}  # TODO: find the passage (DATA_MODEL citations)

    def instant(self, tags, above=None):
        """(tag, fact) at the balance sheet date, or None."""
        for tag in tags:
            for f in self.all(tag):
                if "start" not in f and f["end"] == self.filing["reportDate"] and (above is None or f["val"] > above):
                    return tag, f
        return None

    def instant_max(self, tags):
        """(tag, value) of the largest of these balances at the balance sheet date, or None."""
        return max(filter(None, (self.instant([t]) for t in tags)), key=lambda found: found[1]["val"], default=None)

    def year(self, tag):
        return next((f for f in self.all(tag) if "start" in f and near(f["end"], self.filing["reportDate"]) and 350 <= length(f) <= 380), None)


def ytd(annual, quarterly, tag, fy):
    """Current and prior year-to-date from the 10-Q: current starts the day after the fiscal year ends."""
    found = quarterly.all(tag)
    now = next((f for f in found if "start" in f and near(f["end"], quarterly.filing["reportDate"])
                and near(f["start"], fy["end"], 1)), None)
    if not now:
        return None
    prior = next((f for f in found if "start" in f and near(now["start"], f["start"], 365) and near(now["end"], f["end"], 365)), None)
    return (now, prior) if prior else None


NOT_MEANINGFUL = {"zero_denominator", "negative_denominator", "negative_numerator", "denominator_under_1pct"}


def figure(value=None, formula=None, inputs=(), na_reason=None, na_detail=None, period=(None, None), flags=(), review=()):
    """na_reason is a code from DATA_MODEL.md; na_detail says what was missing."""
    return {"value": value, "status": "ok" if value is not None else "NM" if na_reason in NOT_MEANINGFUL else "NA", "na_reason": na_reason, "na_detail": na_detail, "formula": formula,
            "inputs": list(inputs), "period_start": period[0], "period_end": period[1], "flags": list(flags),
            "review": list(review)}  # lines a flag is about, for a person to read


def term(name, value, citation=None, unit="currency", currency="USD"):
    return {"name": name, "value": value, "unit": unit, "currency": currency if unit not in ("shares", "ratio") else None,
            "citation": citation}


def ltm(name, tags, annual, quarterly):
    """FY + current YTD - prior YTD from one tag. With a later 10-Q, all three or NA: never the bare year."""
    reason = "no " + " / ".join(tags) + " in the 10-K"
    for tag in tags:
        fy = annual.year(tag)
        if not fy:
            continue
        inputs = [term(f"{name} FY", fy["val"], annual.cite(tag, fy))]
        if not quarterly:
            return figure(fy["val"], "FY", inputs, period=(fy["start"], fy["end"]))
        pair = ytd(annual, quarterly, tag, fy)
        if not pair:
            reason = f"{tag}: no current and prior year-to-date in the 10-Q"
            continue
        now, prior = pair
        inputs += [term(f"{name} current YTD", now["val"], quarterly.cite(tag, now)),
                   term(f"{name} prior YTD", prior["val"], quarterly.cite(tag, prior))]
        start = date.fromordinal(date.fromisoformat(prior["end"]).toordinal() + 1).isoformat()
        return figure(fy["val"] + now["val"] - prior["val"], "FY + current YTD − prior YTD", inputs, period=(start, now["end"]))
    return figure(na_reason="missing_input", na_detail=reason)


def preferred_dividends(annual, quarterly, preferred):
    """Twelve months of preferred dividends. Zero only without preferred stock; otherwise zero is flagged."""
    for tag in PREFERRED_DIVIDENDS:
        found = ltm("preferred_dividends", [tag], annual, quarterly)
        if found["value"] is not None:
            return found
    period = (None, (quarterly or annual).filing["reportDate"])
    reported = any(s.all(t) for s in (annual, quarterly) if s for t in PREFERRED_DIVIDENDS)
    if preferred["value"] == 0 and not reported:
        return figure(0, "no preferred stock on the balance sheet", period=period)
    return figure(0, "no preferred dividend figure found", period=period, flags=["preferred_dividends_not_found"])


def to_common(income, dividends):
    """Net income less preferred dividends: what P/E is taken on."""
    out = total("net_income − preferred_dividends", [("net_income", 1, income), ("preferred_dividends", -1, dividends)],
                flags=income["flags"] + dividends["flags"])
    del out["review_status"]  # only EBITDA and net debt are reviewed
    return out


def added_lines(named):
    """Every line added up, signed so that they sum to the figure, each with its source."""
    out = []
    for name, sign, f in named:
        if not f["inputs"]:  # nothing on the balance sheet: say so
            out.append({"name": name, "label": f["formula"], "xbrl_tag": None, "value": 0, "period_start": None,
                        "period_end": f["period_end"], "accession_number": None, "document_url": None})
        for i in f["inputs"]:
            c, s = i["citation"], -sign if i["name"].endswith("prior YTD") else sign
            for tag, label, value in i.get("parts") or [(c["xbrl_tag"], c["label"], i["value"])]:
                out.append({"name": i["name"], "label": label, "xbrl_tag": tag, "value": s * value,
                            **{k: c[k] for k in ("period_start", "period_end", "accession_number", "document_url")}})
    return out


def total(formula, named, flags=()):
    """Sum of (name, sign, figure); NA if any part is NA. Only a person can verify the result."""
    unverified = {"review_status": "needs_review"}
    for name, _, f in named:
        if f["value"] is None:
            return {**figure(na_reason=f["na_reason"], na_detail=f"{name}: {f['na_detail']}", formula=formula),
                    **unverified, "lines": []}
    first = named[0][2]
    result = figure(sum(sign * f["value"] for _, sign, f in named), formula,
                  [{**term(name, f["value"]), "from": f} for name, _, f in named],
                  period=(first["period_start"], first["period_end"]), flags=flags,
                  review=[line for _, _, f in named for line in f["review"]])
    return {**result, **unverified, "lines": added_lines(named)}


def cite_lines(result, made, annual, quarterly):
    """Cite the statement lines behind a made-up tag."""
    for term_ in result["inputs"]:
        source = annual if term_["citation"]["form"] == annual.filing["form"] else quarterly
        fact = next(f for f in source.made[made] if f["end"] == term_["citation"]["period_end"]
                    and f["start"] == term_["citation"]["period_start"])
        term_["citation"].update(xbrl_tag=" + ".join(fact["tags"]), label=" + ".join(fact["labels"]))
        term_["parts"] = fact["parts"]


def calculated_operating_income(annual, quarterly):
    """For a statement with no operating income line. None if the statement does not add up to it."""
    for source in filter(None, (annual, quarterly)):
        if any(r["facts"] and (any(f["tag"] == "us-gaap:OperatingIncomeLoss" for f in r["facts"])
                               or re.search(r"operating (income|loss)|(income|loss) from operations", r["label"], re.I))
               for r in source.income or []):  # the statement has its own line
            return None
        periods = {(f["start"], f["end"]) for r in source.income or [] for f in r["facts"] if f["start"]}
        source.made["calculated_operating_income"] = []
        for start, end in sorted(periods):
            if found := lines.operating_lines(source.income, start, end):
                source.made["calculated_operating_income"].append(
                    {"start": start, "end": end, "val": found[0], "parts": found[1],
                     "tags": [t for t, _, _ in found[1]], "labels": [x for _, x, _ in found[1]]})
    result = ltm("operating_income", ["calculated_operating_income"], annual, quarterly)
    if result["value"] is None:
        return None
    cite_lines(result, "calculated_operating_income", annual, quarterly)
    result["formula"] = "gross profit − operating expense lines, checked against pretax income; " + result["formula"]
    result["flags"].append("operating_income_calculated")
    return result


def depreciation(annual, quarterly):
    """The cash flow statement's D&A line, or its separate D&A lines added together."""
    sources = [s for s in (annual, quarterly) if s]
    read = [lines.da_lines(s.flow) for s in sources]
    # A line that is an expense anywhere is a net line: keep it, signed. Always a credit: leave it out.
    expense = {r["label"].lower() for rows in read for r in rows or [] if not lines.is_credit(r)}
    counts, kept = [], []
    for source, found in zip(sources, read):
        if found is None:
            return figure(na_reason="not_extracted", na_detail=f"no cash flow statement read from the {source.filing['form']}")
        found = [r for r in found if r["label"].lower() in expense]
        if not found:
            return figure(na_reason="missing_input",
                          na_detail=f"the {source.filing['form']} cash flow statement shows no depreciation or amortization line")
        source.made["cash_flow_da"] = lines.by_period(found)
        counts.append(len(found))
        kept += found
    result = ltm("depreciation_amortization", ["cash_flow_da"], annual, quarterly)
    if result["value"] is None:
        result["na_detail"] = "no depreciation or amortization line for every period on the cash flow statement"
        return result
    cite_lines(result, "cash_flow_da", annual, quarterly)
    if len(set(counts)) > 1:
        result["flags"].append("da_lines_differ")  # the 10-K and 10-Q split D&A differently
    if any(f["bracketed"] for row in kept for f in row["facts"]):
        result["flags"].append("da_line_sign_to_review")  # a kept line is printed in brackets
    used = [(annual if t["citation"]["form"] == annual.filing["form"] else quarterly, t["citation"]) for t in result["inputs"]]
    for source in filter(None, (annual, quarterly)):
        rows = {f["rows"] for s, c in used if s is source for f in s.made["cash_flow_da"]
                if (f["start"], f["end"]) == (c["period_start"], c["period_end"])}
        everything = set().union(*(f["rows"] for f in source.made["cash_flow_da"]))
        if rows and any(r != everything for r in rows):
            result["flags"].append("da_line_missing_in_a_period")
            break
    for tag in DA_COMBINED:  # a bigger tagged total means a line may have been missed
        tagged = ltm("check", [tag], annual, quarterly)["value"]
        if tagged is not None and tagged > result["value"] * 1.01:
            result["flags"].append("da_tags_exceed_cash_flow")
            break
    return result


def balance(name, source, found):
    if not found:
        return figure(na_reason="missing_input", na_detail=f"no {name} tag on the balance sheet")
    tag, f = found
    return figure(f["val"], "as reported", [term(name, f["val"], source.cite(tag, f))], period=(None, f["end"]))


def summed(name, source, found, flags):
    """A figure from balance sheet lines: (tag, label, value) each with its citation."""
    end = source.filing["reportDate"]
    return figure(sum(v for _, _, v in found), " + ".join(label or tag for tag, label, _ in found),
                  [term(name, v, source.cite(tag, {"end": end}, label)) for tag, label, v in found], period=(None, end), flags=flags)


def zero(source, flag):
    """Nothing on a balance sheet that adds up. No line to cite, so it is always flagged."""
    return figure(0, "no line on the balance sheet", period=(None, source.filing["reportDate"]), flags=[flag])


SAME_REVENUE = {f"us-gaap:{t}" for t in FLOWS["revenue"]}
# The same amount is often printed under one of these and tagged elsewhere under another.
SAME_NET_INCOME = {f"us-gaap:{t}" for t in ("NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic")}


def on_statement(result, sources):
    """Flag a company-facts figure that the statement itself does not show."""
    for i in result["inputs"]:
        c = i["citation"]
        source = next(s for s in sources if s.filing["accessionNumber"] == c["accession_number"])
        rows = source.sheet if c["period_start"] is None else source.income
        period = {"end": c["period_end"], **({"start": c["period_start"]} if c["period_start"] else {})}
        if not rows:
            flag = "statement_not_read"
        elif not any((c["xbrl_tag"] == f["tag"] or {c["xbrl_tag"], f["tag"]} <= SAME_NET_INCOME or {c["xbrl_tag"], f["tag"]} <= SAME_REVENUE) and f["value"] == i["value"] and all(f[k] == v for k, v in period.items())
                     for row in rows for f in row["facts"]):
            flag = "not_on_statement"
        elif i["name"].startswith("revenue") and any(
                re.match(r"total\b.*(revenue|sales)", row["label"], re.I) and not re.search("cost|expense", row["label"], re.I)
                and (total_ := lines.money(row, **period)) and total_["value"] > i["value"] for row in rows):
            flag = "larger_total_revenue_on_statement"
        else:
            continue
        if flag not in result["flags"]:
            result["flags"].append(flag)
    return result


def omitted_revenue(result, annual, quarterly):
    """NA when the 10-K's revenue lines add up to the year's total and the 10-Q's year-to-date leaves one out."""
    if result["value"] is None or not quarterly or not annual.income or not quarterly.income:
        return result

    def revenue_lines(source, start, end):
        return {r["label"].lower(): f for r in source.income
                if re.search(r"\brevenues?\b|\bsales\b", r["label"], re.I)
                and not re.search(r"^total|cost|expense|marketing|gross|deferred|net (loss|income)|per ", r["label"], re.I)
                and (f := lines.money(r, start=start, end=end))}

    fy, *year_to_date = [(i["value"], i["citation"]["period_start"], i["citation"]["period_end"]) for i in result["inputs"]]
    year = revenue_lines(annual, fy[1], fy[2])
    if len(year) < 2 or abs(sum(f["value"] for f in year.values()) - fy[0]) > sum(f["unit"] / 2 for f in year.values()):
        return result
    for value, start, end in year_to_date:
        found = {k: f for k, f in revenue_lines(quarterly, start, end).items() if k in year}
        if sum(f["value"] for f in found.values()) > value + sum(f["unit"] / 2 for f in found.values()):
            names = ", ".join(sorted(found))
            return figure(na_reason="not_extracted",
                          na_detail=f"the 10-Q year-to-date total is {value:,}, less than the lines the 10-K total includes: {names}")
    return result


def leased(source, tag):
    """[(tag, fact)] for a finance lease tag at the balance sheet date, adding up dimensions when safe."""
    parts = notes.additive(notes.at_date(source, tag, "USD"), {"BalanceSheetLocationAxis"})
    return [(tag, {"val": v, "label": notes.label(members)}) for v, members in parts or []]


LEASE_TOTALS = ("FinanceLeaseLiability", "CapitalLeaseObligations")
LEASE_PARTS = ("FinanceLeaseLiabilityCurrent", "FinanceLeaseLiabilityNoncurrent")


def earlier_lease(source, documents):
    """The latest amount reported before this balance sheet: [(tag, fact)] at one date, or [].

    From company facts, which hold undimensioned values of every filing, and the 10-K's comparatives.
    """
    end, known, at = source.filing["reportDate"], set(source.known), {}
    for tag in LEASE_TOTALS + LEASE_PARTS:
        for f in source.gaap.get(tag, {}).get("units", {}).get("USD", []):
            if "start" not in f and f["end"] < end and f["accn"] in known:
                found = at.setdefault(f["end"], {})
                if tag not in found or f.get("filed", "") > found[tag].get("filed", ""):
                    found[tag] = f
    for s in documents:
        for f in s.tagged[0]:
            tag = f["tag"].removeprefix("us-gaap:")
            if tag in LEASE_TOTALS + LEASE_PARTS and f["unit"] == "USD" and not f["start"] and not f["members"] and f["end"] < end:
                at.setdefault(f["end"], {}).setdefault(tag, {"val": f["value"], "end": f["end"], "accn": s.filing["accessionNumber"]})
    for day in sorted(at, reverse=True):
        found = at[day]
        if total_ := next((t for t in LEASE_TOTALS if t in found), None):
            return [(total_, found[total_])]
        if all(t in found for t in LEASE_PARTS):
            return [(t, found[t]) for t in LEASE_PARTS]
    return []


def missing_lease(sources):
    """No amount at the balance sheet date: the filings' "none", else the last amount reported, else zero. Flagged."""
    latest = sources[-1]
    # an amount at the date that could not be used (one part of two, or unaddable) is not "none": stays NA
    if any(value for tag in LEASE_TOTALS + LEASE_PARTS for value, _ in notes.at_date(latest, tag, "USD")):
        return None
    end, found = latest.filing["reportDate"], earlier_lease(latest, sources)
    said_none = any(notes.NO_LEASES.search(s.tagged[2]) for s in sources)
    # a later statement that there are none beats an old amount
    if notes.confirms_no_leases(sources) or said_none and (not found or found[0][1]["end"] < sources[0].filing["reportDate"]):
        result = zero(latest, "no_finance_leases_reported")
        result["formula"] = "no finance lease reported in the filings"
    elif not found:
        result = zero(latest, "finance_leases_not_found")
        result["formula"] = "finance leases not found in the filings, counted as zero"
    else:
        day = found[0][1]["end"]
        terms = []
        for tag, f in found:
            filing = latest.known[f["accn"]]
            terms.append(term("finance_lease_liabilities", f["val"], latest.cite_filing(filing, tag, f)))
        value = sum(f["val"] for _, f in found)
        flags = ["finance_leases_earlier_date"]
        if value:
            sheet = lines.read_balance_sheet(latest.sheet, end)
            flags.append("already_in_total_debt" if sheet and sheet["debt_includes_leases"] else "may_be_in_total_debt")
        result = figure(value, f"as reported at {day}: nothing tagged at {end}", terms, period=(None, day), flags=flags,
                        review=[f"finance leases are as reported at {day}: {value:,}"])
    return result


def settle_leases(items, sources):
    """Use the filer's own statement of where the lease sits, or fill a lease with no amount at the date, flagged."""
    lease, debt = items["finance_lease_liabilities"], items["total_debt"]
    latest = sources[-1]
    if lease["value"] is None:
        if lease["na_reason"] == "missing_input" and all(s.document for s in sources):
            items["finance_lease_liabilities"] = missing_lease(sources) or lease
        return
    if not {"may_be_in_total_debt", "already_in_total_debt"} & set(lease["flags"]):
        return
    stated = {}  # part: balance sheet tags, from the latest filing that states that part
    for source in reversed(sources):
        found = {}
        for part, line in source.tagged[1]:
            found.setdefault(part, set()).add(line)
        stated = {**found, **stated}
    sheet = lines.read_balance_sheet(latest.sheet, latest.filing["reportDate"]) or {"debt": []}
    debt_tags = {lines.name(tag) for tag, _, _ in sheet["debt"]}
    where = []  # one per amount added: True if it sits in a debt line, None if not stated
    for i in lease["inputs"]:
        part = i["citation"]["xbrl_tag"].split("FinanceLeaseLiability")[-1]
        found = {line in debt_tags or bool(lines.DEBT_TAG.search(line) and (debt["value"] or 0) >= i["value"])
                 for p, tags in stated.items() if not part or p == part for line in tags}
        where.append(found.pop() if len(found) == 1 else None)
    if None in where:
        return
    if all(where) or any(where):
        lease["flags"] = [f for f in lease["flags"] if f not in ("may_be_in_total_debt", "already_in_total_debt")]
    if all(where):
        lease["flags"].append("already_in_total_debt")
    elif any(where):
        lease["inputs"] = [i for i, inside in zip(lease["inputs"], where) if not inside]
        lease["value"] = sum(i["value"] for i in lease["inputs"])
        lease["formula"] = "the part outside total_debt"
        lease["flags"].append("partly_in_total_debt")
    elif "may_be_in_total_debt" in lease["flags"]:  # stated outside, and no debt line says it holds leases
        lease["flags"].remove("may_be_in_total_debt")


def balance_sheet_items(source):
    """total_debt, finance_lease_liabilities, preferred_equity, noncontrolling_interest."""
    names = ("total_debt", "finance_lease_liabilities", "preferred_equity", "noncontrolling_interest")
    sheet = lines.read_balance_sheet(source.sheet, source.filing["reportDate"])
    problem = None
    if sheet is None:
        problem = f"no balance sheet read from the {source.filing['form']}"
    elif not sheet["complete"]:
        problem = sheet["problem"]
    if problem:
        out = {n: figure(na_reason="not_extracted", na_detail=problem) for n in names}
    else:
        out = {}
        flags = ["includes_finance_leases"] if sheet["debt_includes_leases"] else []
        if found := source.instant(DEBT_TOTAL):  # the filer's own total
            out["total_debt"] = balance("total_debt", source, found)
            if sheet["debt"] and abs(sum(v for _, _, v in sheet["debt"]) - out["total_debt"]["value"]) > sheet["tolerance"]:
                out["total_debt"]["flags"].append("balance_sheet_debt_lines_differ")
        elif sheet["debt"]:
            out["total_debt"] = summed("total_debt", source, sheet["debt"], flags)
        elif (other := source.instant(DEBT_ELSEWHERE, above=0)):
            out["total_debt"] = figure(na_reason="not_extracted", na_detail=f"no debt line, but {other[0]} is tagged elsewhere")
        else:
            out["total_debt"] = zero(source, "no_debt_reported")
        for name, key in (("preferred_equity", "preferred"), ("noncontrolling_interest", "noncontrolling")):
            out[name] = summed(name, source, sheet[key], []) if sheet[key] else zero(source, "ev_item_not_reported")
        review_debt(out["total_debt"], source, sheet)
    # Finance leases are often only in the notes, so their absence from the balance sheet proves nothing.
    inside = bool(sheet and sheet["debt_includes_leases"])
    if sheet and sheet["leases"]:
        out["finance_lease_liabilities"] = summed("finance_lease_liabilities", source, sheet["leases"],
                                                  ["already_in_total_debt"] if inside else [])
    else:
        parts = [leased(source, t) for t in ("FinanceLeaseLiabilityCurrent", "FinanceLeaseLiabilityNoncurrent")]
        found = leased(source, "FinanceLeaseLiability") or leased(source, "CapitalLeaseObligations")
        found = found or (parts[0] + parts[1] if all(parts) else [])
        operating = sheet["operating"] if sheet else []
        if found and sheet and sheet["mixed_leases"]:
            out["finance_lease_liabilities"] = figure(
                na_reason="not_extracted", na_detail="the balance sheet adds operating and finance leases together")
        elif found and operating and sum(f["val"] for _, f in found) in (sum(operating), *operating):
            out["finance_lease_liabilities"] = figure(
                na_reason="not_extracted", na_detail="the tagged finance lease amount equals the operating lease lines")
        elif found:  # from the notes: the debt lines may hold it without saying so
            out["finance_lease_liabilities"] = summed("finance_lease_liabilities", source, [(tag, f["label"], f["val"]) for tag, f in found],
                                                      ["already_in_total_debt" if inside else "may_be_in_total_debt"])
        else:
            out["finance_lease_liabilities"] = figure(na_reason="missing_input",
                                                      na_detail="no finance lease amount tagged at the balance sheet date")
    return out


def review_debt(result, source, sheet):
    """Flag borrowing the rules did not add, and name the line. Nothing is added here."""
    if result["value"] is None:
        return
    counted = sum(v for _, _, v in sheet["debt"])
    covered = result["value"] - counted  # a filer's own total may already hold a line we did not pick
    named = [(label or tag, v) for tag, label, v in sheet["uncounted"] if v > covered + sheet["tolerance"]]
    for _, label, v, matched in lines.note_lines(source.tables, sheet, source.filing["reportDate"]):
        if v > covered + sheet["tolerance"] and not any(m in sheet["uncounted"] for m in matched):
            named.append((f"note: {label}", v))
    end = source.filing["reportDate"]
    named += [(f"{label} (inside {container})", v) for label, v, container in lines.breakdown_lines(source.tables, sheet, end)
              if v > covered + sheet["tolerance"]]
    # Debt tagged elsewhere in the filing that the figure does not reach, beyond disclosed discounts and costs.
    if tagged := source.instant_max(DEBT_TOTAL + DEBT_ELSEWHERE):
        tag, value = tagged[0], tagged[1]["val"]
        gap = value - result["value"]
        if gap > sheet["tolerance"] and not any(abs(gap - d) <= sheet["tolerance"] for d in lines.debt_discounts(source.tables, end)):
            result["flags"].append("debt_note_exceeds_balance_sheet")
            rows = lines.rows_equal_to(source.tables, end, gap, sheet["tolerance"])
            result["review"].append(f"{tag} is {value:,}, a gap of {gap:,}" + (f": {', '.join(rows)}" if rows else ""))
    if named:
        result["flags"].append("uncounted_borrowing_line")
        result["review"] += sorted({f"{label}: {v:,}" for label, v in named})
    if sheet["financing"]:
        result["flags"].append("financing_liability_to_review")
        result["review"] += [f"{label or tag}: {v:,}" for tag, label, v in sheet["financing"]]


def investments(source):
    """Current investments and marketable securities: balance sheet lines, or a note that places them in one."""
    end = source.filing["reportDate"]
    if not source.sheet:
        return figure(na_reason="not_extracted", na_detail=f"no balance sheet read from the {source.filing['form']}")
    face, noted = lines.short_term_investments(source.sheet, source.tables, end)
    if face or noted:
        return summed("short_term_investments", source, face + noted, ["short_term_investments_from_notes"] if noted else [])
    out = figure(0, "no current investments on the balance sheet", period=(None, end))
    if (tagged := source.instant_max(CURRENT_SECURITIES)) and tagged[1]["val"] > 0:
        out["flags"].append("short_term_investments_not_placed")
        out["review"].append(f"{tagged[0]} is tagged at {tagged[1]['val']:,} but no balance sheet line or breakdown holds it: not taken off")
    return out


def by_class(source, tag, end=None):
    """[(class member, count, date)] for a share tag, at `end` or the newest date it has.

    [] when it has no per-class values, or a class has two different ones or another dimension.
    """
    facts = [f for f in source.tagged[0] if f["tag"] == tag and f["unit"] == "shares" and f["members"]
             and (not end or f["end"] == end)]
    facts = [f for f in facts if f["end"] == max(x["end"] for x in facts)]
    if any([axis for axis, _ in f["members"]] != ["StatementClassOfStockAxis"] for f in facts):
        return []
    found = sorted({(f["members"][0][1], f["value"], f["end"]) for f in facts})
    return found if len({m for m, _, _ in found}) == len(found) else []


def added_classes(classes, source, texts):
    """The cover page's common classes added up: only if the filings say their economic rights are equal."""
    names = [notes.class_name(member) or member for member, _, _ in classes]
    held = [n for n, (_, value, _) in zip(names, classes) if value]  # an empty class needs no rights
    if len(held) > 1 and (any(notes.class_name(m) is None for m, v, _ in classes if v) or not notes.equal_rights(texts, held)):
        return figure(na_reason="missing_input", na_detail=f"the cover page lists {', '.join(held)} and no sentence in the "
                      "filings says their dividend and liquidation rights are identical, so they are not added up")
    tag, end = "dei:EntityCommonStockSharesOutstanding", classes[0][2]
    return figure(sum(v for _, v, _ in classes), "sum of the common share classes on the cover page",
                  [term(f"{n} shares", v, source.cite(tag, {"end": end}, n), "shares") for n, (_, v, _) in zip(names, classes)],
                  period=(None, end), flags=["share_classes_added"] if len(classes) > 1 else [])


def share_figures(annual, quarterly):
    """Shares outstanding from the latest filing's cover page, and disclosed options and RSUs.

    Company facts leave out per-class counts, so a company with several classes may show none: NA.
    """
    latest = quarterly or annual
    split = notes.split_signal(annual, quarterly)

    def one(name, source, tag, rows, unit, flags=()):
        if len({f["val"] for f in rows}) != 1 or rows[0]["val"] < 0:
            return figure(na_reason="missing_input", na_detail=f"no single {name} in the {source.filing['form']}")
        f = rows[0]
        return figure(f["val"], "as reported", [term(name, f["val"], source.cite(tag, f), unit)],
                      period=(None, f["end"]), flags=flags)

    out, name = {}, "shares_outstanding"
    sheet = [f for f in latest.company("us-gaap", "CommonStockSharesOutstanding", "shares")
             if f["end"] == latest.filing["reportDate"]]
    cover = latest.company("dei", "EntityCommonStockSharesOutstanding", "shares")
    classes = [] if cover else by_class(latest, "dei:EntityCommonStockSharesOutstanding")
    if not sheet:  # per-class balance sheet counts, only to check the cover page against
        parts = by_class(latest, "us-gaap:CommonStockSharesOutstanding", latest.filing["reportDate"])
        sheet = [{"val": sum(v for _, v, _ in parts), "end": latest.filing["reportDate"]}] if parts else []
    if cover:
        newest = [f for f in cover if f["end"] == max(c["end"] for c in cover)]
        out[name] = one(name, latest, "dei:EntityCommonStockSharesOutstanding", newest, "shares")
    elif classes:
        out[name] = added_classes(classes, latest, [s.tagged[2] for s in (quarterly, annual) if s])
        cover = classes
    else:
        out[name] = one(name, latest, "CommonStockSharesOutstanding", sheet, "shares", ["shares_from_balance_sheet"])
    if out[name]["value"] == 0:
        out[name] = figure(na_reason="missing_input", na_detail="the share count is zero")
    count = out[name]["value"]
    if count and cover and len({f["val"] for f in sheet}) == 1 and sheet[0]["val"]:
        if abs(count / sheet[0]["val"] - 1) > SHARE_GAP:
            out[name]["flags"].append("share_count_gap")
            out[name]["review"].append(f"cover page {count:,}; balance sheet {sheet[0]['val']:,}")
    if count and split:
        out[name]["flags"].append("possible_split")
        out[name]["review"].append(split)

    texts = [s.tagged[2] for s in (quarterly, annual) if s]
    status = notes.restricted_status(texts)
    read = {s: notes.awards(s, [SHARE_AWARD + "OptionsOutstandingNumber"], DILUTION["option_exercise_price"][0],
                            [DILUTION["rsus_outstanding"][0], SHARE_AWARD + "NonOptionEquityInstrumentsOutstandingNumber"],
                            count_restricted=status == "not_issued")
            for s in (quarterly, annual) if s}

    def award(name, kind):
        source = next((s for s, found in read.items() if found[kind] != []), latest)
        found, form = read[source], source.filing["form"]
        parts = found[kind]
        tag = found["unit_tag"] if kind == "units" else SHARE_AWARD + "OptionsOutstandingNumber"
        if parts == []:
            return source, None, figure(na_reason="missing_input", na_detail=f"no {name} tagged in the {form}")
        if parts is None:
            return source, None, figure(na_reason="not_extracted",
                                        na_detail=f"the {form} tags {name} only with dimensions that cannot be safely added")
        older = quarterly and source is annual
        if older and split:  # never mix pre-split awards with post-split shares
            return source, None, figure(na_reason="not_extracted",
                                        na_detail=f"{name} is only in the 10-K, and a split may have happened since: {split}")
        flags = ["dilution_from_annual_report"] if older else []
        restricted = found["restricted"] if kind == "units" else 0
        if restricted and count and restricted > count:  # the same scale error
            restricted = None
        if restricted != 0:
            flags.append({"issued": "restricted_stock_excluded", "not_issued": "restricted_stock_counted",
                          "unclear": "restricted_stock_unclear"}[status])
        if kind == "units" and found["cash"]:
            flags.append("cash_settled_excluded")
        value = sum(v for v, _ in parts)
        doubtful = 0  # performance restricted stock the tags do not mark: whether it is issued is not stated
        if kind == "units" and status != "not_issued" and value and notes.named_performance_restricted(texts, value):
            doubtful, value, parts = value, 0, [(0, ())]
            flags.append("restricted_stock_unclear")
        if count and value > count:  # seen: thousands tagged as millions
            return source, None, figure(na_reason="not_extracted",
                                        na_detail=f"{name} tagged in the {form} ({value:,}) exceeds shares outstanding")
        cite = lambda members: source.cite(tag, {"end": source.filing["reportDate"]}, notes.label(members))
        result = figure(value, "as reported" if len(parts) == 1 else "sum of the tagged parts",
                        [term(name, v, cite(m), "shares") for v, m in parts],
                        period=(None, source.filing["reportDate"]), flags=flags)
        if kind == "units":
            if value and any(notes.CASH_ONLY.search(t) for t in texts):  # the tags do not say which awards
                result["flags"].append("cash_settled_unclear")
            if status != "not_issued" and restricted != 0:
                result["restricted_left_out"] = restricted
            if doubtful:  # the ones left in doubt, not those the filing says are issued
                result["restricted_left_out"] = doubtful
        return source, parts, result

    source, parts, out["options_outstanding"] = award("options_outstanding", "options")
    name = "option_exercise_price"
    price_ = notes.exercise_price(parts, read[source]["prices"]) if parts else None
    if price_ is None:
        out[name] = figure(na_reason="missing_input", na_detail=f"no {name} for the options in the {source.filing['form']}")
    else:
        tag = DILUTION[name][0]
        out[name] = figure(price_, "as reported, weighted by options",
                           [term(name, price_, source.cite(tag, {"end": source.filing["reportDate"]}), "USD/shares")],
                           period=(None, source.filing["reportDate"]), flags=out["options_outstanding"]["flags"])
    out["rsus_outstanding"] = award("rsus_outstanding", "units")[2]
    return out


def financials(cik, filings, facts, documents, scope, as_of=None):
    """documents(filing) returns that filing's primary HTML, or None.

    scope says what is being valued: "company", "part" (a segment or a set of assets) or "unknown".
    The filer's figures are used only for "company"; there is no default, so a deal cannot inherit them.
    """
    if scope not in ("company", "part", "unknown"):
        raise ValueError(f"scope must be company, part or unknown, not {scope!r}")
    annual_filing, quarterly_filing = latest_reports(filings, as_of)
    if not annual_filing:
        raise ValueError(f"CIK {cik} has no 10-K" + (f" filed before {as_of}" if as_of else ""))
    head = {"cik": cik, "name": facts.get("entityName"), "currency": "USD", "as_of": as_of, "scope": scope,
            "filings": [f["accessionNumber"] for f in (annual_filing, quarterly_filing) if f]}
    if scope != "company":
        detail = ("the target is part of this company" if scope == "part"
                  else "not known whether the target is the whole company") + "; the parent's figures are not used"
        out = {n: figure(na_reason="segment_only", na_detail=detail) for n in FIGURES}
        for n in ("ebitda", "net_debt"):
            out[n].update(review_status="needs_review", lines=[])
        return {**head, **out}
    annual = Source(facts, annual_filing, cik, documents(annual_filing))
    quarterly = Source(facts, quarterly_filing, cik, documents(quarterly_filing)) if quarterly_filing else None
    sources = [s for s in (annual, quarterly) if s]
    known = {r["accessionNumber"]: r for r in filing_rows(filings) if not as_of or r["filingDate"] < as_of}
    for s in sources:
        s.known = known
    flows = {name: on_statement(ltm(name, tags, annual, quarterly), sources) for name, tags in FLOWS.items()}
    flows["revenue"] = omitted_revenue(flows["revenue"], annual, quarterly)
    if flows["operating_income"]["value"] is None:  # no tagged line in one of the filings
        flows["operating_income"] = calculated_operating_income(annual, quarterly) or flows["operating_income"]
    minority = [i["name"] for i in flows["net_income"]["inputs"] if i["citation"]["xbrl_tag"] == "us-gaap:ProfitLoss"
                and any(f["val"] for s in sources for t in ("NetIncomeLossAttributableToNoncontrollingInterest", "MinorityInterest")
                        for f in s.all(t))]
    if minority:
        flows["net_income"]["flags"].append("includes_noncontrolling_interest")
    da = depreciation(annual, quarterly)
    sheet = quarterly or annual
    items = balance_sheet_items(sheet)
    settle_leases(items, sources)
    total_debt = items["total_debt"]
    dividends = preferred_dividends(annual, quarterly, items["preferred_equity"])
    found, restricted = sheet.instant(CASH), []
    if not found:  # only as a line of the balance sheet: the cash flow statement uses the same tag
        for row in sheet.sheet or []:
            fact = lines.money(row, end=sheet.filing["reportDate"])
            if fact and lines.name(fact["tag"]) == RESTRICTED_CASH:
                found, restricted = sheet.instant([RESTRICTED_CASH]), ["cash_includes_restricted_cash"]
                break
    cash = balance("cash", sheet, found)
    cash["flags"] += restricted
    if found and (line := lines.printed_cash(sheet.sheet, sheet.filing["reportDate"], cash["value"])):
        cash = summed("cash", sheet, [line], restricted)
    cash = on_statement(cash, sources)
    securities = investments(sheet)
    return {
        **head,
        "revenue": flows["revenue"],
        "operating_income": flows["operating_income"],
        "depreciation_amortization": da,
        "ebitda": {**total("operating_income + depreciation_amortization",
                           [("operating_income", 1, flows["operating_income"]), ("depreciation_amortization", 1, da)],
                           flags=flows["operating_income"]["flags"] + da["flags"]),
                   "basis": "calculated"},
        "preferred_dividends": dividends,
        "net_income": to_common(flows["net_income"], dividends),  # available to common shareholders
        **items,
        **share_figures(annual, quarterly),
        "cash": cash,
        "short_term_investments": securities,
        "net_debt": total("total_debt − cash − short_term_investments",
                          [("total_debt", 1, total_debt), ("cash", -1, cash), ("short_term_investments", -1, securities)],
                          flags=total_debt["flags"] + cash["flags"] + securities["flags"]),
    }


# ---- valuation: enterprise value, multiples, averages and implied value (docs/DATA_MODEL.md)

NEAR_ZERO = 0.02  # EBITDA or net income under this share of revenue is flagged (provisional)
NOT_MEANINGFUL_SHARE = 0.01  # and under this share, EV/EBITDA and P/E are NM
MIN_FOR_AVERAGE = 3  # fewer usable multiples give no average and no implied value
MIN_FOR_RANGE = 4  # fewer usable multiples give no quartile range (the docs set no minimum)
MIN_FOR_SENSITIVITY = MIN_FOR_AVERAGE + 1  # leaving one out must leave enough to average
OLD_PRICE_DAYS = 30  # a price dated longer ago than this is flagged (provisional)
BRIDGE = ("net_debt", "preferred_equity", "noncontrolling_interest", "finance_lease_liabilities")
METRICS = {"ev_ebitda": "ebitda", "ev_revenue": "revenue", "pe": "net_income"}
AVERAGE_KEYS = {"harmonic": "harmonic_mean", "median": "median", "mean": "mean"}


def entered(value, note, unit="currency", currency="USD"):
    """A figure a person typed in. Without a note saying where it came from it is not used."""
    if value is None:
        return figure(na_reason="missing_input", na_detail="not entered")
    if not (note or "").strip():
        return figure(na_reason="missing_input", na_detail="entered without a source note")
    if unit != "shares" and currency != "USD":
        return figure(na_reason="currency_mismatch", na_detail=f"entered in {currency}; only USD")
    return figure(value, "entered", [term("entered", value, {"source_type": "user_input", "note": note}, unit, currency)])


def price(value, day, note, currency="USD", as_of=None):
    """A share price a person typed in, with its date and source."""
    if value is None or value <= 0 or not day or not (note or "").strip():
        return figure(na_reason="no_price", na_detail="a price above zero, its date and a source note are all needed")
    if currency != "USD":
        return figure(na_reason="currency_mismatch", na_detail=f"price in {currency}, figures in USD")
    citation = {"source_type": "user_input", "note": note, "price_date": day}
    old = as_of and (date.fromisoformat(as_of) - date.fromisoformat(day)).days > OLD_PRICE_DAYS
    return figure(value, "entered", [term("price", value, citation, "USD/shares")], period=(None, day),
                  flags=["old_price"] if old else [])


def part(company, name):
    """A company's figure, or NA saying it was not given."""
    return company.get(name) or figure(na_reason="missing_input", na_detail="not given")


def merged(figures, key, extra=()):
    return list(dict.fromkeys([x for f in figures for x in f[key]] + list(extra)))


def derived(formula, named, value=None, na_reason=None, na_detail=None, flags=(), review=(), unit="currency"):
    """A calculated figure. It carries each input, with its sources and flags, under "inputs"."""
    figures = [f for _, f in named]
    # a calculated input says its own unit; a raw one has its source term's
    inputs = [{**term(name, f["value"], unit=f.get("unit") or (f["inputs"][0]["unit"] if f["inputs"] else "currency")),
               "from": f} for name, f in named]
    return {**figure(value, formula, inputs, na_reason, na_detail, flags=merged(figures, "flags", flags),
                     review=merged(figures, "review", review)), "unit": unit}


def combine(formula, named, calculate, flags=(), review=(), unit="currency"):
    """calculate(*values), or NA/NM naming the first input that stops it. Missing comes before not meaningful."""
    bad = sorted((x for x in named if x[1]["value"] is None), key=lambda x: x[1]["status"] != "NA")
    if bad:
        name, f = bad[0]
        return derived(formula, named, na_reason=f["na_reason"], na_detail=f"{name}: {f['na_detail']}",
                       flags=flags, review=review, unit=unit)
    return derived(formula, named, calculate(*(f["value"] for _, f in named)), flags=flags, review=review, unit=unit)


def share_count(company, price_):
    """Shares outstanding plus disclosed dilution: RSUs in full, options by the treasury stock method.

    A subject company may give dilutive_shares instead. Dilution that is not disclosed is flagged, never silent.
    """
    named = [("shares_outstanding", part(company, "shares_outstanding"))]
    if part(company, "dilutive_shares")["value"] is not None:
        named.append(("dilutive_shares", company["dilutive_shares"]))
        return combine("shares_outstanding + dilutive_shares", named, lambda s, d: s + d, unit="shares")
    options, strike, rsus = (part(company, n) for n in ("options_outstanding", "option_exercise_price", "rsus_outstanding"))
    missing = [f"{n}: {f['na_detail']}" for n, f in (("options_outstanding", options), ("rsus_outstanding", rsus))
               if f["value"] is None]
    flags = ["dilution_missing"] if missing else []
    if len(missing) == 2:
        flags.append("basic_shares_only")
    if rsus["value"] is not None:
        named.append(("rsus_outstanding", rsus))
    if options["value"]:
        named += [("options_outstanding", options), ("option_exercise_price", strike), ("price", price_)]

    def count(shares, *_):
        extra = rsus["value"] or 0
        if options["value"]:
            extra += options["value"] * max(price_["value"] - strike["value"], 0) / price_["value"]
        return shares + extra

    formula = "shares_outstanding + RSUs + options × (price − exercise price) ÷ price"
    result = combine("basic shares only" if len(missing) == 2 else formula, named, count,
                     flags=flags, review=missing, unit="shares")
    if result["value"]:  # what the doubtful awards would change
        share = lambda n: f"{n:,} shares ({n / result['value']:.1%} of the share count)"
        if "restricted_stock_unclear" in rsus["flags"]:
            n = rsus.get("restricted_left_out")
            result["review"].append("restricted shares left out; the tagged number cannot be used (it cannot be added up, or exceeds shares outstanding)" if n is None
                                    else f"{n:,} restricted shares left out; counting them would add {share(n)}")
        if "cash_settled_unclear" in rsus["flags"]:
            result["review"].append(f"{rsus['value']:,} unit awards counted may include cash-only ones; "
                                    f"without them the count would be up to {share(rsus['value'])} lower")
    if {"dilution_missing", "share_count_gap", "possible_split", "restricted_stock_unclear",
            "cash_settled_unclear"} & set(result["flags"]):
        result["review_status"] = "needs_review"
    return result


def bridge(company):
    """net_debt + preferred + minority interest + finance leases. Any missing part makes it NA."""
    debt_flags = part(company, "net_debt")["flags"]
    leases = part(company, "finance_lease_liabilities")
    # never count a lease twice (operating leases are never added: US GAAP)
    inside = "partly_in_total_debt" not in leases["flags"] and (  # then the value is only the part outside
        "includes_finance_leases" in debt_flags or "already_in_total_debt" in leases["flags"])
    named = [(n, part(company, n)) for n in BRIDGE if not (inside and n == "finance_lease_liabilities")]
    flags = ["includes_finance_leases"] if inside else []
    return combine(" + ".join(n for n, _ in named), named, lambda *v: sum(v), flags=flags)


def chosen_ebitda(company):
    """(figure, basis): operating income + D&A, else company-adjusted EBITDA, labelled."""
    calculated, adjusted = part(company, "ebitda"), part(company, "adjusted_ebitda")
    if calculated["value"] is None and adjusted["value"] is not None:
        return adjusted, "company_adjusted"
    return calculated, "calculated" if calculated["value"] is not None else None


def near_zero(name, driver, revenue):
    if name == "revenue" or driver["value"] is None or driver["value"] <= 0:
        return []
    if revenue["value"] is None:
        return ["near_zero_not_checked"]
    return ["near_zero_denominator"] if driver["value"] < NEAR_ZERO * revenue["value"] else []


def denominator(name, driver):
    """The driver, turned into NM when it is zero or negative."""
    if driver["value"] is None or driver["value"] > 0:
        return driver
    reason = "zero_denominator" if driver["value"] == 0 else "negative_denominator"
    return {**driver, "value": None, "status": "NM", "na_reason": reason,
            "na_detail": f"{name} is {driver['value']:,}"}


def too_thin(name, driver, revenue):
    """EBITDA or net income above zero but under 1% of revenue, turned into NM. Unchanged without a revenue."""
    value, sales = driver["value"], revenue["value"]
    if value is None or sales is None or not 0 < value < NOT_MEANINGFUL_SHARE * sales:
        return driver
    return {**driver, "value": None, "status": "NM", "na_reason": "denominator_under_1pct",
            "na_detail": f"{name} is {value:,}, under 1% of revenue ({sales:,})"}


def ratio(name, top_name, top, bottom_name, bottom, flags, revenue=None):
    """top ÷ bottom. NA if either is missing, then NM for a zero, negative or (with revenue) thin denominator, or
    a zero or negative numerator."""
    driver = denominator(bottom_name, bottom)
    if revenue:
        driver = too_thin(bottom_name, driver, revenue)
        if driver["na_reason"] == "denominator_under_1pct":
            flags = []  # "extreme" is about a multiple that is shown
    named = [(top_name, top), (bottom_name, driver)]
    formula = f"{top_name} ÷ {bottom_name}"
    if top["value"] is not None and top["value"] <= 0 and named[1][1]["value"] is not None:
        return derived(formula, named, na_reason="negative_numerator", na_detail=f"{top_name} is {top['value']:,}",
                       flags=flags, unit="ratio")
    return combine(formula, named, lambda t, b: t / b, flags=flags, unit="ratio")


def multiples(company, price_=None):
    """Enterprise value and the three multiples for one company at an entered price."""
    price_ = price_ or company.get("price") or price(None, None, None)
    shares = share_count(company, price_)
    cap = combine("price × share_count", [("price", price_), ("share_count", shares)], lambda p, s: p * s)
    ev = combine("market_cap + ev_bridge", [("market_cap", cap), ("ev_bridge", bridge(company))], lambda c, b: c + b)
    ev["review_status"] = "needs_review"  # built from unverified figures; only a person can verify it
    ebitda, basis = chosen_ebitda(company)
    revenue, income = part(company, "revenue"), part(company, "net_income")
    return {
        "name": company.get("name"), "ebitda_basis": basis, "share_count": shares, "market_cap": cap,
        "enterprise_value": ev,
        "ev_revenue": ratio("ev_revenue", "enterprise_value", ev, "revenue", revenue, []),
        "ev_ebitda": ratio("ev_ebitda", "enterprise_value", ev, "ebitda", ebitda, near_zero("ebitda", ebitda, revenue), revenue),
        "pe": ratio("pe", "market_cap", cap, "net_income", income, near_zero("net_income", income, revenue), revenue),
    }


def quantile(values, p):
    """Inclusive quantile, as Excel QUARTILE.INC and pandas' default."""
    s = sorted(values)
    at = (len(s) - 1) * p
    low = int(at)
    return s[low] + (s[min(low + 1, len(s) - 1)] - s[low]) * (at - low)


def average(values, method):
    if method == "harmonic":
        return len(values) / sum(1 / v for v in values)
    if method == "mean":
        return sum(values) / len(values)
    return quantile(values, 0.5)


def statistic(formula, used, needed, calculate, flags=()):
    """A figure over the usable multiples, or NA too_few_values. used: (name, multiple figure)."""
    if len(used) < needed:
        return derived(formula, used, na_reason="too_few_values",
                       na_detail=f"{len(used)} usable, {needed} needed", flags=flags, unit="ratio")
    return derived(formula, used, calculate([f["value"] for _, f in used]), flags=flags, unit="ratio")


def unverified(figures):
    return sum(f["value"] is not None and f.get("review_status") != "verified" for f in figures)


def valuation(peers, subject, metric, average_method="harmonic"):
    """Peer multiples, their averages and what the chosen average implies for the subject.

    peers: company dicts (as financials() returns, or entered figures) with "price" and, optionally, "included".
    Full precision throughout; round only for display.
    """
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {', '.join(METRICS)}, not {metric!r}")
    if average_method not in AVERAGE_KEYS:
        raise ValueError(f"average_method must be harmonic, median or mean, not {average_method!r}")
    driver_name = METRICS[metric]
    included = [p for p in peers if p.get("included", True)]
    rows = []
    for peer in included:
        m = multiples(peer)
        rows.append({**m, "multiple": m[metric]})
    used_pairs = [(p, r) for p, r in zip(included, rows) if r["multiple"]["value"] is not None]
    used = [(r["name"], r["multiple"]) for _, r in used_pairs]

    driver, basis = chosen_ebitda(subject) if driver_name == "ebitda" else (part(subject, driver_name), None)
    bases = {r["ebitda_basis"] for _, r in used_pairs} | ({basis} if basis else set())
    flags = ["mixed_ebitda_basis"] if metric == "ev_ebitda" and len(bases) > 1 else []

    averages = {key: statistic(f"{method} of the usable multiples", used, MIN_FOR_AVERAGE,
                               lambda v, m=method: average(v, m), flags)
                for method, key in AVERAGE_KEYS.items()}
    q1, q3 = (statistic(f"quartile {p} (inclusive)", used, MIN_FOR_RANGE, lambda v, p=p: quantile(v, p), flags)
              for p in (0.25, 0.75))
    chosen = averages[AVERAGE_KEYS[average_method]]
    if q1["value"] is not None and not q1["value"] <= chosen["value"] <= q3["value"]:
        flags = flags + ["average_outside_range"]

    owed, shares = bridge(subject), share_count(subject, subject.get("price") or price(None, None, None))
    driven = denominator(driver_name, driver)
    near = near_zero(driver_name, driver, part(subject, "revenue"))

    def implied(multiple):
        """(enterprise value, equity value, value per share) at this multiple."""
        named = [("multiple", multiple), (driver_name, driven)]
        value = combine(f"multiple × {driver_name}", named, lambda m, d: m * d, flags=near)
        if metric == "pe":
            equity = value
            ev = combine("implied_equity_value + ev_bridge", [("implied_equity_value", equity), ("ev_bridge", owed)],
                         lambda e, b: e + b)
        else:
            ev = value
            equity = combine("implied_enterprise_value − ev_bridge",
                             [("implied_enterprise_value", ev), ("ev_bridge", owed)], lambda e, b: e - b)
        if equity["value"] is not None and equity["value"] < 0:
            equity["flags"].append("negative_equity")
        per_share = combine("implied_equity_value ÷ share_count",
                            [("implied_equity_value", equity), ("share_count", shares)], lambda e, s: e / s, unit="USD/shares")
        return ev, equity, per_share

    ev, equity, per_share = implied(chosen)

    loo, multiples_without = [], []
    if len(used) >= MIN_FOR_SENSITIVITY:
        for i, (name, _) in enumerate(used):
            rest = used[:i] + used[i + 1:]
            without = statistic(f"{average_method} without {name}", rest, MIN_FOR_AVERAGE,
                                lambda v: average(v, average_method), flags)
            loo.append((f"value per share without {name}", implied(without)[2]))
            multiples_without.append((f"multiple without {name}", without))
    ends = {}
    for key, pick in (("multiple_without_low", min), ("multiple_without_high", max)):
        ends[key] = statistic(f"{pick.__name__} multiple, leaving one peer out", multiples_without, 1, pick, flags) if loo else \
            statistic("leave one peer out", used, MIN_FOR_SENSITIVITY, pick, flags)
    for key, pick in (("sensitivity_low", min), ("sensitivity_high", max)):
        if not loo:
            ends[key] = derived("leave one peer out", used, na_reason="too_few_values",
                                na_detail=f"{len(used)} usable, {MIN_FOR_SENSITIVITY} needed", unit="USD/shares")
            continue
        stopped = next((f for _, f in loo if f["value"] is None), None)
        ends[key] = stopped or derived(f"{pick.__name__} value per share, leaving one peer out",
                                       loo, pick(f["value"] for _, f in loo),
                                       unit="USD/shares")

    low, high = implied(q1), implied(q3)
    for name, found in (("range_low", low), ("range_high", high)):
        ends[f"{name}_enterprise_value"], ends[f"{name}_equity_value"], ends[name] = found

    # The figures behind this result that no person has checked. P/E multiples use neither.
    subjects_debt = [part(subject, "net_debt")]
    peer_debt = [part(p, "net_debt") for p, _ in used_pairs] if metric != "pe" else []
    ebitdas = [chosen_ebitda(p)[0] for p, _ in used_pairs] + [driver] if metric == "ev_ebitda" else []
    counts = [r["share_count"] for _, r in used_pairs] + [shares]
    return {
        "metric": metric, "average_method": average_method, "currency": "USD",
        "rows": rows, "n_used": len(used), "n_total": len(rows), "flags": flags, **averages, "q1": q1, "q3": q3,
        "implied_enterprise_value": ev, "implied_equity_value": equity, "implied_value_per_share": per_share,
        **ends,
        "needs_review": {"ebitda": unverified(ebitdas), "net_debt": unverified(peer_debt + subjects_debt),
                         "share_count": sum(f.get("review_status") == "needs_review" for f in counts)},
    }
