import csv
import unittest

from api import deals

TALL_OAK = "0001213900-24-092761"  # not used, as in the research's main table


class Deals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all = deals.load()

    def test_matches_the_research_results(self):
        results = {r["accession"]: r for r in deals.read("sec-gap-results.csv")}
        self.assertEqual({d["deal_id"] for d in self.all}, set(results))
        for d in self.all:
            expected = results[d["deal_id"]]
            for metric in ("ev_revenue", "ev_ebitda", "pe"):
                value, text = d[metric]["value"], expected[metric].replace(",", "")
                if d[metric]["na_reason"] == "denominator_under_1pct":  # the research kept a number for these
                    self.assertIn((d["target_name"], metric), {("RXO", "ev_ebitda"), ("Iteris", "pe")})
                    continue
                if d["deal_id"] == TALL_OAK or text == "NA":
                    self.assertIsNone(value, (d["target_name"], metric))
                    self.assertEqual(d[metric]["status"], "NM" if "zero or negative" in expected[metric + "_gap"]
                                     and d["enterprise_value" if metric != "pe" else "equity_value"]["value"] is not None
                                     else "NA", (d["target_name"], metric))
                    self.assertTrue(d[metric]["na_reason"] and d[metric]["na_detail"])
                else:
                    self.assertAlmostEqual(value, float(text), 2, (d["target_name"], metric))
                    self.assertEqual("near_zero_denominator" in d[metric]["flags"], bool(expected[metric + "_flag"]))

    def test_newest_first_unverified_and_cited(self):
        self.assertEqual([d["announced_date"] for d in self.all], sorted((d["announced_date"] for d in self.all), reverse=True))
        for d in self.all:
            self.assertEqual(d["review_status"], "needs_review")
            self.assertTrue(d["proxy"]["document_url"].startswith("https://www.sec.gov/Archives/edgar/data/"))
            self.assertIn(d["announced_date"][:4], d["announcement_passage"])
            stack = [d["enterprise_value"], d["ev_revenue"], d["ev_ebitda"]]
            while stack:
                for i in stack.pop()["inputs"]:
                    if i.get("from"):
                        self.assertTrue(i["from"]["value"] is None or i["from"]["inputs"], (d["target_name"], i["name"]))
                        stack.append(i["from"])
                    elif i["value"] is not None:
                        self.assertTrue(i["citation"]["document_url"], (d["target_name"], i["name"]))

    def test_called_off_is_shown_and_never_averaged(self):
        off = [d for d in self.all if d["called_off"]]
        self.assertEqual([(d["target_name"], d["called_off"]["date"]) for d in off], [("McGrath RentCorp", "2024-09-17")])
        self.assertIn("mutually agreed to terminate", off[0]["called_off"]["passage"])
        self.assertIsNotNone(off[0]["ev_revenue"]["value"])
        for stats in deals.listing(self.all)["summary"].values():
            for name in ("median", "harmonic_mean", "q1", "q3"):
                self.assertNotIn("McGrath RentCorp", [i["name"] for i in stats[name]["inputs"]])
        alone = deals.listing(self.all, "2024-01-29", "2024-01-29")
        self.assertEqual((len(alone["items"]), alone["summary"]["ev_revenue"]["n_used"]), (1, 0))

    def test_thin_ebitda_flags(self):
        flagged = {f: {d["target_name"] for d in self.all if f in d["ev_ebitda"]["flags"]}
                   for f in ("near_zero_denominator", "stretches_range")}
        self.assertEqual(flagged, {"near_zero_denominator": set(), "stretches_range": {"Iteris", "Talkspace"}})
        rxo = next(d for d in self.all if d["target_name"] == "RXO")
        self.assertEqual((rxo["ev_ebitda"]["status"], rxo["ev_ebitda"]["na_reason"]), ("NM", "denominator_under_1pct"))

    def test_counts_and_averages_follow_the_dates(self):
        everything = deals.listing(self.all)["summary"]
        self.assertEqual((everything["ev_revenue"]["n_used"], everything["ev_ebitda"]["n_used"]), (15, 7))
        self.assertAlmostEqual(everything["ev_revenue"]["median"]["value"], 1.8129245, 5)
        one = deals.listing(self.all, "2026-08-10", "2026-08-10")
        self.assertEqual([d["target_name"] for d in one["items"]], ["Varex Imaging"])
        self.assertEqual(one["summary"]["ev_ebitda"]["q1"]["na_reason"], "too_few_values")
        none = deals.listing(self.all, "2030-01-01")
        self.assertEqual((none["items"], none["total"], none["summary"]["ev_revenue"]["median"]["value"]), ([], 20, None))

    def test_endpoint(self):
        try:
            from fastapi.testclient import TestClient
            from api.main import app
        except ImportError:
            self.skipTest("API packages not installed")
        client = TestClient(app)
        self.assertEqual(len(client.get("/api/v1/deals").json()["items"]), 20)
        self.assertEqual(len(client.get("/api/v1/deals?date_from=2026-01-01").json()["items"]), 4)
        self.assertEqual(client.get("/api/v1/deals?date_from=soon").status_code, 400)
        self.assertEqual(client.post("/api/v1/deals").status_code, 405)


if __name__ == "__main__":
    unittest.main()
