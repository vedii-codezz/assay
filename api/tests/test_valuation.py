"""Valuation: answers worked by hand, committed before the code. No network.

Companies are made up. "entered" figures are user-typed values with a source note.
"""
import re
import unittest
from pathlib import Path

from api.calc import entered, financials, multiples, price, valuation
from api.ingest.edgar import possible_buyout
from api.tests.filing import document

SRC = Path(__file__).resolve().parents[2] / "src"


def company(name="Co", **values):
    """Defaults: 100 shares, 20 options at 5, 5 RSUs; bridge 200 + 30 + 20 + 50 = 300."""
    base = {"revenue": 500, "ebitda": 100, "net_income": 46, "net_debt": 200, "preferred_equity": 30,
            "noncontrolling_interest": 20, "finance_lease_liabilities": 50, "shares_outstanding": 100,
            "options_outstanding": 20, "option_exercise_price": 5, "rsus_outstanding": 5}
    base.update(values)
    units = {"shares_outstanding": "shares", "options_outstanding": "shares", "rsus_outstanding": "shares",
             "dilutive_shares": "shares", "option_exercise_price": "USD/shares"}
    out = {"name": name}
    for key, v in base.items():
        out[key] = v if isinstance(v, dict) else entered(v, "test", units.get(key, "currency"))
    return out


def at(value, **kwargs):
    return price(value, "2026-12-22", "typed from an exchange page", **kwargs)


def peer(name, multiple, **values):
    """EV/EBITDA = multiple and P/E = 2 x multiple: 100 shares at `multiple`, EBITDA 100, NI 50, no bridge."""
    fields = {"revenue": 1000, "ebitda": 100, "net_income": 50, "net_debt": 0, "preferred_equity": 0,
              "noncontrolling_interest": 0, "finance_lease_liabilities": 0, "dilutive_shares": 0}
    fields.update(values)
    out = company(name, **fields)
    out["price"] = at(multiple)
    return out


def subject(**values):
    """Bridge 100 + 10 + 5 + 5 = 120; 20 shares."""
    fields = {"revenue": 400, "ebitda": 60, "net_income": 30, "net_debt": 100, "preferred_equity": 10,
              "noncontrolling_interest": 5, "finance_lease_liabilities": 5, "shares_outstanding": 20,
              "dilutive_shares": 0}
    fields.update(values)
    return company("Subject", **fields)


FOUR = [peer("A", 10), peer("B", 12), peer("C", 15), peer("D", 20)]
NA = entered(None, "test")


class Check(unittest.TestCase):
    def value(self, figure, expected, places=9):
        self.assertEqual(figure["status"], "ok", figure)
        self.assertAlmostEqual(figure["value"], expected, places)

    def missing(self, figure, status, reason):
        self.assertEqual((figure["status"], figure["value"], figure["na_reason"]), (status, None, reason), figure)


class Multiples(Check):
    def test_normal(self):
        # options 20 x (10 - 5) / 10 = 10, + RSUs 5 -> 115 shares; cap 1150; EV 1150 + 300 = 1450
        out = multiples(company(), at(10))
        self.value(out["share_count"], 115)
        self.value(out["market_cap"], 1150)
        self.value(out["enterprise_value"], 1450)
        self.value(out["ev_revenue"], 2.9)
        self.value(out["ev_ebitda"], 14.5)
        self.value(out["pe"], 25)  # 1150 / 46
        self.assertEqual(out["ev_ebitda"]["flags"], [])
        self.assertEqual(out["ebitda_basis"], "calculated")

    def test_out_of_the_money_options_add_nothing(self):
        self.value(multiples(company(option_exercise_price=15), at(10))["share_count"], 105)

    def test_each_missing_ev_part_is_na_and_named_but_pe_stands(self):
        for part in ("net_debt", "preferred_equity", "noncontrolling_interest", "finance_lease_liabilities"):
            out = multiples(company(**{part: NA}), at(10))
            for key in ("enterprise_value", "ev_revenue", "ev_ebitda"):
                self.missing(out[key], "NA", "missing_input")
                self.assertIn(part, out[key]["na_detail"])
            self.value(out["pe"], 25)

    def test_missing_shares(self):
        out = multiples(company(shares_outstanding=NA), at(10))
        for key in ("market_cap", "enterprise_value", "pe", "ev_ebitda"):
            self.missing(out[key], "NA", "missing_input")

    def test_price(self):
        self.missing(multiples(company(), None)["market_cap"], "NA", "no_price")
        self.missing(multiples(company(), at(0))["market_cap"], "NA", "no_price")
        self.missing(multiples(company(), price(10, "2026-12-22", ""))["market_cap"], "NA", "no_price")
        self.missing(multiples(company(), at(10, currency="EUR"))["market_cap"], "NA", "currency_mismatch")

    def test_no_dilution_disclosed_is_flagged(self):
        out = multiples(company(options_outstanding=NA, option_exercise_price=NA, rsus_outstanding=NA), at(10))
        self.value(out["share_count"], 100)
        self.assertIn("dilution_missing", out["pe"]["flags"])
        partly = multiples(company(rsus_outstanding=NA), at(10))
        self.value(partly["share_count"], 110)
        self.assertIn("dilution_missing", partly["share_count"]["flags"])
        self.assertTrue(any("rsus_outstanding" in line for line in partly["share_count"]["review"]))

    def test_options_without_an_exercise_price_are_na(self):
        self.missing(multiples(company(option_exercise_price=NA), at(10))["market_cap"], "NA", "missing_input")

    def test_leases_already_in_debt_are_not_added_twice(self):
        inside = entered(50, "test")
        inside["flags"] = ["already_in_total_debt"]
        out = multiples(company(finance_lease_liabilities=inside), at(10))
        self.value(out["enterprise_value"], 1400)
        debt = entered(200, "test")
        debt["flags"] = ["includes_finance_leases"]
        out = multiples(company(net_debt=debt, finance_lease_liabilities=NA), at(10))
        self.value(out["enterprise_value"], 1400)
        maybe = entered(50, "test")
        maybe["flags"] = ["may_be_in_total_debt"]
        out = multiples(company(finance_lease_liabilities=maybe), at(10))
        self.value(out["enterprise_value"], 1450)
        self.assertIn("may_be_in_total_debt", out["ev_ebitda"]["flags"])

    def test_an_unreported_preferred_stock_flag_reaches_the_multiple(self):
        none = entered(0, "test")
        none["flags"] = ["ev_item_not_reported"]
        out = multiples(company(preferred_equity=none), at(10))
        self.value(out["enterprise_value"], 1420)  # 1450 - 30
        self.assertIn("ev_item_not_reported", out["ev_ebitda"]["flags"])

    def test_zero_and_negative_denominators_are_nm(self):
        out = multiples(company(ebitda=0, revenue=0, net_income=-4), at(10))
        self.missing(out["ev_ebitda"], "NM", "zero_denominator")
        self.missing(out["ev_revenue"], "NM", "zero_denominator")
        self.missing(out["pe"], "NM", "negative_denominator")

    def test_negative_enterprise_value_is_nm(self):
        # 1150 - 2000 + 30 + 20 + 50 = -750
        out = multiples(company(net_debt=-2000), at(10))
        self.value(out["enterprise_value"], -750)
        self.missing(out["ev_ebitda"], "NM", "negative_numerator")
        self.missing(out["ev_revenue"], "NM", "negative_numerator")
        self.value(out["pe"], 25)

    def test_missing_comes_before_negative(self):
        out = multiples(company(preferred_equity=NA, ebitda=-5), at(10))
        self.missing(out["ev_ebitda"], "NA", "missing_input")

    def test_near_zero_is_below_two_percent_of_revenue(self):
        low = multiples(company(ebitda=9, net_income=9), at(10))  # 1.8% of 500
        self.assertIn("near_zero_denominator", low["ev_ebitda"]["flags"])
        self.assertIn("near_zero_denominator", low["pe"]["flags"])
        self.assertNotIn("near_zero_denominator", low["ev_revenue"]["flags"])
        self.assertNotIn("near_zero_denominator", multiples(company(ebitda=10), at(10))["ev_ebitda"]["flags"])
        self.assertIn("near_zero_not_checked", multiples(company(revenue=NA), at(10))["ev_ebitda"]["flags"])

    def test_under_one_percent_of_revenue_is_nm(self):
        thin = multiples(company(ebitda=4.9, net_income=4.9), at(10))  # 0.98% of 500
        for metric in ("ev_ebitda", "pe"):
            self.missing(thin[metric], "NM", "denominator_under_1pct")
            self.assertNotIn("near_zero_denominator", thin[metric]["flags"])
        self.assertIsNotNone(thin["ev_revenue"]["value"])
        self.assertIsNotNone(multiples(company(ebitda=5), at(10))["ev_ebitda"]["value"])  # exactly 1% is shown
        self.assertIsNotNone(multiples(company(revenue=NA, ebitda=0.1), at(10))["ev_ebitda"]["value"])  # untested, flagged

    def test_a_thin_multiple_is_left_out_of_the_averages(self):
        thin = {**FOUR[0], "name": "Thin", "ebitda": entered(0.1, "made up")}
        out = valuation([*FOUR, thin], subject(), "ev_ebitda")
        self.assertEqual((out["n_used"], out["n_total"]), (4, 5))

    def test_adjusted_ebitda_is_a_labelled_fallback(self):
        out = multiples(company(ebitda=NA, adjusted_ebitda=116), at(10))
        self.value(out["ev_ebitda"], 12.5)  # 1450 / 116
        self.assertEqual(out["ebitda_basis"], "company_adjusted")
        self.missing(multiples(company(ebitda=NA), at(10))["ev_ebitda"], "NA", "missing_input")

    def test_a_value_without_a_source_is_not_used(self):
        self.missing(multiples(company(net_debt=entered(200, "")), at(10))["enterprise_value"], "NA", "missing_input")

    def test_every_input_has_a_source(self):
        names, leaves = set(), []

        def walk(f):
            for i in f["inputs"]:
                names.add(i["name"])
                walk(i["from"]) if "from" in i else leaves.append(i)

        walk(multiples(company(), at(10))["ev_ebitda"])
        self.assertTrue(leaves and all(i["citation"] for i in leaves))
        self.assertLessEqual({"price", "shares_outstanding", "net_debt", "ebitda"}, names)


class Averages(Check):
    # multiples 10, 12, 15, 20
    # harmonic 4 / (6+5+4+3)/60 = 4 / 0.3 = 13.333..; median 13.5; mean 14.25
    # q1 = 10 + 0.75 x 2 = 11.5; q3 = 15 + 0.25 x 5 = 16.25

    def test_averages_and_quartiles(self):
        out = valuation(FOUR, subject(), "ev_ebitda")
        self.value(out["harmonic_mean"], 40 / 3)
        self.value(out["median"], 13.5)
        self.value(out["mean"], 14.25)
        self.value(out["q1"], 11.5)
        self.value(out["q3"], 16.25)
        self.assertEqual((out["n_used"], out["n_total"], out["average_method"]), (4, 4, "harmonic"))

    def test_implied_value(self):
        # EV 13.333.. x 60 = 800; equity 800 - 120 = 680; / 20 = 34
        # range (11.5 x 60 - 120) / 20 = 28.5 and (16.25 x 60 - 120) / 20 = 42.75
        # leave one out: without 10 -> 3 / (5+4+3)/60 = 15 -> 39; without 20 -> 3 / (6+5+4)/60 = 12 -> 30
        out = valuation(FOUR, subject(), "ev_ebitda")
        self.value(out["implied_enterprise_value"], 800)
        self.value(out["implied_equity_value"], 680)
        self.value(out["implied_value_per_share"], 34)
        self.value(out["range_low"], 28.5)
        self.value(out["range_high"], 42.75)
        self.value(out["sensitivity_low"], 30)
        self.value(out["sensitivity_high"], 39)

    def test_chosen_average(self):
        self.value(valuation(FOUR, subject(), "ev_ebitda", "median")["implied_value_per_share"], 34.5)  # (810-120)/20
        self.value(valuation(FOUR, subject(), "ev_ebitda", "mean")["implied_value_per_share"], 36.75)  # (855-120)/20
        with self.assertRaises(ValueError):
            valuation(FOUR, subject(), "ev_ebitda", "mode")

    def test_pe_goes_through_equity(self):
        # P/E 20, 24, 30, 40: harmonic 26.666..; equity x 30 = 800; per share 40; EV 800 + 120 = 920
        out = valuation(FOUR, subject(), "pe")
        self.value(out["harmonic_mean"], 80 / 3)
        self.value(out["implied_equity_value"], 800)
        self.value(out["implied_value_per_share"], 40)
        self.value(out["implied_enterprise_value"], 920)

    def test_ev_revenue(self):
        # EV / 1000: 1, 1.2, 1.5, 2 -> harmonic 1.333..; EV 533.33..; equity 413.33..; per share 20.666..
        self.value(valuation(FOUR, subject(), "ev_revenue")["implied_value_per_share"], 62 / 3)

    def test_na_nm_and_excluded_peers(self):
        excluded = dict(peer("X", 100), included=False)
        out = valuation(FOUR + [peer("N", 10, ebitda=-1), peer("M", 10, net_debt=NA), excluded], subject(), "ev_ebitda")
        self.assertEqual((out["n_used"], out["n_total"]), (4, 6))
        self.value(out["harmonic_mean"], 40 / 3)
        reasons = {r["name"]: r["multiple"]["na_reason"] for r in out["rows"]}
        self.assertEqual((reasons["N"], reasons["M"]), ("negative_denominator", "missing_input"))
        self.assertNotIn("X", reasons)

    def test_under_three_peers_give_no_average_or_implied_value(self):
        for method in ("harmonic", "median", "mean"):
            out = valuation(FOUR[:2], subject(), "ev_ebitda", method)
            for key in ("harmonic_mean", "median", "mean", "implied_enterprise_value", "implied_equity_value",
                        "implied_value_per_share", "range_low", "sensitivity_high", "multiple_without_low"):
                self.missing(out[key], "NA", "too_few_values" )
            self.assertIn("2 usable, 3 needed", out["implied_value_per_share"]["na_detail"])

    def test_three_peers_have_an_average_but_no_range_or_sensitivity(self):
        # leaving one of three out would average two
        out = valuation(FOUR[:3], subject(), "ev_ebitda")
        self.value(out["harmonic_mean"], 12)  # 3 / (1/10 + 1/12 + 1/15)
        for key in ("range_low", "sensitivity_low", "multiple_without_low"):
            self.missing(out[key], "NA", "too_few_values")
        self.assertIn("3 usable, 4 needed", out["sensitivity_low"]["na_detail"])

    def test_no_usable_peer(self):
        out = valuation([peer("N", 10, ebitda=-1)], subject(), "ev_ebitda")
        self.assertEqual((out["n_used"], out["n_total"]), (0, 1))
        for key in ("harmonic_mean", "median", "mean", "implied_enterprise_value", "implied_value_per_share"):
            self.missing(out[key], "NA", "too_few_values")

    def test_missing_subject_inputs_say_which_steps_fail(self):
        out = valuation(FOUR, subject(finance_lease_liabilities=NA), "ev_ebitda")
        self.value(out["implied_enterprise_value"], 800)
        self.missing(out["implied_equity_value"], "NA", "missing_input")
        self.assertIn("finance_lease_liabilities", out["implied_value_per_share"]["na_detail"])
        out = valuation(FOUR, subject(shares_outstanding=NA), "ev_ebitda")
        self.value(out["implied_equity_value"], 680)
        self.missing(out["implied_value_per_share"], "NA", "missing_input")
        out = valuation(FOUR, subject(ebitda=NA), "ev_ebitda")
        self.value(out["harmonic_mean"], 40 / 3)
        self.missing(out["implied_enterprise_value"], "NA", "missing_input")
        out = valuation(FOUR, subject(net_debt=NA), "pe")
        self.value(out["implied_value_per_share"], 40)
        self.missing(out["implied_enterprise_value"], "NA", "missing_input")

    def test_loss_making_subject_is_nm(self):
        out = valuation(FOUR, subject(ebitda=-5), "ev_ebitda")
        self.missing(out["implied_enterprise_value"], "NM", "negative_denominator")
        self.missing(out["implied_value_per_share"], "NM", "negative_denominator")

    def test_near_zero_subject_is_flagged(self):
        out = valuation(FOUR, subject(ebitda=4), "ev_ebitda")  # 1% of 400
        self.assertIn("near_zero_denominator", out["implied_value_per_share"]["flags"])

    def test_negative_equity_is_kept_and_flagged(self):
        # bridge 1020; 800 - 1020 = -220; / 20 = -11
        out = valuation(FOUR, subject(net_debt=1000), "ev_ebitda")
        self.value(out["implied_value_per_share"], -11)
        self.assertIn("negative_equity", out["implied_equity_value"]["flags"])

    def test_mixed_ebitda_definitions(self):
        self.assertNotIn("mixed_ebitda_basis", valuation(FOUR, subject(), "ev_ebitda")["flags"])
        adjusted = peer("E", 10, ebitda=NA, adjusted_ebitda=100)
        self.assertIn("mixed_ebitda_basis", valuation(FOUR + [adjusted], subject(), "ev_ebitda")["flags"])
        self.assertIn("mixed_ebitda_basis",
                      valuation(FOUR, subject(ebitda=NA, adjusted_ebitda=60), "ev_ebitda")["flags"])
        self.assertNotIn("mixed_ebitda_basis", valuation(FOUR + [adjusted], subject(), "pe")["flags"])

    def test_needs_review_counts(self):
        count = lambda metric, peers=FOUR: valuation(peers, subject(), metric)["needs_review"]
        self.assertEqual(count("ev_ebitda"), {"ebitda": 5, "net_debt": 5, "share_count": 0})  # four peers and the subject
        self.assertEqual(count("ev_revenue"), {"ebitda": 0, "net_debt": 5, "share_count": 0})
        self.assertEqual(count("pe"), {"ebitda": 0, "net_debt": 1, "share_count": 0})  # only the subject's, for implied EV
        checked = peer("A", 10)
        checked["ebitda"]["review_status"] = "verified"  # set by a person, never by code
        self.assertEqual(count("ev_ebitda", [checked] + FOUR[1:]), {"ebitda": 4, "net_debt": 5, "share_count": 0})

    def test_every_input_says_its_unit(self):
        units = {"price": "USD/shares", "shares_outstanding": "shares",
                 "dilutive_shares": "shares", "share_count": "shares", "multiple": "ratio", "options_outstanding": "shares",
                 "rsus_outstanding": "shares", "option_exercise_price": "USD/shares"}

        def walk(f):
            for i in f["inputs"]:
                if "from" in i:
                    peer_multiple = i["name"] in "ABCD"  # the averages' inputs are named after the peers
                    self.assertEqual(i["unit"], "ratio" if peer_multiple else units.get(i["name"], "USD/shares" if i["name"].startswith("value per share without") else "currency"), i["name"])
                    self.assertEqual(i["currency"] is None, i["unit"] in ("shares", "ratio"), i["name"])
                    walk(i["from"])

        for metric in ("ev_ebitda", "pe"):
            out = valuation(FOUR, subject(), metric)
            for key in ("implied_value_per_share", "range_low", "sensitivity_high", "implied_enterprise_value"):
                walk(out[key])
        walk(multiples(company(), at(10))["ev_ebitda"])

    def test_average_outside_the_range_is_flagged(self):
        peers = [peer(n, 10) for n in "ABCD"] + [peer("E", 100)]  # q1 = q3 = 10, mean 28
        self.assertIn("average_outside_range", valuation(peers, subject(), "ev_ebitda", "mean")["flags"])
        self.assertNotIn("average_outside_range", valuation(FOUR, subject(), "ev_ebitda")["flags"])


def sample():
    """The demo's subject and peers, read from src/sampleData.ts so that a change there is seen here."""
    text = (SRC / "sampleData.ts").read_text()

    def fields(block):
        out = {k: float(v) for k, v in re.findall(r"\b(price|shares|debt|cash|revenue|netIncome): (\d+)", block)}
        income, da = re.search(r"\.\.\.ebitda\((\d+), (\d+)\)", block).groups()
        out["ebitda"] = float(income) + float(da)
        return out

    block = text[text.index("export const subject"):text.index("const fy")]
    peers_block = text[text.index("export const peers"):text.index("export const deals")]
    return fields(block), [(name, fields(b)) for name, b in re.findall(r"\{ name: '([^']+)',(.*?)why:", peers_block, re.S)]


def demo_company(name, f):
    """The demo has no preferred stock, minority interests, finance leases or dilution: said, not assumed."""
    out = company(name, revenue=f["revenue"], ebitda=f["ebitda"], net_income=f["netIncome"],
                  net_debt=f["debt"] - f["cash"], preferred_equity=0, noncontrolling_interest=0,
                  finance_lease_liabilities=0, shares_outstanding=f["shares"], dilutive_shares=0)
    if "price" in f:
        out["price"] = at(f["price"])
    return out


# From src/valuation.ts: metric, average: multiple, q1, q3, EV, equity, per share, range, sensitivity
DEMO = {
    ("ev_ebitda", "harmonic"): (12.733397261826504, 10.636484460196293, 14.211764705882352, 993.2049864224673, 928.2049864224673, 37.12819945689869, 30.585831515812433, 41.74070588235294, 34.089749831286426, 38.830783838130635),
    ("ev_ebitda", "median"): (12.538569424964937, 10.636484460196293, 14.211764705882352, 978.008415147265, 913.008415147265, 36.520336605890606, 30.585831515812433, 41.74070588235294, 35.38260869565217, 37.65806451612903),
    ("ev_ebitda", "mean"): (15.855652567970438, 10.636484460196293, 14.211764705882352, 1236.7409003016942, 1171.7409003016942, 46.869636012067765, 30.585831515812433, 41.74070588235294, 35.03292890229752, 49.14383799320661),
    ("ev_revenue", "harmonic"): (2.63094379568461, 2.226275045537341, 3.243624300228074, 894.5208905327675, 829.5208905327675, 33.1808356213107, 27.677340619307834, 41.51329048310181, 32.181628221122644, 34.78520411576834),
    ("ev_revenue", "median"): (2.913043478260869, 2.226275045537341, 3.243624300228074, 990.4347826086955, 925.4347826086955, 37.01739130434782, 27.677340619307834, 41.51329048310181, 35.48, 38.55478260869565),
    ("ev_revenue", "mean"): (2.759163361977589, 2.226275045537341, 3.243624300228074, 938.1155430723802, 873.1155430723802, 34.92462172289521, 27.677340619307834, 41.51329048310181, 33.73201696809145, 36.226068477875316),
    ("pe", "harmonic"): (21.214951738545075, 17.275862068965516, 24.572230014025244, 934.813021280348, 869.813021280348, 34.79252085121392, 28.332413793103445, 40.29845722300141, 31.734041363591015, 36.52941090639723),
    ("pe", "median"): (20.23989898989899, 17.275862068965516, 24.572230014025244, 894.8358585858585, 829.8358585858585, 33.19343434343434, 28.332413793103445, 40.29845722300141, 31.309090909090905, 35.077777777777776),
    ("pe", "mean"): (34.08117008889651, 17.275862068965516, 24.572230014025244, 1462.327973644757, 1397.327973644757, 55.893118945790285, 28.332413793103445, 40.29845722300141, 32.94790993976698, 59.39616390802095),
}
AVERAGE_KEY = {"harmonic": "harmonic_mean", "median": "median", "mean": "mean"}


class Demo(Check):
    def test_same_results_as_the_landing_page(self):
        mine, theirs = sample()
        self.assertEqual(len(theirs), 10)
        peers = [demo_company(name, f) for name, f in theirs]
        for (metric, average), expected in DEMO.items():
            out = valuation(peers, demo_company("Tamsin Gauge Co.", mine), metric, average)
            keys = (AVERAGE_KEY[average], "q1", "q3", "implied_enterprise_value", "implied_equity_value",
                    "implied_value_per_share", "range_low", "range_high", "sensitivity_low", "sensitivity_high")
            for key, value in zip(keys, expected):
                with self.subTest(metric=metric, average=average, key=key):
                    self.value(out[key], value)

    def test_headline_figures(self):
        mine, theirs = sample()
        out = valuation([demo_company(n, f) for n, f in theirs], demo_company("S", mine), "ev_ebitda")
        shown = [round(out[k]["value"], 2) for k in
                 ("implied_value_per_share", "range_low", "range_high", "sensitivity_low", "sensitivity_high")]
        self.assertEqual(shown, [37.13, 30.59, 41.74, 34.09, 38.83])


class SharesFromFilings(unittest.TestCase):
    """Cover-page share count and disclosed dilution, from the latest filing only."""

    K = ("10-K", "2025-02-20", "k", "2024-12-28")
    Q = ("10-Q", "2025-08-01", "q", "2025-06-28")

    def run_financials(self, dei=(), sheet=(), options=(), strike=(), rsus=()):
        keys = ("form", "filingDate", "accessionNumber", "reportDate")
        rows = (self.Q, self.K)
        filings = {**{k: [r[i] for r in rows] for i, k in enumerate(keys)}, "primaryDocument": ["x.htm"] * 2}
        units = lambda unit, found: {"units": {unit: [{"accn": a, "end": e, "val": v} for a, e, v in found]}}
        prefix = "ShareBasedCompensationArrangementByShareBasedPaymentAward"
        facts = {"entityName": "T", "facts": {
            "dei": {"EntityCommonStockSharesOutstanding": units("shares", dei)},
            "us-gaap": {"CommonStockSharesOutstanding": units("shares", sheet),
                        prefix + "OptionsOutstandingNumber": units("shares", options),
                        prefix + "OptionsOutstandingWeightedAverageExercisePrice": units("USD/shares", strike),
                        prefix + "EquityInstrumentsOtherThanOptionsNonvestedNumber": units("shares", rsus)}}}
        return financials(1, filings, facts, lambda f: document(), "company")

    def test_latest_cover_page(self):
        out = self.run_financials(dei=[("q", "2025-07-25", 900), ("k", "2025-02-10", 800)],
                                  options=[("q", "2025-06-28", 40)], strike=[("q", "2025-06-28", 7.5)],
                                  rsus=[("q", "2025-06-28", 12)])
        self.assertEqual([out[k]["value"] for k in ("shares_outstanding", "options_outstanding",
                                                    "option_exercise_price", "rsus_outstanding")], [900, 40, 7.5, 12])
        self.assertEqual(out["shares_outstanding"]["inputs"][0]["citation"]["accession_number"], "q")

    def test_an_older_filing_is_never_used_for_the_share_count(self):
        out = self.run_financials(dei=[("k", "2025-02-10", 800)])
        self.assertEqual((out["shares_outstanding"]["status"], out["shares_outstanding"]["na_reason"]), ("NA", "missing_input"))

    def test_two_counts_on_one_cover_page_are_ambiguous(self):
        out = self.run_financials(dei=[("q", "2025-07-25", 900), ("q", "2025-07-25", 100)])
        self.assertEqual(out["shares_outstanding"]["status"], "NA")

    def test_balance_sheet_count_is_a_flagged_fallback(self):
        out = self.run_financials(sheet=[("q", "2025-06-28", 700)])
        self.assertEqual(out["shares_outstanding"]["value"], 700)
        self.assertIn("shares_from_balance_sheet", out["shares_outstanding"]["flags"])

    def test_dilution_may_come_from_the_10k_and_says_so(self):
        out = self.run_financials(options=[("k", "2024-12-28", 30)], strike=[("k", "2024-12-28", 4)])
        self.assertEqual((out["options_outstanding"]["value"], out["option_exercise_price"]["value"]), (30, 4))
        self.assertIn("dilution_from_annual_report", out["options_outstanding"]["flags"])
        self.assertEqual(out["rsus_outstanding"]["status"], "NA")


BLOCK = ("The holders of our Class A and Class B common stock have identical liquidation and dividend rights "
         "but different voting rights.")
TOAST = ("Our Class A common stock and Class B common stock share proportionately, on a per share basis, in our net "
         "income (losses) and participate equally in the dividends on common stock, if declared.")
MARQETA = "As liquidation and dividend rights are identical for Class A common stock and Class B common stock, we allocate."
FLYWIRE = "The rights, including the liquidation and dividend rights, of the voting and non-voting common stock are identical."
AB = {"CommonClassA": 900, "CommonClassB": 100}


class ShareClasses(unittest.TestCase):
    """Cover-page counts per class, as Block, Toast, Marqeta and Flywire tag them. Sentences as their filings word them."""

    def run_on(self, classes, text):
        contexts = "".join(
            f'<xbrli:context id="c{i}"><xbrli:entity><xbrli:segment><xbrldi:explicitMember dimension="us-gaap:StatementClassOfStockAxis">'
            f'us-gaap:{member}Member</xbrldi:explicitMember></xbrli:segment></xbrli:entity><xbrli:period><xbrli:instant>2025-07-25'
            f'</xbrli:instant></xbrli:period></xbrli:context><ix:nonFraction name="dei:EntityCommonStockSharesOutstanding" '
            f'contextRef="c{i}" unitRef="s">{count:,}</ix:nonFraction>' for i, (member, count) in enumerate(classes.items()))
        html = f'<html><xbrli:unit id="s"><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unit>{contexts}<p>{text}</p></html>'
        k = ("10-K", "2025-02-20", "k", "2024-12-28")
        filings = {**{key: [v] for key, v in zip(("form", "filingDate", "accessionNumber", "reportDate"), k)}, "primaryDocument": ["x.htm"]}
        return financials(1, filings, {"facts": {}}, lambda f: html, "company")["shares_outstanding"]

    def test_classes_with_equal_rights_are_added_and_each_is_cited(self):
        for text in (BLOCK, TOAST, MARQETA):
            out = self.run_on(AB, text)
            self.assertEqual((out["value"], out["flags"]), (1000, ["share_classes_added"]), text)
            self.assertEqual([(i["name"], i["value"], i["citation"]["label"]) for i in out["inputs"]],
                             [("Class A shares", 900, "Class A"), ("Class B shares", 100, "Class B")])
        self.assertEqual(self.run_on({"VotingCommonStock": 900, "NonvotingCommonStock": 100}, FLYWIRE)["value"], 1000)

    def test_without_a_statement_of_equal_rights_it_stays_na_and_says_why(self):
        # a class with no economic rights, as in an Up-C: the sentence names A and C only
        up_c = "Class A and Class C common stock have identical economic rights. Class B common stock has no economic rights."
        for classes, text in ((AB, "Each share of Class B common stock has ten votes."), (AB, up_c),
                              ({**AB, "CommonClassV": 50}, BLOCK)):
            out = self.run_on(classes, text)
            self.assertEqual(out["status"], "NA", text)
            self.assertIn("identical", out["na_detail"])

    def test_an_empty_class_needs_no_statement(self):
        out = self.run_on({"CommonClassA": 900, "CommonClassB": 0}, "")
        self.assertEqual(out["value"], 900)


class Buyout(unittest.TestCase):
    """Filing lists as SEC gives them: BILL (merger proxy), Agilysys (buying another company), a stock buyer."""

    @staticmethod
    def found(*filings):
        keys = ("form", "filingDate", "accessionNumber", "reportDate", "primaryDocument", "items")
        recent = {key: [row[i] for row in [(f, d, "a", "", "x.htm", items) for f, d, items in filings]] for i, key in enumerate(keys)}
        out = possible_buyout(recent, "2026-12-28")
        return out and (out["form"], out["filingDate"])

    def test_a_merger_proxy_or_tender_reply_flags_the_target(self):
        bill = (("DEFA14A", "2026-11-20", ""), ("8-K", "2026-11-20", "1.01,8.01,9.01"), ("PREM14A", "2026-12-18", ""))
        self.assertEqual(self.found(*bill), ("PREM14A", "2026-12-18"))
        self.assertEqual(self.found(*bill[:2]), ("8-K", "2026-11-20"))  # announced, proxy not yet filed
        self.assertEqual(self.found(("SC 14D9", "2026-06-01", "")), ("SC 14D9", "2026-06-01"))

    def test_ordinary_filings_and_a_buyer_are_not_flagged(self):
        self.assertIsNone(self.found(("8-K", "2026-12-11", "7.01,9.01"), ("DEFA14A", "2026-07-16", "")))  # Agilysys
        self.assertIsNone(self.found(("8-K", "2026-07-13", "1.01,2.03"), ("DEFA14A", "2026-04-30", "")))
        self.assertIsNone(self.found(("DEFM14A", "2026-06-01", ""), ("S-4", "2026-05-01", "")))  # its holders vote to buy
        self.assertIsNone(self.found(("DEFM14A", "2025-06-01", "")))  # over a year ago


class Screen(Check):
    """What the Valuation screen adds. FOUR and subject() as in Averages."""

    def test_an_old_price_is_flagged_through_to_the_multiples(self):
        old = price(10, "2026-11-25", "n", as_of="2026-12-26")  # 31 days
        self.assertIn("old_price", old["flags"])
        self.assertNotIn("old_price", price(10, "2026-11-26", "n", as_of="2026-12-26")["flags"])  # 30 days
        self.assertIn("old_price", multiples(company(), old)["ev_ebitda"]["flags"])

    def test_range_gives_enterprise_and_equity_value_too(self):
        # q1 11.5 x 60 = 690, less 120 = 570; q3 16.25 x 60 = 975, less 120 = 855
        out = valuation(FOUR, subject(), "ev_ebitda")
        self.value(out["range_low_enterprise_value"], 690)
        self.value(out["range_low_equity_value"], 570)
        self.value(out["range_high_enterprise_value"], 975)
        self.value(out["range_high_equity_value"], 855)

    def test_pe_range_adds_the_bridge_for_enterprise_value(self):
        # P/E 20, 24, 30, 40; q1 = 23; 23 x 30 = 690 equity, + 120 = 810
        out = valuation(FOUR, subject(), "pe")
        self.value(out["range_low_equity_value"], 690)
        self.value(out["range_low_enterprise_value"], 810)

    def test_leave_one_out_on_the_multiple_needs_no_subject(self):
        # without 10: 15; without 20: 12
        out = valuation(FOUR, {"name": "S"}, "ev_ebitda")
        self.value(out["multiple_without_low"], 12)
        self.value(out["multiple_without_high"], 15)
        self.missing(out["implied_value_per_share"], "NA", "missing_input")

    def test_a_missing_price_leaves_the_peer_out_with_its_reason(self):
        unpriced = {**FOUR[0], "price": price(None, None, None)}
        out = valuation([unpriced, *FOUR[1:]], subject(), "ev_ebitda")
        self.assertEqual((out["n_used"], out["n_total"]), (3, 4))
        self.assertEqual(out["rows"][0]["multiple"]["na_reason"], "no_price")


if __name__ == "__main__":
    unittest.main()
