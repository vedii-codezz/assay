"""Item 1 (business description) of a 10-K, as plain text.

    python3 scripts/research/peer_text.py --self-test
"""
import html, re, sys

HIDDEN = re.compile(r"(?is)<ix:header\b.*?</ix:header>|<(script|style)\b.*?</\1>")
BLOCK_END = re.compile(r"(?i)</(p|div|tr|h\d|li|table)>|<br\s*/?>")
# A heading starts its line. "Items 1 and 2. Business and Properties" is common for oil, gas and mining.
ITEM = r"(?im)^[ |.]*(?:part\s+i\b[ ,.|\-\u2013\u2014]*)?items?[ |]*"
START = re.compile(ITEM + r"(?:1(?![0-9a-z])|one\b)")
END = re.compile(ITEM + r"(?:1[ ]?[abc](?![a-z])|2(?![0-9])|3(?![0-9]))")
# Some filers head the section with the word alone and keep "Item 1" for the contents list.
BARE = re.compile(r"(?m)^ ?(?:BUSINESS|Business|OUR BUSINESS) ?$")
SHORTEST = 1500  # characters; anything shorter is a contents line or a pointer elsewhere


def plain(document):
    body = HIDDEN.sub(" ", document)
    body = re.sub(r"\s*\n\s*", " ", body) if "<" in body else body
    body = BLOCK_END.sub("\n", body)
    body = re.sub(r"(?i)</t[dh]>", " ", body)
    body = html.unescape(re.sub(r"<[^>]+>", "", body))
    body = body.translate({0xa0: " ", 0x2009: " ", 0x2002: " ", 0x2003: " ", 0x200b: "", 0x2019: "'", 0x201c: '"', 0x201d: '"'})
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t]+", " ", body))


def item1(document):
    """The longest stretch from an Item 1 heading to the next item heading, or "" if none is long enough.
    With no such heading, from a line that only says "Business"."""
    text = plain(document)
    ends = [m.start() for m in END.finditer(text)]
    for heading in (START, BARE):
        best = ""
        for start in heading.finditer(text):
            stop = next((e for e in ends if e > start.start()), None)
            if stop and stop - start.start() > len(best):
                best = text[start.start():stop]
        if len(best) >= SHORTEST:
            return best.strip()
    return ""


def self_test():
    body = "<p>We make widgets for farms.</p>" * 80
    doc = ("<ix:header><p>Item 1.</p>hidden</ix:header><table><tr><td>Item 1.</td><td>Business</td></tr>"
           "<tr><td>Item 1A.</td><td>Risk Factors</td></tr></table><p>PART I</p><p>ITEM&#160;1. BUSINESS</p>"
           + body + "<p>Item 1 of this report is above.</p><p>Item 1A. Risk Factors</p><p>Risks.</p>")
    got = item1(doc)
    assert got.startswith("ITEM 1. BUSINESS") and got.endswith("is above.") and "Risks" not in got and "hidden" not in got
    assert item1("<p>Items 1 and 2. Business and Properties</p>" + body + "<p>Item 1A. Risk</p>").startswith("Items 1 and 2")
    assert item1("<p>Item 1. Business</p><p>See the annual report.</p><p>Item 2. Properties</p>") == ""
    assert item1("<p>Item 1. Business</p><p>Item 1A. Risk</p><p>BUSINESS</p>" + body + "<p>Item 1A. Risk</p>").startswith("BUSINESS")
    assert item1("<p>Item 10. Directors</p>" + body + "<p>Item 11. Pay</p>") == ""
    print("ok")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
