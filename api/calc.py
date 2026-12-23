"""LTM revenue, EBITDA, net income, net debt and the other EV items from SEC filings.

Revenue, operating income, net income and cash come from company facts. D&A, debt and the other EV items
come from the filing's own cash flow statement and balance sheet (api/lines.py). Everything is picked
by the accession number of one 10-K and one 10-Q and matched by period dates, never by `fy` or `fp`.
Values are whole USD, never rounded. A missing input is NA with a reason.
Rules: docs/research/sec-financials-rules.md.
"""
import re
from datetime import date

from . import lines
from .ingest import statements
from .ingest.edgar import latest_reports

# First tag present wins. Totals come before narrower tags.
FLOWS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax",
                "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
}
DA_COMBINED = ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet"]
CASH = ["CashAndCashEquivalentsAtCarryingValue", "Cash"]
RESTRICTED_CASH = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
DEBT_TOTAL = ["DebtLongtermAndShorttermCombinedAmount"]
# Debt balances that rule out "no debt" if tagged anywhere in the filing.
DEBT_ELSEWHERE = ["LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings",
                  "NotesPayable", "LineOfCredit", "ConvertibleDebt", "ConvertibleNotesPayable", "SecuredDebt", "UnsecuredDebt",
                  "SeniorNotes", "CommercialPaper", "OtherLongTermDebt", "DebtInstrumentCarryingAmount"]
FIGURES = ["revenue", "operating_income", "depreciation_amortization", "ebitda", "net_income", "total_debt",
           "finance_lease_liabilities", "preferred_equity", "noncontrolling_interest", "cash", "net_debt"]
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
        tables = statements.parse(document) if document else []
        self.tables = tables
        self.sheet = statements.balance_sheet(tables)
        self.flow = statements.cash_flow(tables)
        self.income = statements.income_statement(tables)
        self.made = {}  # facts built from statement lines, keyed by a made-up tag

    def all(self, tag):
        if tag in self.made:
            return self.made[tag]
        return [f for f in self.gaap.get(tag, {}).get("units", {}).get("USD", []) if f["accn"] == self.filing["accessionNumber"]]

    def cite(self, tag, fact, label=None):
        accession = self.filing["accessionNumber"]
        return {"accession_number": accession, "form": self.filing["form"], "filed_date": self.filing["filingDate"],
                "xbrl_tag": tag if ":" in tag else f"us-gaap:{tag}", "label": label, "period_start": fact.get("start"), "period_end": fact["end"],
                "document_url": f"https://www.sec.gov/Archives/edgar/data/{self.cik}/{accession.replace('-', '')}/{self.filing['primaryDocument']}",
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


def figure(value=None, formula=None, inputs=(), na_reason=None, na_detail=None, period=(None, None), flags=(), review=()):
    """na_reason is a code from DATA_MODEL.md; na_detail says what was missing."""
    return {"value": value, "status": "NA" if value is None else "ok", "na_reason": na_reason, "na_detail": na_detail, "formula": formula,
            "inputs": list(inputs), "period_start": period[0], "period_end": period[1], "flags": list(flags),
            "review": list(review)}  # lines a flag is about, for a person to read


def term(name, value, citation=None):
    return {"name": name, "value": value, "unit": "currency", "currency": "USD", "citation": citation}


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
        parts = [source.instant([t]) for t in ("FinanceLeaseLiabilityCurrent", "FinanceLeaseLiabilityNoncurrent")]
        found = [source.instant(["FinanceLeaseLiability", "CapitalLeaseObligations"])]
        found = found if found[0] else parts if all(parts) else []
        operating = sheet["operating"] if sheet else []
        if found and sheet and sheet["mixed_leases"]:
            out["finance_lease_liabilities"] = figure(
                na_reason="not_extracted", na_detail="the balance sheet adds operating and finance leases together")
        elif found and operating and sum(f["val"] for _, f in found) in (sum(operating), *operating):
            out["finance_lease_liabilities"] = figure(
                na_reason="not_extracted", na_detail="the tagged finance lease amount equals the operating lease lines")
        elif found:  # from the notes: the debt lines may hold it without saying so
            out["finance_lease_liabilities"] = summed("finance_lease_liabilities", source, [(tag, None, f["val"]) for tag, f in found],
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
    total_debt = items["total_debt"]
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
    return {
        **head,
        "revenue": flows["revenue"],
        "operating_income": flows["operating_income"],
        "depreciation_amortization": da,
        "ebitda": {**total("operating_income + depreciation_amortization",
                           [("operating_income", 1, flows["operating_income"]), ("depreciation_amortization", 1, da)],
                           flags=flows["operating_income"]["flags"] + da["flags"]),
                   "basis": "calculated"},
        "net_income": flows["net_income"],
        **items,
        "cash": cash,
        "net_debt": total("total_debt − cash", [("total_debt", 1, total_debt), ("cash", -1, cash)],
                          flags=total_debt["flags"] + cash["flags"]),
    }
