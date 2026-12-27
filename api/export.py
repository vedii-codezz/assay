"""The Excel workbook for a saved Valuation (docs/API.md, GET /screens/{screen_id}/export.xlsx).

Inputs are the filed or typed values (blue); every multiple, average and implied value is a live formula over
them (black), following calc.py: NA before NM, blank helpers for peers left out. The Sources sheet cites each input.
All text is written as text, never as a formula.
"""
import io
import math
from datetime import date

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from .calc import NOT_MEANINGFUL_SHARE, MIN_FOR_AVERAGE, MIN_FOR_RANGE, MIN_FOR_SENSITIVITY

INPUT, FORMULA, BOLD = Font(color="0000FF"), Font(color="000000"), Font(bold=True)
FORMATS = {"currency": "#,##0", "shares": "#,##0", "USD/shares": "#,##0.00", "ev_revenue": '0.00"x"', "ev_ebitda": '0.0"x"',
           "pe": '0.0"x"', "ratio": '0.00"x"'}
METRICS = {"ev_revenue": "EV/Revenue", "ev_ebitda": "EV/EBITDA", "pe": "P/E"}
DRIVERS = {"ev_revenue": "revenue", "ev_ebitda": "EBITDA", "pe": "net income"}
FLAG_WORDS = {"stretches_range": "stretches the range: thin EBITDA"}  # as src/app/figures.tsx
METHODS = {"harmonic": "Harmonic mean", "median": "Median", "mean": "Mean"}


def text(cell, value):
    """Text from a filing, a company or a person: typed as a string, so “=…” can never run."""
    cell.value = ILLEGAL_CHARACTERS_RE.sub("", str(value))[:32000]
    cell.data_type = "s"
    return cell


def formula(cell, expression, unit=None):
    cell.value, cell.font = "=" + expression, FORMULA
    if unit:
        cell.number_format = FORMATS[unit]
    return cell


def number(cell, value, unit=None):
    cell.value, cell.font = value, INPUT
    if unit:
        cell.number_format = FORMATS[unit]
    return cell


def link(cell, url, label="open the filing"):
    text(cell, label if url.startswith("https://") else url)
    if url.startswith("https://"):
        cell.hyperlink, cell.style = url, "Hyperlink"


def heading(sheet, row, titles):
    for n, title in enumerate(titles, 1):
        text(sheet.cell(row, n), title).font = BOLD


def widths(sheet, *sizes):
    for n, size in enumerate(sizes, 1):
        sheet.column_dimensions[get_column_letter(n)].width = size


def guard(cells, calculate):
    """calculate if every cell holds a number; else calc.combine's order: NM only when nothing is NA or empty."""
    every = ",".join(f"ISNUMBER({c})" for c in cells)
    usable = ",".join(f'OR(ISNUMBER({c}),{c}="NM")' for c in cells)
    return f'IF(AND({every}),{calculate},IF(AND({usable}),"NM","NA"))'


def ratio(top, bottom, revenue=None):
    """calc.ratio: NA if either is missing, then NM for a zero, negative or thin denominator, or numerator."""
    nm = f"{bottom}<=0,{top}<=0"
    if revenue:  # IF, not AND: Excel would compare a text "NA"
        nm += f",IF(ISNUMBER({revenue}),{bottom}<{NOT_MEANINGFUL_SHARE}*{revenue},FALSE)"
    return guard([top, bottom], f'IF(OR({nm}),"NM",{top}/{bottom})')


def statistic(method, cells, needed=1):
    function = {"harmonic": "HARMEAN({})", "median": "MEDIAN({})", "mean": "AVERAGE({})",
                "q1": "QUARTILE({},1)", "q3": "QUARTILE({},3)"}[method].format(cells)
    return f'IF(COUNT({cells})<{needed},"NA",{function})'


def reasons(*named):
    return "; ".join(f"{name} {f['status']}: {f['na_detail']}" for name, f in named if f["value"] is None)


class Sources:
    """One row per reported or typed value; calculations refer to its Value cell."""

    def __init__(self, sheet):
        self.sheet, self.seen = sheet, {}
        heading(sheet, 1, ["Company", "Input", "Value", "Unit", "Period", "Filing", "Tag or line", "Accession number",
                           "Filing link", "Entered note"])
        widths(sheet, 30, 46, 18, 11, 26, 24, 44, 22, 18, 40)

    def add(self, company, item, cell=None):
        c = item.get("citation") or {}
        key = (company, item["name"], item["value"], item["unit"], c.get("note"), c.get("accession_number"),
               c.get("xbrl_tag"), c.get("period_end"), cell)
        if key in self.seen:
            return self.seen[key]
        row = self.sheet.max_row + 1
        put = lambda column, value: text(self.sheet.cell(row, column), value)
        put(1, company)
        put(2, item["name"].replace("_", " "))
        value = self.sheet.cell(row, 3)
        if item["unit"] == "text":  # a buyer or a date: never a formula
            text(value, item["value"])
        elif cell:  # typed on another sheet, where it can be changed
            formula(value, cell, item["unit"] if item["unit"] in FORMATS else None)
        else:
            number(value, item["value"], item["unit"] if item["unit"] in FORMATS else None)
        put(4, item["unit"])
        if c.get("source_type") == "user_input":
            put(5, f"price date {c['price_date']}" if c.get("price_date") else "date not stored")
            put(6, "entered by you")
            put(10, c.get("note") or "")
        elif c:
            end = c.get("period_end")
            put(5, f"{c['period_start']} to {end}" if c.get("period_start") else f"at {end}" if end else
                f"the filing’s period ends {c['filing_period_end']}" if c.get("filing_period_end") else "source detail not available")
            put(6, f"{c.get('form')} filed {c.get('filed_date')}")
            put(7, " · ".join(x for x in (c.get("xbrl_tag"), c.get("label")) if x) or "source detail not available")
            put(8, c.get("accession_number") or "source detail not available")
            link(self.sheet.cell(row, 9), c.get("document_url") or "source detail not available")
        else:
            put(6, "source detail not available")
            put(7, item.get("why") or "source detail not available")
        self.seen[key] = f"Sources!$C${row}"
        return self.seen[key]

    def expression(self, company, figure, name):
        """(Excel expression, its value) for a figure that does not depend on a price; None if it has no value.

        A figure turned NM for a negative denominator keeps its inputs, so its number is still written and
        the ratio finds NM for itself.
        """
        if figure["value"] is None and figure["status"] != "NM":
            return None
        if not figure["inputs"]:  # no line was filed, such as no debt: cite that rather than write a bare number
            if figure["value"] is None:
                return None
            why = figure["formula"] or ", ".join(figure["flags"]).replace("_", " ")
            return self.add(company, {"name": name, "value": figure["value"], "unit": "currency", "why": why}), figure["value"]
        parts = []
        for i in figure["inputs"]:
            if "from" in i:
                part = self.expression(company, i["from"], i["name"])
                if part is None:
                    return None
            else:
                # a typed figure's term is only called “entered”: name it after the figure it is
                part = (self.add(company, {**i, "name": name} if i["name"] == "entered" else i), i["value"])
            parts.append((i["name"], *part))
        how = figure["formula"] or ""
        if how.startswith("offer price ×"):  # treasury stock method, as api/deals.py
            got = {name: (ref, value) for name, ref, value in parts}
            price, p = got["offer price"]
            added, total = [got["shares outstanding"][0]], got["shares outstanding"][1]
            if "disclosed dilution" in got:
                added.append(got["disclosed dilution"][0])
                total += got["disclosed dilution"][1]
            if "options" in got:
                strike, k = got.get("average exercise price", (price, p))
                added.append(f"{got['options'][0]}*MAX(0,1-{strike}/{price})")
                total += got["options"][1] * max(0, 1 - k / p)
            out, value = f"{price}*({'+'.join(added)})", p * total
        else:  # every other filed figure is a sum, some lines taken away
            out, value = "", 0
            for name, ref, v in parts:
                minus = name.endswith(("prior YTD", "a year earlier")) or f"− {name}" in how
                out += ("-" if minus else "+" if out else "") + ref
                value += -v if minus else v
        expected = figure["value"]
        if expected is not None and not math.isclose(value, expected, rel_tol=1e-9, abs_tol=1e-6):
            raise ValueError(f"{company}: no Excel formula for {how!r} gives {expected}")
        return f"({out})", value


def cell_or_na(cell, got, unit):
    if got:
        formula(cell, got[0], unit)
    else:
        text(cell, "NA")


def share_formula(sources, company, shares, price_cell):
    """calc.share_count over cells, so a new price moves the treasury stock method."""
    parts = {i["name"]: i for i in shares["inputs"]}
    get = lambda name: parts.get(name) and sources.expression(company, parts[name]["from"], name)
    outstanding, typed, rsus = get("shares_outstanding"), get("dilutive_shares"), get("rsus_outstanding")
    if not outstanding:
        return None
    if typed:
        return f"{outstanding[0]}+{typed[0]}"
    out = outstanding[0] + (f"+{rsus[0]}" if rsus else "")
    if "options_outstanding" in parts:
        options, strike = get("options_outstanding"), get("option_exercise_price")
        if not options or not strike:
            return None
        return f'IF(ISNUMBER({price_cell}),{out}+{options[0]}*MAX({price_cell}-{strike[0]},0)/{price_cell},"NA")'
    return out


PEER_COLUMNS = ["Company", "Share price (USD)", "Price date", "In averages", "Share count", "Market cap", "Debt and other claims, net of cash",
                "Enterprise value", "Revenue", "EBITDA", "Net income to common", "EV/Revenue", "EV/EBITDA", "P/E",
                "EV/Revenue averaged", "EV/EBITDA averaged", "P/E averaged", "EBITDA basis", "Warnings", "Needs review",
                "NA and NM reasons when exported", "Possible buyout filing"]


def peers_sheet(sheet, sources, rows):
    heading(sheet, 1, PEER_COLUMNS)
    widths(sheet, 34, 16, 12, 12, 16, 18, 20, 18, 16, 16, 16, 12, 12, 12, 14, 14, 14, 16, 46, 26, 70, 40)
    sheet.freeze_panes = "B2"
    for n, r in enumerate(rows, 2):
        company = r["company"]["name"]
        text(sheet.cell(n, 1), company)
        price = sheet.cell(n, 2)
        if r["price"]:
            number(price, r["price"]["close"], "USD/shares")
            sources.add(company, {"name": "share price", "value": r["price"]["close"], "unit": "USD/shares",
                                  "citation": {"source_type": "user_input", **r["price"]}}, f"Peers!$B${n}")
        else:
            price.font = INPUT  # left empty: typing one here fills the row
        text(sheet.cell(n, 3), r["price"]["price_date"] if r["price"] else "")
        text(sheet.cell(n, 4), "yes" if r["in_average"] else "no").font = INPUT
        ev = r["enterprise_value"]
        cap, bridge = (ev["inputs"][0]["from"], ev["inputs"][1]["from"])
        shares = next(i["from"] for i in cap["inputs"] if i["name"] == "share_count")
        count = share_formula(sources, company, shares, f"B{n}")
        cell_or_na(sheet.cell(n, 5), count and (count,), "shares")
        formula(sheet.cell(n, 6), guard([f"B{n}", f"E{n}"], f"B{n}*E{n}"), "currency")
        cell_or_na(sheet.cell(n, 7), sources.expression(company, bridge, "ev_bridge"), "currency")
        formula(sheet.cell(n, 8), guard([f"F{n}", f"G{n}"], f"F{n}+G{n}"), "currency")
        for column, multiple in ((9, "ev_revenue"), (10, "ev_ebitda"), (11, "pe")):
            cell_or_na(sheet.cell(n, column), sources.expression(company, r[multiple]["inputs"][1]["from"], DRIVERS[multiple]), "currency")
        for column, multiple, top, bottom in ((12, "ev_revenue", "H", "I"), (13, "ev_ebitda", "H", "J"), (14, "pe", "F", "K")):
            formula(sheet.cell(n, column), ratio(f"{top}{n}", f"{bottom}{n}", None if multiple == "ev_revenue" else f"I{n}"), multiple)
            shown = get_column_letter(column)
            formula(sheet.cell(n, column + 3), f'IF(AND(LOWER(D{n})="yes",ISNUMBER({shown}{n})),{shown}{n},"")', multiple)
        text(sheet.cell(n, 18), (r["ebitda_basis"] or "NA").replace("_", " "))
        dated = [line for line in ev["review"] if line.startswith("finance leases are")]
        text(sheet.cell(n, 19), ", ".join([*(x.replace("_", " ") for x in r["flags"]), *dated]))
        text(sheet.cell(n, 20), f"needs review: {', '.join(r['needs_review'])}" if r["needs_review"] else "")
        why = [r["data_problem"]] if r["data_problem"] else []
        why.append(reasons(*((METRICS[m], r[m]) for m in METRICS), ("Enterprise value", ev)))
        text(sheet.cell(n, 21), "; ".join(x for x in why if x))
        if found := r.get("buyout"):
            link(sheet.cell(n, 22), found["document_url"], f"may be being acquired: {found['form']} filed {found['filed_date']}")


def valuation_sheet(sheet, sources, out):
    """Averages, the subject's figures, the implied value and leave-one-out. Returns the cells Summary shows."""
    metric, method, last = out["metric"], out["average_method"], len(out["rows"]) + 1
    widths(sheet, 40, 18, 18, 18, 18)
    cells, row = {}, 1
    text(sheet.cell(row, 1), "Averages over the peers").font = BOLD
    heading(sheet, 2, ["Statistic", *METRICS.values()])
    for row, (key, name) in enumerate((("harmonic", "Harmonic mean"), ("median", "Median"), ("mean", "Mean"),
                                       ("q1", "Quartile 1"), ("q3", "Quartile 3"), ("count", "Peers counted")), 3):
        text(sheet.cell(row, 1), name)
        for column, (m, helper) in enumerate(zip(METRICS, "OPQ"), 2):
            used = f"Peers!${helper}$2:${helper}${last}"
            formula(sheet.cell(row, column), f"COUNT({used})" if key == "count" else
                    statistic(key, used, MIN_FOR_RANGE if key in ("q1", "q3") else MIN_FOR_AVERAGE), None if key == "count" else m)
            cells[(key, m)] = f"Valuation!${get_column_letter(column)}${row}"

    subject, company = out["subject"], out["subject"]["name"]
    of_metric = "pe" == metric
    multiple_inputs = out["implied_equity_value" if of_metric else "implied_enterprise_value"]["inputs"]
    other = out["implied_enterprise_value" if of_metric else "implied_equity_value"]["inputs"]
    driver, owed = multiple_inputs[1]["from"], other[1]["from"]
    row = 11
    text(sheet.cell(row - 1, 1), f"{company}: figures used").font = BOLD
    text(sheet.cell(row, 1), "Share price (USD)")
    if subject["price"]:
        number(sheet.cell(row, 2), subject["price"]["close"], "USD/shares")
        sources.add(company, {"name": "share price", "value": subject["price"]["close"], "unit": "USD/shares",
                              "citation": {"source_type": "user_input", **subject["price"]}}, f"Valuation!$B${row}")
    else:
        sheet.cell(row, 2).font = INPUT
    count = share_formula(sources, company, subject["figures"]["share_count"], "B11")
    for row, name, got, unit in ((12, DRIVERS[metric], sources.expression(company, driver, DRIVERS[metric]), "currency"),
                                 (13, "Debt and other claims, net of cash", sources.expression(company, owed, "ev_bridge"), "currency"),
                                 (14, "Share count", count and (count,), "shares")):
        text(sheet.cell(row, 1), name)
        cell_or_na(sheet.cell(row, 2), got, unit)
    text(sheet.cell(15, 1), "NA and NM reasons when exported")
    text(sheet.cell(15, 2), reasons((DRIVERS[metric], driver), ("Debt and other claims", owed),
                                    ("Share count", subject["figures"]["share_count"])))

    def implied(at_row, multiple):
        """Writes multiple, enterprise value, equity value and value per share across one row."""
        formula(sheet.cell(at_row, 2), multiple, metric)
        value = guard([f"B{at_row}", "$B$12"], f'IF($B$12>0,B{at_row}*$B$12,"NM")')
        if of_metric:
            formula(sheet.cell(at_row, 4), value, "currency")
            formula(sheet.cell(at_row, 3), guard([f"D{at_row}", "$B$13"], f"D{at_row}+$B$13"), "currency")
        else:
            formula(sheet.cell(at_row, 3), value, "currency")
            formula(sheet.cell(at_row, 4), guard([f"C{at_row}", "$B$13"], f"C{at_row}-$B$13"), "currency")
        formula(sheet.cell(at_row, 5), guard([f"D{at_row}", "$B$14"], f'IF($B$14>0,D{at_row}/$B$14,"NM")'), "USD/shares")

    text(sheet.cell(17, 1), f"Implied value at {METRICS[metric]}").font = BOLD
    heading(sheet, 18, ["At", "Multiple", "Enterprise value", "Equity value", "Value per share"])
    for row, name, key in ((19, "Low (Q1)", "q1"), (20, METHODS[method], method), (21, "High (Q3)", "q3")):
        text(sheet.cell(row, 1), name)
        implied(row, cells[(key, metric)])
        cells[name] = row

    # leave one out: a matrix of the averaged multiples with one peer blanked in each row
    helper = "OPQ"[list(METRICS).index(metric)]
    text(sheet.cell(23, 1), "Sensitivity: leaving one peer out").font = BOLD
    heading(sheet, 24, ["Left out", "Multiple", "Enterprise value", "Equity value", "Value per share"])
    peers = len(out["rows"])
    for n, r in enumerate(out["rows"]):
        row, source = 25 + n, f"Peers!${helper}${n + 2}"
        text(sheet.cell(row, 1), r["company"]["name"])
        for other_row in range(peers):
            formula(sheet.cell(row, 8 + other_row), '""' if other_row == n else f"Peers!${helper}${other_row + 2}", metric)
        rest = f"H{row}:{get_column_letter(7 + peers)}{row}"
        all_used = f"Peers!${helper}$2:${helper}${last}"
        implied(row, f'IF(AND(ISNUMBER({source}),COUNT({all_used})>={MIN_FOR_SENSITIVITY}),{statistic(method, rest, MIN_FOR_AVERAGE)},"")')
        for column in range(3, 6):
            cell = sheet.cell(row, column)
            cell.value = f'=IF(ISNUMBER(B{row}),{cell.value[1:]},"")'
    text(sheet.cell(24, 8), "Workings: the averaged multiples with the row’s peer blanked")
    ends = f"E25:E{24 + peers}"
    for row, name, function in ((26 + peers, "Sensitivity low (value per share)", "MIN"),
                                (27 + peers, "Sensitivity high (value per share)", "MAX")):
        text(sheet.cell(row, 1), name)
        # as calc.valuation: one peer whose leaving out gives no value stops both ends
        formula(sheet.cell(row, 2), f'IF(COUNTIF({ends},"NA")>0,"NA",IF(COUNTIF({ends},"NM")>0,"NM",'
                                    f'IF(COUNT({ends})=0,"NA",{function}({ends}))))', "USD/shares")
        cells[name] = f"Valuation!$B${row}"
    return cells


def deals_sheet(sheet, sources, listing):
    heading(sheet, 1, ["Target", "Buyer", "Announced", "Enterprise value", "Equity value", "Revenue", "EBITDA", "Net income",
                       "EV/Revenue", "EV/EBITDA", "P/E", "Review", "Warnings", "NA and NM reasons", "Note", "Proxy",
                       "In averages", "Called off", "EV/Revenue averaged", "EV/EBITDA averaged", "P/E averaged"])
    widths(sheet, 32, 36, 12, 18, 18, 16, 16, 16, 12, 12, 12, 34, 34, 70, 60, 16, 12, 16, 16, 16, 14)
    sheet.freeze_panes = "B2"
    deals = listing["items"]
    for n, d in enumerate(deals, 2):
        name = d["target_name"]
        for column, value in ((1, name), (2, d["acquirer_name"]), (3, d["announced_date"])):
            text(sheet.cell(n, column), value)
        parts = {m: d[m]["inputs"] for m in METRICS}
        for column, label, figure in ((4, "enterprise value", d["enterprise_value"]), (5, "equity value", d["equity_value"]),
                                      (6, "revenue", parts["ev_revenue"][1]["from"]), (7, "EBITDA", parts["ev_ebitda"][1]["from"]),
                                      (8, "net income", parts["pe"][1]["from"])):
            cell_or_na(sheet.cell(n, column), sources.expression(name, figure, label), "currency")
        for column, multiple, top, bottom in ((9, "ev_revenue", "D", "F"), (10, "ev_ebitda", "D", "G"), (11, "pe", "E", "H")):
            formula(sheet.cell(n, column), ratio(f"{top}{n}", f"{bottom}{n}", None if multiple == "ev_revenue" else f"F{n}"), multiple)
        off = d["called_off"]
        text(sheet.cell(n, 12), f"needs review; called off {off['date']}" if off else "needs review")
        flags = sorted({x for m in METRICS for x in d[m]["flags"]})
        text(sheet.cell(n, 13), ", ".join(FLAG_WORDS.get(x, x.replace("_", " ")) for x in flags))
        text(sheet.cell(n, 14), reasons(("Enterprise value", d["enterprise_value"]), *((METRICS[m], d[m]) for m in METRICS)))
        text(sheet.cell(n, 15), d["note"] or "")
        link(sheet.cell(n, 16), d["proxy"]["document_url"])
        text(sheet.cell(n, 17), "no" if off else "yes").font = INPUT
        if off:
            link(sheet.cell(n, 18), off["document_url"], "8-K: called off")
            sources.add(name, {"name": f"called off: “{off['passage']}”", "value": off["date"], "unit": "text",
                               "citation": {**off["passage_filing"], "xbrl_tag": "passage quoted in Input"}})
        for column, (shown, multiple) in enumerate(zip("IJK", METRICS), 19):
            formula(sheet.cell(n, column), f'IF(AND(LOWER(Q{n})="yes",ISNUMBER({shown}{n})),{shown}{n},"")', multiple)
        for item, passage in (("announcement date", d["announcement_passage"]), ("buyer", d["buyer_passage"])):
            sources.add(name, {"name": f"{item}: “{passage}”", "value": d["announced_date"] if item != "buyer" else d["acquirer_name"],
                               "unit": "text", "citation": {**d["proxy"], "xbrl_tag": "passage quoted in Input"}})
    last = len(deals) + 1
    start = last + 2
    heading(sheet, start, ["Across these deals", "EV/Revenue", "EV/EBITDA", "P/E"])
    for row, (key, label) in enumerate((("median", "Median"), ("q1", "Quartile 1"), ("q3", "Quartile 3"),
                                        ("harmonic", "Harmonic mean"), ("count", "Deals counted")), start + 1):
        text(sheet.cell(row, 1), label)
        for column, (letter, metric) in enumerate(zip("STU", METRICS), 2):
            used = f"{letter}2:{letter}{last}"
            formula(sheet.cell(row, column), f"COUNT({used})" if key == "count" else
                    statistic(key, used, MIN_FOR_RANGE if key in ("q1", "q3") else 1), None if key == "count" else metric)


def summary_sheet(sheet, out, cells, deals):
    metric = out["metric"]
    widths(sheet, 40, 22, 22, 22)
    lines = [("Screen", out["screen"]["name"]), ("Subject", out["subject"]["name"]), ("Exported", date.today().isoformat()),
             ("Multiple", METRICS[metric]), ("Average", METHODS[out["average_method"]])]
    for row, (name, value) in enumerate(lines, 1):
        text(sheet.cell(row, 1), name).font = BOLD
        text(sheet.cell(row, 2), value)
    heading(sheet, 7, ["Implied value", "Low (Q1)", METHODS[out["average_method"]], "High (Q3)"])
    columns = [cells["Low (Q1)"], cells[METHODS[out["average_method"]]], cells["High (Q3)"]]
    for row, (name, letter, unit) in enumerate((("Multiple", "B", metric), ("Enterprise value", "C", "currency"),
                                                 ("Equity value", "D", "currency"), ("Value per share", "E", "USD/shares")), 8):
        text(sheet.cell(row, 1), name)
        for column, at in enumerate(columns, 2):
            formula(sheet.cell(row, column), f"Valuation!{letter}{at}", unit)
    for row, name in ((13, "Sensitivity low (value per share)"), (14, "Sensitivity high (value per share)")):
        text(sheet.cell(row, 1), name)
        formula(sheet.cell(row, 2), cells[name], "USD/shares")
    text(sheet.cell(15, 1), "Peers counted")
    formula(sheet.cell(15, 2), cells[("count", metric)])
    review = out["needs_review"]
    notes = [
        f"Needs review: {review['ebitda']} EBITDA, {review['net_debt']} net debt and {review['share_count']} share count figures behind this result.",
        f"Warnings on the result: {', '.join(out['flags']).replace('_', ' ') or 'none'}.",
        f"Precedent Deals: all {deals} researched deals are on their own sheet, each needs review. A called-off deal is listed but left out of their averages. They do not feed the value above.",
        "Blue cells are inputs; black cells are formulas. Change a share price on Peers or Valuation and the results follow.",
        "Warnings, review marks and reasons for NA are as they were when exported.",
    ]
    for row, note in enumerate(notes, 17):
        cell = text(sheet.cell(row, 1), note)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        sheet.row_dimensions[row].height = 32


def workbook(out, listing):
    """out: screen_valuation.build's result. listing: deals.listing's. Returns the .xlsx as bytes."""
    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    peers, valuation, deals, sourced = (book.create_sheet(n) for n in ("Peers", "Valuation", "Precedent Deals", "Sources"))
    sources = Sources(sourced)
    peers_sheet(peers, sources, out["rows"])
    cells = valuation_sheet(valuation, sources, out)
    deals_sheet(deals, sources, listing)
    summary_sheet(summary, out, cells, len(listing["items"]))
    for sheet in book:
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation, sheet.page_setup.fitToHeight = "landscape", 0
    out_ = io.BytesIO()
    book.save(out_)
    return out_.getvalue()
