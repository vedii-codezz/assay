"""Ranked peer candidates and "why this peer". Every word here is computed or quoted; none is generated."""
import calendar
import json
import math
import re
from collections import Counter
from datetime import date

from .research import peer_rank as R

TERMS = 6
OPENING = 15000  # characters: the business description comes first, regulation and boilerplate later
BOILERPLATE = re.compile(r"(?i)website|www\.|sec\.gov|forward-looking|incorporated (in|under|by reference)|"
                         r"annual report|form 10-k|table of contents|emerging growth|smaller reporting")
# Which shared words are worth showing. None of this touches the ranking.
USES, USES_IF_COMMON, COMMON = 3, 10, 0.25  # a word in a quarter of the filings must be used far more to mean something
# A word a fifth of a large industry group uses ("api" in software) does not tell its companies apart.
# Used only to call a match weak; other peers show every term. Both numbers are provisional.
GROUP_MIN, GROUP_COMMON = 100, 0.2
OLD_MONTHS = 18


def singular(word, vocabulary):
    """The singular, when it is a word that appears here; else the word itself ("saas" stays)."""
    for ending, instead in (("ies", "y"), ("es", ""), ("s", "")):
        if word.endswith(ending) and not word.endswith("ss"):
            stem = word[:-len(ending)] + instead
            if len(stem) > 2 and stem in vocabulary and (ending != "es" or stem.endswith(("s", "x", "z", "ch", "sh"))):
                return stem
    return word


def industry_words(bags, groups, vocabulary):
    """{2-digit SIC group: words too common there to be useful}, for groups of GROUP_MIN companies or more."""
    out = {}
    for group, size in Counter(groups.values()).items():
        if group and size >= GROUP_MIN:
            used = Counter()
            for i, bag in bags.items():
                if groups[i] == group:
                    used.update({singular(w, vocabulary) for w in bag})
            out[group] = {w for w, n in used.items() if n >= GROUP_COMMON * size}
    return out


def useful_terms(q, d, subject, peer, vocabulary, company_counts, proper, n, common=frozenset()):
    """(terms, {every form of them: weight}), strongest first.

    q, d: ranking weights by word. subject, peer: word counts; subject is None for a typed description.
    company_counts: how many of the n companies use each word, singular and plural together.
    common: words too common in the industry of the subject or the peer.
    """
    def group(words):
        out = {}
        for w in words:
            out.setdefault(singular(w, vocabulary), []).append(w)
        return out

    mine, theirs, ours = group(q), group(d), group(subject or {})
    their_bag = group(peer)
    found = {}
    for key in (mine.keys() & theirs.keys()) - common:
        forms = set(mine[key]) | set(theirs[key]) | set(ours.get(key, ())) | set(their_bag.get(key, ()))
        need = USES_IF_COMMON if company_counts[key] > COMMON * n else USES
        if sum(peer[f] for f in their_bag.get(key, ())) < need:
            continue
        if subject is not None and sum(subject[f] for f in ours.get(key, ())) < need:
            continue
        if forms & proper:  # a company, product or place name
            continue
        shown = max(forms, key=lambda f: (peer[f] + (subject or {}).get(f, 0), -len(f), f))
        found[shown] = (sum(q[f] for f in mine[key]) * sum(d[f] for f in theirs[key]), forms)
    terms = sorted(found, key=lambda t: (-found[t][0], t))[:TERMS]
    return terms, {f: found[t][0] for t in terms for f in found[t][1]}


def old_filing(filed, today=None):
    """True if the 10-K was filed more than 18 months ago."""
    today = today or date.today()
    year, month = divmod(today.year * 12 + today.month - 1 - OLD_MONTHS, 12)
    day = min(today.day, calendar.monthrange(year, month + 1)[1])
    return date.fromisoformat(filed) < date(year, month + 1, day)


# a full stop after one of these does not end a sentence
SENTENCE_END = re.compile(r"(?<=[.!?])" + "".join(
    rf"(?<!\b{re.escape(a)}\.)" for a in ("U.S", "Inc", "Corp", "Co", "Ltd", "L.P", "No", "Dr", "St", "Mr", "Ms", "Mrs", "e.g", "i.e"))
    + r" +(?=[A-Z])")


class Index:
    """The companies, held in memory. Rebuilt when the loader has run again."""

    def __init__(self, con):
        meta = {r["key"]: json.loads(r["value"]) for r in con.execute("SELECT * FROM meta")}
        self.names = {k: [tuple(p) for p in v] for k, v in meta.get("names", {}).items()}
        self.ordinary = set(meta.get("ordinary", []))
        self.proper = set(meta.get("proper", []))
        self.companies, self.bags = {}, {}
        for row in con.execute(
                "SELECT c.id, c.cik, c.ticker, c.cover_ticker, c.unlisted, c.successor, c.name, c.state, c.sic_code, c.sic_description, c.word_counts, "
                "f.id AS filing_id, f.accession_number, f.form, f.filed_date, f.period_end, f.document_url "
                "FROM companies c JOIN filings f ON f.id = c.description_filing_id"):
            company = dict(row)
            self.bags[company["id"]] = Counter(json.loads(company.pop("word_counts")))
            self.companies[company["id"]] = company
        self.vocabulary = set().union(*self.bags.values()) if self.bags else set()
        self.company_counts = Counter()
        for bag in self.bags.values():
            self.company_counts.update({singular(w, self.vocabulary) for w in bag})
        self.groups = {i: (c["sic_code"] or "")[:2] for i, c in self.companies.items()}
        self.industry_words = industry_words(self.bags, self.groups, self.vocabulary)
        self._cache = {}

    def query(self, screen):
        """(words, subject company or None). A subject company wins over a typed description."""
        cid = screen["subject_company_id"]
        if cid:
            return self.bags.get(cid, Counter()), self.companies.get(cid)
        return Counter(R.words(screen["business_description"], self.names, self.ordinary)), None

    def scores(self, screen):
        """(all scores, best first; weigher) for every other company. Filters do not change a score."""
        query, subject = self.query(screen)
        key = subject["id"] if subject else tuple(sorted(query.items()))
        if key not in self._cache:
            docs = {i: bag for i, bag in self.bags.items()
                    if not subject or (i != subject["id"]
                                       and self.companies[i]["accession_number"] != subject["accession_number"])}
            vector = R.weigher(query, docs, R.FROZEN["max_df"])
            q = vector(query)
            out = []
            for i, bag in docs.items():
                v = vector(bag)
                words = sum(x * q.get(w, 0) for w, x in v.items())
                if words > 0:  # nothing in common is no match, whatever the SIC code
                    sic = R.sic_match(subject["sic_code"] or "", self.companies[i]["sic_code"] or "") if subject else 0
                    out.append((i, words + R.FROZEN["sic_weight"] * sic))
            out.sort(key=lambda x: (-x[1], self.companies[x[0]]["name"]))
            if len(self._cache) >= 32:
                self._cache.clear()
            self._cache[key] = out, vector, q, set(docs)
        return self._cache[key]

    def candidates(self, screen, limit):
        """([(company, score)], counts). The counts add up to every company downloaded."""
        scores, _, _, docs = self.scores(screen)
        sic, states = set(screen["sic_codes"]), set(screen["states"])

        def passes(i):
            c = self.companies[i]
            return (not sic or c["sic_code"] in sic) and (not states or c["state"] in states)

        readable = [i for i, bag in self.bags.items() if bag]
        searched = [i for i in readable if i in docs and passes(i)]
        counts = {"searched": len(searched), "downloaded": len(self.bags), "unreadable": len(self.bags) - len(readable),
                  "same_filing": sum(i not in docs for i in readable),
                  "filtered_out": sum(i in docs and not passes(i) for i in readable)}
        return [(self.companies[i], s) for i, s in scores if passes(i)][:limit], counts

    def shared(self, screen, company_id):
        """(useful terms, {form: weight} to quote with). Fewer than two terms is a weak match.

        Industry words do not count towards those two, but a peer that has two shows them.
        """
        query, subject = self.query(screen)
        _, vector, q, _ = self.scores(screen)
        d = vector(self.bags[company_id])
        common = set().union(*(self.industry_words.get(self.groups.get(c["id"]), ()) for c in (subject, self.companies[company_id]) if c))
        args = (q, d, self.bags[subject["id"]] if subject else None, self.bags[company_id],
                self.vocabulary | set(query), self.company_counts, self.proper, len(self.bags))
        terms, weights = useful_terms(*args, common)
        if len(terms) >= 2:
            terms, weights = useful_terms(*args)
        # with no useful term a weak match is still quoted on whatever is shared
        return terms, weights or {w: x * d[w] for w, x in q.items() if w in d}


def passage(text, weights):
    """The sentence of the text that says most about the shared words, or None. A substring of text."""
    for part in (text[:OPENING], text):
        best, best_score = None, 0
        for line in part.split("\n"):
            for sentence in SENTENCE_END.split(line):
                sentence = sentence.strip()
                if not 60 <= len(sentence) <= 450 or not sentence.endswith(".") or BOILERPLATE.search(sentence):
                    continue
                found = set(re.findall(r"[a-z]+", sentence.lower()))
                score = sum(w for word, w in weights.items() if word in found) / math.sqrt(len(sentence) / 150)
                if score > best_score:
                    best, best_score = sentence, score
        if best:
            return best
    return None
