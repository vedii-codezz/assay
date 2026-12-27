"""Valuation screen endpoints and the SEC cache, on made-up companies and a fake SEC. No network."""
import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from api.tests import test_peers
from api.tests.test_peers import READY

if READY:
    from api import company_data
    from api.ingest.edgar import Edgar, EdgarError
    from api.tests.test_valuation import company

TODAY = date.today().isoformat()


def figures(**values):
    """A company with 100 shares and no dilution or bridge: EV/EBITDA = price, P/E = 2 x price."""
    base = {"revenue": 1000, "ebitda": 100, "net_income": 50, "short_term_investments": 0, "net_debt": 0, "preferred_equity": 0,
            "noncontrolling_interest": 0, "finance_lease_liabilities": 0, "shares_outstanding": 100,
            "options_outstanding": 0, "rsus_outstanding": 0}
    return company("x", **{**base, **values})


@unittest.skipUnless(READY, "needs api/requirements.txt")
class Valuation(unittest.TestCase):
    load, get, send, cid, screen = (getattr(test_peers.PeerFinder, n) for n in ("load", "get", "send", "cid", "screen"))

    def setUp(self):
        test_peers.PeerFinder.setUp(self)
        self.on_disk = {}  # cik: figures
        patch = mock.patch.object(company_data, "load", lambda cik: self.on_disk.get(cik))
        patch.start()
        self.addCleanup(patch.stop)
        names = ["Alpha", "Bravo", "Cedar", "Delta", "Echo"]
        self.ids = {n: self.cid(n) for n in names}
        self.sid = self.screen(business_description="Pressure gauges.")
        self.keep("Alpha", "Bravo", "Cedar", "Delta")
        for n, name in enumerate(names):
            self.on_disk[str(n + 1)] = figures()

    def keep(self, *names, out=()):
        items = [{"company_id": self.ids[n], "included": n not in out} for n in (*names, *out)]
        self.send("PUT", f"/screens/{self.sid}/peers", {"items": items})

    def price(self, name, close, day=TODAY, status=201, **extra):
        return self.send("POST", f"/companies/{self.ids[name]}/prices", {"price_date": day, "close": close, **extra}, status)

    def prices(self):
        for name, close in zip(("Alpha", "Bravo", "Cedar", "Delta"), (10, 12, 15, 20)):
            self.price(name, close)

    def valuation(self, query=""):
        return self.get(f"/screens/{self.sid}/valuation{query}")

    def inputs(self, **values):
        items = [{"metric": k, "value": v, "note": "management accounts"} for k, v in values.items()]
        return self.client.put(f"/api/v1/screens/{self.sid}/subject-inputs", json={"items": items})

    def row(self, out, name):
        return next(r for r in out["rows"] if r["company"]["name"].startswith(name))

    def test_a_new_screen_averages_harmonically_and_remembers_its_multiple(self):
        out = self.valuation()
        self.assertEqual((out["average_method"], out["metric"]), ("harmonic", "ev_ebitda"))
        self.send("PATCH", f"/screens/{self.sid}", {"metric": "ev_revenue"})
        self.assertEqual(self.valuation()["metric"], "ev_revenue")
        self.assertEqual(self.valuation("?metric=pe")["metric"], "pe")
        self.send("PATCH", f"/screens/{self.sid}", {"metric": "ev_sales"}, 400)

    def test_no_price_is_na_and_never_filled_in(self):
        out = self.valuation()
        row = self.row(out, "Alpha")
        self.assertIsNone(row["price"])
        self.assertEqual((row["ev_ebitda"]["status"], row["ev_ebitda"]["na_reason"]), ("NA", "no_price"))
        self.assertEqual(out["harmonic_mean"]["na_reason"], "too_few_values")
        self.assertEqual((out["n_used"], out["n_total"]), (0, 4))

    def test_a_price_is_saved_labelled_and_the_last_one_entered_wins(self):
        self.price("Alpha", 11)
        self.price("Alpha", 10, note="TEST")
        row = self.row(self.valuation(), "Alpha")
        self.assertEqual((row["price"]["close"], row["price"]["price_date"], row["price"]["note"]), (10, TODAY, "TEST"))
        self.assertAlmostEqual(row["ev_ebitda"]["value"], 10)
        self.client.delete(f"/api/v1/companies/{self.ids['Alpha']}/prices")
        self.assertIsNone(self.row(self.valuation(), "Alpha")["price"])

    def test_bad_prices_are_refused(self):
        self.price("Alpha", 0, status=400)
        self.price("Alpha", -1, status=400)
        self.price("Alpha", 10, day=(date.today() + timedelta(1)).isoformat(), status=400)
        self.send("POST", "/companies/999/prices", {"price_date": TODAY, "close": 1}, 404)
        r = self.client.post(f"/api/v1/companies/{self.ids['Alpha']}/prices", content='{"price_date":"%s","close":1e999}' % TODAY,
                             headers={"Content-Type": "application/json"})
        self.assertEqual(r.status_code, 400)

    def test_an_old_price_is_flagged(self):
        self.price("Alpha", 10, day=(date.today() - timedelta(40)).isoformat())
        self.assertIn("old_price", self.row(self.valuation(), "Alpha")["flags"])

    def test_summary_and_every_count(self):
        self.prices()
        out = self.valuation()
        self.assertAlmostEqual(out["harmonic_mean"]["value"], 40 / 3)
        self.assertAlmostEqual(out["q1"]["value"], 11.5)
        self.assertEqual((out["n_used"], out["n_total"]), (4, 4))
        self.assertEqual(self.valuation("?metric=pe")["median"]["value"], 27)

    def test_peers_excluded_in_peer_finder_are_not_shown(self):
        self.keep("Alpha", "Bravo", out=("Cedar",))
        self.assertEqual(len(self.valuation()["rows"]), 2)
        self.keep(out=("Alpha",))
        self.get(f"/screens/{self.sid}/valuation", 422)

    def test_leaving_a_peer_out_keeps_it_on_screen_and_survives_peer_finder(self):
        self.prices()
        path = f"/screens/{self.sid}/valuation-peers/{self.ids['Delta']}"
        self.send("PUT", path, {"in_average": False})
        self.keep("Alpha", "Bravo", "Cedar", "Delta")  # a Peer Finder save rewrites the selection
        out = self.valuation()
        self.assertFalse(self.row(out, "Delta")["in_average"])
        self.assertAlmostEqual(self.row(out, "Delta")["ev_ebitda"]["value"], 20)
        self.assertEqual((out["n_used"], out["n_total"]), (3, 3))
        self.send("PUT", path, {"in_average": True})
        self.assertEqual(self.valuation()["n_used"], 4)
        self.send("PUT", f"/screens/{self.sid}/valuation-peers/{self.ids['Echo']}", {"in_average": False}, 404)

    def test_a_company_without_sec_data_is_na_with_the_reason(self):
        del self.on_disk["1"]
        self.prices()
        out = self.valuation()
        row = self.row(out, "Alpha")
        self.assertFalse(row["fetched"])
        self.assertEqual(row["ev_revenue"]["status"], "NA")
        self.assertIn("not downloaded", row["ev_revenue"]["na_detail"])
        self.assertEqual(out["n_used"], 3)

    def test_one_unreadable_filing_does_not_break_the_screen(self):
        def load(cik):
            if cik == "1":
                raise KeyError("x")
            return self.on_disk[cik]
        with mock.patch.object(company_data, "load", load):
            row = self.row(self.valuation(), "Alpha")
        self.assertIn("could not be read", row["data_problem"])

    def test_typed_subject_figures_use_the_backend_maths(self):
        # EBITDA 40 + 20 = 60, net debt 130 - 30 = 100, bridge 120, 20 shares; (40/3 x 60 - 120) / 20 = 34
        self.prices()
        self.assertEqual(self.valuation()["implied_value_per_share"]["status"], "NA")
        r = self.inputs(revenue=400, operating_income=40, depreciation_amortization=20, net_income=30, total_debt=130,
                        cash=30, preferred_equity=10, noncontrolling_interest=5, finance_lease_liabilities=5,
                        shares_outstanding=20, dilutive_shares=0)
        self.assertEqual(r.status_code, 200, r.text)
        out = self.valuation()
        self.assertAlmostEqual(out["implied_value_per_share"]["value"], 34)
        self.assertAlmostEqual(out["range_low_equity_value"]["value"], 570)
        self.assertEqual(out["subject"]["inputs"]["revenue"], {"value": 400, "note": "management accounts"})

    def test_subject_inputs_need_a_note_and_a_missing_one_stops_only_its_step(self):
        self.prices()
        bad = self.client.put(f"/api/v1/screens/{self.sid}/subject-inputs",
                              json={"items": [{"metric": "revenue", "value": 1, "note": " "}]})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.inputs(adjusted_ebitda=60).status_code, 200)
        out = self.valuation()
        self.assertAlmostEqual(out["implied_enterprise_value"]["value"], 800)
        self.assertEqual(out["implied_equity_value"]["status"], "NA")
        self.assertIn("mixed_ebitda_basis", out["flags"])

    def test_a_public_subject_uses_its_own_financials_and_price(self):
        self.sid = self.screen(subject_company_id=self.ids["Echo"])
        self.keep("Alpha", "Bravo", "Cedar", "Delta")
        self.on_disk["5"] = figures(options_outstanding=10, option_exercise_price=5, ebitda=60)
        self.prices()
        self.assertEqual(self.valuation()["implied_value_per_share"]["na_reason"], "no_price")
        self.price("Echo", 10)  # 100 shares + 10 x (10 - 5) / 10 = 105
        self.assertAlmostEqual(self.valuation()["implied_value_per_share"]["value"], 800 / 105)
        self.assertEqual(self.inputs(revenue=1).status_code, 400)

    def test_fetching_through_the_api(self):
        url = f"/api/v1/companies/{self.ids['Alpha']}/financials"
        del self.on_disk["1"]
        with mock.patch.dict(os.environ, {"SEC_USER_AGENT": ""}):
            r = self.client.post(url)
            self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "sec_unavailable"))
            self.assertIn("SEC_USER_AGENT", r.json()["error"]["message"])
            self.assertFalse(self.valuation()["sec_configured"])
        with mock.patch.dict(os.environ, {"SEC_USER_AGENT": "Test Agent test@example.com"}):
            with mock.patch.object(company_data, "fetch", side_effect=EdgarError("SEC returned HTTP 503")):
                self.assertEqual(self.client.post(url).status_code, 502)
            with mock.patch.object(company_data, "fetch", lambda cik: self.on_disk.update({cik: figures()})):
                self.assertEqual(self.client.post(url).status_code, 200)
            out = self.valuation()
        self.assertTrue(self.row(out, "Alpha")["fetched"])
        self.assertNotIn("test@example.com", json.dumps(out))

    def test_one_failed_fetch_leaves_the_others_data(self):
        def fetch(cik):
            if cik == "2":
                raise EdgarError("SEC returned HTTP 503")
            self.on_disk[cik] = figures()

        del self.on_disk["1"], self.on_disk["2"], self.on_disk["3"]
        with mock.patch.dict(os.environ, {"SEC_USER_AGENT": "Test Agent test@example.com"}), mock.patch.object(company_data, "fetch", fetch):
            codes = [self.client.post(f"/api/v1/companies/{self.ids[n]}/financials").status_code for n in ("Alpha", "Bravo", "Cedar")]
        out = self.valuation()
        self.assertEqual(codes, [200, 502, 200])
        self.assertEqual([self.row(out, n)["fetched"] for n in ("Alpha", "Bravo", "Cedar")], [True, False, True])

    def test_leave_one_out_names_who_was_left_out(self):
        self.prices()
        names = [i["name"] for i in self.valuation()["multiple_without_low"]["inputs"]]
        self.assertIn("multiple without Delta Gauges Holdings", names)

    def test_summary_inputs_do_not_repeat_every_peers_tree(self):
        self.prices()
        out = self.valuation()
        self.assertTrue(all("from" not in i for i in out["harmonic_mean"]["inputs"]))
        self.assertLess(len(json.dumps(out)), 300_000)


class FakeSec:
    """Answers the three SEC addresses with one 10-K and no facts."""

    def __init__(self):
        self.urls = []

    def __call__(self, request, timeout=None):
        url = request.full_url
        self.urls.append((url, request.get_header("User-agent")))
        if "submissions" in url:
            body = {"filings": {"recent": {"form": ["10-K"], "filingDate": ["2026-02-01"], "accessionNumber": ["0-26-1"],
                                           "reportDate": ["2025-12-31"], "primaryDocument": ["a.htm"]}, "files": []}}
        elif "companyfacts" in url:
            body = {"entityName": "Made Up", "facts": {}}
        else:
            body = None
        data = b"<html></html>" if body is None else json.dumps(body).encode()
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = data
        return response


@unittest.skipUnless(READY, "needs api/requirements.txt")
class Cache(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = mock.patch.dict(os.environ, {"ASSAY_SEC_CACHE": folder.name, "SEC_USER_AGENT": ""})
        env.start()
        self.addCleanup(env.stop)
        self.folder = Path(folder.name) / "companies" / "7"
        self.sec = FakeSec()
        self.edgar = Edgar("Test Agent test@example.com", opener=self.sec, sleep=lambda s: None)

    def test_without_a_user_agent_nothing_is_fetched_and_it_says_how(self):
        self.assertIsNone(company_data.load("7"))
        with self.assertRaisesRegex(Exception, "SEC_USER_AGENT"):
            company_data.fetch("7")

    def test_fetch_once_then_read_from_disk(self):
        company_data.fetch("7", self.edgar)
        self.assertEqual(len(self.sec.urls), 3)
        self.assertEqual(company_data.load("7")["name"], "Made Up")
        company_data.fetch("7", self.edgar)
        self.assertEqual(len(self.sec.urls), 3)
        self.assertNotIn("test@example.com", "".join(p.read_bytes().decode("latin-1") for p in self.folder.iterdir()))

    def test_files_already_there_are_not_overwritten(self):
        company_data.fetch("7", self.edgar)
        (self.folder / "facts.json").write_text('{"entityName": "Kept", "facts": {}}')
        next(self.folder.glob("10K_*")).unlink()
        self.assertIsNone(company_data.load("7"))
        company_data.fetch("7", self.edgar)
        self.assertEqual(company_data.load("7")["name"], "Kept")


if __name__ == "__main__":
    unittest.main()
