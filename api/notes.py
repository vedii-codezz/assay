"""Finance leases, share awards and stock splits, read from the whole filing.

Company facts leave out every value tagged with a dimension (award type, plan), so the notes are read
from the filing's own inline XBRL.
"""
import re

LEASE_MENTION = re.compile(r"(finance|financing|capital)( (and|or) operating)?[ -]leas", re.I)
LEASE = r"(finance|financing|capital) leases"
# Only a flat statement that there are none. "No material finance leases" is not one.
NO_LEASES = re.compile(rf"\b(has|have|had) no {LEASE}\b|\b(does|do|did) not (have|hold|enter into) (any )?{LEASE}\b|"
                       rf"\bnot (a )?part(y|ies) to any {LEASE}\b|\bno {LEASE} were identified\b", re.I)
LEASE_TAG = re.compile(r"(Finance|Financing|Capital)Lease")
LESSOR_TAG = re.compile(r"SalesType|DirectFinancing")
UNIT_AWARD = re.compile(r"RestrictedStock|RestrictedShare|Restricted\w*Unit|RSU|Performance|PSU|PhantomUnit|DeferredStockUnit")
RESTRICTED_STOCK = re.compile(r"Restricted(Stock|Share)(?!\w*(Unit|RSU))")  # issued already: in the share count
SPLIT_TEXT = re.compile(r"(effected|became effective|was effective)[^.]{0,80}\bstock split|"
                        r"\bstock split[^.]{0,80}(was effected|became effective|was effective)", re.I)


def additive(facts, axes):
    """facts: (value, members) for one tag at one date. The parts that add up to the total.

    [] if there are none, None if they cannot be added without possibly counting something twice.
    """
    plain = {v for v, members in facts if not members}
    if plain:
        return [(plain.pop(), ())] if len(plain) == 1 else None
    by_members = {}
    for value, members in facts:
        if all(axis in axes for axis, _ in members):
            if by_members.setdefault(frozenset(members), value) != value:
                return None
    if not by_members:
        return None if facts else []
    keep = [m for m in by_members if not any(other < m for other in by_members)]  # drop breakdowns
    for i, a in enumerate(keep):
        for b in keep[i + 1:]:
            if not any(x == y and p != q for x, p in a for y, q in b):  # not provably separate
                return None
    return [(by_members[m], tuple(sorted(m))) for m in keep]


def at_date(source, tag, unit):
    """(value, members) for a us-gaap tag at the filing's balance sheet date: filing and company facts."""
    end = source.filing["reportDate"]
    found = [(f["value"], tuple(f["members"])) for f in source.tagged[0]
             if f["tag"] == f"us-gaap:{tag}" and f["unit"] == unit and not f["start"] and f["end"] == end]
    found += [(f["val"], ()) for f in source.company("us-gaap", tag, unit) if "start" not in f and f["end"] == end]
    return found


def label(members):
    return ", ".join(f"{a}={m}" for a, m in members) or None


def awards(source, option_tags, strike_tag, unit_tags):
    """{"options": parts, "strikes": {members: price}, "units": parts, "excluded": bool, "tags": {...}}"""
    options = [f for t in option_tags for f in at_date(source, t, "shares")]
    unit_like = lambda m: any(UNIT_AWARD.search(name) and "Option" not in name for _, name in m)
    units, unit_tag = [], unit_tags[0]
    for tag in unit_tags:
        if found := at_date(source, tag, "shares"):
            units, unit_tag = found, tag
            break
    if not units:  # some filers tag units under the options tag, with a member saying what they are
        units, unit_tag = [f for f in options if unit_like(f[1])], option_tags[0]
    options = [f for f in options if not unit_like(f[1])]
    restricted = [f for f in units if any(RESTRICTED_STOCK.search(name) for _, name in f[1])]
    units = [f for f in units if f not in restricted]
    axes = {"AwardTypeAxis", "PlanNameAxis"}
    unit_parts = additive(units, axes)
    if unit_parts == [] and restricted:
        unit_parts = [(0, ())]
    prices = at_date(source, strike_tag, "USD/shares")
    return {"options": additive(options, axes), "units": unit_parts, "unit_tag": unit_tag,
            "excluded": bool(restricted), "prices": prices}


def exercise_price(parts, prices):
    """Weighted across the option parts; None if any part has no single price."""
    total = sum(v for v, _ in parts)
    weighted = 0
    for value, members in parts:
        own = {p for p, m in prices if set(m) == set(members)} or {p for p, _ in prices}
        if len(own) != 1:
            return None
        weighted += value * own.pop()
    return weighted / total if total else None


def split_signal(annual, quarterly):
    """Why a stock split may have happened, or None. Looks at the latest filing."""
    latest = quarterly or annual
    facts, _, text = latest.tagged
    if any(f["tag"] == "us-gaap:StockholdersEquityNoteStockSplitConversionRatio1" for f in facts):
        return "the filing tags a split ratio"
    if SPLIT_TEXT.search(text):
        return "the filing says a stock split took effect"
    if quarterly:  # the same count for the same date, restated
        for tag in ("CommonStockSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"):
            before = {(f.get("start"), f["end"]): f["val"] for f in annual.company("us-gaap", tag, "shares")}
            for f in quarterly.company("us-gaap", tag, "shares"):
                old = before.get((f.get("start"), f["end"]))
                if old and f["val"] and not 2 / 3 < f["val"] / old < 1.5:
                    return f"a share count at {f['end']} was restated from {old:,} to {f['val']:,}"
    return None


def confirms_no_leases(sources):
    """True only if every filing was read, tags no lease amount, and says nothing or says there are none."""
    for source in sources:
        if not source.document:
            return False
        facts, _, text = source.tagged
        if any(f["value"] and LEASE_TAG.search(f["tag"]) and not LESSOR_TAG.search(f["tag"]) for f in facts):
            return False
        if LEASE_MENTION.search(text) and not NO_LEASES.search(text):
            return False
    return True
