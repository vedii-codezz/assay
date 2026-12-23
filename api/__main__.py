"""python3 -m api TICKER_OR_CIK [--as-of YYYY-MM-DD]"""
import argparse
import json
import sys
from datetime import date

from .calc import financials
from .ingest.edgar import Edgar, EdgarError


def main():
    args = argparse.ArgumentParser(prog="python3 -m api", description="LTM financials from SEC data, as JSON.")
    args.add_argument("company", help="ticker or CIK")
    args.add_argument("--as-of", type=lambda s: date.fromisoformat(s).isoformat(), help="use only filings made before this date")
    a = args.parse_args()
    try:
        edgar = Edgar()
        cik = edgar.cik(a.company)
        result = financials(cik, edgar.filings(cik, a.as_of), edgar.facts(cik),
                            lambda filing: edgar.document(cik, filing), "company", a.as_of)
    except (EdgarError, ValueError) as e:
        sys.exit(str(e))
    print(json.dumps(result, indent=2, ensure_ascii=False))


main()
