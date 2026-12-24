"""Finance leases, read from the whole filing.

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
