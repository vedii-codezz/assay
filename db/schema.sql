-- SQLite, single user. Only the Peer Finder tables of docs/DATA_MODEL.md.
CREATE TABLE IF NOT EXISTS companies (
  id                    integer PRIMARY KEY,
  cik                   text NOT NULL UNIQUE,
  ticker                text,     -- from SEC's company files: used to search and match
  cover_ticker          text,     -- from a 10-K cover page, not yet checked: shown only
  unlisted              integer NOT NULL DEFAULT 0,  -- the symbol is not in SEC's current ticker list
  successor             text,     -- json: the company an 8-K12B shows replaced this one, with its passage
  name                  text NOT NULL,
  former_names          text NOT NULL DEFAULT '',
  state                 text,     -- US state code, or the country / province name
  sic_code              text,
  sic_description       text,
  description_text      text NOT NULL DEFAULT '',
  description_filing_id integer REFERENCES filings,
  word_counts           text NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS filings (
  id               integer PRIMARY KEY,
  company_id       integer NOT NULL REFERENCES companies,
  accession_number text NOT NULL,
  form             text NOT NULL,
  filed_date       text NOT NULL,
  period_end       text,
  document_url     text NOT NULL,
  UNIQUE (company_id, accession_number)
);

CREATE TABLE IF NOT EXISTS citations (
  id           integer PRIMARY KEY,
  source_type  text NOT NULL CHECK (source_type IN ('filing','price_provider','user_input')),
  filing_id    integer REFERENCES filings,
  passage      text,
  locator      text,
  retrieved_at text NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  CHECK (source_type <> 'filing' OR filing_id IS NOT NULL),
  UNIQUE (filing_id, passage)
);

CREATE TABLE IF NOT EXISTS screens (
  id                   integer PRIMARY KEY,
  name                 text NOT NULL,
  subject_name         text NOT NULL,
  subject_company_id   integer REFERENCES companies,
  business_description text NOT NULL DEFAULT '',
  currency             text NOT NULL DEFAULT 'USD',
  sic_codes            text NOT NULL DEFAULT '[]',  -- JSON list
  states               text NOT NULL DEFAULT '[]',  -- JSON list
  as_of_date           text NOT NULL,
  average_method       text NOT NULL DEFAULT 'harmonic'
                         CHECK (average_method IN ('harmonic','median','mean')),
  metric               text NOT NULL DEFAULT 'ev_ebitda'  -- the multiple Valuation shows
                         CHECK (metric IN ('ev_ebitda','ev_revenue','pe')),
  created_at           text NOT NULL,
  updated_at           text NOT NULL
);

CREATE TABLE IF NOT EXISTS selected_peers (
  screen_id       integer NOT NULL REFERENCES screens ON DELETE CASCADE,
  company_id      integer NOT NULL REFERENCES companies,
  why_note        text,     -- NULL: added by hand, nothing in common to quote
  why_citation_id integer REFERENCES citations,
  match_score     real,
  included        integer NOT NULL DEFAULT 1,
  PRIMARY KEY (screen_id, company_id)
);

-- the current price a person typed for each company
CREATE TABLE IF NOT EXISTS prices (
  company_id integer PRIMARY KEY REFERENCES companies,
  price_date text NOT NULL,
  close      real NOT NULL CHECK (close > 0),
  note       text NOT NULL,
  entered_at text NOT NULL
);

-- figures typed for a private subject
CREATE TABLE IF NOT EXISTS subject_inputs (
  screen_id integer NOT NULL REFERENCES screens ON DELETE CASCADE,
  metric    text NOT NULL,
  value     real NOT NULL,
  note      text NOT NULL,
  PRIMARY KEY (screen_id, metric)
);

-- peers shown on Valuation but left out of its averages; its own table, so saving the Peer Finder selection keeps it
CREATE TABLE IF NOT EXISTS valuation_left_out (
  screen_id  integer NOT NULL REFERENCES screens ON DELETE CASCADE,
  company_id integer NOT NULL REFERENCES companies,
  PRIMARY KEY (screen_id, company_id)
);

-- company names to remove and ordinary words, for typed descriptions
CREATE TABLE IF NOT EXISTS meta (key text PRIMARY KEY, value text NOT NULL);
