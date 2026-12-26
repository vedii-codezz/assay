"""Peer Finder API, on fictional companies in a temporary database. Skipped without api/requirements.txt."""
import importlib.util
import os
import re
import tempfile
import threading
import unittest
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from unittest import mock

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
        body = f"Item 1. Business\n{text}\n{text}\n{text}\nAbout {name} and its offices in {state} since long ago, with staff."
        yield {"cik": str(i + 1), "name": name, "former_names": "Old Gauge Works" if i == 1 else "", "ticker": "ALPH" if i == 0 else None,
               "cover_ticker": "CEDR" if name == "Cedar Valves" else None, "unlisted": name == "Cedar Valves",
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

    def test_saved_screens_are_listed_newest_first(self):
        self.assertEqual(self.get("/screens"), {"items": []})
        first = self.screen(name="First", business_description="Pressure gauges.")
        second = self.screen(name="Second", business_description="Pressure gauges.", as_of_date="2026-01-05")
        peers = [{"company_id": self.cid("Alpha")}, {"company_id": self.cid("Bravo"), "included": False}]
        self.send("PUT", f"/screens/{first}/peers", {"items": peers})
        items = self.get("/screens")["items"]
        self.assertEqual([i["id"] for i in items], [second, first])  # by creation, not by the last change
        self.assertEqual(items[0], {"id": second, "name": "Second", "subject_name": "Subject", "as_of_date": "2026-01-05", "peer_count": 0})
        self.assertEqual(items[1]["peer_count"], 1)  # an excluded company is not a peer

    def test_reading_at_the_same_time_does_not_lock_the_database(self):
        sid = self.screen(business_description="Pressure gauges.")
        self.send("PUT", f"/screens/{sid}/peers", {"items": [{"company_id": self.cid("Alpha")}, {"company_id": self.cid("Bravo")}]})  # two: one row leaves no cursor open
        for first, second in (("", ""), ("", "/peer-candidates"), ("/peer-candidates", "/peer-candidates")):
            with self.subTest(first=first, second=second):
                con = db.connect()
                with con:  # no stored citation, so both requests have one to write
                    con.execute("UPDATE selected_peers SET why_citation_id = NULL")
                    con.execute("DELETE FROM citations")
                con.close()
                # hold each request at its first passage until the other is there too
                together, seen, real = threading.Barrier(2, timeout=10), threading.local(), peers.passage

                def passage(*args):
                    if not getattr(seen, "here", False):
                        seen.here = True
                        together.wait()
                    return real(*args)

                with mock.patch.object(peers, "passage", passage), ThreadPoolExecutor(2) as pool:
                    codes = list(pool.map(lambda tail: self.client.get(f"/api/v1/screens/{sid}{tail}").status_code, (first, second)))
                self.assertEqual(codes, [200, 200])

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
        self.assertIn("shared terms: ", first["why_note"].lower())
        self.assertEqual(first["why"]["weak"], len(first["why"]["terms"]) < 2)
        self.assertFalse(first["old_filing"] and first["filing"]["filed_date"] > date.today().isoformat())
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
        self.assertEqual(kept["Echo Bakery"]["why_note"], "Weak match")  # nothing in common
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

    def test_a_cover_page_ticker_is_shown_but_not_matched(self):
        cedar = self.get("/companies?q=Cedar")["items"][0]
        self.assertEqual((cedar["ticker"], cedar["cover_ticker"], cedar["unlisted"]), (None, "CEDR", True))
        self.assertEqual(self.get("/companies?q=CEDR")["items"], [])

    def why(self, peer, group_common):
        """"Why this peer" for Alpha Gauges, with its three-company group counted as large."""
        with mock.patch.object(peers, "GROUP_MIN", 3), mock.patch.object(peers, "GROUP_COMMON", group_common):
            sid = self.screen(subject_company_id=self.cid("Alpha Gauges"))
            items = self.get(f"/screens/{sid}/peer-candidates")["items"]
        return next(i["why"] for i in items if i["name"] == peer)

    def test_a_peer_that_is_not_weak_keeps_its_industry_words(self):  # all three use "pressure"
        why = self.why("Delta Gauges Holdings", 1.0)
        self.assertFalse(why["weak"])
        self.assertIn("pressure", why["terms"])
        self.assertIn("pressure", why["forms"])

    def test_industry_words_alone_make_a_weak_match(self):  # every shared word is used by two of the three
        why = self.why("Delta Gauges Holdings", 0.6)
        self.assertEqual((why["weak"], why["terms"]), (True, []))

    def test_a_proven_successor_is_shown_and_found_by_its_ticker(self):
        link = {"ticker": "CDRH", "name": "Cedar Holdings", "filed_date": "2026-07-01", "accession_number": "acc-new",
                "document_url": "https://www.sec.gov/Archives/new.htm", "passage": "the successor issuer to Cedar Valves"}
        con = db.connect()
        load.save(con, [{**r, "successor": link, "ticker": "CDRH", "cover_ticker": None, "unlisted": False}
                        if r["name"] == "Cedar Valves" else r for r in rows()], {}, {"gauges"})
        con.close()
        found = self.get("/companies?q=cdrh")["items"]
        self.assertEqual([(c["name"], c["ticker"], c["successor"]["name"]) for c in found],
                         [("Cedar Valves", "CDRH", "Cedar Holdings")])
        self.load()  # a link that is no longer proven is cleared
        self.assertEqual(self.get("/companies?q=cdrh")["items"], [])

    def test_company_counts_add_up_to_the_companies_downloaded(self):
        sid = self.screen(subject_company_id=self.cid("Alpha"))
        for change in ({}, {"states": ["OH"]}):
            self.send("PATCH", f"/screens/{sid}", change)
            out = self.get(f"/screens/{sid}/peer-candidates")
            self.assertEqual(out["downloaded"], len(TEXTS))
            self.assertEqual(out["same_filing"], 1)  # the subject itself
            self.assertEqual(out["downloaded"],
                             out["searched"] + out["unreadable"] + out["same_filing"] + out["filtered_out"])


@unittest.skipUnless(READY, "needs api/requirements.txt")
class Terms(unittest.TestCase):
    """100 companies; a word counts as a term when both filings use it at least three times."""

    def terms(self, subject, peer, df=None, proper=(), weights=None, common=frozenset()):
        df = df or {}
        vocabulary = set(subject or {}) | set(peer) | set(df)
        q = {w: 1.0 for w in (subject or peer)}
        d = {w: 1.0 for w in peer}
        d.update(weights or {})
        return peers.useful_terms(q, d, subject and Counter(subject), Counter(peer), vocabulary, Counter(df), set(proper), 100, common)

    def test_singular_and_plural_are_one_term(self):  # 2 + 2 = 4 uses; the commoner form is shown
        terms, forms = self.terms({"restaurant": 2, "restaurants": 3}, {"restaurant": 4, "restaurants": 1})
        self.assertEqual(terms, ["restaurant"])
        self.assertEqual(set(forms), {"restaurant", "restaurants"})
        self.assertEqual(self.terms({"menu": 3}, {"menus": 3})[0][0] in ("menu", "menus"), True)

    def test_a_plural_is_merged_only_when_the_singular_is_a_word_here(self):
        self.assertEqual(peers.singular("saas", {"saas"}), "saas")
        self.assertEqual(peers.singular("companies", {"company"}), "company")
        self.assertEqual(peers.singular("glasses", {"glass"}), "glass")
        self.assertEqual(peers.singular("apis", {"api"}), "api")

    def test_passing_words_are_not_terms(self):  # "quote" once or twice in a filing
        self.assertEqual(self.terms({"menu": 5, "quote": 1, "pick": 2}, {"menu": 4, "quote": 9, "pick": 9})[0], ["menu"])

    def test_a_word_most_filings_use_needs_ten_uses(self):
        both = {"leverage": 8, "food": 40}
        self.assertEqual(self.terms(both, both, df={"leverage": 60, "food": 40})[0], ["food"])

    def test_names_and_brands_are_not_terms(self):
        both = {"doordash": 5, "menu": 5}
        self.assertEqual(self.terms(both, both, proper={"doordash"})[0], ["menu"])

    def test_a_typed_description_uses_a_word_once(self):
        self.assertEqual(self.terms(None, {"menu": 3, "quote": 1})[0], ["menu"])

    def test_a_word_common_in_the_industry_is_not_useful(self):
        both = {"api": 20, "apis": 20, "menu": 5}
        self.assertEqual(self.terms(both, both, common={"api"})[0], ["menu"])

    def test_industry_words_are_found_only_in_large_groups(self):  # a fifth of 100 or more companies
        software = [Counter(["apis"] * (n < 20) + ["menu"] * (n < 19) + ["other"]) for n in range(100)]
        oil = [Counter({"drilling": 9}) for _ in range(99)]
        bags = dict(enumerate(software + oil))
        groups = {i: "73" if i < 100 else "13" for i in bags}
        found = peers.industry_words(bags, groups, {"api", "apis", "menu", "drilling", "other"})
        self.assertIn("api", found["73"])
        self.assertNotIn("menu", found["73"])
        self.assertNotIn("13", found)

    def test_names_are_found_by_capitals_and_rarity(self):
        texts = ["We deliver with DoorDash and Yelp. Our API and SaaS serve diners. DoorDash is used by diners.",
                 "Medicare pays us. Medicare covers it. SaaS tools and API access.", "Medicare again, with SaaS and API."]
        texts += [f"Medicare SaaS API text {n}" for n in range(5)]
        found = load.proper_nouns(texts)
        self.assertLessEqual({"doordash", "yelp"}, found)
        self.assertFalse(found & {"api", "saas", "medicare", "diners"})


@unittest.skipUnless(READY, "needs api/requirements.txt")
class Filings(unittest.TestCase):
    def test_a_filing_more_than_18_months_old_is_old(self):
        today = date(2026, 12, 24)
        self.assertTrue(peers.old_filing("2025-06-23", today))
        self.assertFalse(peers.old_filing("2025-06-24", today))
        self.assertTrue(peers.old_filing("2025-02-27", date(2026, 8, 31)))  # the cutoff is 28 February
        self.assertFalse(peers.old_filing("2025-02-28", date(2026, 8, 31)))

    def cover(self, *securities, ciks=("96021",)):
        fact = lambda name, ctx, value: f'<ix:nonNumeric contextRef="{ctx}" name="dei:{name}"><span>{value}</span></ix:nonNumeric>'
        out = [fact("EntityCentralIndexKey", f"k{i}", c) for i, c in enumerate(ciks)]
        for i, (title, symbol) in enumerate(securities):
            out += [fact("Security12bTitle", f"c{i}", title), fact("TradingSymbol", f"c{i}", symbol)]
        return "<html>" + "".join(out) + "</html>"

    def test_the_cover_page_gives_the_common_stock_symbol(self):
        for securities, symbol in (
                ([("Common Stock, $1.00 par value", "SYY")], "SYY"),
                ([("1.25% Notes due 2027", "ABC27"), ("Common Stock", "ABC")], "ABC"),
                ([("Units, each consisting of one share of common stock and one warrant", "XU"),
                  ("Common stock, par value $0.0001", "X"), ("Redeemable warrants", "XW")], "X"),
                ([("Common units representing limited partner interests", "NS"), ("Series A Preferred Units", "NSprA")], "NS"),
                ([("5.00% Junior Subordinated Notes due 2075", "SOJD")], None),
                ([("Common Stock", "N/A")], None),
                ([("Class A Common Stock", "AAA"), ("Class B Common Stock", "BBB")], None)):
            with self.subTest(securities):
                self.assertEqual(load.cover_ticker(self.cover(*securities)), symbol)

    def check_tickers(self, companies, listed=None):
        """companies: (cik, SEC ticker, cover symbol, filed). Returns {cik: (ticker, cover_ticker)}."""
        found = [{"cik": c, "ticker": t, "cover": s, "filing": {"filed": f}} for c, t, s, f in companies]
        load.settle_tickers(found, listed or {})
        return {c["cik"]: (c["ticker"], c["cover_ticker"]) for c in found}

    def test_the_sec_ticker_comes_first(self):
        self.assertEqual(self.check_tickers([("1", "AAA", "OLD", "2026-02-01")]), {"1": ("AAA", None)})

    def test_a_cover_symbol_stays_unchecked(self):
        self.assertEqual(self.check_tickers([("1", None, "SYY", "2026-08-21")]), {"1": (None, "SYY")})

    def test_a_symbol_that_is_now_another_companys_is_left_out(self):
        self.assertEqual(self.check_tickers([("1", None, "B", "2024-02-01")], {"B": "9"}), {"1": (None, None)})
        out = self.check_tickers([("1", None, "BRK.B", "2024-02-01"), ("2", "BRK-B", None, "2026-02-01")])
        self.assertEqual(out["1"], (None, None))
        out = self.check_tickers([("1", None, "XYZ", "2023-02-01"), ("2", None, "XYZ", "2026-02-01")])
        self.assertEqual(out, {"1": (None, None), "2": (None, "XYZ")})

    def test_the_sec_list_confirms_a_cover_symbol(self):
        self.assertEqual(self.check_tickers([("96021", None, "SYY", "2026-08-21")], {"SYY": "96021"}),
                         {"96021": ("SYY", None)})

    def test_a_ticker_missing_from_the_sec_list_is_marked(self):
        def unlisted(companies, listed):
            found = [{"cik": c, "ticker": t, "cover": s, "filing": {"filed": "2026-02-01"}} for c, t, s in companies]
            load.settle_tickers(found, listed)
            return [c["unlisted"] for c in found]

        companies = [("1", "AAA", None), ("2", None, "GONE"), ("3", "BRK.B", None), ("4", None, "B"), ("5", None, None)]
        self.assertEqual(unlisted(companies, {"BRK-B": "3", "B": "9"}), [True, True, False, False, False])
        self.assertEqual(unlisted(companies, {}), [False] * 5)  # no list: nothing is known

    def submission(self, form="8-K12B", sentence="Holdings is the successor issuer to Sysco Corporation."):
        cover = self.cover(("Common Stock", "SYY"), ciks=("2134688",))
        return (f"<SEC-DOCUMENT>x\nACCESSION NUMBER:\t\t0001-26-000001\nCONFORMED SUBMISSION TYPE:\t{form}\n"
                "FILED AS OF DATE:\t\t20261216\nCOMPANY CONFORMED NAME:\t\t\tSysco Holdings Corp\nCENTRAL INDEX KEY:\t\t\t0002134688\n"
                f"<DOCUMENT>\n<TYPE>{form}\n<SEQUENCE>1\n<FILENAME>main.htm\n<TEXT>{cover}<p>{sentence.replace(' ', '&#160;', 1)}</p></TEXT>\n</DOCUMENT>\n</SEC-DOCUMENT>")

    def test_a_successor_needs_a_passage_naming_the_old_company(self):
        passage, listed = "Holdings is the successor issuer to Sysco Corporation.", {"SYY": "2134688"}
        link = load.successor(self.submission(), [passage], "SYSCO CORP", listed)
        self.assertEqual(link, {"ticker": "SYY", "name": "Sysco Holdings Corp", "filed_date": "2026-12-16",
                                "accession_number": "0001-26-000001", "passage": passage,
                                "document_url": "https://www.sec.gov/Archives/edgar/data/2134688/000126000001/main.htm"})
        for why, args in (("not a successor filing", (self.submission(form="8-K"), [passage], "SYSCO CORP", listed)),
                          ("passage not there", (self.submission(), ["Holdings replaced Sysco Corporation."], "SYSCO CORP", listed)),
                          ("another company", (self.submission(), [passage], "EXXON MOBIL CORP", listed)),
                          ("no passage", (self.submission(), [], "SYSCO CORP", listed)),
                          ("list disagrees", (self.submission(), [passage], "SYSCO CORP", {"SYY": "9"})),
                          ("no list", (self.submission(), [passage], "SYSCO CORP", {}))):
            with self.subTest(why):
                self.assertIsNone(load.successor(*args))

    def test_an_untagged_cover_needs_the_listed_symbol_in_its_text(self):  # as Exxon's 8-K12B is
        passage = "Holdings is the successor issuer to Sysco Corporation."
        plain = re.sub(r"<ix:nonNumeric.*?</ix:nonNumeric>", "", self.submission()).replace("<html>", "<td>Common Stock</td><td>SYY</td>")
        self.assertEqual(load.successor(plain, [passage], "SYSCO CORP", {"SYY": "2134688"})["ticker"], "SYY")
        self.assertIsNone(load.successor(plain, [passage], "SYSCO CORP", {"SYSH": "2134688"}))

    def test_a_combined_filing_gives_no_symbol(self):  # a subsidiary must not take its parent's
        html = self.cover(("Common Stock", "SO"), ciks=("92122", "3153"))
        self.assertIsNone(load.cover_ticker(html))


if __name__ == "__main__":
    unittest.main()
