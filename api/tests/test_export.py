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
    from api import deals, export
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

    def summary(self, query=""):
        sheet = openpyxl.load_workbook(io.BytesIO(self.export(query)))["Summary"]
        return [sheet[f"A{n}"].value for n in range(17, sheet.max_row + 1)]

    def test_the_summary_carries_the_apps_warnings(self):
        from api import wording
        for query in ("?metric=ev_ebitda", "?metric=ev_revenue", "?metric=pe"):
            out, lines = self.valuation(query), self.summary(query)
            nine = [out[k] for keys in (("range_low", "implied_value_per_share", "range_high"),
                                        ("range_low_equity_value", "implied_equity_value", "range_high_equity_value"),
                                        ("range_low_enterprise_value", "implied_enterprise_value", "range_high_enterprise_value"))
                    for k in keys]
            self.assertEqual(sorted(out["implied_flags"]), sorted({x for f in nine for x in f["flags"]}))
            for about, codes in (("the implied value", out["implied_flags"]), ("the averages of", out["flags"])):
                warnings, notes = wording.by_colour(codes)
                said = lambda kind: [x.split(": ", 1)[1] for x in lines if x.startswith(f"{kind} on {about}")]
                self.assertEqual(said("Warnings"), [(wording.flag_line(warnings) if warnings else "none") + "."])
                self.assertEqual(said("Notes"), [wording.flag_line(notes) + "."] if notes else [])
            blocked = [x for x in lines if x.startswith("Step that can’t be done: ")]
            self.assertEqual(bool(blocked), any(f["value"] is None for f in nine))
        self.assertTrue(any("Peers sheet" in x for x in lines))

    def test_every_formula_stores_a_result_and_the_price_comparison(self):
        self.sid = self.screen(subject_company_id=self.cid("Echo"))
        self.keep("Alpha", "Bravo", "Cedar", "Delta")
        self.price("Echo", 11)
        summary = openpyxl.load_workbook(io.BytesIO(self.export()), data_only=True)["Summary"]
        out = self.valuation()
        self.assertEqual((summary["B6"].value, summary["C6"].value[:10]), (11, "price date"))
        self.assertAlmostEqual(summary["C11"].value, out["implied_value_per_share"]["value"])
        self.assertAlmostEqual(summary["C12"].value, out["implied_value_per_share"]["value"] / 11 - 1)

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

    def changed(self, data, sheet, cell, value):
        book = openpyxl.load_workbook(io.BytesIO(data))
        book[sheet][cell] = value
        out = io.BytesIO()
        book.save(out)
        return out.getvalue()

    def test_typed_figures_of_equal_value_have_their_own_cells(self):
        self.inputs(operating_income=20, depreciation_amortization=20, revenue=900, net_income=20, total_debt=10, cash=10,
                    preferred_equity=0, noncontrolling_interest=0, finance_lease_liabilities=0, shares_outstanding=10,
                    dilutive_shares=10)
        sources = openpyxl.load_workbook(io.BytesIO(self.export()))["Sources"]
        names = [sources[f"B{n}"].value for n in range(2, sources.max_row + 1) if sources[f"F{n}"].value == "entered by you"]
        for name in ("Operating income", "Depreciation amortization", "Total debt", "Cash", "Shares outstanding",
                     "Dilutive shares", "Preferred equity", "Noncontrolling interest"):
            self.assertIn(name, names)

    def test_deal_text_is_never_a_formula(self):
        listing = deals.listing(deals.load())
        listing["items"][0]["acquirer_name"] = "=1+1"
        book = openpyxl.load_workbook(io.BytesIO(export.workbook(self.valuation(), listing)))
        cells = [c for s in book for r in s.iter_rows() for c in r if c.value == "=1+1"]
        self.assertTrue(cells and all(c.data_type == "s" for c in cells))

    def test_a_called_off_deal_is_listed_and_kept_out_of_the_averages(self):
        sheet = openpyxl.load_workbook(io.BytesIO(self.export()))["Precedent Deals"]
        rows = {sheet[f"A{n}"].value: n for n in range(2, 22)}
        n = rows["McGrath RentCorp"]
        self.assertEqual((sheet[f"L{n}"].value, sheet[f"Q{n}"].value), ("Needs review; called off 2024-09-17", "no"))
        self.assertIn("000119312524221095", sheet[f"R{n}"].hyperlink.target)
        self.assertEqual([sheet[f"Q{r}"].value for r in rows.values()].count("no"), 1)
        self.assertEqual(sheet["B24"].value, "=IF(COUNT(S2:S21)<1,\"NA\",MEDIAN(S2:S21))")
        self.assertIn("Stretches the range", sheet[f"M{rows['Talkspace']}"].value)

    @unittest.skipUnless(READY and openpyxl and workbook.SOFFICE, "LibreOffice not installed: recalculation not checked")
    def test_one_typed_figure_changed_in_the_workbook(self):
        data = self.export()
        sources = openpyxl.load_workbook(io.BytesIO(data))["Sources"]
        row = next(n for n in range(2, sources.max_row + 1) if sources[f"B{n}"].value == "Cash")
        data = self.changed(data, "Sources", f"C{row}", 35)
        self.inputs(operating_income=80, depreciation_amortization=20, revenue=900, net_income=60, total_debt=50, cash=35,
                    preferred_equity=0, noncontrolling_interest=0, finance_lease_liabilities=0, shares_outstanding=10,
                    dilutive_shares=1)
        self.check(data, "?metric=ev_ebitda", exported=False)

    @unittest.skipUnless(READY and openpyxl and workbook.SOFFICE, "LibreOffice not installed: recalculation not checked")
    def test_a_loss_making_subject_is_nm_not_na(self):
        self.inputs(operating_income=-80, depreciation_amortization=20, revenue=900, net_income=-60, total_debt=50, cash=10,
                    preferred_equity=0, noncontrolling_interest=0, finance_lease_liabilities=0, shares_outstanding=10,
                    dilutive_shares=1)
        self.price("Echo", 11)  # a third usable peer: fewer give no average
        for query in ("?metric=ev_ebitda", "?metric=pe"):
            self.assertEqual(self.valuation(query)["implied_value_per_share"]["status"], "NM")
            self.check(self.export(query), query)

    @unittest.skipUnless(READY and openpyxl and workbook.SOFFICE, "LibreOffice not installed: recalculation not checked")
    def test_a_public_subject_and_its_price(self):
        self.sid = self.screen(subject_company_id=self.cid("Echo"))
        self.on_disk["5"] = base.figures(options_outstanding=30, option_exercise_price=4, rsus_outstanding=2, net_debt=40)
        self.keep("Alpha", "Bravo", "Cedar", "Delta")
        self.price("Echo", 11)
        for query in ("?metric=ev_ebitda", "?metric=ev_revenue", "?metric=pe"):
            self.check(self.export(query), query)
        data = self.changed(self.export(), "Valuation", "B11", 25)
        self.price("Echo", 25)
        self.check(data, "?metric=ev_ebitda", exported=False)

    def check(self, data, query, exported=True):
        book = workbook.recalculate(data)
        self.assertEqual(workbook.errors(book), [])
        if exported:
            cells, stale = workbook.stored_wrong(data)
            self.assertEqual(stale, [])
            self.assertGreater(cells, 100)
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
        self.check(changed.getvalue(), "?metric=ev_ebitda", exported=False)


if __name__ == "__main__":
    unittest.main()
