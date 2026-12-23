"""Score the frozen ranking when the query is a short typed description, on the development targets.

    python3 scripts/research/peer_short.py --check   2-3 sentences, no company or listed peer named
    python3 scripts/research/peer_short.py           score (needs the Item 1 cache)

Headline: words only, since a typed description has no SIC code. Nothing is tuned.
"""
import csv, json, re, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import peer_rank as R


def sentences(text):
    return len(re.findall(r"[.!?](?=\s|$)", text.strip()))


def named(text, phrases):
    """The phrases (tuples of lowercase words) that appear in text as written names."""
    raw = R.tokens(text)
    low = [w.lower() for w in raw]
    return sorted({" ".join(p) for p in phrases for i in range(len(low))
                   if p and tuple(low[i:i + len(p)]) == p and not raw[i].islower()})


def check():
    pool, key, bad = R.pool(), R.locked_key(), 0
    everyone = {R.name_words(n) for c in pool.values() for n in c["names"]}
    for row in R.read("peer-short.csv"):
        listed = {R.name_words(r["peer"]) for r in key if r["accession"] == row["accession"]}
        hits = named(row["description"], everyone | listed | {R.name_words(row["target"])})
        if hits or not 2 <= sentences(row["description"]) <= 3:
            bad += 1
            print(row["target"], sentences(row["description"]), hits)
    print(f"{bad} problems")
    sys.exit(1 if bad else 0)


def score():
    pool, key = R.pool(), R.locked_key()
    raw, names, ordinary = R.corpus(pool)
    bag = {acc: Counter(R.words(t, names, ordinary)) for acc, t in raw.items()}
    short = {r["accession"]: Counter(R.words(r["description"], names, ordinary)) for r in R.read("peer-short.csv")}
    max_df, weight = R.FROZEN["max_df"], R.FROZEN["sic_weight"]
    rows = []
    for acc, name, cik, day, peers, _ in R.targets(key, "dev"):
        docs = {c: bag[R.usable(v, day)] for c, v in pool.items() if c != cik and R.usable(v, day)}
        sic = {c: R.sic_match(pool[cik]["sic"], pool[c]["sic"]) for c in docs}
        row = {"accession": acc, "target": name, "counted": len(peers)}
        for label, query in (("full", bag[R.usable(pool[cik], day)]), ("short", short[acc])):
            sim = R.similarity(query, docs, max_df)
            for method, scores in (("words", sim), ("both", {c: sim[c] + weight * sic[c] for c in docs})):
                chance = R.chances(scores)
                # a zero score is no match at all: the app does not list it
                row[f"{label}_{method}"] = sum(chance[c] for c in peers if scores[c] > 0)
        rows.append(row)
    summary = {m: R.summarise([(r[m], r["counted"]) for r in rows])
               for m in ("full_words", "full_both", "short_words", "short_both")}
    (R.OUT / "peer-short-result.json").write_text(json.dumps({"summary": summary, "targets": rows}, indent=1) + "\n")
    print(f"{'target':24} counted  full words  short words  full+SIC  short+SIC")
    for r in rows:
        print(f"{r['target']:24} {r['counted']:7}  " + "  ".join(
            f"{r[m] / r['counted']:10.0%}" for m in ("full_words", "short_words", "full_both", "short_both")))
    for m, s in summary.items():
        print(f"{m:12} mean {s['mean']:.4f} pooled {s['pooled']:.4f} range {s['lowest']:.3f}-{s['highest']:.3f}")


def self_test():
    assert sentences("One. Two, e.g.x here.") == 2
    assert named("We block ads for Block and Acme Widget.", {("block",), ("acme", "widget")}) == ["acme widget", "block"]
    print("ok")


if __name__ == "__main__":
    {"--check": check, "--self-test": self_test, "": score}[sys.argv[1] if len(sys.argv) > 1 else ""]()
