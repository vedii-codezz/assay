"""Made-up facts; no network. python3 -m unittest discover -s api -t ."""
import io
import os
import re
import unittest
from unittest import mock

from api import lines
from api.calc import FIGURES, financials
from api.ingest.statements import balance_sheet as balance_rows, cash_flow as flow_rows, income_statement as income_rows, parse
from api.lines import da_lines, printed_cash, read_balance_sheet
from api.ingest.edgar import MIN_INTERVAL, Edgar, EdgarError, latest_reports, merge_pages
from api.tests.filing import Credit, document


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


def balance_rows_of(rows):
    """Rows as statements.parse gives them: (label, tag, {date: value})."""
    return [{"label": label, "facts": [{"tag": f"us-gaap:{tag}", "value": v, "unit": 1, "start": None, "end": end, "dims": False}
                                       for end, v in values.items()]} for label, tag, values in rows]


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
        lease = r["finance_lease_liabilities"]  # the filings never mention one
        self.assertEqual((lease["value"], lease["flags"]), (0, ["no_finance_leases_reported"]))
        self.assertEqual((r["preferred_equity"]["value"], r["preferred_equity"]["flags"]), (0, ["ev_item_not_reported"]))

    def test_preferred_stock_carried_in_paid_in_capital_is_counted(self):  # as Shift4 prints it
        r = self.run_on(equity=[("Preferred stock", "PreferredStockValue", 0),
                                ("Additional paid-in capital - preferred stock", "AdditionalPaidInCapitalPreferredStock", 40),
                                ("Additional paid-in capital - common stock", "AdditionalPaidInCapitalCommonStock", 90)])
        self.assertEqual(r["preferred_equity"]["value"], 40)

    def test_current_investments_are_read_from_their_own_lines_only(self):
        rows = [("Cash and cash equivalents", "CashAndCashEquivalentsAtCarryingValue", 30), ("Short-term investments", "ShortTermInvestments", 9),
                ("Marketable securities", "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent", 8),
                ("Restricted cash", "RestrictedCashCurrent", 7), ("Short-term investments held for customers", "ShortTermInvestments", 6),
                ("Funds held for customers", "MarketableSecurities", 5), ("Loans held for investment", "FinancingReceivableHeldForInvestment", 4),
                ("Total current assets", "AssetsCurrent", 500), ("Long-term investments", "LongTermInvestments", 3),
                ("Marketable securities", "MarketableSecuritiesNoncurrent", 2), ("Total assets", "Assets", 1000)]
        table = [(label, tag, {DATE: v}) for label, tag, v in rows]
        face, noted = lines.short_term_investments(balance_rows_of(table), [], DATE)
        self.assertEqual(([v for _, _, v in face], noted), ([9, 8], []))

    def test_an_investment_inside_other_current_assets_comes_from_its_note(self):
        sheet = [("Other current assets", "OtherAssetsCurrent", {DATE: 50}), ("Total current assets", "AssetsCurrent", {DATE: 80})]
        note = [("Investments in short-term debt securities", "DebtSecuritiesCurrent", {DATE: 20}),
                ("Restricted cash", "RestrictedCashCurrent", {DATE: 10}), ("Total", "OtherAssetsCurrent", {DATE: 50})]
        face, noted = lines.short_term_investments(balance_rows_of(sheet), [balance_rows_of(note)], DATE)
        self.assertEqual((face, [v for _, _, v in noted]), ([], [20]))

    def test_current_investments_come_off_net_debt(self):
        found = ([("us-gaap:ShortTermInvestments", "Short-term investments", 9)], [])
        with mock.patch.object(lines, "short_term_investments", return_value=found):
            r = self.run_on()
        self.assertEqual((r["short_term_investments"]["value"], r["net_debt"]["value"]), (9, 45 - 9))
        self.assertEqual([i["name"] for i in r["net_debt"]["inputs"]], ["total_debt", "cash", "short_term_investments"])
        self.assertIn(("Short-term investments", -9), [(x["label"], x["value"]) for x in r["net_debt"]["lines"]])

    def test_preferred_dividends_are_taken_off_net_income_over_the_same_twelve_months(self):
        tags = {**TAGS, "PreferredStockDividendsAndOtherAdjustments": year_and_ytd(6, 4, 3),
                "DividendsPreferredStock": year_and_ytd(60, 40, 30)}  # the second tag is not mixed in
        r = self.run_on(tags, equity=[("Preferred stock", "PreferredStockValue", 40)])
        self.assertEqual((r["preferred_dividends"]["value"], r["net_income"]["value"]), (7, 11 - 7))
        self.assertEqual(r["net_income"]["formula"], "net_income − preferred_dividends")
        self.assertEqual([i["value"] for i in r["net_income"]["inputs"]], [11, 7])
        self.assertEqual(r["net_income"]["flags"], [])

    def test_preferred_stock_without_a_dividend_figure_is_flagged(self):
        r = self.run_on(equity=[("Preferred stock", "PreferredStockValue", 40)])["net_income"]
        self.assertEqual((r["value"], r["flags"]), (11, ["preferred_dividends_not_found"]))
        half = {**TAGS, "DividendsPreferredStock": year_and_ytd(6, 4, 3)[:1]}  # no year to date: never the bare year
        self.assertIn("preferred_dividends_not_found", self.run_on(half)["net_income"]["flags"])

    def test_no_preferred_stock_takes_nothing_off(self):
        r = self.run_on()
        self.assertEqual((r["preferred_dividends"]["value"], r["preferred_dividends"]["flags"], r["net_income"]["value"]), (0, [], 11))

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


def net_debt_of(liabilities, note=(), **kw):
    rows = balance_sheet(liabilities, **kw)
    docs = [rows] + ([list(note)] if note else [])
    tags = {k: v for k, v in TAGS.items()}
    r = financials(1, filings(K, Q), facts(**tags), lambda f: document(*docs), "company")
    return r["total_debt"]["value"], r["net_debt"]["flags"], r["net_debt"]["review"]


NEVER = re.compile(r"(?!)")
ACCRUED = ("Notes payable (includes accrued interest of $2)", "LongTermDebtNoncurrent", 9)
ROYALTY = ("Liability related to the sale of future milestones and royalties", "spro:RoyaltyLiabilityNoncurrent", 9)


class Fixes(unittest.TestCase):
    run_on = Financials.run_on

    def test_includes_accrued_interest_is_still_debt(self):
        value, flags, _ = net_debt_of(LIABILITIES + [ACCRUED, ("Accrued interest", "InterestPayableCurrent", 2)])
        self.assertEqual((value, flags), (84, []))

    def test_financing_lease_is_finance_lease(self):
        lease = ("Financing lease right of use asset amortization", "FinanceLeaseRightOfUseAssetAmortization", (1, 1, 1))
        self.assertEqual(self.run_on(da=DA + [lease])["depreciation_amortization"]["value"], 12)
        r = self.run_on(liabilities=LIABILITIES + [("Financing lease liability", "OtherLiabilitiesNoncurrent", 4)])
        self.assertEqual(r["finance_lease_liabilities"]["value"], 4)

    def test_partners_capital_gives_total_liabilities(self):
        rows = balance_sheet(LIABILITIES, total=False)[:-2] + [
            ("Limited partners", "LimitedPartnersCapitalAccount", {DATE: 900}),
            ("Total partners' capital", "PartnersCapital", {DATE: 900}),
            ("Total liabilities and partners' capital", "LiabilitiesAndStockholdersEquity", {DATE: 1000})]
        sheet = read_balance_sheet(parse(document(rows))[0], DATE)
        self.assertEqual((sheet["complete"], sheet["preferred"]), (True, []))

    def test_cash_with_restricted_cash_is_used_from_the_balance_sheet_only(self):
        tag = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
        tags = {**{k: v for k, v in TAGS.items() if k != "CashAndCashEquivalentsAtCarryingValue"}, tag: at(30)}
        rows = balance_sheet(LIABILITIES)
        rows[0] = ("Cash", tag, {DATE: 30})
        r = financials(1, filings(K, Q), facts(**tags), lambda f: document(rows), "company")
        self.assertEqual((r["cash"]["value"], r["net_debt"]["flags"]), (30, ["cash_includes_restricted_cash"]))
        r = financials(1, filings(K, Q), facts(**tags), lambda f: document(balance_sheet(LIABILITIES)[1:]), "company")
        self.assertIsNone(r["cash"]["value"])

    def test_cash_flow_without_financing_or_a_standard_net_loss_tag(self):
        flow = cash_flow([NOW], DA)[:-1]
        self.assertEqual(len(da_lines(flow_rows(parse(document(flow))))), 2)
        flow[0] = ("Net loss", "own:NetIncomeLossBeforeEquityMethod", {NOW: 1})
        flow.insert(1, ("Net loss on disposal", "own:NetIncomeLossOnDisposal", {NOW: 1}))
        self.assertEqual(len(da_lines(flow_rows(parse(document(flow))))), 2)

    def test_income_statement_without_a_tax_line(self):
        rows = [("Revenue", "Revenues", {NOW: 1}), ("Loss from operations", "OperatingIncomeLoss", {NOW: -1}),
                ("Net loss", "NetIncomeLoss", {NOW: -1})]
        self.assertIsNotNone(income_rows(parse(document(rows))))

    def test_royalty_liability_is_flagged_and_not_added(self):
        value, flags, review = net_debt_of(LIABILITIES + [ROYALTY])
        self.assertEqual(value, 75)
        self.assertIn("financing_liability_to_review", flags)
        self.assertIn("sale of future milestones", review[0])

    def test_safety_check_names_the_line_when_a_fix_is_off(self):
        old = re.compile(r"[,(]?\s*\b(net of|less|excluding|including)\b.*", re.I)
        for line, patch in ((ACCRUED, ("QUALIFIER", old)), (ROYALTY, ("FINANCING", NEVER))):
            with mock.patch.object(lines, *patch):
                value, flags, review = net_debt_of(LIABILITIES + [line])
            self.assertEqual((value, flags), (75, ["uncounted_borrowing_line"]))
            self.assertIn(line[0], review[0])

    def test_safety_check_reads_the_debt_note(self):
        other = ("Other liabilities", "OtherLiabilitiesNoncurrent", 9)
        note = [("Royalty financing transaction", "own:RoyaltyFinancingTransaction", {DATE: 9})]
        value, flags, review = net_debt_of(LIABILITIES + [other], note)
        self.assertEqual((value, flags), (75, ["uncounted_borrowing_line"]))
        self.assertIn("note: Royalty financing", review[0])


class RoundTwoMisses(unittest.TestCase):
    run_on = Financials.run_on

    def test_amortization_credits_contracts_and_derivatives_are_not_added(self):
        extra = [("Below market intangible amortization", "own:AmortizationOfIntangibleLiability", (Credit(4), Credit(3), Credit(2))),
                 ("Amortization of intangibles", "own:AmortizationOfIntangiblesAndOutOfMarketContracts", (6, 6, 6)),
                 ("Changes in derivatives and amortization of accumulated OCI", "IncreaseDecreaseInDerivativeAssetsAndLiabilities", (5, 5, 5))]
        r = self.run_on(da=DA + extra)["depreciation_amortization"]
        self.assertEqual((r["value"], r["flags"]), (11, []))

    def test_a_line_that_is_sometimes_a_credit_is_subtracted_there_and_flagged(self):
        net = ("Amortization, net", "own:AmortizationNet", (Credit(2), 1, 1))
        r = self.run_on(da=DA + [net])["depreciation_amortization"]
        self.assertEqual((r["value"], r["flags"]), (9, ["da_line_sign_to_review"]))

    def test_a_finance_lease_line_in_brackets_is_kept_and_flagged(self):
        lease = ("Finance lease amortization", "own:FinanceLeaseAmortization", (Credit(3), Credit(2), Credit(1)))
        r = self.run_on(da=DA + [lease])["depreciation_amortization"]
        self.assertEqual((r["value"], r["flags"]), (11 + 4, ["da_line_sign_to_review"]))

    def test_an_insurance_loan_is_debt(self):
        value, flags, _ = net_debt_of(LIABILITIES + [("Insurance loan", "own:InsuranceLoanCurrent", 4)])
        self.assertEqual((value, flags), (79, []))

    def test_a_loan_inside_other_liabilities_is_flagged_and_not_added(self):
        other = ("Other current liabilities", "OtherLiabilitiesCurrent", 20)
        table = [("Current portion of loan and line of credit", "LongTermConstructionLoanCurrent", {DATE: 8}),
                 ("Advances from joint interest owners", "own:Advances", {DATE: 5}),
                 ("Total other current liabilities", "OtherLiabilitiesCurrent", {DATE: 20})]
        value, flags, review = net_debt_of(LIABILITIES + [other], table)
        self.assertEqual((value, flags), (75, ["uncounted_borrowing_line"]))
        self.assertEqual(review, ["Current portion of loan and line of credit (inside Other current liabilities): 8"])

    def test_tagged_debt_above_the_balance_sheet_is_flagged_beyond_disclosed_discounts(self):
        def debt(*note):
            docs = {"q": document(balance_sheet(LIABILITIES), list(note))}
            return financials(1, filings(K, Q), facts(**TAGS, LongTermDebt=at(78)), lambda f: docs.get(f["accessionNumber"]),
                              "company")["total_debt"]

        total = ("Total debt", "LongTermDebt", {DATE: 78})
        r = debt(("Short-term debt", "DebtCurrent", {DATE: 3}), total)
        self.assertEqual((r["value"], r["flags"]), (75, ["debt_note_exceeds_balance_sheet"]))
        self.assertIn("a gap of 3: Short-term debt", r["review"][0])
        self.assertEqual(debt(total, ("Unamortized debt discount", "DebtInstrumentUnamortizedDiscount", {DATE: 1}),
                              ("Unamortized debt issuance costs", "DeferredFinanceCostsNet", {DATE: 2}))["flags"], [])
        # Smaller than the disclosed costs is not the same as explained by them.
        costs = ("Unamortized debt issuance costs", "DeferredFinanceCostsNet", {DATE: 5})
        self.assertEqual(debt(total, costs)["flags"], ["debt_note_exceeds_balance_sheet"])

    def test_restricted_cash_shown_separately_is_left_out_once(self):
        lines_ = [("Cash and cash equivalents", "CashCashEquivalentsAndShortTermInvestments", {DATE: 24}),
                  ("Restricted cash", "RestrictedCash", {DATE: 6})]
        sheet = lines_ + balance_sheet(LIABILITIES)[1:]
        self.assertEqual(printed_cash(parse(document(sheet))[0], DATE, 30)[2], 24)  # tagged cash held the restricted 6
        self.assertIsNone(printed_cash(parse(document(sheet))[0], DATE, 24))  # already excluded: never taken off twice
        docs = {"q": document(sheet)}
        r = financials(1, filings(K, Q), facts(**TAGS), lambda f: docs.get(f["accessionNumber"]), "company")
        self.assertEqual((r["cash"]["value"], r["net_debt"]["value"]), (24, 51))

    def test_revenue_is_na_when_the_year_to_date_total_leaves_out_a_line(self):
        def statement(periods, parts, accn):
            rows = [(label, "own:" + label.split()[0], {p: v for p in periods}) for label, v in parts]
            shown = income_statement(accn, periods, TAGS)
            return rows + [("Total revenues" if tag == "Revenues" else label, tag, values) for label, tag, values in shown]

        parts = [("Product revenue", 90), ("Government contract revenue", 10)]
        docs = {"k": document(statement([FY], parts, "k")),
                "q": document(balance_sheet(LIABILITIES), statement([NOW, PRIOR], [("Product revenue", 40), ("Government contract revenue", 30)], "q"))}
        r = financials(1, filings(K, Q), facts(**TAGS), lambda f: docs.get(f["accessionNumber"]), "company")["revenue"]
        self.assertEqual((r["status"], r["na_reason"]), ("NA", "not_extracted"))
        self.assertIn("government contract revenue", r["na_detail"])

    def test_ebitda_and_net_debt_need_review_and_list_the_lines_added(self):
        r = self.run_on()
        for name in ("ebitda", "net_debt"):
            self.assertEqual(r[name]["review_status"], "needs_review")
            self.assertEqual(sum(x["value"] for x in r[name]["lines"]), r[name]["value"])
            self.assertTrue(all(x["accession_number"] and x["document_url"] for x in r[name]["lines"] if x["value"]))  # a zero has no line
        self.assertIn("Amortization of intangible assets", [x["label"] for x in r["ebitda"]["lines"]])
        for r in (self.run_on(da=[]), self.run_on(scope="part")):
            self.assertEqual((r["ebitda"]["review_status"], r["ebitda"]["lines"]), ("needs_review", []))


class OperatingIncome(unittest.TestCase):
    ROWS = [("Gross profit", "GrossProfit", 50), ("Selling expenses", "SellingExpense", 20), ("Interest expense", "InterestExpense", 3),
            ("Other impairments", "OtherAssetImpairmentCharges", 5), ("Other income (loss)", "OtherNonoperatingIncomeExpense", -2),
            ("Income before taxes", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesX", 20)]

    def value(self, rows):
        table = parse(document([(a, b, {NOW: c}) for a, b, c in rows]))[0]
        found = lines.operating_lines(table, *NOW)
        return found and found[0]

    def test_only_when_the_statement_adds_up(self):
        self.assertEqual(self.value(self.ROWS), 25)
        self.assertIsNone(self.value(self.ROWS[:-1] + [("Income before taxes", self.ROWS[-1][1], 60)]))
        unknown = [("Mystery", "Mystery", 0)]
        self.assertIsNone(self.value(self.ROWS[:2] + unknown + self.ROWS[2:]))

    def test_mixed_lease_lines_are_not_finance_leases(self):
        mixed = ("Lease liabilities", "own:OperatingAndFinanceLeaseLiabilityNoncurrent", 6)
        r = Financials.run_on(self, {**TAGS, "FinanceLeaseLiability": at(2)}, liabilities=LIABILITIES + [mixed])
        self.assertEqual(r["finance_lease_liabilities"]["status"], "NA")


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
