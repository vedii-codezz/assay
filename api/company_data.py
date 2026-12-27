"""A company's SEC data: read from the cache the research scripts fill, or fetched into it on request.

Files already there are never overwritten, so the research scores keep reading what they read before.
shortcut: cached data is never refreshed; add a refresh when a newer filing has to replace it.
"""
import gzip
import json
import os
import threading
from functools import lru_cache
from pathlib import Path

from .calc import financials
from .ingest.edgar import Edgar, EdgarError, latest_reports, merge_pages, possible_buyout

_lock = threading.Lock()  # one fetch at a time: Edgar's rate limit is per client and not thread-safe
_client = None


def folder(cik):
    return Path(os.environ.get("ASSAY_SEC_CACHE") or Path.home() / ".cache" / "assay-sec") / "companies" / str(int(cik))


def configured():
    return "@" in os.environ.get("SEC_USER_AGENT", "")


def read(path):
    """A cached file's text, gzipped or not. FileNotFoundError if neither is there."""
    if path.exists():
        return path.read_text("utf-8", "replace")
    return gzip.decompress(path.with_name(path.name + ".gz").read_bytes()).decode("utf-8", "replace")


def document_path(where, filing):
    """The filing's document under either name, or None."""
    return next((p for p in where.glob(f"*_{filing['accessionNumber']}.htm*") if p.suffix in (".htm", ".gz")), None)


def reports(subs, load):
    return [f for f in latest_reports(merge_pages(subs, load)) if f]


def buyout(cik, today):
    """{form, filed_date, document_url} of the filing that suggests a buyout, or None. From the cached list only.

    shortcut: the list is as old as the download (see the module note).
    """
    try:
        recent = json.loads(read(folder(cik) / "submissions.json"))["filings"]["recent"]
        found = possible_buyout(recent, today)
    except (OSError, ValueError, KeyError):
        return None
    if not found:
        return None
    accession = found["accessionNumber"]
    return {"form": found["form"], "filed_date": found["filingDate"],
            "document_url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{found['primaryDocument']}"}


def load(cik):
    """financials() from the cache, or None if something it needs has not been downloaded."""
    where = folder(cik)
    try:
        subs = json.loads(read(where / "submissions.json"))
        found = reports(subs, lambda name: json.loads(read(where / name)))
        stamp = (where / "facts.json").stat().st_mtime_ns
    except FileNotFoundError:
        return None
    paths = [document_path(where, f) for f in found]
    if not found or not all(paths):
        return None
    return calculated(where, int(cik), stamp, tuple(paths))


@lru_cache(maxsize=256)  # parsing two filings takes a while, and every price typed asks again
def calculated(where, cik, stamp, paths):
    def document(filing):
        path = document_path(where, filing)
        return read(path.with_suffix("") if path.suffix == ".gz" else path)

    subs = json.loads(read(where / "submissions.json"))
    filings = merge_pages(subs, lambda name: json.loads(read(where / name)))
    return financials(cik, filings, json.loads(read(where / "facts.json")), document, "company")


def write(path, data):
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    part.replace(path)


def fetch(cik, edgar=None):
    """Download what load() needs and does not have. Raises EdgarError saying why it could not."""
    global _client
    cik, where = int(cik), folder(cik)
    with _lock:
        _client = edgar or _client or Edgar()  # Edgar() refuses without SEC_USER_AGENT
        client, new = _client, {}
        if edgar:
            _client = None

        def get(name, url):
            try:
                return json.loads(read(where / name))
            except FileNotFoundError:
                new[name] = client.get(url, lambda r: r.read())
                return json.loads(new[name])

        subs = get("submissions.json", f"https://data.sec.gov/submissions/CIK{cik:010}.json")
        found = reports(subs, lambda name: get(name, f"https://data.sec.gov/submissions/{name}"))
        if not found:
            raise EdgarError("SEC lists no 10-K for this company.")
        get("facts.json", f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json")
        where.mkdir(parents=True, exist_ok=True)
        for filing in found:
            if not document_path(where, filing):
                name = f"{filing['form'].replace('-', '')}_{filing['reportDate']}_{filing['accessionNumber']}.htm.gz"
                write(where / name, gzip.compress(client.document(cik, filing).encode()))
        for name, data in new.items():  # last, so a fetch cut short is not read as complete
            write(where / name, data)
