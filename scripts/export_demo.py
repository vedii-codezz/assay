"""Save the API's answers as the static files behind /demo.

    .venv/bin/python -m scripts.export_demo data/assay.db SAVED_EXPORT.xlsx

The database is opened read-only and copied; only the copy is touched. SAVED_EXPORT.xlsx is the screen's
Excel Export, downloaded from the app. Every number comes from the API's own code: this script calculates none.
Needs the SEC data already on disk. Writes public/demo/.
"""
import functools, getpass, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public/demo"
SCREEN, PRICE_DATE = 1, "2026-12-24"  # the banner and src/app/demo.ts say the same
XLSX = "assay-toast-valuation.xlsx"


def private():
    """What must not be published, read from this machine and never printed."""
    git = [subprocess.run(["git", "config", key], capture_output=True, text=True, cwd=ROOT).stdout.strip()
           for key in ("user.name", "user.email")]
    agent = os.environ.get("SEC_USER_AGENT", "")
    words = [getpass.getuser(), str(Path.home()), "/home/", "/Users/", agent, *git, *re.findall(r"[\w.+-]+@[\w.-]+", agent)]
    return [w.lower() for w in words if len(w) > 3]


def check(name, text, secrets):
    low = text.lower()
    if any(s in low for s in secrets) or re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", low):
        sys.exit(f"{name} holds a name, email, contact or file path. Nothing was written.")


def shared(value, nodes, seen):
    """The value with every object and list inside it stored once in nodes and replaced by {"@": index}."""
    if not isinstance(value, (dict, list)):
        return value

    def ref(child):
        if not isinstance(child, (dict, list)):
            return child
        stored = shared(child, nodes, seen)
        key = json.dumps(stored, separators=(",", ":"))
        if key not in seen:
            seen[key] = len(nodes)
            nodes.append(stored)
        return {"@": seen[key]}

    return {k: ref(v) for k, v in value.items()} if isinstance(value, dict) else [ref(v) for v in value]


def main(source, workbook):
    secrets = private()
    os.environ.pop("SEC_USER_AGENT", None)  # nothing is fetched, and the screen must not offer to
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "demo.db"
        with sqlite3.connect(f"file:{Path(source).resolve()}?mode=ro", uri=True) as a, sqlite3.connect(copy) as b:
            a.backup(b)
        os.environ["ASSAY_DB"] = str(copy)
        from fastapi.testclient import TestClient
        from api import company_data
        company_data.load = functools.cache(company_data.load)  # 1,152 valuations read the same filings
        company_data.buyout = functools.cache(company_data.buyout)
        from api.main import app
        client, db = TestClient(app), sqlite3.connect(copy)

        def get(path):
            r = client.get("/api/v1" + path)
            if r.status_code != 200:
                sys.exit(f"{path}: {r.status_code} {r.text[:200]}")
            return r.json()

        saved = get(f"/screens/{SCREEN}/valuation")
        ids = [row["company"]["company_id"] for row in saved["rows"]]
        left_out = [row["company"]["company_id"] for row in saved["rows"] if not row["in_average"]]
        prices = {p["price_date"] for p in [*(row["price"] for row in saved["rows"]), saved["subject"]["price"]] if p}
        if prices != {PRICE_DATE}:
            sys.exit(f"Share prices are dated {sorted(prices)}, but the demo says {PRICE_DATE}.")
        with zipfile.ZipFile(workbook) as z:
            book = " ".join(z.read(n).decode("utf-8", "replace") for n in z.namelist())
        if str(saved["implied_value_per_share"]["value"])[:9] not in book:
            sys.exit("The workbook does not hold the saved value per share: export it again from the app.")
        check("The workbook", book, secrets)

        files = {name: get(path) for name, path in (
            ("screens", "/screens"), ("screen", f"/screens/{SCREEN}"), ("candidates", f"/screens/{SCREEN}/peer-candidates"),
            ("filters", "/filters"), ("deals", "/deals"))}
        files["screens"]["items"] = [s for s in files["screens"]["items"] if s["id"] == SCREEN]

        def rows_only(rows):
            return [{k: v for k, v in row.items() if k != "in_average"} for row in rows]

        files["rows"] = rows_only(saved["rows"])
        nodes, seen, combos = [], {}, {}
        for mask in range(2 ** len(ids)):  # bit n set: the n-th row is in the averages
            db.execute("DELETE FROM valuation_left_out WHERE screen_id = ?", [SCREEN])
            db.executemany("INSERT INTO valuation_left_out VALUES (?, ?)",
                           [(SCREEN, i) for n, i in enumerate(ids) if not mask >> n & 1])
            db.commit()
            for metric in ("ev_ebitda", "ev_revenue", "pe"):
                for method in ("harmonic", "median", "mean"):
                    out = get(f"/screens/{SCREEN}/valuation?metric={metric}&average_method={method}")
                    if rows_only(out.pop("rows")) != files["rows"]:
                        sys.exit("A row changed with the choice: the demo's files cannot hold that.")
                    combos[f"{mask}|{metric}|{method}"] = shared(out, nodes, seen)
            print(f"\r{mask + 1} of {2 ** len(ids)} peer choices", end="", flush=True)
        print()
        files["combos"] = {"nodes": nodes, "combos": combos}
        files["meta"] = {"metric": saved["metric"], "average_method": saved["average_method"], "left_out": left_out}

        texts = {name: json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n" for name, data in files.items()}
        for name, text in texts.items():
            check(f"{name}.json", text, secrets)
        OUT.mkdir(parents=True, exist_ok=True)
        for name, text in texts.items():
            (OUT / f"{name}.json").write_text(text)
        shutil.copyfile(workbook, OUT / XLSX)
    print(f"Wrote {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
