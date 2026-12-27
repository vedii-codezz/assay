"""The Valuation screen's wording, for Excel: as src/app/flags.ts (api/tests/test_wording.py compares them)."""
import re

# flags that only record a rule the code applied, or describe the group of peers: notes, not warnings
ROUTINE = {"ev_item_not_reported", "no_finance_leases_reported", "no_debt_reported", "includes_finance_leases",
           "already_in_total_debt", "partly_in_total_debt", "dilution_from_annual_report", "restricted_stock_excluded",
           "restricted_stock_counted", "cash_settled_excluded", "mixed_ebitda_basis", "average_outside_range"}
FLAGS = {"old_price": "price is over 30 days old", "near_zero_denominator": "near-zero denominator",
         "stretches_range": "stretches the range: thin EBITDA",
         "average_outside_range": "the chosen average is outside Q1 to Q3"}


def words(code):
    code = re.sub(r"\bebitda\b", "EBITDA", code.replace("_", " "), flags=re.I | re.A)
    return re.sub(r"\bev\b", "EV", code, flags=re.I | re.A)


def capital(text):
    return text[:1].upper() + text[1:]


def flag_line(codes):
    return capital(", ".join(FLAGS.get(c, words(c)) for c in codes))


def by_colour(codes):
    """(warnings, notes): the app's amber and grey."""
    return [c for c in codes if c not in ROUTINE], [c for c in codes if c in ROUTINE]


def reason(f):
    """One plain sentence from a figure's reason."""
    parts = (f["na_detail"] or "").split(": ")
    detail = parts.pop()
    name = words(parts.pop()) if parts else ""
    why = f["na_reason"]
    if why == "no_price":
        return "No share price entered"
    if why == "negative_denominator":
        return f"{capital(name)} is negative"
    if why == "zero_denominator":
        return f"{capital(name)} is zero"
    if why == "denominator_under_1pct":
        return f"{capital(name)} is under 1% of revenue"
    if short := re.fullmatch(r"(\d+) usable, (\d+) needed", detail, flags=re.A):
        return "No peer has a usable multiple" if short[1] == "0" else f"Needs {short[2]} usable multiples, has {short[1]}"
    if detail == "not entered":
        return f"No {name}" if name else "Not entered"
    return capital(words(detail))


def company_warning(c):
    """One per company: a missing ticker says more than the age of the filing."""
    if c.get("unlisted"):
        return "not in SEC’s current ticker list, may no longer be listed"
    if not c.get("old_filing"):
        return None
    return "old filing" if c.get("successor") else "old filing, may no longer be listed"
