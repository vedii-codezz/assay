"""Which statement lines are D&A, debt, finance leases, preferred stock and minority interests.

Rows come from api/ingest/statements.py. The line's printed label counts as much as its tag, because
filers put totals under narrow tags and use their own tags.
"""
import re

from .ingest.statements import own_net_income

NET_INCOME = ("NetIncomeLoss", "ProfitLoss", "IncomeLossFromContinuingOperations",
              "IncomeLossFromContinuingOperationsIncludingPortionAttributableToNoncontrollingInterest")
# Amortization that is not D&A: financing costs, discounts, lease assets, contract and deferred items.
NOT_DA = re.compile(r"debt|financing|loan|discount|premium|deferred|issuance|right.of.use|\brou\b|operating lease|contract|"
                    r"pension|actuarial|prior service|hedg|swap|"
                    r"investment|securit|grant|research|prepa|commission|content|inventor|stock|compensation|liabilit|accretion|cloud", re.I)
DEBT_TAG = re.compile(r"Debt|Borrowing|NotesPayable|LoansPayable|NotesAndLoans|LineOfCredit|CreditFacility|SecuredLoans|CommercialPaper|SeniorNotes|ConvertibleNotes")
DEBT_LABEL = re.compile(r"\bdebt\b|borrowing|notes? payable|loans? payable|line of credit|credit facilit|revolving|term loan|"
                        r"(senior|convertible|secured|unsecured)\b[^,]{0,30}\bnotes\b|commercial paper|secured loans?|"
                        r"\bloans, net|debentures?|mortgages? (payable|notes?)|bonds payable|insurance (premium )?(loan|financ)|premium financ", re.I)
NOT_DEBT = re.compile(r"interest|deferred|receivable|issuance|securities|derivative|warrant|operating lease|tax", re.I)
QUALIFIER = re.compile(r"[,(]?\s*\b(net of|less|excluding|including|includes|inclusive of)\b.*", re.I)  # "Debt, net of issuance costs" is debt
EQUITY_ROW = re.compile(r"CommonStock|PreferredStock|PreferenceStock|AdditionalPaidIn|RetainedEarnings|TemporaryEquity|Redeemable|"
                        r"MinorityInterest|StockholdersEquity|PartnersCapital|MembersEquity")
PERMANENT = re.compile(r"CommonStock|AdditionalPaidIn|RetainedEarnings|PartnersCapital|MembersEquity")
EQUITY_ONLY = re.compile(r"CommonStock|AdditionalPaidIn|RetainedEarnings|TreasuryStock|AccumulatedOther|StockholdersEquity|LiabilitiesAndStockholders|"
                         r"(General|Limited)PartnersCapitalAccount|^PartnersCapital($|Including)|MembersEquity")
# Money raised against future royalties, milestones or revenue: a person decides whether it is debt.
FINANCING = re.compile(r"sale of future|sale of [\w ,]{0,30}(royalt|milestone)|(royalt|milestone|revenue)\w*[\w ]{0,20}"
                       r"(financing|monetization|purchase (agreement|liabilit))|financing (obligation|liabilit|arrangement)", re.I)
# Amortization of these is not D&A either; the tag may say so when the label does not.
CONTRACT_OR_DERIVATIVE = re.compile(r"contract|derivative|accumulated (oci|other comprehensive)", re.I)
# Matched on the tag only: a debt balance's label often says "net of issuance costs".
DEBT_DISCOUNT = re.compile(r"Unamortized\w*(Discount|Premium|Issuance)|DebtIssuanceCost|DeferredFinanc")
# Never dropped or treated as a credit.
ALWAYS_DA = re.compile(r"depreciat|depletion|financ(e|ing) lease", re.I)
# The safety net. Deliberately shares nothing with the rules above, so it still works if one of them is wrong.
BORROWING = re.compile(r"\bdebt|borrow|notes? payable|\bloans?\b|debenture|mortgage|\bbonds?\b|credit (facilit|line)|line of credit|"
                       r"revolving|advances? from|sale of future|liability related to (the )?sale|convertible (senior )?notes?|"
                       r"financing (obligation|liabilit|arrangement|transaction)|(royalty|milestone)[\w ]{0,20}financing", re.I)
NOT_BORROWING = re.compile(r"^(accrued )?interest|interest payable|operating lease|deferred (revenue|income|tax)|receivable|derivative|warrant", re.I)
# Note amounts that are not a balance owed.
NOT_BALANCE = re.compile("FaceAmount|FairValue|Capacity|Repayment|Maturit|Proceeds|Discount|Issuance|Interest(Payable|Expense)")


def name(tag):
    return tag.split(":")[1]


def words(label, tag):
    """The label and the tag's name as words."""
    return label + " | " + re.sub("(?<=[a-z])(?=[A-Z])", " ", name(tag))


def money(row, **period):
    """The row's fact for a period: one without dimensions first."""
    found = [f for f in row["facts"] if all(f[k] == v for k, v in period.items())]
    return next((f for f in found if not f["dims"]), found[0] if found else None)


def da_lines(flow):
    """D&A rows of the operating section, or None if there is no cash flow statement to read."""
    if not flow:
        return None
    ends = [i for i, r in enumerate(flow) if any(name(f["tag"]).startswith("NetCashProvidedByUsedInOperating") for f in r["facts"])]
    if not ends:
        return None
    starts = [i for i, r in enumerate(flow[:ends[0]]) if any(name(f["tag"]) in NET_INCOME for f in r["facts"])]
    starts = starts or [i for i, r in enumerate(flow[:ends[0]]) if own_net_income(r)][:1]
    if not starts:
        return None
    found = []
    for row in flow[starts[-1] + 1:ends[0]]:
        label = row["label"]
        if not re.search(r"depreciat|depletion|amorti[sz]", label, re.I) or not row["facts"]:
            continue
        if re.search("discontinued", label, re.I):  # operating income is continuing operations only
            continue
        if not ALWAYS_DA.search(label):
            if NOT_DA.search(label) or any(CONTRACT_OR_DERIVATIVE.search(words(label, f["tag"])) for f in row["facts"]):
                continue
        found.append(row)
    return found


def is_credit(row):
    """An amortization line printed in brackets in every period."""
    return not ALWAYS_DA.search(row["label"]) and all(f["bracketed"] for f in row["facts"])


def printed(row, fact):
    """The value as added to D&A. An amortization line printed in brackets is a credit."""
    if fact["bracketed"] and not ALWAYS_DA.search(row["label"]):
        return -abs(fact["value"])
    return fact["value"]


def by_period(rows):
    """One made-up fact per period: the D&A lines added together."""
    periods = {(f["start"], f["end"]) for r in rows for f in r["facts"] if f["start"]}
    out = []
    for start, end in sorted(periods):
        parts = [(r, money(r, start=start, end=end)) for r in rows]
        parts = [(r, f) for r, f in parts if f]
        added = [(f["tag"], r["label"], printed(r, f)) for r, f in parts]
        out.append({"start": start, "end": end, "val": sum(v for _, _, v in added), "parts": added,
                    "tags": [f["tag"] for _, f in parts], "labels": [r["label"] for r, _ in parts],
                    "rows": frozenset(i for i, r in enumerate(rows) if money(r, start=start, end=end))})
    return out


def stated_liabilities(rows, start, end, date):
    """(total liabilities, index of the first row that is not a liability).

    With no total liabilities line: total liabilities and equity, less equity and mezzanine equity.
    """
    if end is not None:
        return money(rows[end], end=date), end
    value, boundary, mezzanine, permanent = {}, None, 0, False
    for i in range(start + 1, len(rows)):
        fact = money(rows[i], end=date)
        local = name(fact["tag"]) if fact else ""
        if boundary is None and (EQUITY_ROW.search(local) or re.match(r"preferred stock", rows[i]["label"], re.I)):
            boundary = i
        if not fact:
            continue
        value.setdefault(local, fact)
        permanent |= bool(PERMANENT.search(local))
        if (boundary is not None and not permanent and not re.match(r"total\b", rows[i]["label"], re.I)
                and (re.search("TemporaryEquity|Redeemable", local) or re.search("redeemable", rows[i]["label"], re.I))):
            mezzanine += fact["value"]
    everything = value.get("LiabilitiesAndStockholdersEquity")
    equity = None
    for owners in ("StockholdersEquity", "PartnersCapital", "MembersEquity"):
        if whole := value.get(owners + "IncludingPortionAttributableToNoncontrollingInterest"):
            equity = whole["value"]
        elif owners in value:
            equity = value[owners]["value"] + value.get("MinorityInterest", {"value": 0})["value"]
        if equity is not None:
            break
    if boundary is None or everything is None or equity is None:
        return None, boundary
    return {**everything, "value": everything["value"] - equity - mezzanine}, boundary


def read_balance_sheet(rows, date):
    """Lines of the balance sheet at `date`, and whether the liability lines add up to total liabilities."""
    if not rows:
        return None
    tags = [[name(f["tag"]) for f in r["facts"]] for r in rows]
    start = next((i for i, t in enumerate(tags) if "Assets" in t), None)
    if start is None:
        return None
    line_of_total = next((i for i in range(start + 1, len(rows)) if "Liabilities" in tags[i]), None)
    stated, end = stated_liabilities(rows, start, line_of_total, date)
    out = {"debt": [], "leases": [], "preferred": [], "noncontrolling": [], "operating": [], "debt_includes_leases": False,
           "financing": [], "uncounted": [], "mixed_leases": False,
           "complete": False, "tolerance": 0, "problem": "no total to check the liability lines against"}
    added, out["others"] = 0, []
    for i in range(start + 1, len(rows)):
        fact = money(rows[i], end=date)
        if not fact or i == line_of_total:
            continue
        label, tag = rows[i]["label"], fact["tag"]
        local, line = name(tag), (tag, label, fact["value"])
        if re.match(r"total\b", label, re.I) or local in ("LiabilitiesCurrent", "LiabilitiesNoncurrent"):
            continue
        liability_side = end is None or i < end
        if liability_side and re.search(r"operating lease", label + " " + re.sub("(?<=[a-z])(?=[A-Z])", " ", local), re.I):
            out["operating"].append(fact["value"])
        if liability_side:
            added += fact["value"]
            out["others"].append(line)
            out["tolerance"] += fact["unit"] / 2
        out["mixed_leases"] |= "OperatingAndFinanceLease" in local
        lease = (re.search(r"(financ(e|ing)|capital) lease", label, re.I) or re.search(r"FinanceLease|CapitalLease", local)) \
            and "OperatingAndFinanceLease" not in local
        what = QUALIFIER.sub("", label)
        debt = (DEBT_TAG.search(local) or DEBT_LABEL.search(what)) and not NOT_DEBT.search(what) and not re.search("Deferred|Interest", local)
        financing = liability_side and fact["value"] and FINANCING.search(words(label, tag))
        borrowing = liability_side and fact["value"] and BORROWING.search(words(label, tag)) and not NOT_BORROWING.search(label)
        if financing:
            out["financing"].append(line)
        if borrowing and (financing or not (debt or lease)):
            out["uncounted"].append(line)
        if financing:
            continue
        if liability_side and debt:
            out["debt"].append(line)
            out["debt_includes_leases"] |= bool(lease)
        elif liability_side and lease:
            out["leases"].append(line)
        elif local == "AdditionalPaidInCapitalPreferredStock":  # where the amount sits when par rounds to nothing
            out["preferred"].append(line)
        elif not EQUITY_ONLY.search(local):
            if re.search(r"noncontrolling|minority", label, re.I) or re.search("MinorityInterest|RedeemableNoncontrolling", local):
                out["noncontrolling"].append(line)
            elif re.search(r"preferred|preference", label, re.I) or re.search("Preferred|Preference|TemporaryEquity", local):
                out["preferred"].append(line)
    if stated:
        out["complete"] = abs(added - stated["value"]) <= max(out["tolerance"], 1)
        out["problem"] = None if out["complete"] else (f"the liability lines read add to {added:,}, "
                                                       f"but total liabilities are {stated['value']:,}")
    return out


def note_lines(tables, sheet, date):
    """Note rows that call an amount borrowing when it is a balance sheet line, or a pair of them, that was not counted."""
    counted = {line for line in sheet["debt"] + sheet["leases"]}
    left = [line for line in sheet["others"] if line not in counted and line[2] > 0]
    amounts = {line[2]: [line] for line in left}
    for i, a in enumerate(left):
        for b in left[i + 1:]:
            if name(a[0]) != name(b[0]):  # current and noncurrent parts
                amounts.setdefault(a[2] + b[2], [a, b])
    found = []
    for table in tables:
        for row in table:
            for f in row["facts"]:
                if (f["end"] == date and not f["start"] and f["value"] in amounts and not NOT_BALANCE.search(f["tag"])
                        and BORROWING.search(words(row["label"], f["tag"])) and not NOT_BORROWING.search(row["label"])):
                    found.append((f["tag"], row["label"], f["value"], amounts[f["value"]]))
    return found


def printed_cash(sheet_rows, date, tagged):
    """(tag, label, value) of the cash line, when the tagged cash is that line plus restricted cash shown separately."""
    facts = [(r["label"], f) for r in sheet_rows or [] if (f := money(r, end=date))]
    restricted = [f["value"] for label, f in facts if re.match(r"restricted cash", label, re.I) and f["value"]]
    for label, f in facts:
        if re.match(r"cash( and (cash )?equivalents)?\b", label, re.I) and not re.search("restricted", label, re.I):
            gap = tagged - f["value"]
            if gap > 0 and any(abs(gap - v) <= f["unit"] for v in restricted + [sum(restricted)]):
                return f["tag"], label, f["value"]
            return None
    return None


INVESTMENT_LABEL = re.compile(r"short.term\b.*(investment|securities)|investments? in short.term|marketable\b.*(securities|investments)|"
                              r"(investments|securities),? (- |– )?current\b|available.for.sale|held.to.maturity|^(current )?investments?$", re.I)
INVESTMENT_TAG = re.compile(r"ShortTermInvestments|MarketableSecurities|(AvailableForSale|HeldToMaturity|DebtSecurities|EquitySecurities)\w*Current")
# Never cash of our own: what is held for customers, restricted, long-term, a loan, a total or already in the cash line.
NOT_INVESTMENT = re.compile(r"customer|client|held (for|on behalf)|funds? payable|restricted|settlement|loan|receivable|non.?current|"
                            r"long.term|^total|^cash", re.I)


def is_investment(label, tag):
    said = re.sub("(?<=[a-z])(?=[A-Z])", " ", name(tag))
    return bool((INVESTMENT_LABEL.search(label) or INVESTMENT_TAG.search(name(tag)))
                and not NOT_INVESTMENT.search(label) and not NOT_INVESTMENT.search(said))


def short_term_investments(rows, tables, date):
    """(lines on the balance sheet, lines from a note) for current investments and marketable securities at `date`.

    A note line counts only inside a table that breaks down an "other" or "prepaid" current asset line.
    """
    facts = [(r["label"], f) for r in rows if (f := money(r, end=date))]
    total = next((i for i, (_, f) in enumerate(facts) if name(f["tag"]) == "AssetsCurrent"), None)
    everything = next((i for i, (_, f) in enumerate(facts) if name(f["tag"]) == "Assets"), len(facts))
    current = facts[:everything if total is None else total]
    if total is None:  # no current section: the line itself has to say it is current
        current = [(label, f) for label, f in current
                   if re.search(r"Current$|^ShortTermInvestments", name(f["tag"])) or re.search(r"short.term|current", label, re.I)]
    face = [(f["tag"], label, f["value"]) for label, f in current if f["value"] and is_investment(label, f["tag"])]
    others = [(f["tag"], f["value"]) for label, f in current if f["value"] > 0 and re.search(r"\bother\b|prepaid", label, re.I)]
    noted, seen = [], {v for _, _, v in face}
    for table in tables:
        found = [(r["label"], f) for r in table for f in r["facts"] if f["end"] == date and not f["start"] and not f["dims"]]
        if any(f["tag"] == "us-gaap:LiabilitiesAndStockholdersEquity" for _, f in found):
            continue  # the balance sheet itself
        for tag, value in others:
            if not any(f["tag"] == tag and f["value"] == value for _, f in found):
                continue
            for label, f in found:
                if 0 < f["value"] < value and f["value"] not in seen and is_investment(label, f["tag"]):
                    seen.add(f["value"])
                    noted.append((f["tag"], label, f["value"]))
    return face, noted


def breakdown_lines(tables, sheet, date):
    """Borrowing rows inside a note table that breaks down an uncounted "other" or "accrued" liabilities line."""
    counted = sheet["debt"] + sheet["leases"]
    others = [line for line in sheet["others"] if line not in counted and line[2] > 0
              and re.search(r"\bother\b|accrued", line[1], re.I)]
    found = []
    for table in tables:
        rows = [(r["label"], f) for r in table for f in r["facts"] if f["end"] == date and not f["start"]]
        if any(f["tag"] == "us-gaap:LiabilitiesAndStockholdersEquity" for _, f in rows):
            continue  # the balance sheet itself
        for tag, container, total_value in others:
            if not any(f["tag"] == tag and f["value"] == total_value and not f["dims"] for _, f in rows):
                continue
            found += [(label, f["value"], container) for label, f in rows
                      if 0 < f["value"] < total_value and f["value"] not in [v for _, _, v in counted]
                      and not NOT_BALANCE.search(f["tag"]) and BORROWING.search(words(label, f["tag"]))
                      and not NOT_BORROWING.search(label) and not re.search(r"customer|advances? from joint", label, re.I)]
    return found


def debt_discounts(tables, date):
    """Every amount the disclosed discounts, issuance costs and premiums can add up to: the only real
    reasons principal differs from the carrying amount."""
    found = set()
    for table in tables:
        for row in table:
            for f in row["facts"]:
                local = name(f["tag"])
                if f["end"] == date and not f["start"] and not f["dims"] and DEBT_DISCOUNT.search(local):
                    premium = "Premium" in local and "Discount" not in local
                    found.add(-abs(f["value"]) if premium else f["value"])
    sums = {0}
    for value in sorted(found)[:12]:
        sums |= {total + value for total in sums}
    return sums


def rows_equal_to(tables, date, value, tolerance):
    """Labels of borrowing rows of this amount, to name what a gap is."""
    return sorted({r["label"] for t in tables for r in t for f in r["facts"]
                   if f["end"] == date and not f["start"] and abs(f["value"] - value) <= tolerance
                   and not NOT_BALANCE.search(f["tag"]) and BORROWING.search(words(r["label"], f["tag"]))})


GROSS = re.compile("GrossProfit$")
PRETAX = re.compile("IncomeLossFromContinuingOperationsBeforeIncomeTaxes")
NON_OPERATING = re.compile(r"interest|foreign (exchange|currency)|other (income|expense|\(expense)|gain|loss on|investment", re.I)
EXPENSE_LINE = re.compile(r"expense|cost|selling|general|administrative|research|development|impairment|depreciat|amorti|restructur", re.I)


def operating_lines(rows, start, end):
    """Gross profit less the operating expense lines, only if that and the other lines give pretax income.

    Returns (value, lines) or None. Signs come from what each line says, never from trying combinations.
    """
    facts = [(r["label"], money(r, start=start, end=end)) for r in rows or []]
    facts = [(label, f) for label, f in facts if f]
    gross = next((i for i, (_, f) in enumerate(facts) if GROSS.search(f["tag"])), None)
    pretax = next((i for i, (_, f) in enumerate(facts) if PRETAX.search(f["tag"])), None)
    if gross is None or pretax is None or pretax <= gross:
        return None
    between = [(label, f) for label, f in facts[gross + 1:pretax] if not re.match(r"total\b", label, re.I)]
    operating = [(label, f) for label, f in between if not NON_OPERATING.search(label)]
    other = [(label, f) for label, f in between if NON_OPERATING.search(label)]
    if not operating or any(not EXPENSE_LINE.search(label) or re.search("income|gain", label, re.I) for label, _ in operating):
        return None
    result = facts[gross][1]["value"] - sum(f["value"] for _, f in operating)
    check = result
    for label, f in other:
        credit, debit = re.search("income|gain", label, re.I), re.search("expense|loss", label, re.I)
        if not (credit or debit):
            return None
        check += f["value"] if credit else -f["value"]  # a line naming both is already signed
    used = [facts[gross]] + operating
    signed = [(f["tag"], label, f["value"] if i == 0 else -f["value"]) for i, (label, f) in enumerate(used)]
    tolerance = sum(f["unit"] / 2 for _, f in used + other + [facts[pretax]])
    if abs(check - facts[pretax][1]["value"]) > max(tolerance, 1):
        return None
    return result, signed
