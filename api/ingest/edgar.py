"""SEC EDGAR client. The User-Agent comes from SEC_USER_AGENT and is never stored or printed."""
import http.client
import json
import os
import time
import urllib.error
import urllib.request

# SEC allows 10 requests per second; stay under it.
MIN_INTERVAL = 0.125


class EdgarError(Exception):
    pass


class Edgar:
    # shortcut: the rate limit is per client and not thread-safe; share one limiter once jobs run in parallel.
    def __init__(self, agent=None, opener=urllib.request.urlopen, clock=time.monotonic, sleep=time.sleep):
        agent = (agent or os.environ.get("SEC_USER_AGENT", "")).strip()
        if "@" not in agent:
            raise EdgarError('Set SEC_USER_AGENT to a name and contact email, e.g. "Your Name you@example.com".')
        self._agent, self._open, self._clock, self._sleep = agent, opener, clock, sleep
        self._last = None

    def get(self, url, read=json.load):
        if self._last is not None:
            wait = self._last + MIN_INTERVAL - self._clock()
            if wait > 0:
                self._sleep(wait)
        self._last = self._clock()
        try:
            with self._open(urllib.request.Request(url, headers={"User-Agent": self._agent}), timeout=60) as r:
                return read(r)
        except urllib.error.HTTPError as e:
            raise EdgarError(f"SEC returned HTTP {e.code} for {url}") from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise EdgarError(f"could not read {url}: {type(e).__name__}") from None

    def document(self, cik, filing):
        """A filing's primary HTML document."""
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{filing['accessionNumber'].replace('-', '')}/{filing['primaryDocument']}"
        return self.get(url, lambda r: r.read().decode("utf-8", "replace"))

    def cik(self, ticker_or_cik):
        text = str(ticker_or_cik).strip()
        if text.isdigit():
            return int(text)
        for row in self.get("https://www.sec.gov/files/company_tickers.json").values():
            if row["ticker"].upper() == text.upper():
                return int(row["cik_str"])
        raise EdgarError(f"Ticker {text!r} is not in SEC's current list. Acquired or delisted companies need their CIK.")

    def filings(self, cik, as_of=None):
        """The filing list as columns, adding older pages until it holds a 10-K filed before as_of."""
        subs = self.get(f"https://data.sec.gov/submissions/CIK{cik:010}.json")
        return merge_pages(subs, lambda name: self.get(f"https://data.sec.gov/submissions/{name}"), as_of)

    def facts(self, cik):
        return self.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json")


def rows(recent):
    keys = ("form", "filingDate", "accessionNumber", "reportDate", "primaryDocument")
    return [dict(zip(keys, v)) for v in zip(*(recent[k] for k in keys))]


def latest_reports(recent, as_of=None):
    """(10-K, 10-Q or None): the latest 10-K filed before as_of, and the latest 10-Q for a later period."""
    filed = sorted((r for r in rows(recent) if not as_of or r["filingDate"] < as_of), key=lambda r: (r["reportDate"], r["filingDate"]))
    annual = [r for r in filed if r["form"] == "10-K"]
    if not annual:
        return None, None
    later = [r for r in filed if r["form"] == "10-Q" and r["reportDate"] > annual[-1]["reportDate"]]
    return annual[-1], later[-1] if later else None


def merge_pages(subs, load, as_of=None):
    recent = subs["filings"]["recent"]
    for page in subs["filings"].get("files", []):
        if latest_reports(recent, as_of)[0]:
            break
        older = load(page["name"])
        recent = {k: recent[k] + older[k] for k in recent}
    return recent
