"""Numbers and examples from the saved final result. Nothing is ranked or scored again.

    python3 scripts/research/peer_report.py           print the numbers, write peer-finder-examples.md
    python3 scripts/research/peer_report.py --verify  every quoted passage is in that 10-K's Item 1
"""
import gzip, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import peer_rank as R

# Found after the key was locked: "Atlantica" matched an unrelated shell, ATLANTICA INC.
# The company on the bankers' list files no 10-K. Results are shown with and without it.
WRONG = "Atlantica"
METHODS = ("sic", "words", "both")


def flat(text):
    return " ".join(text.split())


def verify():
    bad = 0
    for r in R.read("peer-examples.csv"):
        for side in ("target", "peer"):
            item = gzip.decompress((R.texts_folder() / f"{r[side + '_accession']}.txt.gz").read_bytes()).decode()
            if not r[side + "_passage"] or flat(r[side + "_passage"]) not in flat(item):
                bad += 1
                print(f"{r['target']} {r['rank']}: {side} passage not in its 10-K")
    print(f"{bad} bad passages")
    sys.exit(1 if bad else 0)


def numbers():
    result, key = json.loads(R.RESULT.read_text()), R.locked_key()
    wrong = {(r["accession"], r["peer_cik"]) for r in key if r["peer"] == WRONG}
    for label, drop in (("locked key", set()), ("without the wrong match", wrong)):
        rows = [{m: {c: p for c, p in t["peers"][m].items() if (t["accession"], c) not in drop} for m in METHODS}
                for t in result["targets"]]
        print(label)
        for m in METHODS:
            s = R.summarise([(sum(r[m].values()), len(r[m])) for r in rows])
            gain = sum(sum(r[m].values()) / len(r[m]) - sum(r["sic"].values()) / len(r["sic"]) for r in rows) / len(rows)
            print(f"  {m:5} mean {s['mean']:.4f} pooled {s['pooled']:.4f} range {s['lowest']:.3f}-{s['highest']:.3f} gain {gain:.4f}")
    print("counted pairs", sum(len(t["peers"]["both"]) for t in result["targets"]))
    for k in (20, 50, 100):
        hit = total = 0
        for t in result["targets"]:
            top = {str(c) for c, _ in t["order"]["both"][:k]}
            hit += len(top & set(t["peers"]["both"]))
            total += len(t["peers"]["both"])
        print(f"primary ranking, pooled share in top {k}: {hit / total:.3f}")
    print("\n| Target | Peers counted | Words + SIC | Words | SIC only |\n| --- | --- | --- | --- | --- |")
    for t in sorted(result["targets"], key=lambda t: sum(t["peers"]["both"].values()) / len(t["peers"]["both"])):
        n = len(t["peers"]["both"])
        print(f"| {t['target']} | {n} of {t['pairs']} | " +
              " | ".join(f"{sum(t['peers'][m].values()) / n:.0%}" for m in ("both", "words", "sic")) + " |")


def examples():
    rows = R.read("peer-examples.csv")
    out = ["# Peer Finder: top 10 for five final-test targets", "",
           "The five targets were fixed by seed before scoring. Ranking: words plus SIC code. The note is "
           "Claude's reading; each quote is checked against that 10-K's Item 1 by `peer_report.py --verify`. "
           "\"Not chosen\" does not mean a bad match.", ""]
    for target in dict.fromkeys(r["target"] for r in rows):
        mine = [r for r in rows if r["target"] == target]
        out += [f"## {target}", f"{sum(r['bankers_chose'] == 'yes' for r in mine)} of 10 were also chosen by the "
                f"bankers. Target 10-K: `{mine[0]['target_accession']}`.", ""]
        for r in mine:
            out += [f"{r['rank']}. **{r['company']}**{' (bankers chose)' if r['bankers_chose'] == 'yes' else ''}: {r['note']}",
                    f"   - {target}: \"{r['target_passage']}\"",
                    f"   - Peer (`{r['peer_accession']}`): \"{r['peer_passage']}\""]
        out.append("")
    (R.OUT / "peer-finder-examples.md").write_text("\n".join(out))


if __name__ == "__main__":
    if "--verify" in sys.argv:
        verify()
    numbers()
    examples()
