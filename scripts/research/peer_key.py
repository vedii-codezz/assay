"""Build the Peer Finder answer key from the advisers' "selected companies" lists.

    python3 scripts/research/peer_key.py            write docs/research/peer-key*.csv
    python3 scripts/research/peer_key.py --verify   every passage is in its filing and names its peers
    python3 scripts/research/peer_key.py --split     halve the eligible targets into dev and test
    python3 scripts/research/peer_key.py --self-test

The lists in peer-key-lists.csv were picked out of the cached proxies by Claude, as line ranges of
the text label_proxies.to_text() makes. Names are matched to SEC company numbers offline, from the
filing indexes: an exact name match, or a hand decision in BY_HAND. Nothing else is guessed.
"""
import csv, random, re, sys, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from label_proxies import to_text

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/research"
CACHE = Path.home() / ".cache/assay-sec"
ANNUAL = ("10-K", "10-KT")
FORMS = ANNUAL + ("10-Q", "20-F", "40-F")
# Targets whose list is not for the filer of the proxy: matched by name instead.
OTHER_TARGET = {"Greenbrook TMS"}
SUFFIX = {"inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "plc", "llc", "lp", "l",
          "p", "n", "v", "sa", "se", "ag", "ab", "asa", "nv", "the"}
# peer name as printed -> (CIK or None, why). None: no SEC filer we can tie it to.
BY_HAND = {
    'Alkami': (1529274, "checked by hand"),
    'Alphatec': (1350653, "checked by hand"),
    'Aquestive': (1398733, "checked by hand"),
    'Aspira': (926617, "checked by hand"),
    'Astrana': (1083446, "checked by hand"),
    'Avadel': (1012477, "checked by hand"),
    'Baytex': (1279495, "checked by hand"),
    'Brink': (78890, "checked by hand"),
    'Cadence Design': (813672, "checked by hand"),
    'CenterPoint': (1130310, "checked by hand"),
    'Cigna': (1739940, "checked by hand"),
    'Civitas': (1509589, "checked by hand"),
    'Clearway Energy': (1567683, "checked by hand"),
    'Clover Health': (1801170, "checked by hand"),
    'Coca-Cola Europacific': (1650107, "checked by hand"),
    'Cognizant': (1058290, "checked by hand"),
    'Coherus': (1512762, "checked by hand"),
    'Coterra': (858470, "checked by hand"),
    'Crescent': (1866175, "checked by hand"),
    'Delek Logistics': (1552797, "checked by hand"),
    'Diamondback': (1539838, "checked by hand"),
    'Digital Realty': (1297996, "checked by hand"),
    'Dillard': (28917, "checked by hand"),
    'Elevance': (1156039, "checked by hand"),
    'Enova': (1529864, "checked by hand"),
    'Eton': (1710340, "checked by hand"),
    'Euronet': (1029199, "checked by hand"),
    'Eversource': (72741, "checked by hand"),
    'Fidelity National Information': (1136893, "checked by hand"),
    'GE HealthCare': (1932393, "checked by hand"),
    'GoodRx': (1809519, "checked by hand"),
    'Gulfport': (874499, "checked by hand"),
    'Honeywell': (773840, "checked by hand"),
    'HighPeak': (1792849, "checked by hand"),
    'Howmet': (4281, "checked by hand"),
    'IDEAYA': (1676725, "checked by hand"),
    'Infusystem': (1337013, "checked by hand"),
    'InnovAge': (1834376, "checked by hand"),
    'Integra LifeSciences': (917520, "checked by hand"),
    'Interpublic': (51644, "checked by hand"),
    'Ironwood': (1446847, "checked by hand"),
    'Jack Henry': (779152, "checked by hand"),
    'Kohl': (885639, "checked by hand"),
    'Kornit Digital': (1625791, "checked by hand"),
    'LifeStance Health': (1845257, "checked by hand"),
    'Lifestance Health': (1845257, "checked by hand"),
    'Lightspeed': (1823306, "checked by hand"),
    'Lithium Argentina': (1440972, "checked by hand"),
    'MGM Resorts': (789570, "checked by hand"),
    'Mach Natural': (1980088, "checked by hand"),
    'Macy': (794367, "checked by hand"),
    'Magnolia Oil': (1698990, "checked by hand"),
    'Markforged': (1816613, "checked by hand"),
    'Marqueta': (1522540, "checked by hand"),
    'Matador': (1520006, "checked by hand"),
    'Materialise': (1091223, "checked by hand"),
    'Mayville': (1766368, "checked by hand"),
    'Mohawk': (851968, "checked by hand"),
    'Molina': (1179929, "checked by hand"),
    'Mynaric': (1850453, "checked by hand"),
    'Nexstar Media': (1142417, "checked by hand"),
    'NorthWestern Energy': (1993004, "checked by hand"),
    'Northwest Natural': (1733998, "checked by hand"),
    'Omnicom': (29989, "checked by hand"),
    'Oportun': (1538716, "checked by hand"),
    'Organon': (1821825, "checked by hand"),
    'Orthofix': (884624, "checked by hand"),
    'P3 Health': (1832511, "checked by hand"),
    'Pagaya': (1883085, "checked by hand"),
    'Palatin': (911216, "checked by hand"),
    'Pathward': (907471, "checked by hand"),
    'PayPal': (1633917, "checked by hand"),
    'Payoneer': (1845815, "checked by hand"),
    'Paysafe': (1833835, "checked by hand"),
    'Pediatrix Medical': (893949, "checked by hand"),
    'Pinnacle West': (764622, "checked by hand"),
    'Pioneer Natural': (1038357, "checked by hand"),
    'Plains All American': (1070423, "checked by hand"),
    'Planet Labs': (1836833, "checked by hand"),
    'Portland General': (784977, "checked by hand"),
    'Priority Technology': (1653558, "checked by hand"),
    'Privia': (1759655, "checked by hand"),
    'Quanex': (1423221, "checked by hand"),
    'Remitly': (1782170, "checked by hand"),
    'Rentokil': (930157, "checked by hand"),
    'Repay': (1720592, "checked by hand"),
    'Riley Exploration': (1001614, "checked by hand"),
    'Riley Permian': (1001614, "checked by hand"),
    'Shift4': (1794669, "checked by hand"),
    'Sigma Lithium': (1848309, "checked by hand"),
    'Sirius XM': (908937, "checked by hand"),
    'Smith & Wesson': (1092796, "checked by hand"),
    'Spirit AeroSystems': (1364885, "checked by hand"),
    'Spotify': (1639920, "checked by hand"),
    'Stantec': (1131383, "checked by hand"),
    'Stratasys': (1517396, "checked by hand"),
    'Sturm': (95029, "checked by hand"),
    'Sturm, Ruger': (95029, "checked by hand"),
    'TechTarget': (2018064, "checked by hand"),
    'Teledyne': (1094285, "checked by hand"),
    'Tenable': (1660280, "checked by hand"),
    'TransDigm': (1260221, "checked by hand"),
    'Treace Medical': (1630627, "checked by hand"),
    'US Physical Therapy': (885978, "checked by hand"),
    'U.S. Physical Therapy': (885978, "checked by hand"),
    'UnitedHealth': (731766, "checked by hand"),
    'Varonis': (1361113, "checked by hand"),
    'VieMed': (1729149, "checked by hand"),
    'WPP': (806968, "checked by hand"),
    'Walgreens Boots': (1618921, "checked by hand"),
    'Willdan': (1370450, "checked by hand"),
    'Winnebago': (107687, "checked by hand"),
    'Wise': (2099039, "checked by hand"),
    'ZoomInfo': (1794515, "checked by hand"),
    'agilon': (1831097, "checked by hand"),
    'Brookfield Renewable': (1533232, "checked by hand"),
    'Borr Drilling': (1715497, "checked by hand"),
    'Britvic': (None, "foreign company; the similar SEC name is a different one"),
    'Senior plc': (None, "foreign company; the similar SEC name is a different one"),
}
BANKS = ["A.G.P.", "Allen & Company", "Barclays", "BMO Capital Markets", "BofA Securities", "BofA", "Canaccord Genuity", "Centerview", "Deutsche Bank", "Intrepid Partners",
         "Duff & Phelps", "Evercore", "Goldman Sachs", "Greenhill", "Guggenheim", "Houlihan Lokey", "J.P. Morgan",
         "Janney", "Jefferies", "Keefe, Bruyette", "KBW", "Lazard", "Lenox", "Lincoln", "Moelis", "Morgan Stanley",
         "MTS Securities", "Needham", "Oppenheimer", "Piper Sandler", "PJT Partners", "Qatalyst", "Raymond James",
         "Rothschild", "Stephens", "Stifel", "TD Cowen", "Truist", "UBS", "Wainwright", "Wells Fargo", "William Blair"]


def norm(name):
    name = re.split(r" ?/", name)[0]  # "Primo Water Corp /CN/"
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    words = re.sub(r"[^a-z0-9]+", " ", name.replace("&", " and ").replace("'", "")).split()
    while words and words[-1] in SUFFIX:
        words.pop()
    if words and words[0] == "the":
        words.pop(0)
    return " ".join(words)


def index_rows(cache):
    for path in sorted(cache.glob("20??-QTR?.idx")):
        for line in path.read_text("latin-1").splitlines():
            form = line.split(" ", 1)[0]
            if form not in FORMS:
                continue
            m = re.match(r"\S+ +(.*?) +(\d+) +(\d{4}-\d{2}-\d{2}) +\S+\s*$", line)
            if m:
                yield form, m[1], int(m[2]), m[3]


def filers(rows):
    names, filings = {}, {}
    for form, name, cik, date in rows:
        names.setdefault(norm(name), set()).add(cik)
        filings.setdefault(cik, {"name": name, "rows": []})["rows"].append((date, form))
        filings[cik]["name"] = name
    return names, filings


def match(peer, names):
    """(cik, how). An exact normalised name, or a hand decision; several companies means no match."""
    if peer in BY_HAND:
        cik, why = BY_HAND[peer]
        return cik, why
    ciks = names.get(norm(peer), set())
    if len(ciks) == 1:
        return next(iter(ciks)), "exact name"
    return None, "several filers have this name" if ciks else "no filer with this name"


def flat(text):
    return " ".join(text.split()).lower()


def passage(text, lines):
    first, last = map(int, lines.split("-"))
    return "\n".join(text.split("\n")[first - 1:last])


def adviser(text, lines):
    """The bank named closest before the list."""
    before = "\n".join(text.split("\n")[:int(lines.split("-")[0])])
    return max((before.rfind(b), b) for b in BANKS)[1]


def read(name):
    with open(OUT / name, newline="") as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def texts():
    seen = {}
    def get(acc):
        if acc not in seen:
            seen[acc] = to_text((CACHE / "filings" / f"{acc}.txt").read_text(errors="replace"))
        return seen[acc]
    return get


def build():
    with open(CACHE / "manifest.csv", newline="") as f:
        manifest = {r["accession"]: r for r in csv.DictReader(f)}
    names, filings = filers(index_rows(CACHE))
    get, key, passages = texts(), {}, []
    for entry in read("peer-key-lists.csv"):
        acc, target = entry["accession"], entry["target"]
        proxy = manifest[acc]
        tcik = match(target, names)[0] if target in OTHER_TARGET else int(proxy["cik"])
        text = get(acc)
        bank = adviser(text, entry["lines"])
        passages.append({"accession": acc, "lines": entry["lines"], "adviser": bank, "passage": passage(text, entry["lines"])})
        for peer in entry["names"].split(";"):
            cik, how = match(peer, names)
            if cik == tcik and cik:
                continue  # the target listed beside its peers
            k = (acc, cik or norm(peer))
            if k in key:
                if bank not in key[k]["advisers"].split("; "):
                    key[k]["advisers"] += "; " + bank
                continue
            annual = sorted(d for d, form in filings.get(cik, {}).get("rows", []) if form in ANNUAL)
            status = ("unmatched" if not cik else "no 10-K" if not annual else
                      "10-K before proxy" if annual[0] < proxy["date"] else "10-K not yet confirmed")
            key[k] = {"accession": acc, "target": target, "target_cik": tcik or "", "proxy_date": proxy["date"],
                      "peer": peer, "peer_cik": cik or "", "peer_sec_name": filings.get(cik, {}).get("name", ""),
                      "match": how, "status": status, "advisers": bank, "lines": entry["lines"]}
    write("peer-key.csv", list(key.values()))
    write("peer-key-passages.csv", passages)
    summary(list(key.values()))


def summary(key):
    per = {}
    for r in key:
        per.setdefault((r["accession"], r["target"]), []).append(r["status"])
    print(f"{len(per)} targets, {len(key)} target-peer pairs")
    for status in sorted({r["status"] for r in key}):
        print(f"  {status}: {sum(r['status'] == status for r in key)}")
    for label, ok in (("matched to a 10-K filer", ("10-K before proxy", "10-K not yet confirmed")),
                      ("with a 10-K seen before the proxy", ("10-K before proxy",))):
        print(f"Targets with 5+ peers {label}: {sum(sum(s in ok for s in v) >= 5 for v in per.values())}")


def verify():
    get, stored, bad = texts(), {}, []
    for p in read("peer-key-passages.csv"):
        if flat(p["passage"]) not in flat(get(p["accession"])):
            bad.append(f"{p['accession']} {p['lines']}: passage not in the filing")
        stored[p["accession"], p["lines"]] = flat(p["passage"])
    for entry in read("peer-key-lists.csv"):
        text = stored.get((entry["accession"], entry["lines"]), "")
        bad += [f"{entry['accession']} {entry['lines']}: {n!r} not in the passage"
                for n in entry["names"].split(";") if flat(n) not in text]
    for r in read("peer-key.csv"):
        if flat(r["peer"]) not in stored.get((r["accession"], r["lines"]), ""):
            bad.append(f"{r['accession']}: {r['peer']!r} not in its passage")
    print("\n".join(bad) or "all passages found, every peer named in its passage")
    sys.exit(1 if bad else 0)


def split(key, seed=20261224):
    """Targets with 5+ peers that file 10-Ks, halved at random. {accession: "dev" or "test"}."""
    per = {}
    for r in key:
        if r["status"].startswith("10-K"):
            per[r["accession"]] = per.get(r["accession"], 0) + 1
    order = sorted(a for a, n in per.items() if n >= 5)
    random.Random(seed).shuffle(order)
    return {a: "dev" if i < len(order) // 2 else "test" for i, a in enumerate(order)}


def write_split():
    key = read("peer-key.csv")
    name = {r["accession"]: r["target"] for r in key}
    write("peer-split.csv", [{"accession": a, "target": name[a], "half": h} for a, h in sorted(split(key).items())])


def self_test():
    assert norm("The Sherwin-Williams Company") == norm("SHERWIN WILLIAMS CO")
    assert norm("Primo Water Corp /CN/") == "primo water"
    names, _ = filers([("10-K", "Acme Inc.", 1, "2024-01-01"), ("10-K", "ACME CORP", 2, "2024-01-01"),
                       ("20-F", "Bolt plc", 3, "2024-01-01")])
    assert match("Acme", names) == (None, "several filers have this name")
    assert match("Bolt", names)[0] == 3 and match("Nobody", names)[0] is None
    assert passage("a\nb\nc", "2-3") == "b\nc"
    rows = [{"accession": str(a), "status": "10-K before proxy"} for a in range(4) for _ in range(5)]
    rows += [{"accession": "9", "status": "unmatched"}] * 9
    halves = split(rows)
    assert sorted(halves.values()) == ["dev", "dev", "test", "test"] and halves == split(rows[::-1])
    print("ok")


if __name__ == "__main__":
    {"--verify": verify, "--self-test": self_test, "--split": write_split}.get(sys.argv[1] if len(sys.argv) > 1 else "", build)()
