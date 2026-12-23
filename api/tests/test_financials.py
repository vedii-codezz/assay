"""Made-up facts; no network. python3 -m unittest discover -s api -t ."""
import io
import os
import unittest
from unittest import mock

from api.calc import financials
from api.ingest.edgar import MIN_INTERVAL, Edgar, EdgarError, latest_reports, merge_pages


def filings(*rows):
    keys = ("form", "filingDate", "accessionNumber", "reportDate")
    return {**{k: [r[i] for r in rows] for i, k in enumerate(keys)}, "primaryDocument": ["x.htm"] * len(rows)}


K = ("10-K", "2025-02-20", "k", "2024-12-28")  # 52-week year
Q = ("10-Q", "2025-08-01", "q", "2025-06-28")


def flow(accn, start, end, val):
    return {"accn": accn, "start": start, "end": end, "val": val}


def year_and_ytd(fy, now, prior):
    return [flow("k", "2023-12-31", "2024-12-28", fy), flow("q", "2025-03-30", "2025-06-28", 9999),  # one quarter
            flow("q", "2024-12-29", "2025-06-28", now), flow("q", "2023-12-31", "2024-06-29", prior)]


def facts(**tags):
    return {"entityName": "Test Co", "facts": {"us-gaap": {t: {"units": {"USD": v}} for t, v in tags.items()}}}


def at(val, accn="q", end="2025-06-28"):
    return [{"accn": accn, "end": end, "val": val}]


FULL = dict(
    Revenues=year_and_ytd(100, 60, 40), OperatingIncomeLoss=year_and_ytd(-20, -5, 3),
    NetIncomeLoss=year_and_ytd(10, 4, 3), Depreciation=year_and_ytd(8, 5, 4),
    AmortizationOfIntangibleAssets=year_and_ytd(2, 1, 1), CashAndCashEquivalentsAtCarryingValue=at(30),
    LongTermDebtNoncurrent=at(70), LongTermDebtCurrent=at(5),
)


class Financials(unittest.TestCase):
    def run_on(self, tags, rows=(K, Q), as_of=None):
        return financials(1, filings(*rows), facts(**tags), as_of)

    def test_ltm_uses_year_to_date_and_cites_three_periods(self):
        r = self.run_on(FULL)
        self.assertEqual([r[k]["value"] for k in ("revenue", "ebitda", "net_income", "net_debt")], [120, -17, 11, 45])
        self.assertEqual([i["citation"]["accession_number"] for i in r["revenue"]["inputs"]], ["k", "q", "q"])
        self.assertEqual((r["revenue"]["period_start"], r["revenue"]["period_end"]), ("2024-06-30", "2025-06-28"))

    def test_missing_prior_period_is_na_not_the_full_year(self):
        r = self.run_on({**FULL, "Revenues": year_and_ytd(100, 60, 40)[:3]})
        self.assertEqual((r["revenue"]["value"], r["revenue"]["status"]), (None, "NA"))
        self.assertIn("year-to-date", r["revenue"]["na_detail"])

    def test_one_half_of_d_and_a_is_not_used(self):
        tags = {k: v for k, v in FULL.items() if k != "AmortizationOfIntangibleAssets"}
        self.assertIsNone(self.run_on(tags)["ebitda"]["value"])

    def test_no_debt_tag_is_na_not_zero(self):
        tags = {k: v for k, v in FULL.items() if not k.startswith("LongTermDebt")}
        r = self.run_on(tags)
        self.assertIsNone(r["total_debt"]["value"])
        self.assertIsNone(r["net_debt"]["value"])

    def test_the_largest_combined_d_and_a_tag_wins(self):
        r = self.run_on({**FULL, "DepreciationDepletionAndAmortization": year_and_ytd(23, 0, 0),
                         "DepreciationAndAmortization": year_and_ytd(36, 0, 0)})
        self.assertEqual(r["depreciation_amortization"]["value"], 36)

    def test_one_current_debt_line_tagged_twice_is_counted_once(self):
        r = self.run_on({**FULL, "ShortTermBorrowings": at(5)})
        self.assertEqual(r["total_debt"]["value"], 75)
        self.assertEqual(self.run_on({**FULL, "ShortTermBorrowings": at(6)})["total_debt"]["value"], 81)

    def test_unclear_debt_is_na_and_summed_d_and_a_is_flagged(self):
        tags = {k: v for k, v in FULL.items() if not k.startswith("LongTermDebt")}
        r = self.run_on({**tags, "LongTermDebt": at(800), "ConvertibleDebtCurrent": at(399)})
        self.assertEqual((r["total_debt"]["value"], r["net_debt"]["status"]), (None, "NA"))
        self.assertEqual(r["ebitda"]["flags"], ["da_summed_from_two_tags"])

    def test_current_debt_alone_is_na(self):
        tags = {k: v for k, v in FULL.items() if k != "LongTermDebtNoncurrent"}
        for extra in ({}, {"ShortTermBorrowings": at(6)}):
            r = self.run_on({**tags, **extra})["total_debt"]
            self.assertEqual((r["value"], r["na_reason"], r["na_detail"]), (None, "missing_input", "only current debt is tagged"))

    def test_a_debt_tag_that_is_not_added_is_flagged(self):
        r = self.run_on({**FULL, "CommercialPaper": at(9)})
        self.assertEqual((r["total_debt"]["value"], r["net_debt"]["flags"]), (75, ["other_debt_tag_present"]))

    def test_as_of_uses_only_earlier_filings(self):
        year = {**FULL, "CashAndCashEquivalentsAtCarryingValue": at(20, "k", "2024-12-28")}
        r = self.run_on(year, as_of="2025-08-01")  # the 10-Q was filed that day
        self.assertEqual((r["filings"], r["revenue"]["value"], r["cash"]["value"]), (["k"], 100, 20))
        with self.assertRaises(ValueError):
            self.run_on(FULL, as_of="2025-01-01")

    def test_a_10q_older_than_the_10k_is_ignored(self):
        old = ("10-Q", "2024-11-01", "old", "2024-09-28")
        self.assertIsNone(latest_reports(filings(K, old))[1])


class Client(unittest.TestCase):
    def test_needs_a_user_agent(self):
        with mock.patch.dict(os.environ, {}, clear=True), self.assertRaises(EdgarError):
            Edgar()

    def test_waits_between_requests_and_keeps_the_agent_out_of_errors(self):
        now, waits, sent = [0.0], [], []

        def opener(request, timeout):
            sent.append(request.get_header("User-agent"))
            return io.BytesIO(b"{}")

        def sleep(s):
            waits.append(s)
            now[0] += s

        client = Edgar("Test a@example.com", opener, lambda: now[0], sleep)
        for _ in range(12):
            client.get("https://example.invalid/x")
        self.assertEqual(waits, [MIN_INTERVAL] * 11)
        self.assertGreaterEqual(now[0], 1.0)  # so never more than 10 in a second
        self.assertEqual(set(sent), {"Test a@example.com"})

        def broken(request, timeout):
            raise TimeoutError(request.get_header("User-agent"))

        with self.assertRaises(EdgarError) as e:
            Edgar("Test a@example.com", broken).get("https://example.invalid/x")
        self.assertNotIn("a@example.com", str(e.exception))

    def test_older_filing_pages_are_read_only_when_needed(self):
        recent = {"filings": {"recent": filings(Q), "files": [{"name": "old.json"}]}}
        self.assertEqual(merge_pages(recent, lambda name: filings(K))["accessionNumber"], ["q", "k"])
        merge_pages({"filings": {"recent": filings(K), "files": [{"name": "old.json"}]}}, self.fail)


if __name__ == "__main__":
    unittest.main()
