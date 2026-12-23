"""Which statement lines are D&A, debt, finance leases, preferred stock and minority interests.

Rows come from api/ingest/statements.py. The line's printed label counts as much as its tag, because
filers put totals under narrow tags and use their own tags.
"""
import re

NET_INCOME = ("NetIncomeLoss", "ProfitLoss", "IncomeLossFromContinuingOperations",
              "IncomeLossFromContinuingOperationsIncludingPortionAttributableToNoncontrollingInterest")
# Amortization that is not D&A: financing costs, discounts, lease assets, contract and deferred items.
NOT_DA = re.compile(r"debt|financing|loan|discount|premium|deferred|issuance|right.of.use|\brou\b|operating lease|contract|"
                    r"pension|actuarial|prior service|hedg|swap|"
                    r"investment|securit|grant|research|prepa|commission|content|inventor|stock|compensation|liabilit|accretion|cloud", re.I)
DEBT_TAG = re.compile(r"Debt|Borrowing|NotesPayable|LoansPayable|NotesAndLoans|LineOfCredit|CreditFacility|SecuredLoans|CommercialPaper|SeniorNotes|ConvertibleNotes")
DEBT_LABEL = re.compile(r"\bdebt\b|borrowing|notes? payable|loans? payable|line of credit|credit facilit|revolving|term loan|"
                        r"(senior|convertible|secured|unsecured)\b[^,]{0,30}\bnotes\b|commercial paper|secured loans?|"
                        r"\bloans, net|debentures?|mortgages? (payable|notes?)|bonds payable", re.I)
NOT_DEBT = re.compile(r"interest|deferred|receivable|issuance|securities|derivative|warrant|operating lease|tax", re.I)
QUALIFIER = re.compile(r"[,(]?\s*\b(net of|less|excluding|including)\b.*", re.I)  # "Debt, net of issuance costs" is debt
EQUITY_ROW = re.compile(r"CommonStock|PreferredStock|PreferenceStock|AdditionalPaidIn|RetainedEarnings|TemporaryEquity|Redeemable|"
                        r"MinorityInterest|StockholdersEquity|PartnersCapital|MembersEquity")
PERMANENT = re.compile(r"CommonStock|AdditionalPaidIn|RetainedEarnings")
EQUITY_ONLY = re.compile(r"CommonStock|AdditionalPaidIn|RetainedEarnings|TreasuryStock|AccumulatedOther|StockholdersEquity|LiabilitiesAndStockholders")


def name(tag):
    return tag.split(":")[1]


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
    if not starts:
        return None
    found = []
    for row in flow[starts[-1] + 1:ends[0]]:
        label = row["label"]
        if not re.search(r"depreciat|depletion|amorti[sz]", label, re.I) or not row["facts"]:
            continue
        if re.search("discontinued", label, re.I):  # operating income is continuing operations only
            continue
        if re.search(r"depreciat|depletion|finance lease", label, re.I) or not NOT_DA.search(label):
            found.append(row)
    return found


def by_period(rows):
    """One made-up fact per period: the D&A lines added together."""
    periods = {(f["start"], f["end"]) for r in rows for f in r["facts"] if f["start"]}
    out = []
    for start, end in sorted(periods):
        parts = [(r, money(r, start=start, end=end)) for r in rows]
        parts = [(r, f) for r, f in parts if f]
        out.append({"start": start, "end": end, "val": sum(f["value"] for _, f in parts),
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
    equity = value.get("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")
    if equity:
        equity = equity["value"]
    elif "StockholdersEquity" in value:
        equity = value["StockholdersEquity"]["value"] + value.get("MinorityInterest", {"value": 0})["value"]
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
           "complete": False, "tolerance": 0, "problem": "no total to check the liability lines against"}
    added = 0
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
            out["tolerance"] += fact["unit"] / 2
        lease = re.search(r"(finance|capital) lease", label, re.I) or re.search(r"FinanceLease|CapitalLease", local)
        what = QUALIFIER.sub("", label)
        debt = (DEBT_TAG.search(local) or DEBT_LABEL.search(what)) and not NOT_DEBT.search(what) and not re.search("Deferred|Interest", local)
        if liability_side and debt:
            out["debt"].append(line)
            out["debt_includes_leases"] |= bool(lease)
        elif liability_side and lease:
            out["leases"].append(line)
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
