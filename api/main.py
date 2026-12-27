"""The Peer Finder API (docs/API.md) and, after `npm run build`, the screen at /app.

    python3 -m api.load
    uvicorn api.main:app          binds to 127.0.0.1; there is no login
"""
import json
import sqlite3
from datetime import date, datetime, timezone

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import company_data, db, deals, export, peers, screen_valuation
from .ingest.edgar import EdgarError

app = FastAPI(title="ASSAY", docs_url=None, redoc_url=None)
# A web page elsewhere cannot reach this local server by pointing its own host name at 127.0.0.1.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


class ApiError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


def invalid(message):
    return ApiError(400, "invalid_request", message)


def reply(status, code, message):
    return JSONResponse({"error": {"code": code, "message": message}}, status)


@app.exception_handler(ApiError)
def api_error(request: Request, e: ApiError):
    return reply(e.status, e.code, e.message)


@app.exception_handler(RequestValidationError)
def bad_request(request: Request, e: RequestValidationError):
    first = e.errors()[0]
    return reply(400, "invalid_request", f"{'.'.join(map(str, first['loc'][1:]))}: {first['msg']}")


@app.exception_handler(HTTPException)
def http_error(request: Request, e: HTTPException):
    return reply(e.status_code, "not_found" if e.status_code == 404 else "invalid_request", str(e.detail))


@app.exception_handler(Exception)
def internal(request: Request, e: Exception):
    return reply(500, "internal_error", "Unexpected failure; see the server log.")


def connection():
    con = db.connect()
    try:
        yield con
    finally:
        con.close()


_index = {}


def index(con):
    loaded = con.execute("SELECT value FROM meta WHERE key = 'loaded'").fetchone()
    stamp = (str(db.path()), loaded and loaded[0])
    if stamp not in _index:
        _index.clear()
        _index[stamp] = peers.Index(con)
    if not _index[stamp].companies:
        raise ApiError(500, "internal_error", "No companies loaded. Run: python3 -m api.load")
    return _index[stamp]


# ---- shapes

class ScreenFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str | None = Field(None, max_length=200)
    subject_name: str | None = Field(None, max_length=200)
    subject_company_id: int | None = None
    business_description: str | None = Field(None, max_length=5000)
    currency: str | None = None
    sic_codes: list[str] | None = None
    states: list[str] | None = None
    as_of_date: date | None = None
    average_method: str | None = None
    metric: str | None = None
    revenue_min: float | None = None
    revenue_max: float | None = None
    subject_inputs: list | None = None


class PeerItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    company_id: int
    included: bool = True
    why_note: str | None = None
    why_citation_id: int | None = None


class Price(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    price_date: date
    close: float = Field(gt=0, allow_inf_nan=False)
    currency: str = "USD"
    note: str = Field("", max_length=500)


class SubjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    metric: str
    value: float = Field(allow_inf_nan=False)
    note: str = Field(min_length=1, max_length=500)


class SubjectInputs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[SubjectInput] = Field(max_length=len(screen_valuation.INPUTS))


class InAverage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    in_average: bool


class Peers(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[PeerItem] = Field(max_length=500)


def check(con, body: ScreenFields):
    """The fields that were sent, ready to store."""
    if body.revenue_min is not None or body.revenue_max is not None:
        raise invalid("The size filter is not built yet.")
    if body.subject_inputs:
        raise invalid("Subject figures are not built yet.")
    sent = body.model_dump(exclude_unset=True, exclude={"revenue_min", "revenue_max", "subject_inputs"})
    if sent.get("currency") not in (None, "USD"):
        raise invalid("Only USD.")
    if sent.get("average_method") not in (None, "harmonic", "median", "mean"):
        raise invalid("average_method must be harmonic, median or mean.")
    if sent.get("metric") not in (None, "ev_ebitda", "ev_revenue", "pe"):
        raise invalid("metric must be ev_ebitda, ev_revenue or pe.")
    if sent.get("subject_company_id") is not None:
        company(con, sent["subject_company_id"], error=invalid)
    for key in ("sic_codes", "states"):
        if key in sent:
            sent[key] = json.dumps(sent[key] or [])
    if sent.get("as_of_date"):
        sent["as_of_date"] = sent["as_of_date"].isoformat()
    return {k: v for k, v in sent.items() if v is not None or k == "subject_company_id"}


def company(con, company_id, error=None):
    row = con.execute("SELECT id FROM companies WHERE id = ?", [company_id]).fetchone()
    if not row:
        message = f"Company {company_id} does not exist."
        raise error(message) if error else ApiError(404, "not_found", message)
    return row


def screen(con, screen_id):
    row = con.execute("SELECT * FROM screens WHERE id = ?", [screen_id]).fetchone()
    if not row:
        raise ApiError(404, "not_found", f"Screen {screen_id} does not exist.")
    return {**dict(row), "sic_codes": json.loads(row["sic_codes"]), "states": json.loads(row["states"])}


def require_query(s):
    if not s["subject_company_id"] and not s["business_description"].strip():
        raise invalid("Give a subject company or a business description.")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def public(c):
    """A company as the API shows it, with the 10-K its description comes from."""
    return {"company_id": c["id"], "cik": c["cik"], "ticker": c["ticker"], "cover_ticker": c["cover_ticker"], "name": c["name"], "state": c["state"],
            "sic_code": c["sic_code"], "sic_description": c["sic_description"],
            "old_filing": peers.old_filing(c["filed_date"]), "unlisted": bool(c["unlisted"]),
            "successor": c["successor"] and json.loads(c["successor"]),
            "filing": {"accession_number": c["accession_number"], "form": c["form"], "filed_date": c["filed_date"],
                       "period_end": c["period_end"], "document_url": c["document_url"]}}


def cite(con, c, weights):
    """The stored citation for a company's best passage, or None."""
    text = con.execute("SELECT description_text FROM companies WHERE id = ?", [c["id"]]).fetchone()[0]
    found = peers.passage(text, weights)
    if not found:
        return None
    stored = "SELECT id FROM citations WHERE filing_id = ? AND passage = ?"
    row = con.execute(stored, [c["filing_id"], found]).fetchone()
    if not row:  # only a new passage takes the write lock
        con.execute("INSERT OR IGNORE INTO citations (source_type, filing_id, passage, locator) VALUES ('filing', ?, ?, 'Item 1')",
                    [c["filing_id"], found])
        row = con.execute(stored, [c["filing_id"], found]).fetchone()
    return {"citation_id": row[0], "passage": found, "locator": "Item 1"}


def why(con, idx, s, company_id):
    """Shared words and a passage from each 10-K (the peer's only, for a typed description)."""
    c = idx.companies.get(company_id)
    if not c:
        return {"terms": [], "forms": [], "weak": False, "peer": None, "subject": None}
    terms, weights = idx.shared(s, company_id)
    subject = idx.companies.get(s["subject_company_id"]) if s["subject_company_id"] else None
    return {"terms": terms, "forms": sorted(weights) if terms else [], "weak": len(terms) < 2,
            "peer": cite(con, c, weights) if weights else None,
            "subject": cite(con, subject, weights) if weights and subject else None}


def note(w):
    shared = f"shared terms: {', '.join(w['terms'])}" if w["terms"] else None
    if w["weak"]:
        return "Weak match" + (f"; {shared}" if shared else "")
    return shared and shared[0].upper() + shared[1:]


def selected(con, idx, s):
    scores = dict(idx.scores(s)[0]) if s["subject_company_id"] or s["business_description"] else {}
    out = []
    # fetchall: an open cursor keeps a read lock, and two requests holding one cannot both go on to write (cite)
    for row in con.execute("SELECT * FROM selected_peers WHERE screen_id = ? ORDER BY match_score DESC, company_id", [s["id"]]).fetchall():
        c = idx.companies[row["company_id"]]
        out.append({**public(c), "included": bool(row["included"]), "why_note": row["why_note"],
                    "why_citation_id": row["why_citation_id"], "match_score": scores.get(c["id"]),
                    "why": why(con, idx, s, c["id"])})
    return out


def full(con, s):
    idx = index(con)
    subject = idx.companies.get(s["subject_company_id"]) if s["subject_company_id"] else None
    inputs = con.execute("SELECT metric, value, note FROM subject_inputs WHERE screen_id = ?", [s["id"]])
    out = {**s, "subject_company": public(subject) if subject else None, "subject_inputs": [dict(r) for r in inputs],
           "selected_peers": selected(con, idx, s), "selected_deals": []}
    con.commit()
    return out


# ---- routes

@app.get("/api/v1/deals")
def precedent_deals(date_from: date | None = None, date_to: date | None = None):
    """Read-only, and not tied to a screen: the deals are the same for every subject."""
    return deals.listing(deals.load(), date_from and date_from.isoformat(), date_to and date_to.isoformat())


@app.get("/api/v1/companies")
def companies(q: str = Query(min_length=1, max_length=100), limit: int = Query(20, ge=1, le=50), con: sqlite3.Connection = Depends(connection)):
    idx = index(con)
    like = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    rows = con.execute(
        "SELECT id FROM companies WHERE name LIKE :like ESCAPE '\\' OR former_names LIKE :like ESCAPE '\\' "
        "OR upper(ticker) = upper(:q) ORDER BY coalesce(upper(ticker) = upper(:q), 0) DESC, name LIKE :like_start ESCAPE '\\' DESC, name LIMIT :limit",
        {"like": like, "like_start": like[1:], "q": q.strip(), "limit": limit}).fetchall()
    return {"items": [{"id": r["id"], **public(idx.companies[r["id"]])} for r in rows]}


@app.get("/api/v1/filters")
def filters(con: sqlite3.Connection = Depends(connection)):
    idx = index(con)
    sic, states = {}, {}
    for c in idx.companies.values():
        if c["sic_code"]:
            sic.setdefault(c["sic_code"], [c["sic_description"], 0])[1] += 1
        if c["state"]:
            states[c["state"]] = states.get(c["state"], 0) + 1
    return {"sic": [{"code": k, "description": d, "count": n} for k, (d, n) in sorted(sic.items(), key=lambda x: x[1][0] or x[0])],
            "states": [{"code": k, "count": n} for k, n in sorted(states.items())], "companies": len(idx.companies)}


@app.get("/api/v1/screens")
def list_screens(con: sqlite3.Connection = Depends(connection)):
    rows = con.execute("SELECT s.id, s.name, s.subject_name, s.as_of_date, "
                       "(SELECT count(*) FROM selected_peers p WHERE p.screen_id = s.id AND p.included) AS peer_count "
                       "FROM screens s ORDER BY s.created_at DESC, s.id DESC").fetchall()
    return {"items": [dict(r) for r in rows]}


@app.post("/api/v1/screens", status_code=201)
def create(body: ScreenFields, con: sqlite3.Connection = Depends(connection)):
    fields = check(con, body)
    for key in ("name", "subject_name"):
        if not fields.get(key):
            raise invalid(f"{key} is required.")
    require_query({"subject_company_id": fields.get("subject_company_id"), "business_description": fields.get("business_description", "")})
    fields.setdefault("as_of_date", date.today().isoformat())
    fields.update(created_at=now(), updated_at=now())
    cursor = con.execute(f"INSERT INTO screens ({', '.join(fields)}) VALUES ({', '.join('?' * len(fields))})", list(fields.values()))
    con.commit()
    return full(con, screen(con, cursor.lastrowid))


@app.get("/api/v1/screens/{screen_id}")
def read_screen(screen_id: int, con: sqlite3.Connection = Depends(connection)):
    return full(con, screen(con, screen_id))


@app.patch("/api/v1/screens/{screen_id}")
def change(screen_id: int, body: ScreenFields, con: sqlite3.Connection = Depends(connection)):
    old, fields = screen(con, screen_id), check(con, body)
    require_query({**old, **fields})
    for key in ("name", "subject_name"):
        if key in fields and not fields[key]:
            raise invalid(f"{key} is required.")
    fields["updated_at"] = now()
    con.execute(f"UPDATE screens SET {', '.join(f'{k} = ?' for k in fields)} WHERE id = ?", [*fields.values(), screen_id])
    con.commit()
    return full(con, screen(con, screen_id))


@app.get("/api/v1/screens/{screen_id}/peer-candidates")
def peer_candidates(screen_id: int, limit: int = Query(20, ge=1, le=100), con: sqlite3.Connection = Depends(connection)):
    s, idx = screen(con, screen_id), index(con)
    query, subject = idx.query(s)
    found, counts = idx.candidates(s, limit)
    items = []
    for c, score in found:
        w = why(con, idx, s, c["id"])
        items.append({**public(c), "match_score": score, "why_note": note(w),
                      "why_citation_id": w["peer"]["citation_id"] if w["peer"] else None, "why": w})
    con.commit()
    problem = None
    if not query:
        problem = ("This company's 10-K description could not be read. Start from a typed description instead."
                   if subject else "The description has no words to match on.")
    return {"items": items, **counts, "basis": "company_10k" if subject else "typed_description", "problem": problem}


@app.put("/api/v1/screens/{screen_id}/peers")
def save_peers(screen_id: int, body: Peers, con: sqlite3.Connection = Depends(connection)):
    s, idx = screen(con, screen_id), index(con)
    ids = [i.company_id for i in body.items]
    if len(set(ids)) != len(ids):
        raise invalid("A company is listed twice.")
    scores = dict(idx.scores(s)[0])
    rows = []
    for item in body.items:
        company(con, item.company_id, error=invalid)
        if item.company_id == s["subject_company_id"]:
            raise invalid("The subject cannot be its own peer.")
        if item.why_citation_id is not None:
            owner = con.execute("SELECT f.company_id FROM citations c JOIN filings f ON f.id = c.filing_id WHERE c.id = ?",
                                [item.why_citation_id]).fetchone()
            if not owner or owner[0] != item.company_id:
                raise invalid(f"Citation {item.why_citation_id} is not from company {item.company_id}.")
            why_note, citation = item.why_note, item.why_citation_id
        else:
            w = why(con, idx, s, item.company_id)
            why_note, citation = note(w), w["peer"]["citation_id"] if w["peer"] else None
        rows.append((screen_id, item.company_id, why_note, citation, scores.get(item.company_id), int(item.included)))
    with con:  # all or nothing
        con.execute("DELETE FROM selected_peers WHERE screen_id = ?", [screen_id])
        con.executemany("INSERT INTO selected_peers (screen_id, company_id, why_note, why_citation_id, match_score, included) "
                        "VALUES (?, ?, ?, ?, ?, ?)", rows)
        con.execute("UPDATE screens SET updated_at = ? WHERE id = ?", [now(), screen_id])
    items = selected(con, idx, screen(con, screen_id))
    con.commit()  # citations made while describing the saved peers
    return {"items": items}


# ---- Valuation

@app.get("/api/v1/screens/{screen_id}/valuation")
def read_valuation(screen_id: int, metric: str | None = None, average_method: str | None = None,
                   con: sqlite3.Connection = Depends(connection)):
    s, idx = screen(con, screen_id), index(con)
    metric = metric or s["metric"]
    if metric not in ("ev_ebitda", "ev_revenue", "pe"):
        raise invalid("metric must be ev_ebitda, ev_revenue or pe.")
    average_method = average_method or s["average_method"]
    if average_method not in ("harmonic", "median", "mean"):
        raise invalid("average_method must be harmonic, median or mean.")
    rows = con.execute("SELECT p.company_id, o.company_id IS NULL AS in_average FROM selected_peers p "
                       "LEFT JOIN valuation_left_out o USING (screen_id, company_id) "
                       "WHERE p.screen_id = ? AND p.included ORDER BY p.match_score DESC, p.company_id", [screen_id]).fetchall()
    if not rows:
        raise ApiError(422, "no_peers_selected", "Include at least one peer in Peer Finder first.")
    subject = idx.companies.get(s["subject_company_id"]) if s["subject_company_id"] else None
    return screen_valuation.build(
        s, [(public(idx.companies[r["company_id"]]), bool(r["in_average"])) for r in rows],
        public(subject) if subject else None,
        {r["company_id"]: dict(r) for r in con.execute("SELECT * FROM prices")},
        {r["metric"]: {"value": r["value"], "note": r["note"]}
         for r in con.execute("SELECT * FROM subject_inputs WHERE screen_id = ?", [screen_id])},
        metric, average_method)


@app.get("/api/v1/screens/{screen_id}/export.xlsx")
def export_valuation(screen_id: int, metric: str | None = None, average_method: str | None = None,
                     con: sqlite3.Connection = Depends(connection)):
    """The Valuation as a workbook with live formulas, from the same figures the screen shows."""
    out = read_valuation(screen_id, metric, average_method, con)
    book = export.workbook(out, deals.listing(deals.load()))
    return Response(book, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="assay-valuation-{screen_id}-{out["metric"]}.xlsx"'})


@app.post("/api/v1/companies/{company_id}/prices", status_code=201)
def save_price(company_id: int, body: Price, con: sqlite3.Connection = Depends(connection)):
    company(con, company_id)
    if body.currency != "USD":
        raise invalid("Only USD.")
    if body.price_date > date.today():
        raise invalid("The price date is in the future.")
    row = {"company_id": company_id, "price_date": body.price_date.isoformat(), "close": body.close,
           "note": body.note or "entered by you", "entered_at": now()}
    with con:
        con.execute("INSERT OR REPLACE INTO prices VALUES (:company_id, :price_date, :close, :note, :entered_at)", row)
    return row


@app.delete("/api/v1/companies/{company_id}/prices", status_code=204)
def clear_price(company_id: int, con: sqlite3.Connection = Depends(connection)):
    company(con, company_id)
    with con:
        con.execute("DELETE FROM prices WHERE company_id = ?", [company_id])


@app.post("/api/v1/companies/{company_id}/financials")
def fetch_financials(company_id: int, con: sqlite3.Connection = Depends(connection)):
    company(con, company_id)
    cik = con.execute("SELECT cik FROM companies WHERE id = ?", [company_id]).fetchone()[0]
    try:
        company_data.fetch(cik)
    except EdgarError as e:  # never holds the User-Agent
        raise ApiError(400 if not company_data.configured() else 502, "sec_unavailable", str(e))
    return {"company_id": company_id}


@app.put("/api/v1/screens/{screen_id}/valuation-peers/{company_id}")
def set_in_average(screen_id: int, company_id: int, body: InAverage, con: sqlite3.Connection = Depends(connection)):
    screen(con, screen_id)
    if not con.execute("SELECT 1 FROM selected_peers WHERE screen_id = ? AND company_id = ? AND included",
                       [screen_id, company_id]).fetchone():
        raise ApiError(404, "not_found", f"Company {company_id} is not a peer on this screen.")
    with con:
        con.execute("DELETE FROM valuation_left_out WHERE screen_id = ? AND company_id = ?", [screen_id, company_id])
        if not body.in_average:
            con.execute("INSERT INTO valuation_left_out VALUES (?, ?)", [screen_id, company_id])
    return {"company_id": company_id, "in_average": body.in_average}


@app.put("/api/v1/screens/{screen_id}/subject-inputs")
def save_subject_inputs(screen_id: int, body: SubjectInputs, con: sqlite3.Connection = Depends(connection)):
    if screen(con, screen_id)["subject_company_id"]:
        raise invalid("This subject is a public company: its own filings are used.")
    seen = set()
    for i in body.items:
        if i.metric not in screen_valuation.INPUTS or i.metric in seen:
            raise invalid(f"Unknown or repeated figure: {i.metric}.")
        seen.add(i.metric)
        if i.metric in screen_valuation.SHARES and (i.value < 0 or (i.metric == "shares_outstanding" and i.value == 0)):
            raise invalid(f"{i.metric} must be above zero." if i.metric == "shares_outstanding" else f"{i.metric} cannot be negative.")
    with con:
        con.execute("DELETE FROM subject_inputs WHERE screen_id = ?", [screen_id])
        con.executemany("INSERT INTO subject_inputs VALUES (?, ?, ?, ?)", [(screen_id, i.metric, i.value, i.note) for i in body.items])
    return {"items": [i.model_dump() for i in body.items]}


# ---- the built screen

DIST = db.ROOT / "dist"


@app.get("/app")
def app_page():
    if not (DIST / "app.html").exists():
        raise ApiError(404, "not_found", "The screen is not built. Run: npm run build")
    return FileResponse(DIST / "app.html")


if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True))
