"""Which statement lines are D&A, debt, finance leases, preferred stock and minority interests.

Rows come from api/ingest/statements.py. The line's printed label counts as much as its tag, because
filers put totals under narrow tags and use their own tags.
"""
import re

NET_INCOME = ("NetIncomeLoss", "ProfitLoss", "IncomeLossFromContinuingOperations",
              "IncomeLossFromContinuingOperationsIncludingPortionAttributableToNoncontrollingInterest")
# Amortization that is not D&A: financing costs, discounts, lease assets, contract and deferred items.
NOT_DA = re.compile(r"debt|financing|loan|discount|premium|deferred|issuance|right.of.use|operating lease|contract|"
                    r"investment|securit|grant|commission|content|inventor|stock|compensation|liabilit|accretion|cloud", re.I)
DEBT_TAG = re.compile(r"Debt|Borrowing|NotesPayable|LoansPayable|NotesAndLoans|LineOfCredit|CreditFacility|CommercialPaper|SeniorNotes|ConvertibleNotes")
DEBT_LABEL = re.compile(r"\bdebt\b|borrowing|notes? payable|loans? payable|line of credit|credit facilit|revolving|term loan|"
                        r"(senior|convertible|secured|unsecured)\b[^,]{0,30}\bnotes\b|commercial paper", re.I)
NOT_DEBT = re.compile(r"interest|deferred|receivable|issuance|securities|derivative|warrant|operating lease|tax", re.I)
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
        if re.search(r"depreciat|depletion", label, re.I) or not NOT_DA.search(label):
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
                    "tags": [f["tag"] for _, f in parts], "labels": [r["label"] for r, _ in parts]})
    return out


def read_balance_sheet(rows, date):
    """Lines of the balance sheet at `date`, and whether the liability lines add up to total liabilities."""
    if not rows:
        return None
    tags = [[name(f["tag"]) for f in r["facts"]] for r in rows]
    start = next((i for i, t in enumerate(tags) if "Assets" in t), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(rows)) if "Liabilities" in tags[i]), None)
    out = {"debt": [], "leases": [], "preferred": [], "noncontrolling": [], "debt_includes_leases": False,
           "complete": False, "tolerance": 0}
    total, added = None, 0
    for i in range(start + 1, len(rows)):
        fact = money(rows[i], end=date)
        if not fact:
            continue
        label, tag = rows[i]["label"], fact["tag"]
        local, line = name(tag), (tag, label, fact["value"])
        if i == end:
            total = fact["value"]
            continue
        subtotal = re.match(r"total\b", label, re.I) or local in ("LiabilitiesCurrent", "LiabilitiesNoncurrent")
        if subtotal:
            continue
        if end is not None and i < end:
            added += fact["value"]
            out["tolerance"] += fact["unit"] / 2
        lease = re.search(r"(finance|capital) lease", label, re.I) or re.search(r"FinanceLease|CapitalLease", local)
        debt = (DEBT_TAG.search(local) or DEBT_LABEL.search(label)) and not NOT_DEBT.search(label) and not re.search("Deferred|Interest", local)
        liability_side = end is None or i < end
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
    out["complete"] = total is not None and abs(added - total) <= max(out["tolerance"], 1)
    return out
