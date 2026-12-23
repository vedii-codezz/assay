"""Made-up facts; no network. python3 -m unittest discover -s api -t ."""
import io
import os
import unittest
from unittest import mock

from api.calc import FIGURES, financials
from api.ingest.statements import balance_sheet as balance_rows, cash_flow as flow_rows, parse
from api.lines import da_lines, read_balance_sheet
from api.ingest.edgar import MIN_INTERVAL, Edgar, EdgarError, latest_reports, merge_pages
from api.tests.filing import document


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


FY = ("2023-12-31", "2024-12-28")
NOW = ("2024-12-29", "2025-06-28")
PRIOR = ("2023-12-31", "2024-06-29")
DATE = "2025-06-28"
TAGS = dict(Revenues=year_and_ytd(100, 60, 40), OperatingIncomeLoss=year_and_ytd(-20, -5, 3),
            NetIncomeLoss=year_and_ytd(10, 4, 3), CashAndCashEquivalentsAtCarryingValue=at(30))
DA = [("Depreciation", "Depreciation", (8, 5, 4)), ("Amortization of intangible assets", "AmortizationOfIntangibleAssets", (2, 1, 1))]
LIABILITIES = [("Accounts payable", "AccountsPayableCurrent", 25), ("Current portion of long-term debt", "LongTermDebtCurrent", 5),
               ("Long-term debt", "LongTermDebtNoncurrent", 70)]


def cash_flow(periods, da):
    """da: (label, tag, (FY, current YTD, prior YTD)); periods picks which columns."""
    value = dict(zip((FY, NOW, PRIOR), (0, 1, 2)))
    rows = [("Net loss", "NetIncomeLoss", {p: 1 for p in periods})]
    rows += [(label, tag, {p: values[value[p]] for p in periods}) for label, tag, values in da]
    rows += [("Operating activities", "NetCashProvidedByUsedInOperatingActivities", {p: 1 for p in periods}),
             ("Financing activities", "NetCashProvidedByUsedInFinancingActivities", {p: 1 for p in periods})]
    return rows


def income_statement(accn, periods, tags):
    """The income statement showing what company facts say, so nothing is flagged."""
    rows = []
    for tag in ("Revenues", "OperatingIncomeLoss", "IncomeTaxExpenseBenefit", "NetIncomeLoss"):
        found = {(f["start"], f["end"]): f["val"] for f in tags.get(tag, []) if f["accn"] == accn}
        found = {p: found.get(p, 1) for p in periods}
        rows.append((tag, tag, found))
    return rows


def balance_sheet(liabilities, equity=(), total=None, cash=30):
    """total: the "Total liabilities" line; None adds up the lines, False leaves it out."""
    owed = sum(v for _, _, v in liabilities)
    rows = [("Cash", "CashAndCashEquivalentsAtCarryingValue", {DATE: cash}), ("Total assets", "Assets", {DATE: 1000})] + [(label, tag, {DATE: v}) for label, tag, v in liabilities]
    if total is not False:
        rows.append(("Total liabilities", "Liabilities", {DATE: owed if total is None else total}))
    rows += [(label, tag, {DATE: v}) for label, tag, v in equity]
    stock = 1000 - owed - sum(v for _, _, v in equity)
    rows += [("Total stockholders' equity", "StockholdersEquity", {DATE: stock}),
             ("Total liabilities and equity", "LiabilitiesAndStockholdersEquity", {DATE: 1000})]
    return rows


class Financials(unittest.TestCase):
    def run_on(self, tags=TAGS, liabilities=LIABILITIES, da=DA, equity=(), total=None, scope="company", rows=(K, Q), as_of=None):
        docs = {"k": document(income_statement("k", [FY], tags), cash_flow([FY], da)),
                "q": document(balance_sheet(liabilities, equity, total), income_statement("q", [NOW, PRIOR], tags),
                              cash_flow([NOW, PRIOR], da))}
        return financials(1, filings(*rows), facts(**tags), lambda f: docs.get(f["accessionNumber"]), scope, as_of)

    def test_ltm_uses_year_to_date_and_cites_three_periods(self):
        r = self.run_on()
        self.assertEqual([r[k]["value"] for k in ("revenue", "ebitda", "net_income", "net_debt")], [120, -17, 11, 45])
        self.assertEqual([i["citation"]["accession_number"] for i in r["revenue"]["inputs"]], ["k", "q", "q"])
        self.assertEqual((r["revenue"]["period_start"], r["revenue"]["period_end"]), ("2024-06-30", "2025-06-28"))

    def test_missing_prior_period_is_na_not_the_full_year(self):
        r = self.run_on({**TAGS, "Revenues": year_and_ytd(100, 60, 40)[:3]})
        self.assertEqual((r["revenue"]["value"], r["revenue"]["status"]), (None, "NA"))
        self.assertIn("year-to-date", r["revenue"]["na_detail"])

    def test_d_and_a_lines_are_added_and_debt_costs_left_out(self):
        fees = ("Amortization of debt issuance costs", "AmortizationOfFinancingCosts", (7, 7, 7))
        other = ("Amortization of payment for research", "ResearchAndDevelopmentAssetAcquired", (3, 3, 3))
        r = self.run_on(da=DA + [fees, other])["depreciation_amortization"]
        self.assertEqual((r["value"], r["flags"]), (8 + 5 - 4 + 2, []))
        self.assertEqual(r["inputs"][0]["citation"]["label"], "Depreciation + Amortization of intangible assets")

    def test_no_d_and_a_line_is_na_and_a_bigger_tagged_total_is_flagged(self):
        self.assertIsNone(self.run_on(da=[])["ebitda"]["value"])
        r = self.run_on({**TAGS, "DepreciationAndAmortization": year_and_ytd(36, 0, 0)})
        self.assertEqual(r["ebitda"]["flags"], ["da_tags_exceed_cash_flow"])

    def test_every_debt_line_is_added_once(self):
        r = self.run_on(liabilities=LIABILITIES + [("Notes payable", "NotesPayable", 9), ("Accrued interest on debt", "InterestPayableCurrent", 2)])
        self.assertEqual(r["total_debt"]["value"], 84)
        kaman = [("Long-term debt, net of debt issuance costs", "LongTermDebtNoncurrent", 70)]
        self.assertEqual(self.run_on(liabilities=LIABILITIES[:1] + kaman)["total_debt"]["value"], 70)

    def test_no_debt_line_is_a_flagged_zero_only_if_the_sheet_adds_up(self):
        payables = LIABILITIES[:1]
        r = self.run_on(liabilities=payables)
        self.assertEqual((r["total_debt"]["value"], r["net_debt"]["value"], r["net_debt"]["flags"]), (0, -30, ["no_debt_reported"]))
        self.assertEqual(self.run_on(liabilities=payables, total=99)["total_debt"]["na_reason"], "not_extracted")
        r = self.run_on({**TAGS, "LongTermDebt": at(800)}, liabilities=payables)
        self.assertEqual(r["net_debt"]["status"], "NA")

    def test_without_a_total_liabilities_line_the_equity_section_gives_the_total(self):
        mezzanine = [("Redeemable preferred shares", "TemporaryEquityCarryingAmountAttributableToParent", 12),
                     ("Common stock", "CommonStockValue", 1)]
        loans = LIABILITIES + [("Secured loans, net", "SecuredLoans", 9)]
        rows = balance_sheet(loans, total=False)
        rows[-2:-2] = [(label, tag, {DATE: v}) for label, tag, v in mezzanine]
        rows[-2] = ("Total stockholders' equity", "StockholdersEquity", {DATE: 1000 - 109 - 12})
        sheet = read_balance_sheet(parse(document(rows))[0], DATE)
        self.assertEqual((sheet["complete"], sum(v for _, _, v in sheet["debt"]), sheet["preferred"][0][2]), (True, 84, 12))
        sheet = read_balance_sheet(parse(document(rows[:3] + rows[4:]))[0], DATE)  # one line lost
        self.assertFalse(sheet["complete"])
        self.assertIn("add to 104", sheet["problem"])

    def test_statements_split_across_tables_are_joined(self):
        sheet, flow = balance_sheet(LIABILITIES), cash_flow([NOW], DA)
        tables = parse(document(sheet[:2], sheet[2:], flow[:2], flow[2:]))
        self.assertTrue(read_balance_sheet(balance_rows(tables), DATE)["complete"])
        self.assertEqual(len(da_lines(flow_rows(tables))), 2)

    def test_other_claims_are_separate_figures(self):
        lease = ("Finance lease liabilities", "FinanceLeaseLiabilityNoncurrent", 4)
        r = self.run_on(liabilities=LIABILITIES + [lease], equity=[("Series A preferred stock", "PreferredStockValue", 12),
                                                                  ("Noncontrolling interest", "MinorityInterest", 3)])
        self.assertEqual([r[k]["value"] for k in ("total_debt", "finance_lease_liabilities", "preferred_equity",
                                                  "noncontrolling_interest")], [75, 4, 12, 3])
        r = self.run_on()
        self.assertEqual(r["finance_lease_liabilities"]["status"], "NA")
        self.assertEqual((r["preferred_equity"]["value"], r["preferred_equity"]["flags"]), (0, ["ev_item_not_reported"]))

    def test_leases_discontinued_and_pension_lines_are_not_d_and_a(self):
        extra = [(label, "Depreciation", (3, 3, 3)) for label in
                 ("Amortization of ROU assets", "Depreciation - discontinued operations", "Amortization of pension prior service cost")]
        self.assertEqual(self.run_on(da=DA + extra)["depreciation_amortization"]["value"], 11)
        lease = ("Amortization of finance lease right-of-use assets", "FinanceLeaseRightOfUseAssetAmortization", (1, 1, 1))
        self.assertEqual(self.run_on(da=DA + [lease])["depreciation_amortization"]["value"], 12)

    def test_a_d_and_a_line_missing_in_one_period_is_flagged(self):
        docs = [("Depreciation", "Depreciation", (8, 5, 4)), ("Amortization of intangible assets", "AmortizationOfIntangibleAssets", (2, 1, 1))]
        flow = cash_flow([NOW, PRIOR], docs)
        del flow[2][2][PRIOR]
        quarterly = document(balance_sheet(LIABILITIES), income_statement("q", [NOW, PRIOR], TAGS), flow)
        annual = document(income_statement("k", [FY], TAGS), cash_flow([FY], docs))
        r = financials(1, filings(K, Q), facts(**TAGS), lambda f: {"k": annual, "q": quarterly}[f["accessionNumber"]], "company")
        self.assertIn("da_line_missing_in_a_period", r["ebitda"]["flags"])

    def test_a_figure_the_statement_does_not_show_is_flagged(self):
        r = self.run_on()
        self.assertEqual([r[k]["flags"] for k in ("revenue", "net_income", "cash")], [[], [], []])
        docs = document(balance_sheet(LIABILITIES, cash=31))
        r = financials(1, filings(K, Q), facts(**TAGS), lambda f: docs, "company")
        self.assertEqual((r["revenue"]["flags"], r["cash"]["flags"], r["net_debt"]["flags"]),
                         (["statement_not_read"], ["not_on_statement"], ["not_on_statement"]))

    def test_operating_leases_tagged_as_finance_leases_are_na(self):
        rows = LIABILITIES + [("Operating lease liabilities", "OperatingLeaseLiabilityNoncurrent", 6)]
        tagged = {**TAGS, "FinanceLeaseLiability": at(6)}
        self.assertEqual(self.run_on(tagged, liabilities=rows)["finance_lease_liabilities"]["status"], "NA")
        r = self.run_on({**TAGS, "FinanceLeaseLiability": at(2)}, liabilities=rows)["finance_lease_liabilities"]
        self.assertEqual((r["value"], r["flags"]), (2, ["may_be_in_total_debt"]))

    def test_part_of_a_company_never_gets_the_parents_figures(self):
        for scope in ("part", "unknown"):
            r = self.run_on(scope=scope)
            self.assertEqual({r[n]["value"] for n in FIGURES}, {None})
            self.assertEqual(r["revenue"]["na_reason"], "segment_only")
        with self.assertRaises(ValueError):
            self.run_on(scope="")

    def test_as_of_uses_only_earlier_filings(self):
        year = {**TAGS, "CashAndCashEquivalentsAtCarryingValue": at(20, "k", "2024-12-28")}
        r = self.run_on(year, as_of="2025-08-01")  # the 10-Q was filed that day
        self.assertEqual((r["filings"], r["revenue"]["value"], r["cash"]["value"]), (["k"], 100, 20))
        with self.assertRaises(ValueError):
            self.run_on(as_of="2025-01-01")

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

    def test_a_document_is_read_as_text(self):
        client = Edgar("Test a@example.com", lambda request, timeout: io.BytesIO(request.full_url.encode()))
        url = client.document(7, {"accessionNumber": "0001-25-000001", "primaryDocument": "x.htm"})
        self.assertEqual(url, "https://www.sec.gov/Archives/edgar/data/7/000125000001/x.htm")

    def test_older_filing_pages_are_read_only_when_needed(self):
        recent = {"filings": {"recent": filings(Q), "files": [{"name": "old.json"}]}}
        self.assertEqual(merge_pages(recent, lambda name: filings(K))["accessionNumber"], ["q", "k"])
        merge_pages({"filings": {"recent": filings(K), "files": [{"name": "old.json"}]}}, self.fail)


if __name__ == "__main__":
    unittest.main()
