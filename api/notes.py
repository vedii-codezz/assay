"""Finance leases, share awards and stock splits, read from the whole filing.

Company facts leave out every value tagged with a dimension (award type, plan), so the notes are read
from the filing's own inline XBRL.
"""
import re

LEASE_MENTION = re.compile(r"(finance|financing|capital)( (and|or) operating)?[ -]leas", re.I)
LEASE = r"(finance|financing|capital) leases"
# Only a flat statement that there are none. "No material finance leases" is not one.
NO_LEASES = re.compile(rf"\b(has|have|had) no {LEASE}\b|\b(does|do|did) not (have|hold|enter into) (any )?{LEASE}\b|"
                       rf"\bnot (a )?part(y|ies) to any {LEASE}\b|\bno {LEASE} were identified\b|"
                       rf"\bthere (was|were|is|are) no (finance|financing|capital) lease (obligations|liabilities)\b", re.I)
LEASE_TAG = re.compile(r"(Finance|Financing|Capital)Lease")
LESSOR_TAG = re.compile(r"SalesType|DirectFinancing")
UNIT_AWARD = re.compile(r"RestrictedStock|RestrictedShare|Restricted\w*Unit|RSU|Performance|PSU|PhantomUnit|DeferredStockUnit")
RESTRICTED_STOCK = re.compile(r"Restricted(Stock|Share)(?!\w*(Unit|RSU))")  # may or may not be issued yet: the text says
CASH_MEMBER = re.compile(r"Cash(?!less)|Liability")
RS = r"(?:restricted (?:common )?(?:stock|shares?)\b(?!\s+units?\b)|RSAs?\b)"  # restricted stock, never units
# What a filing says about whether restricted stock is already issued. Anything else proves nothing.
ISSUED = re.compile("|".join([
    RS + r"[^.]{0,120}?(?<!not )\b(?:treated|considered|deemed) (?:as )?(?:issued|outstanding)",
    r"\bissued and outstanding\b[^.]{0,80}?\bincluding\b[^.]{0,40}?" + RS,
    r"\bshares\b[^.]{0,60}?\bissued and unvested",
    RS + r"[^.]{0,120}?\bconfer voting rights",
    r"\bholders of " + RS + r"[^.]{0,80}?\bhave voting rights"]), re.I)
NOT_ISSUED = re.compile("|".join([
    RS + r"(?:(?!\brestricted\b)[\s\S]){0,300}?\bvested and issued\b",  # the heading of an award table
    r"\bissued\b[^.]{0,80}?\b(?:up)?on\b[^.]{0,60}?\bvesting of (?:the )?" + RS,
    RS + r"[^.]{0,120}?\b(?:not (?:yet )?(?:been )?issued(?! any)|(?:will|shall) be issued (?:up)?on vesting)",
    RS + r"[\s\S]{0,300}?\breceive at the end of[^.]{0,80}?vesting period"]), re.I)
EQUAL_RIGHTS = re.compile(r"\bidentical (?:liquidation and dividend|dividend and liquidation|economic) rights\b|"
                          r"\b(?:liquidation and dividend|dividend and liquidation|economic) rights\b[^.]{0,120}?\bare identical\b|"
                          r"\bshare proportionately, on a per share basis\b[^.]{0,120}?\bparticipate equally\b", re.I)


def class_name(member):
    """"Class A", "voting" or "non-voting" from an XBRL class member; None if it says neither."""
    if found := re.search(r"Class([A-Z])(?![a-z])", member):
        return f"Class {found.group(1)}"
    if "voting" in member.lower():
        return "non-voting" if re.search(r"non-?voting", member, re.I) else "voting"
    return None


def equal_rights(texts, names):
    """True if one sentence says the rights are the same and names every one of these classes."""
    return any(EQUAL_RIGHTS.search(sentence) and all(re.search(rf"(?<![-\w]){name}\b", sentence, re.I) for name in names)
               for text in texts for sentence in re.split(r"(?<=\.)\s+", text))


def named_performance_restricted(texts, count):
    """True if a filing calls exactly this many shares performance restricted stock (the tags may not)."""
    said = re.compile(rf"performance restricted (?:stock|shares)\b(?!\s+units?\b)[^.]{{0,250}}?(?<![\d,]){count:,}(?![\d,])", re.I)
    return any(said.search(t) for t in texts)


# Awards that only pay cash. "May be settled in cash" is a choice, not this.
CASH_ONLY = re.compile(r"\bcash[- ]settled (?:[a-z-]+ ){0,4}(?:units?|awards?|RSUs?|PSUs?)\b|\bshare[- ]based cash awards\b|"
                       r"\b(?:units?|awards?)\b[^.]{0,60}?\b(?:(?:settled|payable|paid) (?:only|solely) in cash|"
                       r"(?:only|solely) (?:be )?(?:settled|payable|paid) in cash)|\bawards (?:that are )?payable in cash\b", re.I)
SPLIT_TEXT = re.compile(r"(effected|became effective|was effective)[^.]{0,80}\bstock split|"
                        r"\bstock split[^.]{0,80}(was effected|became effective|was effective)", re.I)


def rounded_repeat(a, b):
    """True if a is b rounded, as in "19.3 million" in the text beside 19,256,000 in the table."""
    digits = str(int(a))
    unit = 10 ** (len(digits) - len(digits.rstrip("0")))
    return a != b and len(digits.rstrip("0")) >= 3 and b % unit != 0 and abs(a - b) <= unit / 2


def restricted_status(texts):
    """"issued", "not_issued", or "unclear" when the filings say neither or both."""
    issued, not_issued = (any(p.search(t) for t in texts) for p in (ISSUED, NOT_ISSUED))
    return "unclear" if issued == not_issued else "issued" if issued else "not_issued"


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
    keep = [m for m in keep if not any(rounded_repeat(by_members[m], by_members[other]) for other in keep)]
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


def is_member(pattern, fact):
    return any(pattern.search(name) for _, name in fact[1])


def split_restricted(units):
    """(other units, restricted stock). A part inside a restricted stock total is restricted stock too."""
    restricted = [f for f in units if is_member(RESTRICTED_STOCK, f)]
    others = [f for f in units if f not in restricted]
    for total_ in list(restricted):
        for part in list(restricted):
            for other in list(others):
                if part[0] and other[0] and total_[0] == part[0] + other[0] and {total_, part} <= set(restricted):
                    restricted.remove(part)  # time-based and performance-based rows of one restricted stock table
                    others.remove(other)
    return others, restricted


def awards(source, option_tags, strike_tag, unit_tags, count_restricted=False):
    """Options and unit awards at the balance sheet date.

    "units" leaves out cash-only awards, and restricted stock unless count_restricted.
    "restricted" is the number of restricted shares: 0 for none, None if they cannot be added.
    """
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
    cash = [f for f in units if is_member(CASH_MEMBER, f)]
    units, restricted = split_restricted([f for f in units if f not in cash])
    axes = {"AwardTypeAxis", "PlanNameAxis"}
    unit_parts = additive(units + restricted if count_restricted else units, axes)
    if unit_parts == [] and (restricted or cash):
        unit_parts = [(0, ())]
    restricted_parts = additive(restricted, axes)
    return {"options": additive(options, axes), "units": unit_parts, "unit_tag": unit_tag, "cash": bool(cash),
            "restricted": None if restricted_parts is None else sum(v for v, _ in restricted_parts),
            "prices": at_date(source, strike_tag, "USD/shares")}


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
