"""Peer Finder API, on fictional companies in a temporary database. Skipped without api/requirements.txt."""
import importlib.util
import os
import tempfile
import unittest
from collections import Counter

READY = all(importlib.util.find_spec(m) for m in ("fastapi", "httpx"))
if READY:
    from fastapi.testclient import TestClient

    from api import db, load, peers
    from api.main import app
    from api.research import peer_rank as R

TEXTS = {
    "Alpha Gauges": ("3823", "OH", "We make calibrated pressure gauges and transmitters for chemical process plants."),
    "Bravo Sensors": ("3823", "TX", "We design pressure transmitters and calibrated sensors sold to refineries and process plants."),
    "Cedar Valves": ("3490", "OH", "We build industrial valves and pressure regulators for process plants and pipelines."),
    "Delta Gauges Holdings": ("3823", "CA", "Our calibrated gauges measure pressure and temperature in chemical plants."),
    "Echo Bakery": ("2050", "NY", "We bake fresh bread and pastries for grocery stores across the state."),
    **{f"Filler {n}": ("7372", "WA", f"We sell software number{chr(97 + n)} to dentists and clinics for appointments.") for n in range(12)},
}


def rows():
    for i, (name, (sic, state, text)) in enumerate(TEXTS.items()):
        body = f"Item 1. Business\n{text}\nAbout {name} and its offices in {state} since long ago, with staff."
        yield {"cik": str(i + 1), "name": name, "former_names": "Old Gauge Works" if i == 1 else "", "ticker": "ALPH" if i == 0 else None,
               "state": state, "sic_code": sic, "sic_description": f"SIC {sic}", "text": body,
               "counts": Counter(R.words(body, {})),
               "filing": {"accession": f"acc-{i}", "form": "10-K", "filed": "2026-02-01", "period": "2025-12-31",
                          "url": f"https://www.sec.gov/Archives/{i}.htm"}}


@unittest.skipUnless(READY, "needs api/requirements.txt")
class PeerFinder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        before = os.environ.get("ASSAY_DB")
        os.environ["ASSAY_DB"] = os.path.join(folder.name, "test.db")
        self.addCleanup(lambda: os.environ.pop("ASSAY_DB") if before is None else os.environ.update(ASSAY_DB=before))
        self.load()
        self.client = TestClient(app)

    def load(self):
        con = db.connect()
        load.save(con, list(rows()), {}, {"gauges"})
        con.close()

    def get(self, path, status=200):
        r = self.client.get("/api/v1" + path)
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def send(self, method, path, body, status=200):
        r = self.client.request(method, "/api/v1" + path, json=body)
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def cid(self, name):
        return self.get(f"/companies?q={name}")["items"][0]["id"]

    def screen(self, **fields):
        fields = {"name": "S", "subject_name": "Subject", **fields}
        return self.send("POST", "/screens", fields, 201)["id"]

    def names(self, screen_id):
        return [i["name"] for i in self.get(f"/screens/{screen_id}/peer-candidates")["items"]]

    def test_search_by_name_ticker_and_former_name(self):
        self.assertEqual(self.get("/companies?q=alph")["items"][0]["name"], "Alpha Gauges")
        self.assertEqual(self.get("/companies?q=old gauge")["items"][0]["name"], "Bravo Sensors")
        self.assertEqual(self.get("/companies?q=%25")["items"], [])

    def test_company_screen_ranks_and_quotes_both_filings(self):
        sid = self.screen(subject_company_id=self.cid("Alpha"))
        out = self.get(f"/screens/{sid}/peer-candidates")
        self.assertEqual(out["basis"], "company_10k")
        self.assertEqual(out["searched"], len(TEXTS) - 1)
        names = [i["name"] for i in out["items"]]
        self.assertNotIn("Alpha Gauges", names)
        self.assertNotIn("Echo Bakery", names)  # nothing in common: not listed
        self.assertEqual(set(names[:2]), {"Bravo Sensors", "Delta Gauges Holdings"})
        first = out["items"][0]
        self.assertTrue(first["why_note"].startswith("Shared terms: "))
        con = db.connect()
        for side, company in (("peer", first["company_id"]), ("subject", self.cid("Alpha"))):
            text = con.execute("SELECT description_text FROM companies WHERE id = ?", [company]).fetchone()[0]
            self.assertIn(first["why"][side]["passage"], text)
        before = con.execute("SELECT count(*) FROM citations").fetchone()[0]
        self.get(f"/screens/{sid}/peer-candidates")
        self.assertEqual(con.execute("SELECT count(*) FROM citations").fetchone()[0], before)  # reused
        con.close()

    def test_typed_description_quotes_the_peer_only_and_filters_narrow(self):
        sid = self.screen(business_description="Calibrated pressure transmitters for process plants.")
        out = self.get(f"/screens/{sid}/peer-candidates")
        self.assertEqual(out["basis"], "typed_description")
        self.assertIsNone(out["items"][0]["why"]["subject"])
        score = {i["name"]: i["match_score"] for i in out["items"]}
        self.send("PATCH", f"/screens/{sid}", {"states": ["OH"]})
        out = self.get(f"/screens/{sid}/peer-candidates")
        self.assertEqual({i["name"] for i in out["items"]}, {"Alpha Gauges", "Cedar Valves"})
        self.assertEqual(out["searched"], 2)
        self.assertEqual(out["items"][0]["match_score"], score[out["items"][0]["name"]])  # filtering never rescores
        self.send("PATCH", f"/screens/{sid}", {"sic_codes": ["3490"]})
        self.assertEqual(self.names(sid), ["Cedar Valves"])

    def test_selection_is_saved_and_survives_a_reload_of_the_companies(self):
        subject = self.cid("Alpha")
        sid = self.screen(subject_company_id=subject)
        first = self.get(f"/screens/{sid}/peer-candidates")["items"][0]
        items = [{"company_id": first["company_id"], "included": False, "why_note": first["why_note"],
                  "why_citation_id": first["why_citation_id"]}, {"company_id": self.cid("Echo")}]  # by hand
        saved = self.send("PUT", f"/screens/{sid}/peers", {"items": items})["items"]
        con = db.connect()
        known = {r[0] for r in con.execute("SELECT id FROM citations")}
        con.close()
        returned = {w["citation_id"] for p in saved for w in (p["why"]["peer"], p["why"]["subject"]) if w}
        self.assertLessEqual(returned, known)
        self.load()  # the loader again: same ids, selection kept
        kept = {p["name"]: p for p in self.get(f"/screens/{sid}")["selected_peers"]}
        self.assertEqual(kept[first["name"]]["included"], False)
        self.assertEqual(kept["Echo Bakery"]["included"], True)
        self.assertIsNone(kept["Echo Bakery"]["why_note"])
        self.assertEqual(self.cid("Alpha"), subject)

    def test_errors(self):
        self.assertEqual(self.get("/screens/99", 404)["error"]["code"], "not_found")
        self.assertEqual(self.get("/companies", 400)["error"]["code"], "invalid_request")
        for body in ({"name": "S", "subject_name": "x"}, {"name": "S", "subject_name": "x", "business_description": "a", "revenue_min": 1},
                     {"name": "S", "subject_name": "x", "business_description": "a", "surprise": 1},
                     {"name": "S", "subject_name": "x", "subject_company_id": 999}):
            self.assertEqual(self.send("POST", "/screens", body, 400)["error"]["code"], "invalid_request")
        subject = self.cid("Alpha")
        sid = self.screen(subject_company_id=subject)
        other = self.get(f"/screens/{sid}/peer-candidates")["items"][0]
        for items in ([{"company_id": subject}], [{"company_id": 999}],
                      [{"company_id": self.cid("Echo"), "why_citation_id": other["why_citation_id"]}]):
            self.send("PUT", f"/screens/{sid}/peers", {"items": items}, 400)
        self.assertEqual(self.client.get("/api/v1/filters", headers={"host": "evil.example"}).status_code, 400)

    def test_passage_skips_boilerplate_and_needs_a_shared_word(self):
        text = "Our website lists every pressure gauge that we have ever made for our many customers.\n" \
               "We make pressure gauges for chemical plants and have done so for a long time now."
        self.assertTrue(peers.passage(text, {"pressure": 1}).startswith("We make"))
        self.assertIsNone(peers.passage(text, {"bread": 1}))
        text = "Our pressure gauge was cleared for sale by the U.S. Food and Drug Administration for use by Acme Co. Plants."
        self.assertEqual(peers.passage(text, {"pressure": 1}), text)


if __name__ == "__main__":
    unittest.main()
