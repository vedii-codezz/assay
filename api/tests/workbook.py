"""Recalculate an exported workbook in LibreOffice and compare it with the API. Used by test_export.py and
scripts/check_export.py."""
import io
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from openpyxl import load_workbook

SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")


def recalculate(data):
    """The workbook's computed values: LibreOffice opens it, calculates and saves it again."""
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder, "in.xlsx")
        source.write_bytes(data)
        subprocess.run([SOFFICE, "--headless", f"-env:UserInstallation={Path(folder, 'profile').as_uri()}",
                        "--convert-to", "xlsx", "--outdir", str(Path(folder, "out")), str(source)],
                       check=True, capture_output=True, timeout=180)
        return load_workbook(io.BytesIO(Path(folder, "out", "in.xlsx").read_bytes()), data_only=True)


def errors(book):
    return [f"{s.title}!{c.coordinate}: {c.value}" for s in book for row in s.iter_rows() for c in row
            if isinstance(c.value, str) and c.data_type == "e" or isinstance(c.value, str) and c.value.startswith(("#", "Err:"))]


def compare(book, out, listing):
    """(number of cells compared, mismatches) between the recalculated book and the API's figures."""
    compared, wrong = 0, []

    def same(sheet, cell, figure):
        nonlocal compared
        compared += 1
        got = book[sheet][cell].value
        want = figure["value"] if figure["value"] is not None else figure["status"]
        if isinstance(want, str) or not isinstance(got, (int, float)):
            ok = got == want
        else:
            ok = math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-9)
        if not ok:
            wrong.append(f"{sheet}!{cell}: workbook {got!r}, app {want!r}")

    for n, r in enumerate(out["rows"], 2):
        same("Peers", f"H{n}", r["enterprise_value"])
        for column, metric in zip("LMN", ("ev_revenue", "ev_ebitda", "pe")):
            same("Peers", f"{column}{n}", r[metric])
    method = out["average_method"]
    stats = {"harmonic": 3, "median": 4, "mean": 5, "q1": 6, "q3": 7}
    column = {"ev_revenue": "B", "ev_ebitda": "C", "pe": "D"}[out["metric"]]
    for key, row in stats.items():
        name = {"harmonic": "harmonic_mean"}.get(key, key)
        same("Valuation", f"{column}{row}", out[name])
    for row, prefix, value in ((19, "range_low", "range_low"), (20, "implied", "implied_value_per_share"),
                               (21, "range_high", "range_high")):
        same("Valuation", f"C{row}", out[f"{prefix}_enterprise_value"])
        same("Valuation", f"D{row}", out[f"{prefix}_equity_value"])
        same("Valuation", f"E{row}", out[value])
    same("Summary", "C11", out["implied_value_per_share"])
    same("Summary", "B13", out["sensitivity_low"])
    same("Summary", "B14", out["sensitivity_high"])
    assert method in stats
    for n, d in enumerate(listing["items"], 2):
        same("Precedent Deals", f"D{n}", d["enterprise_value"])
        for c, metric in zip("IJK", ("ev_revenue", "ev_ebitda", "pe")):
            same("Precedent Deals", f"{c}{n}", d[metric])
    start = len(listing["items"]) + 3
    for c, metric in (("B", "ev_revenue"), ("C", "ev_ebitda")):
        for row, key in enumerate(("median", "q1", "q3", "harmonic_mean"), start + 1):
            same("Precedent Deals", f"{c}{row}", listing["summary"][metric][key])
        same("Precedent Deals", f"{c}{start + 5}", {"value": listing["summary"][metric]["n_used"]})
    return compared, wrong
