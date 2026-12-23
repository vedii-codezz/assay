"""EXPERIMENTAL. Not for product use: it failed the accuracy check (8 of 20, then 9 of 20 filings wrong).

Labels the cached merger proxies by the rules in docs/research/labelling-rules.md.

    python3 scripts/research/label_proxies.py        # writes docs/research/merger-proxy-sample.csv

Reads only the cache filled by sample_proxies.py. `--self-test` needs no cache.
These are text-pattern guesses; the measured error rates are in docs/research/merger-proxy-sample.md.
"""
import csv, html, re, sys
from pathlib import Path

from sample_proxies import CACHE

OUT = Path(__file__).resolve().parents[2] / "docs" / "research" / "merger-proxy-sample.csv"
MULTIPLES = ("ev_revenue", "ev_ebitda", "pe")

# The deal's own multiple: wording that ties a figure to this deal's price.
DEAL_TIED = re.compile(
    r"(?i)(?:implied transaction multiple|transaction multiples? of the (?:asset sale|merger|transaction)"
    r"|implied by the (?:merger consideration|per share merger consideration|offer price|transaction value)"
    r"|multiples? (?:for|of) the (?:company|proposed (?:merger|transaction))[^.]{0,80}?(?:merger consideration|offer price)"
    r"|(?:merger consideration|offer price) (?:implie[sd]|represent(?:s|ed)) (?:an? )?[^.]{0,60}?multiple)")
METRIC = {
    "ev_revenue": re.compile(r"(?i)revenues?\b|\bsales\b"),
    "ev_ebitda": re.compile(r"EBITDA"),
    "pe": re.compile(r"(?i)\bEPS\b|earnings per share|price[- /]+(?:to[- ])?earnings|\bP ?/ ?E\b"),
}
NUMBER = re.compile(r"\d+\.\d+ ?x\b")
FORWARD = re.compile(r"(?i)estimate|forward|\bNTM\b|next[- ]twelve|20\d\dE\b|projected|forecast")

STATEMENT = re.compile(r"(?i)\n[ |]*(?:[^\n|]{0,60}?)(?:consolidated |combined |condensed )*statements? of "
                       r"(?:operations|income|earnings|comprehensive (?:loss|income))(?![^\n]{0,80}pro ?forma)[^\n]{0,60}(?=\n)")
ACTUAL_YEAR = re.compile(r"\b(?:FY ?)?20(?:2\d)A\b")
ROW = {
    "ev_revenue": re.compile(r"(?i)(?:total |net )?(?:revenues?|net sales)\b[^\n]{0,60}?\|[ $|(]*\d"),
    "ev_ebitda": re.compile(r"(?i)(?:adjusted )?EBITDA\b[^\n]{0,60}?\|[ $|(]*\d"),
    "pe": re.compile(r"(?i)net (?:income|earnings|\(?loss\)?|income \(loss\))[^\n]{0,80}?\|[ $|]*\(?\d"),
}
CASH_PRICE = re.compile(r"(?i)\$ ?[\d,]+\.\d+ (?:per (?:share|unit) )?(?:of [^.$]{0,40})?in cash|in cash,? (?:equal to|in an amount equal to) \$")
SHARES = re.compile(r"(?i)[\d,]{6,} (?:shares|units|ordinary shares|common shares)[^.]{0,120}?(?:outstanding|entitled to vote)"
                    r"|(?:were|was) [\d,]{6,} [^.]{0,80}?outstanding")
EV_GIVEN = re.compile(r"(?i)(?:enterprise value|transaction value)[^.]{0,80}?(?:of|at) (?:approximately |about )?\$ ?[\d,.]+ ?(?:million|billion)")
EQUITY_GIVEN = re.compile(r"(?i)equity (?:value|purchase price)[^.]{0,80}?(?:of|at) (?:approximately |about )?\$ ?[\d,.]+ ?(?:million|billion)"
                          r"|(?:purchase price|aggregate consideration|total consideration) (?:of|equal to) (?:approximately )?\$ ?[\d,.]+ ?(?:million|billion)")


def to_text(filing):
    """The DEFM14A document of a full submission file, as lines with | between table cells."""
    body = next(b for t, b in re.findall(r"<DOCUMENT>\s*<TYPE>(\S+)(.*?)</DOCUMENT>", filing, re.S) if t == "DEFM14A")
    # Paragraph tags and source line breaks inside a cell would split a table row.
    body = re.sub(r"(?is)<t[dh]\b[^>]*>.*?</t[dh]>",
                  lambda c: re.sub(r"(?i)</(p|div)>|<br\s*/?>|\s*\n\s*", " ", c[0]), body)
    body = re.sub(r"(?i)</tr>\s*", "</tr>", re.sub(r"(?i)\s*<t([dh])\b", r"<t\1", body))
    body = re.sub(r"(?i)</(p|div|tr|h\d|li|table)>|<br\s*/?>", "\n", body)
    body = re.sub(r"(?i)</t[dh]>", " | ", body)
    body = html.unescape(re.sub(r"<[^>]+>", "", body))
    body = body.translate({0xa0: " ", 0x92: "'", 0x93: '"', 0x94: '"', 0x200b: " "})
    body = re.sub(r"[ \t]+", " ", body)
    body = re.sub(r"(\| *){2,}", "| ", body)
    return re.sub(r"\n[ |]*(?=\n)", "", body)


def passage(text, start, end, pad=100):
    return re.sub(r"\s+", " ", text[max(0, start - pad):end + pad]).strip()


def deal_type(text):
    count = lambda rx: len(re.findall(rx, text))
    head = text[:20000]
    if count(r"(?i)blank check") >= 10:
        return "spac"
    if count(r"(?i)asset purchase agreement") >= 30:
        return "asset_sale"
    if count(r"TBVPS|(?i:tangible book value)") >= 8 or re.search(r"\bBancorp\b", head):
        return "bank_or_insurer"
    if count(r"\bAFFO\b") >= 5 or re.search(r"\bREIT\b", head):
        return "reit"
    return "operating_company"


def stated(text):
    """{multiple: (basis, passage)} for multiples the filing ties to this deal's price."""
    found = {}
    for m in DEAL_TIED.finditer(text):
        end = m.end() + 200
        for n in NUMBER.finditer(text, m.start(), end):
            near = text[max(m.start(), n.start() - 60):n.end() + 50]
            if re.search(r"(?i)book value|TBV", near):
                continue
            for key, rx in METRIC.items():
                if key not in found and rx.search(near):
                    basis = "forward" if FORWARD.search(near) else "historical"
                    found[key] = (basis, passage(text, m.start(), n.end(), 150))
    return found


def figures(text, hit):
    """The numbers on a row, as (is_loss, digits)."""
    line = text[hit.start():text.find("\n", hit.start())]
    return [(bool(n[1]), n[2]) for n in re.finditer(r"\|[ $|]*(\(?)[ $]*(\d[\d,.]*)", line)]


def usable(text, hit, spac):
    """(hit, column) if this row can be the target's own historical figure, else None."""
    near = text[max(0, hit.start() - 1500):hit.start()]
    # A blank-check company's own statements are not the target's.
    if spac and re.search(r"(?i)trust account", text[max(0, hit.start() - 1500):hit.end() + 1500]):
        return None
    if not re.search(r"(?i)pro ?forma", near[-800:]):
        return hit, 0
    # shortcut: in a two-company pro forma table the target is taken to be the second column;
    # read the column headings if the error rate shows this is often wrong.
    if not spac and re.search(r"Historical", near) and len(figures(text, hit)) > 1:
        return hit, 1
    return None


def historical(text, spac=False):
    """{multiple: (start, end, column)} where the filing shows a historical figure for its denominator."""
    spans = [(m.start(), m.end() + 6000) for m in STATEMENT.finditer(text)]
    spans += [(m.start(), m.end() + 1500) for m in ACTUAL_YEAR.finditer(text)]
    found = {}
    for key, rx in ROW.items():
        for a, b in spans:
            hit = next(filter(None, (usable(text, h, spac) for h in rx.finditer(text, a, b))), None)
            if hit:
                found[key] = (hit[0].start(), hit[0].end(), hit[1])
                break
    # EBITDA can also be built from operating income plus D&A.
    if "ev_ebitda" not in found:
        op = re.compile(r"(?i)(?<![a-z] )(?:operating (?:income|loss)|(?:income|loss) from operations)\b[^\n]{0,40}?\|[ $|(]*\d")
        for a, b in spans:
            hit = next(filter(None, (usable(text, h, spac) for h in op.finditer(text, a, b))), None)
            if hit and re.compile(r"(?i)depreciation").search(text, a, b + 20000):
                found["ev_ebitda"] = (hit[0].start(), hit[0].end(), hit[1])
                break
    return found


def negative(text, span):
    """True when the denominator's figure is a loss."""
    line = text[span[0]:text.find("\n", span[0])]
    nums = re.findall(r"\|[ $|]*(\(?)[ $]*\d", line)
    return len(nums) > span[2] and bool(nums[span[2]])


def label(text):
    kind = deal_type(text)
    row = {"deal_type": kind}
    ev, equity = EV_GIVEN.search(text), EQUITY_GIVEN.search(text)
    price, shares = CASH_PRICE.search(text), SHARES.search(text)
    value = ev or equity or (price and shares)
    row.update(ev_given=bool(ev), equity_value_given=bool(equity),
               peer_table=bool(re.search(r"(?i)(?:selected|comparable)[^.\n]{0,30}(?:public )?(?:company|companies) (?:trading )?analys", text)),
               precedent_table=bool(re.search(r"(?i)precedent transactions?|selected (?:precedent )?transactions? analys", text)))
    said, past = stated(text), historical(text, kind == "spac")
    for key in MULTIPLES:
        result, basis, reason, proof = "missing", "", "", ""
        if key in said:
            result, (basis, proof) = "stated", said[key]
        elif key in past and value and not negative(text, past[key]):
            result, basis = "calculable", "historical"
            v = ev or equity or price
            proof = f"VALUE: {passage(text, v.start(), v.end())} || DENOMINATOR: {passage(text, *past[key][:2])}"
        elif key in past and negative(text, past[key]):
            reason = "negative_denominator"
        elif not value:
            reason = "no_cash_price" if re.search(r"(?i)exchange ratio", text) and not price else "no_share_count_or_value"
        else:
            reason = "financials_not_in_filing"
        row.update({key: result, f"{key}_basis": basis, f"{key}_reason": reason, f"{key}_passage": proof})
    ebitda = row["ev_ebitda_passage"]
    row["ebitda_basis"] = "" if not ebitda else "company_adjusted" if re.search(r"(?i)adjusted EBITDA", ebitda) else \
        "operating_income_plus_da" if re.search(r"(?i)operating|from operations", ebitda) else "ebitda_as_reported"
    return row


def main():
    with open(CACHE / "manifest.csv", newline="") as f:
        sample = list(csv.DictReader(f))
    rows = []
    for s in sorted(sample, key=lambda s: s["accession"]):
        text = to_text((CACHE / "filings" / f"{s['accession']}.txt").read_text("latin-1"))
        rows.append({"accession": s["accession"], "company": s["company"], "filed": s["date"], **label(text)})
    with open(OUT, "w", newline="") as out:
        w = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for group, part in (("all", rows), ("operating", [r for r in rows if r["deal_type"] == "operating_company"])):
        for key in MULTIPLES:
            counts = {v: sum(r[key] == v for r in part) for v in ("stated", "calculable", "missing")}
            print(f"{group:9} n={len(part)} {key:10} {counts}")


def self_test():
    doc = ("<DOCUMENT>\n<TYPE>DEFM14A\n<p>$10.00 per share in cash. There were 5,000,000 shares outstanding.</p>"
           "<p>Consolidated Statements of Operations</p><table><tr><td>Total revenue</td><td>100</td></tr>"
           "<tr><td>Net loss</td><td>(5)</td></tr></table>"
           "<p>The implied transaction multiple for the merger was 12.0x estimated earnings per share.</p></DOCUMENT>")
    r = label(to_text(doc))
    assert (r["ev_revenue"], r["pe"], r["pe_basis"]) == ("calculable", "stated", "forward"), r
    assert (r["ev_ebitda"], r["ev_ebitda_reason"]) == ("missing", "financials_not_in_filing"), r
    r = label(to_text(doc.replace("implied transaction", "peer")))
    assert r["pe_reason"] == "negative_denominator", r
    print("ok")


if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else main()
