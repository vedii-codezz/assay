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

    def test_a_mention_without_an_amount_is_a_flagged_zero(self):
        for text in ("Leases are classified as finance or operating leases.", "The company does not have material financing leases."):
            self.check(run(filing(text=text), filing()), 0, "finance_leases_not_found")

    def test_no_amount_at_the_date_uses_the_latest_earlier_one(self):
        said = "Leases are classified as finance or operating leases."
        older = {"us-gaap": {"FinanceLeaseLiability": {"units": {"USD": [
            {"accn": "k", "end": "2023-12-28", "val": 9, "filed": "2025-02-20"},
            {"accn": "k", "end": "2024-12-28", "val": 7, "filed": "2025-02-20"}]}}}}
        out = run(filing(text=said), filing(), older)
        self.check(out, 7, "finance_leases_earlier_date", "may_be_in_total_debt")
        figure = out["finance_lease_liabilities"]
        self.assertEqual((figure["period_end"], figure["inputs"][0]["citation"]["accession_number"]), ("2024-12-28", "k"))

    def test_a_later_statement_of_none_beats_an_older_amount(self):
        older = {"us-gaap": {"FinanceLeaseLiability": {"units": {"USD": [{"accn": "k", "end": "2022-12-31", "val": 686}]}}}}
        text = "There were no finance lease obligations as of December 28, 2024."
        self.check(run(filing(text=text), filing(), older), 0, "no_finance_leases_reported")

    def test_an_acquired_lease_in_a_purchase_table_is_not_a_reported_amount(self):
        bought = fact("BusinessCombinationRecognizedIdentifiableAssetsAcquiredAndLiabilitiesAssumedCapitalLeaseObligation", 34, unit="usd")
        self.check(run(filing(bought), filing()), 0, "finance_leases_not_found")

    def test_an_explicit_statement_that_there_are_none_is_zero(self):
        for text in ("The Company has no finance leases.", "As of June 30, 2025, we were not party to any finance leases.",
                     "The Company did not have finance leases.", "No finance leases were identified."):
            self.check(run(filing(text=text), filing()), 0, "no_finance_leases_reported")

    def test_an_unread_filing_confirms_nothing(self):
        self.check(run(filing(), None), None)

    def test_a_tagged_lease_cash_flow_makes_the_zero_a_warning(self):
        paid = fact("FinanceLeasePrincipalPayments", 5, unit="usd")
        self.check(run(filing(paid), filing()), 0, "finance_leases_not_found")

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


class RestrictedStock(unittest.TestCase):
    """100 shares, 5 restricted shares, 2 performance units, 1 option struck above the $10 price."""

    def run_on(self, text, restricted=5):
        found = filing(fact(OPTIONS, 1), fact(STRIKE, 20, unit="per"), fact(UNITS, 2, AwardType="PerformanceShares"),
                       fact(UNITS, restricted, AwardType="RestrictedStock"), text=text)
        out = run(found, filing(), cover(100))
        return out["rsus_outstanding"], multiples(out, price(10, "2026-01-02", "test price"))["share_count"]

    def check(self, text, units, shares, flag, review):
        figure, count = self.run_on(text)
        self.assertEqual((figure["value"], count["value"]), (units, shares), figure)
        self.assertIn(flag, figure["flags"])
        self.assertEqual(count.get("review_status") == "needs_review", review, count)
        return count

    def test_not_yet_issued_is_counted(self):
        for text in ("Restricted Common Share activity Outstanding 4 Granted 3 Vested and issued (2) Outstanding 5.",
                     "Shares issued on vesting of restricted share awards, net of tax withholding.",
                     "New shares are issued upon the exercise of options or vesting of restricted stock.",
                     "Holders of RSAs receive at the end of a specified vesting period one share for each RSA."):
            with self.subTest(text):
                self.check(text, 7, 107, "restricted_stock_counted", False)

    def test_already_issued_is_left_out(self):
        for text in ("All restricted stock awards are treated as issued and outstanding.",
                     "Dividends were declared for all issued and outstanding common shares including unvested restricted stock.",
                     "There were 5 shares of common stock issued and unvested."):
            with self.subTest(text):
                self.check(text, 2, 102, "restricted_stock_excluded", False)

    def test_unclear_is_left_out_and_shows_what_it_would_change(self):
        for text in ("",
                     "Restricted stock awards are not considered outstanding in basic weighted average shares.",
                     "The Company has issued restricted stock awards to employees.",
                     "Restricted stock and performance units are issued from authorized but unissued stock.",
                     "Restricted share units: Vested and issued (2).",
                     "RSAs confer voting rights. Holders of RSAs receive at the end of a vesting period one share."):
            with self.subTest(text):
                count = self.check(text, 2, 102, "restricted_stock_unclear", True)
                said = " ".join(count["review"])
                self.assertIn("5 restricted shares", said)
                self.assertIn("4.9%", said)  # 5 more on 102

    def test_none_outstanding_is_not_flagged(self):
        figure, _ = self.run_on("", restricted=0)
        self.assertFalse([f for f in figure["flags"] if f.startswith("restricted_stock")])

    def test_performance_shares_that_are_part_of_the_restricted_total_are_restricted(self):  # 8 = 6 + 2
        found = filing(fact(UNITS, 8, AwardType="RestrictedStock"),
                       fact(UNITS, 6, AwardType="TimeBasedRestrictedStockAwards"),
                       fact(UNITS, 2, AwardType="PerformanceShares"))
        out = run(found, filing(), cover(100))
        self.assertEqual(out["rsus_outstanding"]["value"], 0)
        self.assertEqual(out["rsus_outstanding"]["restricted_left_out"], 8)

    def test_performance_restricted_stock_named_only_in_the_text_is_unclear(self):  # 3 of them; 5 issued
        text = ("Dividends were declared for all issued and outstanding common shares including unvested restricted stock. "
                "The number of unvested shares of performance restricted stock as of June 30 was 3.")
        found = filing(fact(OPTIONS, 1), fact(STRIKE, 20, unit="per"), fact(UNITS, 3, PlanName="A"),
                       fact(UNITS, 5, AwardType="RestrictedStock", PlanName="B"), text=text)
        out = run(found, filing(), cover(100))
        figure = out["rsus_outstanding"]
        self.assertEqual((figure["value"], figure["restricted_left_out"]), (0, 3), figure)
        count = multiples(out, price(10, "2026-01-02", "test price"))["share_count"]
        self.assertEqual((count["value"], count["review_status"]), (100, "needs_review"))
        self.assertIn("3 restricted shares", " ".join(count["review"]))


class CashSettled(unittest.TestCase):
    def count(self, *facts, text=""):
        out = run(filing(fact(OPTIONS, 1), fact(STRIKE, 20, unit="per"), *facts, text=text), filing(), cover(100))
        return out["rsus_outstanding"], multiples(out, price(10, "2026-01-02", "test price"))["share_count"]

    def test_a_tag_that_says_cash_is_left_out(self):
        figure, _ = self.count(fact(UNITS, 3, AwardType="PerformanceShares"),
                               fact(UNITS, 4, AwardType="CashSettledPerformanceUnits"))
        self.assertEqual(figure["value"], 3)
        self.assertIn("cash_settled_excluded", figure["flags"])

    def test_cash_only_awards_the_tags_do_not_show_are_flagged(self):
        for text in ("Liability Awards: cash-settled performance share unit awards.",
                     "The remaining units were issued as Share-Based Cash Awards."):
            with self.subTest(text):
                figure, count = self.count(fact(UNITS, 4, AwardType="PerformanceUnitAwards"), text=text)
                self.assertEqual((figure["value"], count["review_status"]), (4, "needs_review"))
                self.assertIn("cash_settled_unclear", figure["flags"])
                self.assertIn("4 unit awards", " ".join(count["review"]))

    def test_awards_that_only_may_be_settled_in_cash_are_not_flagged(self):
        for text in ("Performance awards may be settled in cash, stock or both.",
                     "The restricted stock units can be settled in cash.",
                     "The convertible notes are repayable in cash up to par."):
            with self.subTest(text):
                figure, _ = self.count(fact(UNITS, 4, AwardType="RestrictedStockUnits"), text=text)
                self.assertNotIn("cash_settled_unclear", figure["flags"])


class RoundedRepeats(unittest.TestCase):
    def test_the_same_count_rounded_in_the_text_is_counted_once(self):
        found = filing(fact(UNITS, 19_300_000, PlanName="AllPlans"), fact(UNITS, 19_256_000, PlanName="Old"))
        self.assertEqual(run(found, filing())["rsus_outstanding"]["value"], 19_256_000)

    def test_two_small_round_counts_are_both_counted(self):
        found = filing(fact(UNITS, 100_000, PlanName="A"), fact(UNITS, 104_000, PlanName="B"))
        self.assertEqual(run(found, filing())["rsus_outstanding"]["value"], 204_000)


class NeedsReview(unittest.TestCase):
    def test_enterprise_value_from_unverified_figures_needs_review(self):
        out = run(filing(), filing(), cover(100))
        self.assertEqual(multiples(out, price(10, "2026-01-02", "test price"))["enterprise_value"]["review_status"],
                         "needs_review")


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
