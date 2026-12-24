"""Finance leases, share awards and share counts read from the filing. Made-up filings; no network.

Expected values are worked by hand in the comments, and were committed before the code.
"""
import unittest

from api.calc import bridge, financials, multiples, price
from api.tests.filing import document
from api.tests.test_financials import DATE, balance_sheet

K = ("10-K", "2025-02-20", "k", "2024-12-31")
Q = ("10-Q", "2025-08-01", "q", "2025-06-30")
KD, QD = K[3], Q[3]
AWARD = "ShareBasedCompensationArrangementByShareBasedPaymentAward"
OPTIONS = AWARD + "OptionsOutstandingNumber"
STRIKE = AWARD + "OptionsOutstandingWeightedAverageExercisePrice"
UNITS = AWARD + "EquityInstrumentsOtherThanOptionsNonvestedNumber"
UNITS_2 = AWARD + "NonOptionEquityInstrumentsOutstandingNumber"


def fact(tag, value, date=QD, unit="shares", **members):
    """members: axis name (without "Axis") = member name (without "Member")."""
    return (tag, value, date, unit, members)


def lease(part, value, date=QD, **members):
    return fact("FinanceLeaseLiability" + part, value, date, "usd", **members)


def filing(*facts, text="", locations=()):
    """An inline XBRL filing: facts outside any table, prose, and (tag, balance sheet tag) locations."""
    contexts, body = [], ""
    for i, (tag, value, date, unit, members) in enumerate(facts):
        dims = "".join(f'<xbrldi:explicitMember dimension="us-gaap:{a}Axis">co:{m}Member</xbrldi:explicitMember>'
                       for a, m in members.items())
        contexts.append(f'<xbrli:context id="n{i}"><xbrli:entity><xbrli:segment>{dims}</xbrli:segment></xbrli:entity>'
                        f'<xbrli:period><xbrli:instant>{date}</xbrli:instant></xbrli:period></xbrli:context>')
        body += f'<p><ix:nonFraction name="us-gaap:{tag}" contextRef="n{i}" unitRef="{unit}" scale="0">{value:,}</ix:nonFraction></p>'
    for part, line in locations:
        body += (f'<ix:nonNumeric name="us-gaap:FinanceLeaseLiability{part}StatementOfFinancialPositionExtensibleList" '
                 f'contextRef="n0">http://fasb.org/us-gaap/2025#{line}</ix:nonNumeric>')
    units = ('<xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>'
             '<xbrli:unit id="shares"><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unit>'
             '<xbrli:unit id="per"><xbrli:divide><xbrli:unitNumerator><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unitNumerator>'
             '<xbrli:unitDenominator><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unitDenominator></xbrli:divide></xbrli:unit>')
    return f"<html>{units}{''.join(contexts)}{body}<p>{text}</p></html>"


def run(q=None, k=None, company_facts=None):
    """q, k: the filings' HTML; None means it could not be read."""
    keys = ("form", "filingDate", "accessionNumber", "reportDate")
    filings = {**{key: [Q[i], K[i]] for i, key in enumerate(keys)}, "primaryDocument": ["x.htm"] * 2}
    facts = {"entityName": "T", "facts": company_facts or {}}
    return financials(1, filings, facts, lambda f: {"q": q, "k": k}[f["accessionNumber"]], "company")


def cover(shares, sheet=None, weighted=()):
    """Company facts: cover-page count, balance sheet count, and (accession, date, value) sheet counts."""
    rows = lambda found: {"units": {"shares": [{"accn": a, "end": d, "val": v} for a, d, v in found]}}
    counts = list(weighted) + ([("q", QD, sheet)] if sheet else [])
    return {"dei": {"EntityCommonStockSharesOutstanding": rows([("q", "2025-07-25", shares)])},
            "us-gaap": {"CommonStockSharesOutstanding": rows(counts)}}


class FinanceLeases(unittest.TestCase):
    def check(self, out, value, *flags):
        figure = out["finance_lease_liabilities"]
        self.assertEqual(figure["value"], value, figure)
        for flag in flags:
            self.assertIn(flag, figure["flags"])

    def test_no_mention_anywhere_is_zero_and_says_so(self):
        self.check(run(filing(), filing()), 0, "no_finance_leases_reported")

    def test_a_mention_without_an_amount_is_na(self):
        self.check(run(filing(), filing(text="Leases are classified as finance or operating leases.")), None)
        self.check(run(filing(text="Payments on financing lease obligations were small."), filing()), None)

    def test_an_explicit_statement_that_there_are_none_is_zero(self):
        for text in ("The Company has no finance leases.", "As of June 30, 2025, we were not party to any finance leases.",
                     "The Company did not have finance leases.", "No finance leases were identified."):
            self.check(run(filing(text=text), filing()), 0, "no_finance_leases_reported")

    def test_not_material_is_not_none(self):
        self.check(run(filing(text="The company does not have material financing leases."), filing()), None)

    def test_an_unread_filing_confirms_nothing(self):
        self.check(run(filing(), None), None)

    def test_a_tagged_lease_cash_flow_blocks_the_zero(self):
        paid = fact("FinanceLeasePrincipalPayments", 5, unit="usd")
        self.check(run(filing(paid), filing()), None)

    def test_current_plus_long_term_from_the_note(self):  # 4 + 6
        out = run(filing(lease("Current", 4), lease("Noncurrent", 6)), filing())
        self.check(out, 10, "may_be_in_total_debt")
        sources = out["finance_lease_liabilities"]["inputs"]
        self.assertEqual([i["citation"]["xbrl_tag"] for i in sources],
                         ["us-gaap:FinanceLeaseLiabilityCurrent", "us-gaap:FinanceLeaseLiabilityNoncurrent"])

    def test_one_part_alone_is_na(self):
        self.check(run(filing(lease("Current", 4)), filing()), None)

    def test_amounts_tagged_only_with_a_dimension_are_added(self):  # 4 + 6
        found = filing(lease("", 4, BalanceSheetLocation="OtherCurrent"), lease("", 6, BalanceSheetLocation="OtherLong"))
        self.check(run(found, filing()), 10)

    def test_the_stated_balance_sheet_line_decides_double_counting(self):
        found = (lease("Current", 4), lease("Noncurrent", 6))
        outside = run(filing(*found, locations=[("Current", "AccruedLiabilitiesCurrent"),
                                                ("Noncurrent", "OtherLiabilitiesNoncurrent")]), filing())
        self.check(outside, 10)
        self.assertNotIn("may_be_in_total_debt", outside["finance_lease_liabilities"]["flags"])


class LeasesInsideDebt(unittest.TestCase):
    """Balance sheet debt line: 70, tagged as debt and lease obligations together. Note: 4 current + 6 long-term."""

    def run_on(self, current_line, noncurrent_line, annual_states=False):
        line = ("Long-term debt and finance lease obligations", "LongTermDebtAndCapitalLeaseObligations", 70)
        sheet = document(balance_sheet([("Accounts payable", "AccountsPayableCurrent", 25), line])).replace(DATE, QD)
        stated = [("Current", current_line)] + ([] if annual_states else [("Noncurrent", noncurrent_line)])
        older = filing(lease("Noncurrent", 9, KD), locations=[("Noncurrent", noncurrent_line)]) if annual_states else filing()
        cash = {"units": {"USD": [{"accn": "q", "end": QD, "val": 30}]}}
        return run(sheet + filing(lease("Current", 4), lease("Noncurrent", 6), locations=stated), older,
                   {"us-gaap": {"CashAndCashEquivalentsAtCarryingValue": cash}})

    def added(self, out):
        """What the bridge adds beyond net debt, preferred stock and minority interests."""
        others = sum(out[n]["value"] for n in ("net_debt", "preferred_equity", "noncontrolling_interest"))
        return bridge(out)["value"] - others

    def test_wholly_inside_is_not_added_again(self):
        out = self.run_on("LongTermDebtAndCapitalLeaseObligations", "LongTermDebtAndCapitalLeaseObligations")
        self.assertEqual(self.added(out), 0)

    def test_the_part_outside_debt_is_added(self):
        out = self.run_on("OtherLiabilitiesCurrent", "LongTermDebtAndCapitalLeaseObligations")
        self.assertEqual((out["finance_lease_liabilities"]["value"], self.added(out)), (4, 4))
        self.assertIn("partly_in_total_debt", out["finance_lease_liabilities"]["flags"])

    def test_each_part_uses_the_latest_filing_that_states_it(self):
        out = self.run_on("OtherLiabilitiesCurrent", "LongTermDebtAndCapitalLeaseObligations", annual_states=True)
        self.assertEqual(self.added(out), 4)


class ShareAwards(unittest.TestCase):
    def values(self, out, *names):
        return [out[n]["value"] for n in names]

    def awards(self, out):
        return self.values(out, "options_outstanding", "option_exercise_price", "rsus_outstanding")

    def test_amounts_tagged_by_award_type_are_read(self):  # RSU 10 + PSU 2; 40 options at 7.5
        found = filing(fact(OPTIONS, 40), fact(STRIKE, 7.5, unit="per"),
                       fact(UNITS, 10, AwardType="RestrictedStockUnits"), fact(UNITS, 2, AwardType="PerformanceShares"))
        self.assertEqual(self.awards(run(found, filing())), [40, 7.5, 12])

    def test_the_other_unit_tag(self):
        found = filing(fact(UNITS_2, 9, AwardType="RestrictedStockUnitsRSU"))
        self.assertEqual(run(found, filing())["rsus_outstanding"]["value"], 9)

    def test_units_tagged_as_options_are_counted_as_units(self):
        found = filing(fact(OPTIONS, 40), fact(STRIKE, 7.5, unit="per"),
                       fact(OPTIONS, 13, AwardType="RestrictedStockUnitsRSU"))
        self.assertEqual(self.awards(run(found, filing())), [40, 7.5, 13])

    def test_restricted_stock_is_already_in_the_share_count(self):
        found = filing(fact(UNITS, 100, AwardType="RestrictedStock"), fact(UNITS, 7, AwardType="PerformanceShares"))
        out = run(found, filing())
        self.assertEqual(out["rsus_outstanding"]["value"], 7)
        self.assertIn("restricted_stock_excluded", out["rsus_outstanding"]["flags"])

    def test_leaving_restricted_stock_out_needs_review(self):  # some "restricted shares" are not issued yet
        found = filing(fact(OPTIONS, 1), fact(STRIKE, 1, unit="per"), fact(UNITS, 100, AwardType="RestrictedStock"))
        out = multiples(run(found, filing(), cover(1000)), price(10, "2026-01-02", "test price"))
        self.assertEqual(out["share_count"]["review_status"], "needs_review")

    def test_more_awards_than_shares_is_not_believed(self):  # a filer's scale error: thousands tagged as millions
        found = filing(fact(UNITS, 781_000_000), fact(OPTIONS, 40), fact(STRIKE, 7.5, unit="per"))
        out = run(found, filing(), cover(69_000_000))
        self.assertEqual((out["rsus_outstanding"]["status"], out["options_outstanding"]["value"]), ("NA", 40))

    def test_breakdowns_that_may_overlap_are_na(self):
        found = filing(fact(UNITS, 10, AwardType="RestrictedStockUnits"), fact(UNITS, 10, PlanName="A"))
        self.assertEqual(run(found, filing())["rsus_outstanding"]["status"], "NA")

    def test_separate_members_are_added_and_their_breakdown_is_not(self):  # 10 + 5, not + 3
        found = filing(fact(UNITS, 10, AwardType="RestrictedStockUnits"), fact(UNITS, 5, AwardType="PerformanceShares"),
                       fact(UNITS, 3, AwardType="RestrictedStockUnits", PlanName="A"))
        self.assertEqual(run(found, filing())["rsus_outstanding"]["value"], 15)

    def test_another_entitys_awards_are_not_used(self):
        found = filing(fact(OPTIONS, 40, RelatedPartyTransactionsByRelatedParty="Sub"))
        self.assertIsNone(run(found, filing())["options_outstanding"]["value"])

    def test_exercise_price_is_weighted_across_plans(self):  # (100 x 2 + 300 x 6) / 400 = 5
        found = filing(fact(OPTIONS, 100, PlanName="A"), fact(STRIKE, 2, unit="per", PlanName="A"),
                       fact(OPTIONS, 300, PlanName="B"), fact(STRIKE, 6, unit="per", PlanName="B"))
        self.assertEqual(self.values(run(found, filing()), "options_outstanding", "option_exercise_price"), [400, 5])

    def test_nothing_disclosed_is_basic_shares_only_and_needs_review(self):
        out = multiples(run(filing(), filing(), cover(1000)), price(10, "2026-01-02", "test price"))
        count = out["share_count"]
        self.assertEqual((count["value"], count["review_status"]), (1000, "needs_review"))
        self.assertIn("basic_shares_only", count["flags"])


class ShareCounts(unittest.TestCase):
    def test_a_large_gap_with_the_balance_sheet_is_flagged(self):
        out = run(filing(), filing(), cover(916, sheet=152))
        self.assertEqual(out["shares_outstanding"]["value"], 916)
        self.assertIn("share_count_gap", out["shares_outstanding"]["flags"])
        self.assertNotIn("share_count_gap", run(filing(), filing(), cover(105, sheet=100))["shares_outstanding"]["flags"])

    def test_restated_counts_mean_a_split_and_older_awards_are_dropped(self):  # 2400 restated to 100
        old = filing(fact(OPTIONS, 480, KD), fact(STRIKE, 1, KD, "per"))
        out = run(filing(), old, cover(100, weighted=[("k", KD, 2400), ("q", KD, 100)]))
        self.assertIn("possible_split", out["shares_outstanding"]["flags"])
        self.assertIsNone(out["options_outstanding"]["value"])
        self.assertIn("split", out["options_outstanding"]["na_detail"])

    def test_a_tagged_split_ratio_does_the_same(self):
        split = filing(fact("StockholdersEquityNoteStockSplitConversionRatio1", 24, unit="shares"))
        out = run(split, filing(fact(UNITS, 480, KD)), cover(100))
        self.assertIsNone(out["rsus_outstanding"]["value"])

    def test_awards_in_the_later_filing_are_already_post_split(self):
        later = filing(fact(OPTIONS, 20), fact(STRIKE, 24, unit="per"),
                       fact("StockholdersEquityNoteStockSplitConversionRatio1", 24))
        out = run(later, filing(fact(OPTIONS, 480, KD)), cover(100))
        self.assertEqual(out["options_outstanding"]["value"], 20)


if __name__ == "__main__":
    unittest.main()
