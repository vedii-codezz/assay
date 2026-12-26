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
    if not any(r["name"] == "cover_ticker" for r in con.execute("PRAGMA table_info(companies)")):
        con.execute("ALTER TABLE companies ADD COLUMN cover_ticker text")  # a database made before the column
    return con
