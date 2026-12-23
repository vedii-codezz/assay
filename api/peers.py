"""Ranked peer candidates and "why this peer". Every word here is computed or quoted; none is generated."""
import json
import math
import re
from collections import Counter

from .research import peer_rank as R

TERMS = 6
OPENING = 15000  # characters: the business description comes first, regulation and boilerplate later
BOILERPLATE = re.compile(r"(?i)website|www\.|sec\.gov|forward-looking|incorporated (in|under|by reference)|"
                         r"annual report|form 10-k|table of contents|emerging growth|smaller reporting")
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
        self.companies, self.bags = {}, {}
        for row in con.execute(
                "SELECT c.id, c.cik, c.ticker, c.name, c.state, c.sic_code, c.sic_description, c.word_counts, "
                "f.id AS filing_id, f.accession_number, f.form, f.filed_date, f.period_end, f.document_url "
                "FROM companies c JOIN filings f ON f.id = c.description_filing_id"):
            company = dict(row)
            self.bags[company["id"]] = Counter(json.loads(company.pop("word_counts")))
            self.companies[company["id"]] = company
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
        """([(company, score)], number of companies searched)."""
        scores, _, _, docs = self.scores(screen)
        sic, states = set(screen["sic_codes"]), set(screen["states"])

        def passes(i):
            c = self.companies[i]
            return (not sic or c["sic_code"] in sic) and (not states or c["state"] in states)

        searched = sum(1 for i in docs if self.bags[i] and passes(i))
        return [(self.companies[i], s) for i, s in scores if passes(i)][:limit], searched

    def shared(self, screen, company_id):
        """([shared words, strongest first], {word: weight})."""
        _, vector, q, _ = self.scores(screen)
        d = vector(self.bags[company_id])
        weights = {w: x * d[w] for w, x in q.items() if w in d}
        top = sorted(weights, key=lambda w: (-weights[w], w))[:TERMS]
        return top, {w: weights[w] for w in top}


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
