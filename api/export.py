"""The Excel workbook for a saved Valuation (docs/API.md, GET /screens/{screen_id}/export.xlsx).

Inputs are the filed or typed values (blue); every multiple, average and implied value is a live formula over
them (black), following calc.py: NA before NM, blank helpers for peers left out. The Sources sheet cites each input.
All text is written as text, never as a formula.

Every formula also stores its result, so a preview or Protected View is not blank: the app's figure where it has one.
"""
import io
import math
import zipfile
from datetime import date
from xml.etree import ElementTree as ET

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .calc import NOT_MEANINGFUL_SHARE, MIN_FOR_AVERAGE, MIN_FOR_RANGE, MIN_FOR_SENSITIVITY, average, quantile
from .screen_valuation import IMPLIED
from .wording import by_colour, capital, company_warning, flag_line, reason, words

FONT, SIZE = "Arial", 10
INPUT, FORMULA, BOLD = (Font(name=FONT, size=SIZE, color="0000FF"), Font(name=FONT, size=SIZE, color="000000"),
                        Font(name=FONT, size=SIZE, bold=True))
HEADER, HEADER_FILL = Font(name=FONT, size=SIZE, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="262626")
KEY_FILL, RULE = PatternFill("solid", fgColor="FFE3A3"), Border(bottom=Side(style="medium", color="F5A623"))
MILLIONS = " ($ millions)"
AGAINST = '0.0%" above";0.0%" below";0.0%'
# dollar amounts show in millions by format alone: the cells hold full dollars
FORMATS = {"currency": "#,##0.0,,", "shares": "#,##0", "USD/shares": "#,##0.00", "ev_revenue": '0.00"x"', "ev_ebitda": '0.0"x"',
           "pe": '0.0"x"', "ratio": '0.00"x"'}
METRICS = {"ev_revenue": "EV/Revenue", "ev_ebitda": "EV/EBITDA", "pe": "P/E"}
DRIVERS = {"ev_revenue": "revenue", "ev_ebitda": "EBITDA", "pe": "net income"}
UNITS = {"currency": "$ millions", "USD/shares": "USD per share", "shares": "Shares", "text": "Text"}
METHODS = {"harmonic": "Harmonic mean", "median": "Median", "mean": "Mean"}


def text(cell, value):
    """Text from a filing, a company or a person: typed as a string, so “=…” can never run."""
    cell.value = ILLEGAL_CHARACTERS_RE.sub("", str(value))[:32000]
    cell.data_type = "s"
    return cell


def formula(cell, expression, value, unit=None):
    """A live formula, and the result to store beside it."""
    cell.value, cell.font = "=" + expression, FORMULA
    cell.parent.results[cell.coordinate] = value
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


def heading(sheet, row, titles, column=1):
    for n, title in enumerate(titles, column):
        cell = text(sheet.cell(row, n), title)
        cell.font, cell.fill, cell.border = HEADER, HEADER_FILL, RULE
        cell.alignment = Alignment(wrap_text=True, vertical="bottom")


def shown(figure):
    """What the app's figure reads in a cell: its number, else NA or NM."""
    return figure["value"] if figure["value"] is not None else figure["status"]


def is_number(value):
    return isinstance(value, (int, float))


def guarded(values, calculate):
    """guard()'s result, for the value stored with it."""
    if all(map(is_number, values)):
        return calculate()
    return "NM" if all(is_number(v) or v == "NM" for v in values) else "NA"


def stat_value(method, values, needed=1):
    """statistic()'s result, with calc.py's own maths."""
    if len(values) < needed:
        return "NA"
    if method in ("q1", "q3"):
        return quantile(values, 0.25 if method == "q1" else 0.75)
    return average(values, method)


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
    return "; ".join(f"{capital(name)} {f['status']}: {words(f['na_detail'])}" for name, f in named if f["value"] is None)


class Sources:
    """One row per reported or typed value; calculations refer to its Value cell."""

    def __init__(self, sheet):
        self.sheet, self.seen = sheet, {}
        heading(sheet, 1, ["Company", "Input", "Value (dollar amounts in $ millions)", "Unit", "Period", "Filing", "Tag or line", "Accession number",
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
        put(2, capital(words(item["name"])))
        value = self.sheet.cell(row, 3)
        if item["unit"] == "text":  # a buyer or a date: never a formula
            text(value, item["value"])
        elif cell:  # typed on another sheet, where it can be changed
            formula(value, cell, item["value"], item["unit"] if item["unit"] in FORMATS else None)
        else:
            number(value, item["value"], item["unit"] if item["unit"] in FORMATS else None)
        put(4, UNITS.get(item["unit"], item["unit"]))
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
            why = figure["formula"] or words(", ".join(figure["flags"]))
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


def cell_or_na(cell, got, unit, value=None):
    """got: (expression, value). value: the app's own figure, where the cell is not a filed number."""
    if got:
        formula(cell, got[0], got[1] if value is None else value, unit)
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


PEER_COLUMNS = ["Company", "Share price (USD)", "Price date", "In averages", "Share count", "Market cap" + MILLIONS,
                "Debt and other claims, net of cash" + MILLIONS, "Enterprise value" + MILLIONS, "Revenue" + MILLIONS,
                "EBITDA" + MILLIONS, "Net income to common" + MILLIONS, "EV/Revenue", "EV/EBITDA", "P/E",
                "EV/Revenue averaged", "EV/EBITDA averaged", "P/E averaged", "EBITDA basis", "Warnings and notes", "Needs review",
                "NA and NM reasons when exported", "Possible buyout filing"]


def peer_warnings(r):
    """What the app shows under the peer's name, in its order."""
    first = company_warning(r["company"])
    return [*([capital(first)] if first else []), *(flag_line(group) for group in by_colour(r["flags"]) if group),
            *(capital(line) for line in r["enterprise_value"]["review"] if line.startswith("finance leases are"))]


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
        cell_or_na(sheet.cell(n, 5), count and (count, shown(shares)), "shares")
        formula(sheet.cell(n, 6), guard([f"B{n}", f"E{n}"], f"B{n}*E{n}"), shown(cap), "currency")
        cell_or_na(sheet.cell(n, 7), sources.expression(company, bridge, "ev_bridge"), "currency")
        formula(sheet.cell(n, 8), guard([f"F{n}", f"G{n}"], f"F{n}+G{n}"), shown(ev), "currency")
        for column, multiple in ((9, "ev_revenue"), (10, "ev_ebitda"), (11, "pe")):
            cell_or_na(sheet.cell(n, column), sources.expression(company, r[multiple]["inputs"][1]["from"], DRIVERS[multiple]), "currency")
        for column, multiple, top, bottom in ((12, "ev_revenue", "H", "I"), (13, "ev_ebitda", "H", "J"), (14, "pe", "F", "K")):
            formula(sheet.cell(n, column), ratio(f"{top}{n}", f"{bottom}{n}", None if multiple == "ev_revenue" else f"I{n}"),
                    shown(r[multiple]), multiple)
            at = get_column_letter(column)
            used = r["in_average"] and r[multiple]["value"] is not None
            formula(sheet.cell(n, column + 3), f'IF(AND(LOWER(D{n})="yes",ISNUMBER({at}{n})),{at}{n},"")',
                    r[multiple]["value"] if used else "", multiple)
        text(sheet.cell(n, 18), capital(words(r["ebitda_basis"] or "NA")))
        text(sheet.cell(n, 19), "\n".join(peer_warnings(r)))
        text(sheet.cell(n, 20), f"Needs review: {', '.join(map(words, r['needs_review']))} unchecked" if r["needs_review"] else "")
        why = [r["data_problem"]] if r["data_problem"] else []
        why.append(reasons(*((METRICS[m], r[m]) for m in METRICS), ("Enterprise value", ev)))
        text(sheet.cell(n, 21), "; ".join(x for x in why if x))
        if found := r.get("buyout"):
            link(sheet.cell(n, 22), found["document_url"], f"may be being acquired: {found['form']} filed {found['filed_date']}")


def valuation_sheet(sheet, sources, out):
    """Averages, the subject's figures, the implied value and leave-one-out. Returns (cell, value) for Summary."""
    metric, method, last = out["metric"], out["average_method"], len(out["rows"]) + 1
    widths(sheet, 46, 20, 20, 20, 20)
    cells, row = {}, 1
    averaged = {m: [r[m]["value"] for r in out["rows"] if r["in_average"] and r[m]["value"] is not None] for m in METRICS}
    text(sheet.cell(row, 1), "Averages over the peers").font = BOLD
    heading(sheet, 2, ["Statistic", *METRICS.values()])
    for row, (key, name) in enumerate((("harmonic", "Harmonic mean"), ("median", "Median"), ("mean", "Mean"),
                                       ("q1", "Quartile 1"), ("q3", "Quartile 3"), ("count", "Peers counted")), 3):
        text(sheet.cell(row, 1), name)
        for column, (m, helper) in enumerate(zip(METRICS, "OPQ"), 2):
            used = f"Peers!${helper}$2:${helper}${last}"
            needed = MIN_FOR_RANGE if key in ("q1", "q3") else MIN_FOR_AVERAGE
            if key == "count":
                value = len(averaged[m])
            elif m == metric:  # the app's own figure
                value = shown(out["harmonic_mean" if key == "harmonic" else key])
            else:
                value = stat_value(key, averaged[m], needed)
            formula(sheet.cell(row, column), f"COUNT({used})" if key == "count" else statistic(key, used, needed), value,
                    None if key == "count" else m)
            cells[(key, m)] = (f"Valuation!${get_column_letter(column)}${row}", value)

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
    shares = subject["figures"]["share_count"]
    count = share_formula(sources, company, shares, "B11")
    used = {}  # what rows 12 to 14 hold
    for row, name, got, unit in ((12, capital(DRIVERS[metric]) + MILLIONS, sources.expression(company, driver, DRIVERS[metric]), "currency"),
                                 (13, "Debt and other claims, net of cash" + MILLIONS, sources.expression(company, owed, "ev_bridge"), "currency"),
                                 (14, "Share count", count and (count, shown(shares)), "shares")):
        text(sheet.cell(row, 1), name)
        cell_or_na(sheet.cell(row, 2), got, unit)
        used[row] = got[1] if got else "NA"
    text(sheet.cell(15, 1), "NA and NM reasons when exported")
    text(sheet.cell(15, 2), reasons((DRIVERS[metric], driver), ("Debt and other claims", owed), ("Share count", shares)))

    def implied(at_row, multiple, known):
        """Writes multiple, enterprise value, equity value and value per share across one row. known: their values."""
        formula(sheet.cell(at_row, 2), multiple, known[0], metric)
        value = guard([f"B{at_row}", "$B$12"], f'IF($B$12>0,B{at_row}*$B$12,"NM")')
        if of_metric:
            formula(sheet.cell(at_row, 4), value, known[2], "currency")
            formula(sheet.cell(at_row, 3), guard([f"D{at_row}", "$B$13"], f"D{at_row}+$B$13"), known[1], "currency")
        else:
            formula(sheet.cell(at_row, 3), value, known[1], "currency")
            formula(sheet.cell(at_row, 4), guard([f"C{at_row}", "$B$13"], f"C{at_row}-$B$13"), known[2], "currency")
        formula(sheet.cell(at_row, 5), guard([f"D{at_row}", "$B$14"], f'IF($B$14>0,D{at_row}/$B$14,"NM")'), known[3], "USD/shares")

    titles = ["At", "Multiple", "Enterprise value" + MILLIONS, "Equity value" + MILLIONS, "Value per share (USD)"]
    text(sheet.cell(17, 1), f"Implied value at {METRICS[metric]}").font = BOLD
    heading(sheet, 18, titles)
    for row, name, key, column in ((19, "Low (Q1)", "q1", 0), (20, METHODS[method], method, 1), (21, "High (Q3)", "q3", 2)):
        text(sheet.cell(row, 1), name)
        at, value = cells[(key, metric)]
        figures = [shown(out[IMPLIED[n][column]]) for n in ("Enterprise value", "Equity value", "Value per share")]
        implied(row, at, [value, *figures])
        cells[name] = row
        cells[("implied", name)] = [value, *figures]

    # leave one out: a matrix of the averaged multiples with one peer blanked in each row
    helper = "OPQ"[list(METRICS).index(metric)]
    text(sheet.cell(23, 1), "Sensitivity: leaving one peer out").font = BOLD
    heading(sheet, 24, titles)
    sheet.cell(24, 1).value = "Left out"
    peers = len(out["rows"])
    each = [r[metric]["value"] if r["in_average"] and r[metric]["value"] is not None else "" for r in out["rows"]]
    for n, r in enumerate(out["rows"]):
        row, source = 25 + n, f"Peers!${helper}${n + 2}"
        text(sheet.cell(row, 1), r["company"]["name"])
        for other_row in range(peers):
            formula(sheet.cell(row, 8 + other_row), '""' if other_row == n else f"Peers!${helper}${other_row + 2}",
                    "" if other_row == n else each[other_row], metric)
        rest = f"H{row}:{get_column_letter(7 + peers)}{row}"
        all_used = f"Peers!${helper}$2:${helper}${last}"
        without, known = "", ["", "", "", ""]
        if is_number(each[n]) and len(averaged[metric]) >= MIN_FOR_SENSITIVITY:
            without = stat_value(method, [v for i, v in enumerate(each) if i != n and is_number(v)], MIN_FOR_AVERAGE)
            known = [without, "", "", ""]
        if is_number(without):
            d, owes, count_ = used[12], used[13], used[14]
            value = guarded([without, d], lambda: without * d if d > 0 else "NM")
            if of_metric:
                equity = value
                ev = guarded([equity, owes], lambda: equity + owes)
            else:
                ev = value
                equity = guarded([ev, owes], lambda: ev - owes)
            known = [without, ev, equity, guarded([equity, count_], lambda: equity / count_ if count_ > 0 else "NM")]
        implied(row, f'IF(AND(ISNUMBER({source}),COUNT({all_used})>={MIN_FOR_SENSITIVITY}),{statistic(method, rest, MIN_FOR_AVERAGE)},"")', known)
        for column in range(3, 6):
            cell = sheet.cell(row, column)
            cell.value = f'=IF(ISNUMBER(B{row}),{cell.value[1:]},"")'
    heading(sheet, 24, ["Workings: the averaged multiples with the row’s peer blanked"], 8)
    sheet.cell(24, 8).alignment = Alignment()
    ends = f"E25:E{24 + peers}"
    for row, name, function, figure in ((26 + peers, "Sensitivity low (value per share)", "MIN", out["sensitivity_low"]),
                                        (27 + peers, "Sensitivity high (value per share)", "MAX", out["sensitivity_high"])):
        text(sheet.cell(row, 1), name)
        # as calc.valuation: one peer whose leaving out gives no value stops both ends
        formula(sheet.cell(row, 2), f'IF(COUNTIF({ends},"NA")>0,"NA",IF(COUNTIF({ends},"NM")>0,"NM",'
                                    f'IF(COUNT({ends})=0,"NA",{function}({ends}))))', shown(figure), "USD/shares")
        cells[name] = (f"Valuation!$B${row}", shown(figure))
    sheet.print_area = f"A1:E{27 + peers}"  # the workings to the right are not for printing
    return cells


def deals_sheet(sheet, sources, listing):
    heading(sheet, 1, ["Target", "Buyer", "Announced", *(n + MILLIONS for n in ("Enterprise value", "Equity value", "Revenue", "EBITDA", "Net income")),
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
            formula(sheet.cell(n, column), ratio(f"{top}{n}", f"{bottom}{n}", None if multiple == "ev_revenue" else f"F{n}"),
                    shown(d[multiple]), multiple)
        off = d["called_off"]
        text(sheet.cell(n, 12), f"Needs review; called off {off['date']}" if off else "Needs review")
        flags = sorted({x for m in METRICS for x in d[m]["flags"]})
        text(sheet.cell(n, 13), "\n".join(flag_line(group) for group in by_colour(flags) if group))
        text(sheet.cell(n, 14), reasons(("Enterprise value", d["enterprise_value"]), *((METRICS[m], d[m]) for m in METRICS)))
        text(sheet.cell(n, 15), d["note"] or "")
        link(sheet.cell(n, 16), d["proxy"]["document_url"])
        text(sheet.cell(n, 17), "no" if off else "yes").font = INPUT
        if off:
            link(sheet.cell(n, 18), off["document_url"], "8-K: called off")
            sources.add(name, {"name": f"called off: “{off['passage']}”", "value": off["date"], "unit": "text",
                               "citation": {**off["passage_filing"], "xbrl_tag": "passage quoted in Input"}})
        for column, (at, multiple) in enumerate(zip("IJK", METRICS), 19):
            value = "" if off or d[multiple]["value"] is None else d[multiple]["value"]
            formula(sheet.cell(n, column), f'IF(AND(LOWER(Q{n})="yes",ISNUMBER({at}{n})),{at}{n},"")', value, multiple)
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
            needed = MIN_FOR_RANGE if key in ("q1", "q3") else 1
            values = [d[metric]["value"] for d in deals if not d["called_off"] and d[metric]["value"] is not None]
            if app := listing["summary"].get(metric):  # the app summarises EV/Revenue and EV/EBITDA
                value = app["n_used"] if key == "count" else shown(app["harmonic_mean" if key == "harmonic" else key])
            else:
                value = len(values) if key == "count" else stat_value(key, values, needed)
            formula(sheet.cell(row, column), f"COUNT({used})" if key == "count" else statistic(key, used, needed), value,
                    None if key == "count" else metric)


def summary_notes(out, deals):
    """The app's warnings and notes on this result, in its words and order, then how to read the file."""
    metric, subject = out["metric"], out["subject"]
    notes = [f"{out['n_used']} of {out['n_total']} peers used. NA and NM multiples, and peers you left out, are not counted."]
    for about, codes in ((f"the averages of {METRICS[metric]}", out["flags"]), ("the implied value", out["implied_flags"])):
        warnings, routine = by_colour(codes)
        notes.append(f"Warnings on {about}: {flag_line(warnings) if warnings else 'none'}.")
        if routine:
            notes.append(f"Notes on {about}: {flag_line(routine)}.")
    blocked = dict.fromkeys(f"{label}: {reason(out[key])}" for label, keys in IMPLIED.items() for key in keys
                            if out[key]["value"] is None)
    notes += [f"Step that can’t be done: {line}" for line in blocked]
    review = out["needs_review"]
    if sum(review.values()):
        notes.append(f"Needs review: {review['ebitda']} EBITDA, {review['net_debt']} net debt and "
                     f"{review['share_count']} share count figures behind this result.")
    if subject["company"] and (first := company_warning(subject["company"])):
        notes.append(f"Subject: {capital(first)}.")
    if subject["data_problem"]:
        notes.append(f"Subject: {subject['data_problem']}.")
    return notes + [
        "Every figure built from SEC filings and typed prices needs review until a person checks it.",
        "Each peer’s own warnings and notes are on the Peers sheet, in the “Warnings and notes” column.",
        f"Precedent Deals: all {deals} researched deals are on their own sheet, each needs review. A called-off deal is listed but left out of their averages. They do not feed the value above.",
        "Blue cells are inputs; black cells are formulas. Change a share price on Peers or Valuation and the results follow.",
        "Dollar amounts are shown in $ millions. The cells hold full dollars, so type any amount in full.",
        "Warnings, review marks and reasons for NA are as they were when exported.",
    ]


def summary_sheet(sheet, out, cells, deals):
    metric, subject = out["metric"], out["subject"]
    widths(sheet, 40, 22, 22, 22)
    lines = [("Screen", out["screen"]["name"]), ("Subject", subject["name"]), ("Exported", date.today().isoformat()),
             ("Multiple", METRICS[metric]), ("Average", METHODS[out["average_method"]])]
    for row, (name, value) in enumerate(lines, 1):
        text(sheet.cell(row, 1), name).font = BOLD
        text(sheet.cell(row, 2), value)

    price = subject["price"]["close"] if subject["price"] else "NA"
    text(sheet.cell(6, 1), "Share price (USD)").font = BOLD
    formula(sheet.cell(6, 2), 'IF(ISNUMBER(Valuation!$B$11),Valuation!$B$11,"NA")', price, "USD/shares")
    text(sheet.cell(6, 3), f"price date {subject['price']['price_date']}" if subject["price"] else
         "no share price entered" if subject["company"] else "private company: no share price")
    sheet.cell(6, 3).alignment = Alignment(indent=1)

    def against(row, column, value_row, value):
        """How far the value per share above it is above or below the share price."""
        at = f"{get_column_letter(column)}{value_row}"
        got = value / price - 1 if is_number(value) and is_number(price) else "NA"
        formula(sheet.cell(row, column), f'IF(AND(ISNUMBER({at}),ISNUMBER($B$6)),{at}/$B$6-1,"NA")', got)
        sheet.cell(row, column).number_format = AGAINST

    names = ["Low (Q1)", METHODS[out["average_method"]], "High (Q3)"]
    heading(sheet, 7, ["Implied value", *names])
    for row, (name, letter, unit) in enumerate((("Multiple", "B", metric), ("Enterprise value" + MILLIONS, "C", "currency"),
                                                 ("Equity value" + MILLIONS, "D", "currency"), ("Value per share (USD)", "E", "USD/shares")), 8):
        text(sheet.cell(row, 1), name)
        for column, at in enumerate(names, 2):
            formula(sheet.cell(row, column), f"Valuation!{letter}{cells[at]}", cells[("implied", at)][row - 8], unit)
    text(sheet.cell(12, 1), "Value per share against the share price")
    for column, at in enumerate(names, 2):
        against(12, column, 11, cells[("implied", at)][3])
    # the sensitivity range sits under Low and High, as the values above it do
    text(sheet.cell(13, 1), "Sensitivity, value per share (one peer left out)")
    text(sheet.cell(14, 1), "Sensitivity against the share price")
    for column, end in ((2, "low"), (4, "high")):
        at, value = cells[f"Sensitivity {end} (value per share)"]
        formula(sheet.cell(13, column), at, value, "USD/shares")
        against(14, column, 13, value)
    text(sheet.cell(15, 1), "Peers counted")
    at, value = cells[("count", metric)]
    formula(sheet.cell(15, 2), at, value)
    for column in range(1, 5):
        cell = sheet.cell(11, column)
        cell.fill, cell.font = KEY_FILL, Font(name=FONT, size=SIZE, bold=True)
    for row, note in enumerate(summary_notes(out, deals), 17):
        cell = text(sheet.cell(row, 1), note)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        sheet.row_dimensions[row].height = 13 * (len(note) // 115 + 1) + 4  # merged cells do not size themselves


# sheet: (pages wide, landscape, rows and columns repeated on each page, columns that wrap)
PRINT = {"Summary": (1, False, None, None, ""), "Peers": (3, True, "1:1", "A:A", "STUV"), "Valuation": (1, False, None, None, ""),
         "Precedent Deals": (3, True, "1:1", "A:A", "ABLMNO"), "Sources": (1, True, "1:1", "A:A", "ABEFGHJ")}


INDENTED = {"Peers": "C", "Precedent Deals": "L", "Sources": "D"}  # text columns right after a column of numbers


def finish(book):
    """One font throughout, long text wrapped, and each sheet set to print."""
    for sheet in book:
        wide, landscape, rows, columns, wrapped = PRINT[sheet.title]
        for row in sheet.iter_rows():
            for cell in row:
                f = cell.font
                cell.font = Font(name=FONT, size=SIZE, bold=f.bold, color=f.color, underline=f.underline)
                if cell.fill != HEADER_FILL and cell.value is not None:
                    # one line along the top of each row; NA and NM line up with the numbers they stand in for
                    wrap = cell.alignment.wrap_text or bool(wrapped and cell.row > 1 and get_column_letter(cell.column) in wrapped)
                    right = cell.value in ("NA", "NM") or sheet.results.get(cell.coordinate) in ("NA", "NM")
                    # text that follows a column of numbers is set in from it
                    gap = get_column_letter(cell.column) in INDENTED.get(sheet.title, "")
                    indent = 1 if gap and cell.row > 1 else cell.alignment.indent
                    cell.alignment = Alignment(wrap_text=wrap, vertical="top", indent=indent,
                                               horizontal="right" if right else "left" if indent else None)
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape" if landscape else "portrait"
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
        sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = wide, 0
        sheet.page_margins.left = sheet.page_margins.right = 0.4
        sheet.print_title_rows, sheet.print_title_cols = rows, columns
        for row in sheet.iter_rows():
            for cell in row:
                below = sheet.cell(cell.row + 1, cell.column)
                if cell.fill == HEADER_FILL and (below.data_type in "nf" and below.value is not None) and cell.column > 1 \
                        and get_column_letter(cell.column) not in INDENTED.get(sheet.title, "") and len(str(cell.value)) < 60:
                    cell.alignment = Alignment(wrap_text=True, vertical="bottom", horizontal="right")
        sheet.oddFooter.center.text = "&A, page &P of &N"
        sheet.oddFooter.center.font, sheet.oddFooter.center.size = FONT, SIZE


MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def stored(data, book):
    """openpyxl writes a formula without its result: put each one in, as Excel would have saved it."""
    ET.register_namespace("", MAIN)
    ET.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")
    parts = {f"xl/worksheets/sheet{n}.xml": sheet.results for n, sheet in enumerate(book, 1)}
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as made:
        for name in source.namelist():
            content = source.read(name)
            if name in parts:
                root = ET.fromstring(content)
                for cell in root.iter(f"{{{MAIN}}}c"):
                    if cell.find(f"{{{MAIN}}}f") is None:
                        continue
                    value = parts[name][cell.get("r")]
                    slot = cell.find(f"{{{MAIN}}}v")
                    if slot is None:
                        slot = ET.SubElement(cell, f"{{{MAIN}}}v")
                    if isinstance(value, str):
                        cell.set("t", "str")
                        slot.text = value
                    else:
                        cell.attrib.pop("t", None)
                        slot.text = repr(value)
                content = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            made.writestr(name, content)
    return out.getvalue()


def workbook(out, listing):
    """out: screen_valuation.build's result. listing: deals.listing's. Returns the .xlsx as bytes."""
    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    peers, valuation, deals, sourced = (book.create_sheet(n) for n in ("Peers", "Valuation", "Precedent Deals", "Sources"))
    for sheet in book:
        sheet.results = {}  # coordinate: what its formula comes to
    sources = Sources(sourced)
    peers_sheet(peers, sources, out["rows"])
    cells = valuation_sheet(valuation, sources, out)
    deals_sheet(deals, sources, listing)
    summary_sheet(summary, out, cells, len(listing["items"]))
    finish(book)
    saved = io.BytesIO()
    book.save(saved)
    return stored(saved.getvalue(), book)
