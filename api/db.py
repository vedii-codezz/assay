import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def path():
    return Path(os.environ.get("ASSAY_DB") or ROOT / "data" / "assay.db")


def connect():
    """One connection per request. check_same_thread: FastAPI may hand a request between threads."""
    path().parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path(), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((ROOT / "db" / "schema.sql").read_text())
    have = {r["name"] for r in con.execute("PRAGMA table_info(companies)")}
    for column, kind in (("cover_ticker", "text"), ("unlisted", "integer NOT NULL DEFAULT 0"), ("successor", "text")):
        if column not in have:  # a database made before the column
            con.execute(f"ALTER TABLE companies ADD COLUMN {column} {kind}")
    if "metric" not in {r["name"] for r in con.execute("PRAGMA table_info(screens)")}:
        con.execute("ALTER TABLE screens ADD COLUMN metric text NOT NULL DEFAULT 'ev_ebitda' "
                    "CHECK (metric IN ('ev_ebitda','ev_revenue','pe'))")
    return con
