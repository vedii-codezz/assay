"""Rank peers for each target and score the ranking against the bankers' lists.

    python3 scripts/research/peer_rank.py --check      every downloaded 10-K is whole
    python3 scripts/research/peer_rank.py --settle     write peer-key-locked.csv from the filing lists
    python3 scripts/research/peer_rank.py --extract    Item 1 of every 10-K, into the cache
    python3 scripts/research/peer_rank.py --sample 20  show 20 random companies' Item 1 to check by hand
    python3 scripts/research/peer_rank.py              score settings on the development half
    python3 scripts/research/peer_rank.py --final      the final half, once, from a clean commit
    python3 scripts/research/peer_rank.py --self-test

Rules and measures: docs/research/peer-finder.md. Method settings: FROZEN below.
"""
import csv, gzip, hashlib, json, math, random, re, subprocess, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
from peer_download import available, versions
from peer_key import CACHE, OUT, SUFFIX, read, write
from peer_text import item1

SEED, TOP = 20261224, 20
MAX_DF = (0.1, 0.25, 0.5)           # words in more than this share of descriptions are ignored
SIC_WEIGHT = (0.05, 0.1, 0.2, 0.4)  # added to the cosine, times the SIC match (0 to 1)
# Chosen on the development half: middle of the flat region (max_df 0.1-0.5, weight 0.05-0.1 all
# score 0.75-0.78 there), not the single best cell. The targets in peer-finder.md apply to "primary".
FROZEN = {"max_df": 0.25, "sic_weight": 0.1, "primary": "both"}
RESULT = OUT / "peer-final.json"
KEY_SHA256 = "d1d0daebbe3fd61c0c8a203d3e29cc22eb7f1fbe30141598df14e338592e1462"


# ---- data

def pool():
    """{cik: {"name", "names", "sic", "role", "filings"}} from the two peer-pool files."""
    out = {int(r["cik"]): {"name": r["name"], "names": [r["name"], *filter(None, r["former_names"].split("; "))],
                           "sic": r["sic"], "role": r["role"], "filings": []} for r in read("peer-pool.csv")}
    for r in read("peer-pool-filings.csv"):
        out[int(r["cik"])]["filings"].append({"accessionNumber": r["accession"], "reportDate": r["report_date"],
                                              "filingDate": r["filed"]})
    return out


def document(cik, f):
    return CACHE / "companies" / str(cik) / f"10K_{f['reportDate']}_{f['accessionNumber']}.htm.gz"


def texts_folder():
    """A new folder whenever the extractor changes, so old text is never reused."""
    return CACHE / f"item1-{hashlib.sha256((HERE / 'peer_text.py').read_bytes()).hexdigest()[:8]}"


def usable(company, day):
    found = versions(company["filings"], [day])
    return found[0]["accessionNumber"] if found else None


def locked_key():
    data = (OUT / "peer-key-locked.csv").read_bytes()
    if hashlib.sha256(data).hexdigest() != KEY_SHA256:
        sys.exit("peer-key-locked.csv has changed since it was locked. Show results with both keys.")
    return read("peer-key-locked.csv")


# ---- words

def tokens(text):
    return re.findall(r"[A-Za-z0-9]+", text.replace("&", " and ").replace("'s ", " ").replace("'", ""))


def name_words(name):
    words = [w.lower() for w in tokens(re.split(r" ?/", name)[0])]
    while words and words[-1] in SUFFIX | {"and"}:  # "Sturm, Ruger & Co" ends in "and"
        words.pop()
    if words and words[0] == "the":
        words.pop(0)
    return tuple(words)


def name_list(companies, ordinary):
    """{first word: [names, longest first]}: each company name, and each of its words that is not ordinary,
    since filings shorten names ("Wesson", "Ruger"). This takes some place names with it."""
    phrases = set()
    for c in companies.values():
        for name in c["names"]:
            words = name_words(name)
            if words:
                phrases.add(words)
                phrases.update((w,) for w in words if len(w) > 2 and w not in ordinary)
    by_first = {}
    for p in sorted(phrases, key=len, reverse=True):
        by_first.setdefault(p[0], []).append(p)
    return by_first


def words(text, names, ordinary=frozenset()):
    """Lowercase words of 3+ letters, without pool company names. An ordinary word ("block") goes only
    when capitalised; a name that is not one ("nCino", "agilon") goes however it is written."""
    raw = tokens(text)
    low = [w.lower() for w in raw]
    out, i = [], 0
    while i < len(raw):
        hit = None
        if not raw[i][0].islower() or low[i] not in ordinary:
            hit = next((p for p in names.get(low[i], ()) if tuple(low[i:i + len(p)]) == p), None)
        if hit:
            i += len(hit)
            continue
        if len(low[i]) > 2 and low[i].isalpha():
            out.append(low[i])
        i += 1
    return out


def corpus(companies):
    """(Item 1 texts by accession, company names to remove, ordinary words)."""
    folder = texts_folder()
    raw = {f["accessionNumber"]: gzip.decompress((folder / f"{f['accessionNumber']}.txt.gz").read_bytes()).decode()
           for c in companies.values() for f in c["filings"]}
    lower = Counter()
    for text in raw.values():
        lower.update({w for w in tokens(text) if w[0].islower()})
    ordinary = {w for w, n in lower.items() if n > len(raw) * 0.01}
    return raw, name_list(companies, ordinary), ordinary


def bags(companies):
    """{accession: Counter of words}. An empty Item 1 stays, as an empty bag."""
    raw, names, ordinary = corpus(companies)
    return {acc: Counter(words(text, names, ordinary)) for acc, text in raw.items()}


# ---- ranking

def weigher(query, docs, max_df):
    """bag -> its unit TF-IDF vector (1 + log tf), IDF from the query and these descriptions only."""
    everything = [query, *docs.values()]
    df = Counter()
    for bag in everything:
        df.update(bag.keys())
    n = len(everything)
    idf = {w: math.log(n / d) for w, d in df.items() if 1 < d <= max_df * n}

    def vector(bag):
        v = {w: (1 + math.log(t)) * idf[w] for w, t in bag.items() if w in idf}
        length = math.sqrt(sum(x * x for x in v.values()))
        return {w: x / length for w, x in v.items()} if length else {}

    return vector


def similarity(query, docs, max_df):
    """Cosine of each description to the query."""
    vector = weigher(query, docs, max_df)
    q = vector(query)
    return {key: sum(x * q.get(w, 0) for w, x in vector(bag).items()) for key, bag in docs.items()}


def sic_match(a, b):
    """1 for the same four digits, then 0.75, 0.5 and 0. A blank code matches nothing."""
    if not a or not b:
        return 0
    return next((n / 4 for n in (4, 3, 2) if a.zfill(4)[:n] == b.zfill(4)[:n]), 0)


def chances(scores, k=TOP):
    """{candidate: chance of being in the top k} when equal scores are ordered at random."""
    groups = {}
    for c, s in scores.items():
        groups.setdefault(s, []).append(c)
    out, free = {}, k
    for s in sorted(groups, reverse=True):
        p = min(1, free / len(groups[s])) if free > 0 else 0
        out.update(dict.fromkeys(groups[s], p))
        free -= len(groups[s])
    return out


def rankings(target, day, companies, bag, max_df, weight, keep=None):
    """{"sic" | "words" | "both": {cik: score}} over every other company with a usable 10-K on that day."""
    versions_ = {cik: usable(c, day) for cik, c in companies.items() if keep is None or cik in keep or cik == target}
    own = versions_.pop(target)
    docs = {cik: bag[acc] for cik, acc in versions_.items() if acc}
    sim = similarity(bag[own], docs, max_df)
    sic = {cik: sic_match(companies[target]["sic"], companies[cik]["sic"]) for cik in docs}
    return {"sic": sic, "words": sim, "both": {c: sim[c] + weight * sic[c] for c in docs}}


# ---- measures

def targets(key, half):
    """[(accession, name, target cik, proxy date, counted peer ciks, all banker pairs)] for one half."""
    rows = {}
    for r in key:
        rows.setdefault(r["accession"], []).append(r)
    out = []
    for s in read("peer-split.csv"):
        mine = rows[s["accession"]]
        peers = {int(r["peer_cik"]) for r in mine if r["status"] == "usable"}
        if s["half"] == half and len(peers) >= 5:  # below 5 after the download: removed, never reshuffled
            out.append((s["accession"], s["target"], int(mine[0]["target_cik"]), mine[0]["proxy_date"], peers, len(mine)))
    return out


def summarise(rows):
    """rows: [(found, counted)] per target."""
    shares = [f / n for f, n in rows]
    return {"targets": len(rows), "mean": sum(shares) / len(shares), "lowest": min(shares), "highest": max(shares),
            "pooled": sum(f for f, _ in rows) / sum(n for _, n in rows),
            "largest_possible": sum(min(TOP, n) / n for _, n in rows) / len(rows)}


def interval(gains, draws=10000):
    """95% paired bootstrap interval for the mean gain."""
    r = random.Random(SEED)
    means = sorted(sum(r.choices(gains, k=len(gains))) / len(gains) for _ in range(draws))
    return means[int(draws * 0.025)], means[int(draws * 0.975)]


def evaluate(these, companies, bag, max_df, weight, keep=None, drop=frozenset()):
    """One entry per target: {"peers": {method: {cik: chance}}, "order": {method: scores}}."""
    out = []
    for acc, name, cik, day, peers, pairs in these:
        ranked = rankings(cik, day, companies, bag, max_df, weight, keep)
        for scores in ranked.values():
            for c in drop:
                scores.pop(c, None)
        counted = sorted(peers - drop)
        if counted:
            p = {m: chances(s) for m, s in ranked.items()}
            out.append({"accession": acc, "target": name, "pairs": pairs,
                        "peers": {m: {c: p[m].get(c, 0) for c in counted} for m in p}, "order": ranked})
    return out


def table(results):
    return {m: summarise([(sum(r["peers"][m].values()), len(r["peers"][m])) for r in results])
            for m in ("sic", "words", "both")}


# ---- commands

def check():
    companies, bad = pool(), []
    todo = [(cik, f) for cik, c in companies.items() for f in c["filings"]]
    for cik, f in todo:
        path = document(cik, f)
        try:
            data = gzip.decompress(path.read_bytes())
        except (OSError, EOFError) as e:
            bad.append(f"{path}: {type(e).__name__}")
            continue
        end = re.sub(rb"(?s)<!--.*?-->", b"", data[-100000:])[-4000:]  # some filers append long comments
        if len(data) < 20000 or not re.search(rb"(?i)</(html|body|xbrl|document|ix:\w+)>", end) or b"Request Rate Threshold" in data[:5000]:
            bad.append(f"{path}: {len(data)} bytes, ends {data[-60:]!r}")
    print(f"{len(companies)} companies, {len(todo)} 10-Ks, {len(bad)} bad")
    print("\n".join(bad))
    days = sorted({r["proxy_date"] for r in read("peer-key.csv") if r["accession"] in {s["accession"] for s in read("peer-split.csv")}})
    for day, n in available([(c, v["role"], {}, v["filings"]) for c, v in companies.items()], days):
        print(f"  {day}: {n} usable random companies{'  <-- under 300' if n < 300 else ''}")


def settle():
    companies, key = pool(), read("peer-key.csv")
    for r in key:
        c = companies.get(int(r["peer_cik"])) if r["peer_cik"] else None
        if r["peer_cik"]:
            r["status"] = "usable" if c and usable(c, r["proxy_date"]) else "no usable 10-K"
        else:
            r["status"] = "unmatched"
    write("peer-key-locked.csv", key)
    print(Counter(r["status"] for r in key))
    for half in ("dev", "test"):
        these = targets(key, half)
        print(half, len(these), "targets;", [t[1] for t in these if not usable(companies[t[2]], t[3])], "without their own 10-K")


def extract_one(job):
    source, out = job
    out.write_bytes(gzip.compress(item1(gzip.decompress(source.read_bytes()).decode("utf-8", "replace")).encode()))


def extract():
    folder = texts_folder()
    folder.mkdir(exist_ok=True)
    jobs = [(document(cik, f), folder / f"{f['accessionNumber']}.txt.gz") for cik, c in pool().items() for f in c["filings"]]
    with ProcessPoolExecutor() as ex:
        list(ex.map(extract_one, jobs, chunksize=8))
    sizes = sorted((len(gzip.decompress(out.read_bytes())), out.name) for _, out in jobs)
    print(f"{len(sizes)} extracted; empty {sum(n == 0 for n, _ in sizes)}, under 5000 characters "
          f"{sum(0 < n < 5000 for n, _ in sizes)}, over 300000 {sum(n > 300000 for n, _ in sizes)}")


def sample(count):
    companies = pool()
    for cik in random.Random(SEED).sample(sorted(c for c, v in companies.items() if v["role"] == "random"), count):
        f = max(companies[cik]["filings"], key=lambda f: f["filingDate"])
        text = gzip.decompress((texts_folder() / f"{f['accessionNumber']}.txt.gz").read_bytes()).decode()
        print(f"\n## {cik} {companies[cik]['name']} {f['reportDate']} {len(text)} characters\n{document(cik, f)}")
        print(f"HEAD: {text[:300]!r}\nTAIL: {text[-400:]!r}")


def develop():
    companies, key = pool(), locked_key()
    bag, these = bags(companies), targets(key, "dev")
    for max_df in MAX_DF:
        for weight in SIC_WEIGHT:
            t = table(evaluate(these, companies, bag, max_df, weight))
            print(f"max_df {max_df} weight {weight}: " + "  ".join(f"{m} {v['mean']:.3f} (pooled {v['pooled']:.3f})" for m, v in t.items()))


def final():
    if FROZEN is None:
        sys.exit("Set FROZEN from the development half and commit first.")
    if RESULT.exists():
        sys.exit(f"{RESULT} exists. The final half is run once.")
    if subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=HERE).stdout.strip():
        sys.exit("Commit everything first.")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip()
    companies, key = pool(), locked_key()
    bag = bags(companies)
    settings = FROZEN["max_df"], FROZEN["sic_weight"]
    these = targets(key, "test")
    results = evaluate(these, companies, bag, *settings)
    scores = table(results)
    gains = {m: [sum(r["peers"][m].values()) / len(r["peers"][m]) - sum(r["peers"]["sic"].values()) / len(r["peers"]["sic"])
                 for r in results] for m in ("words", "both")}

    both_halves = {p for t in targets(key, "dev") for p in t[4]} & {p for t in these for p in t[4]}
    overlap = evaluate(these, companies, bag, *settings, drop=frozenset(both_halves))

    banker = {int(r["peer_cik"]) for r in key if r["peer_cik"]} | {int(r["target_cik"]) for r in key}
    added = sorted(c for c in companies if c not in banker)
    sizes = {}
    for size in (0, 100, 200, 300, 400, len(added)):
        draws = 1 if size in (0, len(added)) else 5
        tables = [table(evaluate(these, companies, bag, *settings, keep=banker | set(random.Random(SEED + i).sample(added, size))))
                  for i in range(draws)]
        sizes[size] = {m: sum(t[m]["mean"] for t in tables) / draws for m in scores}

    dev = evaluate(targets(key, "dev"), companies, bag, *settings)
    found = {half: {m: sum(sum(r["peers"][m].values()) for r in res) for m in scores} for half, res in (("dev", dev), ("test", results))}
    out = {
        "commit": commit, "settings": FROZEN,
        "key_sha256": KEY_SHA256,
        "scores": scores,
        "against_sic": {m: {"gain": sum(g) / len(g), "interval95": interval(g), "wins": sum(x > 1e-9 for x in g),
                            "ties": sum(abs(x) <= 1e-9 for x in g), "losses": sum(x < -1e-9 for x in g)} for m, g in gains.items()},
        "without_peers_in_both_halves": {"peers_in_both": len(both_halves), "scores": table(overlap)},
        "banker_pairs": {"all": len(key), "test_targets": sum(r["pairs"] for r in results), "found": found},
        "pool_size": sizes,
        "targets": [{"accession": r["accession"], "target": r["target"], "pairs": r["pairs"], "peers": r["peers"],
                     "order": {m: [[c, round(s, 6)] for c, s in sorted(o.items(), key=lambda x: -x[1])]
                               for m, o in r["order"].items()}} for r in results],
    }
    RESULT.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "targets"}, indent=1))


def self_test():
    assert chances({"a": 3, "b": 2, "c": 2, "d": 1}, 2) == {"a": 1, "b": 0.5, "c": 0.5, "d": 0}
    assert sic_match("7372", "7372") == 1 and sic_match("7372", "7371") == 0.75 and sic_match("", "") == 0
    assert sic_match("100", "0100") == 1
    names = name_list({1: {"names": ["BLOCK, INC."]}, 2: {"names": ["Flexsteel Industries Inc", "American Widget Co"]}}, {"american"})
    text = "Block and BLOCK sell a block to Flexsteel; FLEXSTEEL INDUSTRIES and American Widget buy American steel."
    assert words(text, names, {"block"}) == ["and", "sell", "block", "and", "buy", "american", "steel"]
    names = name_list({1: {"names": ["SMITH & WESSON BRANDS, INC.", "STURM RUGER & CO INC"]}}, {"and", "brands"})
    assert words("Smith and Wesson, Wesson and Ruger make brands", names) == ["and", "and", "make", "brands"]
    assert words("nCino and agilon grow", name_list({1: {"names": ["nCino, Inc.", "agilon health, inc."]}}, {"health"}), {"health"}) == ["and", "grow"]
    docs = {"x": Counter("cloud software cloud".split()), "y": Counter("oil wells".split())}
    sim = similarity(Counter("cloud software".split()), docs, 1.0)
    assert sim["x"] > 0.9 and sim["y"] == 0
    assert similarity(Counter(), {"x": Counter()}, 0.5) == {"x": 0}
    s = summarise([(1, 2), (10, 40)])
    assert s["mean"] == 0.375 and abs(s["pooled"] - 11 / 42) < 1e-9 and s["largest_possible"] == 0.75
    print("ok")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--sample":
        sample(int(sys.argv[2]))
    else:
        {"": develop, "--check": check, "--settle": settle, "--extract": extract, "--final": final,
         "--self-test": self_test}[arg]()
