"""Excel Export on real filings: recalculate in LibreOffice and compare with the app, before and after changing a price.

    cp data/assay.db /tmp/test.db && ASSAY_DB=/tmp/test.db .venv/bin/python -m scripts.check_export

Needs the loaded database (a throwaway copy: screens and prices are saved in it), the cached SEC data and
LibreOffice. Every price and subject figure is a made-up TEST value. Workbooks go to shots/.
"""
import io
import os
import sys
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from api import deals
from api.main import app
from api.tests import workbook

PEERS = [("FLEXSTEEL", 40), ("TEGNA", 18), ("Apple Inc", 200), ("Riley Exploration", 28), ("Varex", 12), ("IDEAYA", 25),
         ("Monster Beverage", 60), ("HNI CORP", None)]
SUBJECT = dict(revenue=400e6, operating_income=40e6, depreciation_amortization=10e6, net_income=30e6, total_debt=100e6,
               cash=20e6, preferred_equity=0, noncontrolling_interest=0, finance_lease_liabilities=0,
               shares_outstanding=20e6, dilutive_shares=1e6)
DAY = (date.today() - timedelta(2)).isoformat()


def main():
    if not workbook.SOFFICE:
        sys.exit("LibreOffice is not installed: recalculation not checked.")
    if not os.environ.get("ASSAY_DB"):
        sys.exit("Set ASSAY_DB to a throwaway copy of the database.")
    client = TestClient(app)

    def call(method, path, body=None):
        response = client.request(method, "/api/v1" + path, json=body)
        assert response.is_success, (path, response.text[:300])
        return response

    ids = [call("GET", f"/companies?q={q}").json()["items"][0]["id"] for q, _ in PEERS]
    for company in ids:
        call("DELETE", f"/companies/{company}/prices")

    def screen(name, companies, subject):
        sid = call("POST", "/screens", {"name": name, "subject_name": "TEST Subject Co (made up)",
                                        "business_description": "furniture and seating"}).json()["id"]
        call("PUT", f"/screens/{sid}/peers", {"items": [{"company_id": c} for c in companies]})
        call("PUT", f"/screens/{sid}/subject-inputs",
             {"items": [{"metric": k, "value": v, "note": "TEST figure, made up"} for k, v in subject.items()]})
        return sid

    def price(n, close):
        call("POST", f"/companies/{ids[n]}/prices", {"price_date": DAY, "close": close, "note": "TEST price, not real"})

    def check(label, sid, data, query, exported=True):
        book = workbook.recalculate(data)
        assert not workbook.errors(book), workbook.errors(book)[:5]
        out = call("GET", f"/screens/{sid}/valuation{query}").json()
        compared, wrong = workbook.compare(book, out, deals.listing(deals.load()))
        assert not wrong, wrong[:8]
        if exported:
            cells, stale = workbook.stored_wrong(data)
            assert not stale, stale[:8]
            label += f" ({cells} stored results)"
        per_share = out["implied_value_per_share"]
        print(f"{label:76} {compared} cells match; value per share: workbook {book['Summary']['C11'].value}, "
              f"app {per_share['value'] if per_share['value'] is not None else per_share['status']}")

    for n, (_, close) in enumerate(PEERS):
        if close:
            price(n, close)
    full = screen("TEST Flexsteel example, made-up prices", ids, SUBJECT)
    # a second screen with gaps: a peer not downloaded, one with negative EBITDA, and a subject with no debt or D&A
    gaps = screen("TEST screen with missing data", [ids[0], ids[5], ids[7]], {"revenue": 400e6, "operating_income": 40e6})

    Path("shots").mkdir(exist_ok=True)
    books = {}
    for label, sid, name in (("Flexsteel example", full, "assay-example-flexsteel.xlsx"),
                             ("Screen with missing data", gaps, "assay-example-missing-data.xlsx")):
        for metric in ("ev_ebitda", "ev_revenue", "pe"):
            query = f"?metric={metric}"
            data = call("GET", f"/screens/{sid}/export.xlsx{query}").content
            if metric == "ev_ebitda":
                Path("shots", name).write_bytes(data)
                books[sid] = data
            check(f"{label}, {metric}", sid, data, query)

    loss = screen("TEST subject with a loss", ids[:5], {**SUBJECT, "operating_income": -60e6, "net_income": -30e6})
    # a public subject: filed figures, and Flexsteel's options make its share count follow its price
    public = call("POST", "/screens", {"name": "TEST public subject", "subject_name": "Flexsteel",
                                       "subject_company_id": ids[0]}).json()["id"]
    call("PUT", f"/screens/{public}/peers", {"items": [{"company_id": c} for c in ids[1:7]]})
    for label, sid, metrics in (("Subject with a loss", loss, ("ev_ebitda", "pe")),
                                ("Public subject", public, ("ev_ebitda", "ev_revenue", "pe"))):
        for metric in metrics:
            data = call("GET", f"/screens/{sid}/export.xlsx?metric={metric}").content
            check(f"{label}, {metric}", sid, data, f"?metric={metric}")
    book = load_workbook(io.BytesIO(call("GET", f"/screens/{public}/export.xlsx").content))
    book["Valuation"]["B11"] = 62.25
    moved = io.BytesIO()
    book.save(moved)
    price(0, 62.25)
    check("Public subject, its price changed to 62.25", public, moved.getvalue(), "?metric=ev_ebitda", False)
    price(0, 40)

    book = load_workbook(io.BytesIO(books[full]))
    row = next(n for n in range(2, 20) if "FLEXSTEEL" in str(book["Peers"][f"A{n}"].value))
    book["Peers"][f"B{row}"] = 55.5  # Flexsteel has options, so its share count moves too
    changed = io.BytesIO()
    book.save(changed)
    price(0, 55.5)
    check("Flexsteel example, its price changed to 55.50", full, changed.getvalue(), "?metric=ev_ebitda", False)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
