"""LTM revenue, EBITDA, net income and net debt from SEC company facts.

Pure functions over two things EDGAR returns: the filing list and company facts. Facts are picked by
the accession number of one 10-K and one 10-Q and matched by period dates, never by `fy` or `fp`.
Values are whole USD, never rounded. A missing input is NA with a reason, never zero.
"""
from datetime import date

from .ingest.edgar import latest_reports

# First tag present wins. Totals come before narrower tags.
FLOWS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax",
                "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
}
DA_COMBINED = ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet"]
DA_PARTS = ["Depreciation", "AmortizationOfIntangibleAssets"]  # both or neither
CASH = ["CashAndCashEquivalentsAtCarryingValue", "Cash"]
DEBT_TOTAL = ["DebtLongtermAndShorttermCombinedAmount"]
DEBT_NONCURRENT = ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "ConvertibleDebtNoncurrent"]
DEBT_CURRENT = ["DebtCurrent", "LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent", "ConvertibleDebtCurrent"]
# Debt tags the rules do not add, because each may or may not sit inside a tag that is added. Their presence is flagged.
DEBT_OTHER = ["CommercialPaper", "NotesPayable", "SecuredDebt", "UnsecuredDebt", "OtherLongTermDebt", "OtherShortTermBorrowings",
              "LineOfCredit", "ConvertibleNotesPayable", "SeniorNotes"]
DAYS = 7  # tolerance for 52/53-week years


def near(a, b, shift=0):
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days - shift) <= DAYS


def length(f):
    return (date.fromisoformat(f["end"]) - date.fromisoformat(f["start"])).days


class Source:
    """Facts from one filing."""

    def __init__(self, facts, filing, cik):
        self.gaap = facts.get("facts", {}).get("us-gaap", {})
        self.filing, self.cik = filing, cik

    def all(self, tag):
        return [f for f in self.gaap.get(tag, {}).get("units", {}).get("USD", []) if f["accn"] == self.filing["accessionNumber"]]

    def cite(self, tag, fact):
        accession = self.filing["accessionNumber"]
        return {"accession_number": accession, "form": self.filing["form"], "filed_date": self.filing["filingDate"],
                "xbrl_tag": f"us-gaap:{tag}", "period_start": fact.get("start"), "period_end": fact["end"],
                "document_url": f"https://www.sec.gov/Archives/edgar/data/{self.cik}/{accession.replace('-', '')}/{self.filing['primaryDocument']}",
                "passage": None}  # TODO: find the passage (DATA_MODEL citations)

    def instant(self, tags):
        """(tag, fact) at the balance sheet date, or None."""
        for tag in tags:
            for f in self.all(tag):
                if "start" not in f and f["end"] == self.filing["reportDate"]:
                    return tag, f
        return None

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


def figure(value=None, formula=None, inputs=(), na_reason=None, na_detail=None, period=(None, None), flags=()):
    """na_reason is a code from DATA_MODEL.md; na_detail says what was missing."""
    return {"value": value, "status": "NA" if value is None else "ok", "na_reason": na_reason, "na_detail": na_detail, "formula": formula,
            "inputs": list(inputs), "period_start": period[0], "period_end": period[1], "flags": list(flags)}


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


def total(formula, named, flags=()):
    """Sum of (name, sign, figure); NA if any part is NA."""
    for name, _, f in named:
        if f["value"] is None:
            return figure(na_reason=f["na_reason"], na_detail=f"{name}: {f['na_detail']}", formula=formula)
    first = named[0][2]
    return figure(sum(sign * f["value"] for _, sign, f in named), formula,
                  [{**term(name, f["value"]), "from": f} for name, _, f in named],
                  period=(first["period_start"], first["period_end"]), flags=flags)


def depreciation(annual, quarterly):
    found = [ltm("depreciation_amortization", [tag], annual, quarterly) for tag in DA_COMBINED]
    if usable := [f for f in found if f["value"] is not None]:
        return max(usable, key=lambda f: f["value"])  # a filer with several uses the narrower ones for part of the total
    parts = [(tag, 1, ltm(tag, [tag], annual, quarterly)) for tag in DA_PARTS]
    return total(" + ".join(DA_PARTS), parts, flags=["da_summed_from_two_tags"])  # one tag may already hold both


def balance(name, source, found):
    if not found:
        return figure(na_reason="missing_input", na_detail=f"no {name} tag on the balance sheet")
    tag, f = found
    return figure(f["val"], "as reported", [term(name, f["val"], source.cite(tag, f))], period=(None, f["end"]))


def debt(source):
    """A total tag, or noncurrent plus current. A missing tag does not prove zero."""
    if found := source.instant(DEBT_TOTAL):
        return balance("total_debt", source, found)
    parts, flags = [], []
    if noncurrent := source.instant(DEBT_NONCURRENT):
        parts.append(noncurrent)
        if current := source.instant(DEBT_CURRENT):
            parts.append(current)
        else:
            flags.append("current_debt_not_reported")
    elif whole := source.instant(["LongTermDebt"]):  # already includes the current portion
        parts.append(whole)
    if not any(tag == "DebtCurrent" for tag, _ in parts) and (short := source.instant(["ShortTermBorrowings"])):
        if not any(tag in DEBT_CURRENT and f["val"] == short[1]["val"] for tag, f in parts):  # else one line, tagged twice
            parts.append(short)
    if parts and parts[0][0] == "LongTermDebt" and (other := source.instant(["DebtCurrent", "ConvertibleDebtCurrent"])):
        # It may or may not be inside LongTermDebt, and guessing either way can be wrong.
        return figure(na_reason="not_extracted", na_detail=f"cannot tell whether {other[0]} is inside LongTermDebt")
    if not any(tag in DEBT_NONCURRENT or tag == "LongTermDebt" for tag, _ in parts):
        detail = "only current debt is tagged" if parts or source.instant(DEBT_CURRENT) else "no debt tag on the balance sheet"
        return figure(na_reason="missing_input", na_detail=detail)
    if any(source.instant([tag]) for tag in DEBT_OTHER):
        flags.append("other_debt_tag_present")
    if any("CapitalLease" in tag for tag, _ in parts):
        flags.append("includes_finance_leases")
    return figure(sum(f["val"] for _, f in parts), " + ".join(tag for tag, _ in parts),
                  [term(tag, f["val"], source.cite(tag, f)) for tag, f in parts], period=(None, parts[0][1]["end"]), flags=flags)


def financials(cik, filings, facts, as_of=None):
    annual_filing, quarterly_filing = latest_reports(filings, as_of)
    if not annual_filing:
        raise ValueError(f"CIK {cik} has no 10-K" + (f" filed before {as_of}" if as_of else ""))
    annual = Source(facts, annual_filing, cik)
    quarterly = Source(facts, quarterly_filing, cik) if quarterly_filing else None
    flows = {name: ltm(name, tags, annual, quarterly) for name, tags in FLOWS.items()}
    da = depreciation(annual, quarterly)
    sheet = quarterly or annual
    total_debt, cash = debt(sheet), balance("cash", sheet, sheet.instant(CASH))
    return {
        "cik": cik, "name": facts.get("entityName"), "currency": "USD", "as_of": as_of,
        "filings": [f["accessionNumber"] for f in (annual_filing, quarterly_filing) if f],
        "revenue": flows["revenue"],
        "operating_income": flows["operating_income"],
        "depreciation_amortization": da,
        "ebitda": {**total("operating_income + depreciation_amortization",
                           [("operating_income", 1, flows["operating_income"]), ("depreciation_amortization", 1, da)], flags=da["flags"]),
                   "basis": "calculated"},
        "net_income": flows["net_income"],
        "total_debt": total_debt,
        "cash": cash,
        "net_debt": total("total_debt − cash", [("total_debt", 1, total_debt), ("cash", -1, cash)], flags=total_debt["flags"]),
    }
