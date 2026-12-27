"""Recalculate an exported workbook in LibreOffice and compare it with the API. Used by test_export.py and
scripts/check_export.py."""
import io
import math
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from openpyxl import load_workbook

SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")
MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def recalculate(data):
    """The workbook's computed values: LibreOffice opens it, calculates and saves it again."""
    # LibreOffice keeps stored results as they are: openpyxl drops them, so this is a real recalculation
    saved = io.BytesIO()
    load_workbook(io.BytesIO(data)).save(saved)
    data = saved.getvalue()
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder, "in.xlsx")
        source.write_bytes(data)
        subprocess.run([SOFFICE, "--headless", f"-env:UserInstallation={Path(folder, 'profile').as_uri()}",
                        "--convert-to", "xlsx", "--outdir", str(Path(folder, "out")), str(source)],
                       check=True, capture_output=True, timeout=180)
        return load_workbook(io.BytesIO(Path(folder, "out", "in.xlsx").read_bytes()), data_only=True)


def stored_wrong(data):
    """(formula cells, those whose stored result is missing or is not what a recalculation gives)."""
    formulas = load_workbook(io.BytesIO(data))
    kept = load_workbook(io.BytesIO(data), data_only=True)
    fresh = recalculate(data)
    checked, wrong = 0, []
    with zipfile.ZipFile(io.BytesIO(data)) as parts:
        for n, sheet in enumerate(formulas, 1):
            xml = ET.fromstring(parts.read(f"xl/worksheets/sheet{n}.xml"))
            # openpyxl reads a stored "" as nothing, so presence is read from the file itself
            present = {c.get("r") for c in xml.iter(f"{MAIN}c") if c.find(f"{MAIN}v") is not None}
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.data_type != "f":
                        continue
                    checked += 1
                    at = cell.coordinate
                    got, want = kept[sheet.title][at].value, fresh[sheet.title][at].value
                    got, want = ("" if v is None else v for v in (got, want))
                    same = got == want if isinstance(got, str) or isinstance(want, str) else \
                        math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-9)
                    if at not in present or not same:
                        wrong.append(f"{sheet.title}!{at}: stored {got!r}, recalculated {want!r}")
    return checked, wrong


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
    same("Summary", "D13", out["sensitivity_high"])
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
