"""Read the balance sheet and cash flow statement out of an inline XBRL 10-K or 10-Q.

Company facts say what was tagged, not which statement it sits on or what the line is called.
"""
import re
from html import unescape
from html.parser import HTMLParser


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.contexts, self.tables, self.stack = {}, [], []  # stack: open tables
        self.units, self.unit = {}, None
        self.context = self.field = None
        self.open = []  # open ix:nonFraction elements
        self.every, self.axis = [], None  # all facts, in tables or not; the dimension being read
        self.locations, self.location = [], None  # where the filer says a finance lease sits

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        tag = tag if tag.startswith("ix:") else tag.split(":")[-1]  # XBRL prefixes are the filer's choice
        if tag == "context":
            self.context = self.contexts[a["id"]] = {"start": None, "end": None, "dims": False, "members": []}
        elif tag in ("startdate", "enddate", "instant"):
            self.field = "start" if tag == "startdate" else "end"
        elif tag in ("explicitmember", "typedmember") and self.context:
            self.context["dims"] = True
            self.axis = a.get("dimension", "").split(":")[-1]
        elif tag == "unit":
            self.unit = a["id"]
            self.units[self.unit] = []
        elif tag == "measure" and self.unit:
            self.field = "measure"
        elif tag == "table":
            self.stack.append([])
            self.tables.append(self.stack[-1])
        elif tag == "tr" and self.stack:
            self.stack[-1].append({"cells": [], "facts": []})
        elif tag in ("td", "th") and self.stack and self.stack[-1]:
            self.stack[-1][-1]["cells"].append("")
        elif tag == "ix:nonfraction":
            row_text = "".join(self.stack[-1][-1]["cells"]) if self.stack and self.stack[-1] else ""
            # A credit is often only shown by a bracket outside the element, with no sign attribute.
            fact = {**a, "text": "", "bracketed": row_text.rstrip().endswith("(")}
            self.open.append(fact)
            self.every.append(fact)
            if self.stack and self.stack[-1]:
                row = self.stack[-1][-1]
                if len(row["cells"]) > 1:  # facts in the label cell are parentheticals
                    row["facts"].append(fact)

        elif tag == "ix:nonnumeric":
            name = a.get("name", "").split(":")[-1]
            if found := re.fullmatch(r"FinanceLeaseLiability(\w*?)StatementOfFinancialPositionExtensibleList", name):
                self.location = [found.group(1), ""]
                self.locations.append(self.location)

    def handle_endtag(self, tag):
        tag = tag if tag.startswith("ix:") else tag.split(":")[-1]
        if tag == "context":
            self.context = None
        elif tag == "unit":
            self.unit = None
        elif tag == "table" and self.stack:
            self.stack.pop()
        elif tag == "ix:nonfraction" and self.open:
            self.open.pop()
        elif tag == "ix:nonnumeric":
            self.location = None

    def handle_data(self, data):
        if self.location:
            self.location[1] += data.strip()
        if self.axis and self.context and data.strip():
            self.context["members"].append((self.axis, data.strip().split(":")[-1].removesuffix("Member")))
            self.axis = None
        if self.field == "measure" and self.unit and data.strip():
            self.units[self.unit].append(data.strip())
            self.field = None
        if self.field and self.context and data.strip():
            self.context[self.field] = data.strip()
            self.field = None
        for fact in self.open:
            fact["text"] += data
        if self.stack and self.stack[-1] and self.stack[-1][-1]["cells"]:
            self.stack[-1][-1]["cells"][-1] += data


def _number(fact):
    """Whole units, or None if the element is not a plain number."""
    text, fmt = fact["text"].strip().replace(",", "").replace("\xa0", ""), fact.get("format", "")
    if "zero" in fmt or text in ("-", "—", "–"):
        return 0
    if not re.fullmatch(r"\d+(\.\d+)?", text):
        return None
    value = round(float(text) * 10 ** int(fact.get("scale", 0)), 4)
    value = int(value) if value == int(value) else value
    return -value if fact.get("sign") == "-" else value


def _unit(fact):
    """The value of the last digit printed: "1,091.1" in millions is 100,000."""
    decimals = fact["text"].strip().partition(".")[2]
    return 10 ** int(fact.get("scale", 0)) / 10 ** len(decimals)


def parse(document):
    """Tables as lists of rows: {"label", "facts": [{tag, value, unit, start, end, dims}]}. USD amounts only."""
    p = _Parser()
    p.feed(document)
    tables = []
    for table in p.tables:
        rows = []
        for row in table:
            facts = []
            for f in row["facts"]:
                value, context = _number(f), p.contexts.get(f.get("contextref"))
                if value is not None and context and [m.split(":")[-1] for m in p.units.get(f.get("unitref"), [])] == ["USD"]:
                    facts.append({"tag": f["name"], "value": value, "unit": _unit(f), "bracketed": f["bracketed"], **context})
            label = next((" ".join(c.split()) for c in row["cells"] if c.strip()), "")
            rows.append({"label": label, "facts": facts})
        tables.append(rows)
    return tables


def _has(table, *names):
    return any(f["tag"] in names for row in table for f in row["facts"])


def _span(tables, last, first, reach):
    """Rows from the nearest table holding one of `first` through the first table holding one of `last`."""
    for j, table in enumerate(tables):
        if not _has(table, *last):
            continue
        for i in range(j, max(-1, j - reach - 1), -1):
            if _has(tables[i], *first):
                return [row for t in tables[i:j + 1] for row in t]
    return None


NET_INCOME = ["us-gaap:NetIncomeLoss", "us-gaap:ProfitLoss", "us-gaap:IncomeLossFromContinuingOperations",
              "us-gaap:IncomeLossFromContinuingOperationsIncludingPortionAttributableToNoncontrollingInterest"]


def own_net_income(row):
    """A net income line under the filer's own tag."""
    return bool(re.match(r"(consolidated )?net (income|loss|earnings)\b", row["label"], re.I)
                and any(re.search("NetIncomeLoss|ProfitLoss", f["tag"].split(":")[-1]) for f in row["facts"]))


def balance_sheet(tables):
    return _span(tables, ["us-gaap:LiabilitiesAndStockholdersEquity"], ["us-gaap:Assets"], 2)


def income_statement(tables):
    """The table with net income and income taxes, and the one before it in case the statement is split."""
    taxes = ["us-gaap:IncomeTaxExpenseBenefit",
             "us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
             "us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"]
    for j, table in enumerate(tables):
        if _has(table, "us-gaap:NetIncomeLoss", "us-gaap:ProfitLoss") and (_has(table, *taxes) or j and _has(tables[j - 1], *taxes)):
            return [row for t in tables[max(0, j - 1):j + 1] for row in t]
    # No tax line (common for loss-makers), or net income under the per-common-share tag.
    for j, table in enumerate(tables):
        if (_has(table, "us-gaap:NetIncomeLoss", "us-gaap:ProfitLoss", "us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic")
                and _has(table, "us-gaap:OperatingIncomeLoss", "us-gaap:OperatingExpenses", "us-gaap:CostsAndExpenses")):
            return [row for t in tables[max(0, j - 1):j + 1] for row in t]
    return None


def cash_flow(tables):
    financing = ["us-gaap:NetCashProvidedByUsedInFinancingActivities",
                 "us-gaap:NetCashProvidedByUsedInFinancingActivitiesContinuingOperations"]
    operating = ["us-gaap:NetCashProvidedByUsedInOperatingActivities",
                 "us-gaap:NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"]
    if found := _span(tables, financing, NET_INCOME, 3):
        return found
    # No financing line, or net income under the filer's own tag: net income through operating cash flow.
    for j, table in enumerate(tables):
        if _has(table, *operating):
            for i in range(j, max(-1, j - 2), -1):
                if _has(tables[i], *NET_INCOME) or any(own_net_income(r) for r in tables[i]):
                    return [row for t in tables[i:j + 1] for row in t]
    return None


def tagged(document):
    """Every number tagged anywhere, where finance leases are said to sit, and the filing's text.

    Returns (facts, [(part, balance sheet tag)], text). part is "", "Current" or "Noncurrent".
    """
    p = _Parser()
    p.feed(document)
    facts = []
    for f in p.every:
        value, context = _number(f), p.contexts.get(f.get("contextref"))
        if value is not None and context:
            unit = "/".join(m.split(":")[-1] for m in p.units.get(f.get("unitref"), []))
            facts.append({"tag": f["name"], "value": value, "unit": unit, **context})
    text = re.sub(r"(?s)<ix:header>.*?</ix:header>", " ", document)
    text = " ".join(unescape(re.sub(r"<[^>]+>", " ", text)).split())
    return facts, [(part, where.split("#")[-1]) for part, where in p.locations], text
