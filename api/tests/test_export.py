"""The Excel Export on made-up companies. Recalculation needs LibreOffice; without it those tests are skipped."""
import io
import unittest

from api.tests import test_valuation_api as base
from api.tests.test_peers import READY

try:
    import openpyxl
except ImportError:
    openpyxl = None

if READY and openpyxl:
    from api import deals
    from api.calc import figure
    from api.tests import workbook


@unittest.skipUnless(READY and openpyxl, "needs api/requirements.txt")
class Export(unittest.TestCase):
    load, get, send, cid, screen = base.Valuation.load, base.Valuation.get, base.Valuation.send, base.Valuation.cid, base.Valuation.screen
    keep, price, prices, valuation, inputs, row = (getattr(base.Valuation, n) for n in ("keep", "price", "prices", "valuation", "inputs", "row"))

    def setUp(self):
        base.Valuation.setUp(self)
        # options that move with the price, a loss, a missing figure, and one peer left out
        self.on_disk["1"] = base.figures(options_outstanding=20, option_exercise_price=5, rsus_outstanding=3)
        self.on_disk["2"] = base.figures(ebitda=-10, net_income=1)
        self.on_disk["3"] = base.figures(net_debt=250)
        self.on_disk["3"]["revenue"] = figure(na_reason="missing_input", na_detail="no revenue tag")
        self.keep("Alpha", "Bravo", "Cedar", "Delta", "Echo")
        self.prices()
        self.send("PUT", f"/screens/{self.sid}/valuation-peers/{self.ids['Delta']}", {"in_average": False})
        self.inputs(operating_income=80, depreciation_amortization=20, revenue=900, net_income=60, total_debt=50, cash=10,
                    preferred_equity=0, noncontrolling_interest=0, finance_lease_liabilities=0, shares_outstanding=10,
                    dilutive_shares=1)

    def export(self, query=""):
        response = self.client.get(f"/api/v1/screens/{self.sid}/export.xlsx{query}")
        self.assertEqual(response.status_code, 200, response.text[:500])
        return response.content

    def test_sheets_formulas_and_blue_inputs(self):
        book = openpyxl.load_workbook(io.BytesIO(self.export()))
        self.assertEqual(book.sheetnames, ["Summary", "Peers", "Valuation", "Precedent Deals", "Sources"])
        peers = book["Peers"]
        self.assertEqual(peers["B2"].font.color.rgb[-6:], "0000FF")
        for cell in ("F2", "H2", "L2", "M2", "N2"):
            self.assertTrue(peers[cell].value.startswith("="), cell)
            self.assertEqual(peers[cell].font.color.rgb[-6:], "000000")
        self.assertTrue(book["Valuation"]["B3"].value.startswith("=IF(COUNT("))
        cited = [c.hyperlink.target for c in book["Sources"]["I"] if c.hyperlink]
        self.assertTrue(cited and all(t.startswith("https://") for t in cited))

    def test_text_is_never_a_formula(self):
        hostile = ["=1+1", "+1", "-1", "@SUM(1)", "=HYPERLINK(\"http://x\")\x07"]
        self.send("PATCH", f"/screens/{self.sid}", {"name": hostile[4], "subject_name": hostile[0]})
        for n, name in enumerate(hostile[:4]):
            self.price(("Alpha", "Bravo", "Cedar", "Delta")[n], 10, note=name)
        book = openpyxl.load_workbook(io.BytesIO(self.export()))
        summary = book["Summary"]
        self.assertEqual((summary["B1"].data_type, summary["B1"].value), ("s", "=HYPERLINK(\"http://x\")"))
        self.assertEqual((summary["B2"].data_type, summary["B2"].value), ("s", "=1+1"))
        notes = [c for c in book["Sources"]["J"] if c.value in hostile]
        self.assertEqual(sorted(c.value for c in notes), sorted(hostile[:4]))
        self.assertTrue(all(c.data_type == "s" for c in notes))

    def test_errors_from_the_endpoint(self):
        self.assertEqual(self.client.get("/api/v1/screens/999/export.xlsx").status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/screens/{self.sid}/export.xlsx?metric=nope").status_code, 400)
        self.keep(out=("Alpha", "Bravo", "Cedar", "Delta", "Echo"))
        self.assertEqual(self.client.get(f"/api/v1/screens/{self.sid}/export.xlsx").status_code, 422)

    def check(self, data, query):
        book = workbook.recalculate(data)
        self.assertEqual(workbook.errors(book), [])
        compared, wrong = workbook.compare(book, self.valuation(query), deals.listing(deals.load()))
        self.assertEqual(wrong, [])
        self.assertGreater(compared, 100)

    @unittest.skipUnless(READY and openpyxl and workbook.SOFFICE, "LibreOffice not installed: recalculation not checked")
    def test_recalculated_results_match_the_app(self):
        for query in ("?metric=ev_ebitda", "?metric=ev_revenue&average_method=median", "?metric=pe&average_method=mean"):
            with self.subTest(query):
                self.check(self.export(query), query)

    @unittest.skipUnless(READY and openpyxl and workbook.SOFFICE, "LibreOffice not installed: recalculation not checked")
    def test_a_price_changed_in_the_workbook_gives_what_the_app_gives(self):
        book = openpyxl.load_workbook(io.BytesIO(self.export()))
        names = {book["Peers"][f"A{n}"].value: n for n in range(2, 7)}
        for name, close in (("Alpha", 37.5), ("Echo", 9)):  # Alpha has options; Echo had no price at all
            row = next(n for full, n in names.items() if full.startswith(name))
            book["Peers"][f"B{row}"] = close
        changed = io.BytesIO()
        book.save(changed)
        self.price("Alpha", 37.5)
        self.price("Echo", 9)
        self.check(changed.getvalue(), "?metric=ev_ebitda")


if __name__ == "__main__":
    unittest.main()
