"""
SQLite data layer for the consent assistant.

Tables:
  narrators, interviews       -> the archive itself (synthetic data only)
  consent_records             -> versioned consent forms, never updated in place
                                 (a withdrawal = new version, old one is 'superseded')
  use_requests                -> every clearance decision we make, with reasons
  audit_log                   -> who did what and whether it actually worked
  sessions, turns             -> conversation state so multi-turn survives restarts

Owner: Sravani Saluru (data layer + tools)
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from . import config

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS narrators (
    narrator_id   TEXT PRIMARY KEY,
    full_name     TEXT NOT NULL,
    pseudonym     TEXT,
    community     TEXT
);

CREATE TABLE IF NOT EXISTS interviews (
    interview_id  TEXT PRIMARY KEY,
    narrator_id   TEXT NOT NULL REFERENCES narrators(narrator_id),
    title         TEXT NOT NULL,
    recorded_on   TEXT,
    collection    TEXT,
    summary       TEXT
);

CREATE TABLE IF NOT EXISTS consent_records (
    consent_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    interview_id      TEXT NOT NULL REFERENCES interviews(interview_id),
    version           INTEGER NOT NULL,
    signed_on         TEXT NOT NULL,
    media_allowed     TEXT NOT NULL,      -- comma list: audio,video,transcript,photo
    audiences_allowed TEXT NOT NULL,      -- comma list: research,education,exhibition,public_web,broadcast,commercial
    quote_scope       TEXT NOT NULL,      -- none | short | extended | full
    max_quote_words   INTEGER NOT NULL DEFAULT 0,
    attribution       TEXT NOT NULL,      -- named | pseudonym | anonymous
    embargo_until     TEXT,
    status            TEXT NOT NULL,      -- active | withdrawn | superseded
    change_note       TEXT,
    created_at        TEXT NOT NULL,
    UNIQUE (interview_id, version)
);

CREATE TABLE IF NOT EXISTS use_requests (
    request_id      TEXT PRIMARY KEY,
    session_id      TEXT,
    interview_id    TEXT NOT NULL,
    requester_role  TEXT,
    purpose         TEXT,
    media           TEXT,
    audience        TEXT,
    quote_words     INTEGER,
    attribution     TEXT,
    use_date        TEXT,
    decision        TEXT NOT NULL,      -- APPROVED | APPROVED_WITH_CONDITIONS | DENIED | NEEDS_REVIEW
    status          TEXT NOT NULL,      -- cleared | denied | pending_approval | revoked
    reasons         TEXT,               -- json list
    conditions      TEXT,               -- json list
    consent_version INTEGER,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    log_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    logged_at  TEXT NOT NULL,
    actor      TEXT,
    action     TEXT NOT NULL,
    target     TEXT,
    status     TEXT NOT NULL,          -- EXECUTED | SIMULATED | FAILED | PENDING_APPROVAL
    detail     TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id  TEXT PRIMARY KEY,
    state_json  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS turns (
    turn_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL,
    speaker     TEXT NOT NULL,         -- user | bot
    message     TEXT NOT NULL,
    intent      TEXT,
    created_at  TEXT NOT NULL
);
"""


def now_str():
    return datetime.now().isoformat(timespec="seconds")


def get_conn(db_path=None):
    path = db_path or config.DB_PATH
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn, seed=True):
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    if seed:
        already = conn.execute("SELECT COUNT(*) FROM interviews").fetchone()[0]
        if already == 0:
            from .seed_data import load_seed
            load_seed(conn)


def _split(csv_text):
    return [x for x in (csv_text or "").split(",") if x]


def consent_row_to_dict(row):
    if row is None:
        return None
    d = dict(row)
    d["media_allowed"] = _split(d["media_allowed"])
    d["audiences_allowed"] = _split(d["audiences_allowed"])
    return d


# ---------------- archive lookups ----------------

def get_interview(conn, interview_id):
    row = conn.execute(
        """SELECT i.*, n.full_name, n.pseudonym, n.community
           FROM interviews i JOIN narrators n ON n.narrator_id = i.narrator_id
           WHERE i.interview_id = ?""",
        (interview_id.upper(),),
    ).fetchone()
    return dict(row) if row else None


def list_interviews(conn):
    rows = conn.execute(
        """SELECT i.interview_id, i.title, i.recorded_on, i.collection, n.full_name, n.pseudonym
           FROM interviews i JOIN narrators n ON n.narrator_id = i.narrator_id
           ORDER BY i.interview_id"""
    ).fetchall()
    return [dict(r) for r in rows]


def find_interviews_by_name(conn, name_fragment):
    # used when user says "Meera's interview" instead of the ID
    like = f"%{name_fragment.lower()}%"
    rows = conn.execute(
        """SELECT i.interview_id, i.title, n.full_name
           FROM interviews i JOIN narrators n ON n.narrator_id = i.narrator_id
           WHERE lower(n.full_name) LIKE ? OR lower(i.title) LIKE ?
           ORDER BY i.interview_id""",
        (like, like),
    ).fetchall()
    return [dict(r) for r in rows]


def all_narrator_first_names(conn):
    rows = conn.execute("SELECT full_name FROM narrators").fetchall()
    return sorted({r["full_name"].split()[0].lower() for r in rows})


# ---------------- consent records ----------------

def get_current_consent(conn, interview_id):
    """Latest consent version that isn't superseded (can be active or withdrawn)."""
    row = conn.execute(
        """SELECT * FROM consent_records
           WHERE interview_id = ? AND status != 'superseded'
           ORDER BY version DESC LIMIT 1""",
        (interview_id.upper(),),
    ).fetchone()
    return consent_row_to_dict(row)


def get_consent_history(conn, interview_id):
    rows = conn.execute(
        "SELECT * FROM consent_records WHERE interview_id = ? ORDER BY version",
        (interview_id.upper(),),
    ).fetchall()
    return [consent_row_to_dict(r) for r in rows]


def insert_consent_version(conn, interview_id, new_values, change_note):
    """Supersede the current version and write a new one. Caller handles commit."""
    current = get_current_consent(conn, interview_id)
    next_version = (current["version"] + 1) if current else 1
    if current:
        conn.execute(
            "UPDATE consent_records SET status = 'superseded' WHERE consent_id = ?",
            (current["consent_id"],),
        )
    merged = dict(current or {})
    merged["signed_on"] = now_str()[:10]  # new version is effective from today
    merged.update(new_values)
    conn.execute(
        """INSERT INTO consent_records
           (interview_id, version, signed_on, media_allowed, audiences_allowed, quote_scope,
            max_quote_words, attribution, embargo_until, status, change_note, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            interview_id.upper(),
            next_version,
            merged.get("signed_on") or now_str()[:10],
            ",".join(merged.get("media_allowed", [])),
            ",".join(merged.get("audiences_allowed", [])),
            merged.get("quote_scope", "none"),
            int(merged.get("max_quote_words", 0)),
            merged.get("attribution", "anonymous"),
            merged.get("embargo_until"),
            merged.get("status", "active"),
            change_note,
            now_str(),
        ),
    )
    return next_version


# ---------------- use requests ----------------

def next_request_id(conn):
    row = conn.execute("SELECT request_id FROM use_requests ORDER BY request_id DESC LIMIT 1").fetchone()
    last_num = int(row["request_id"].split("-")[1]) if row else 0
    return f"REQ-{last_num + 1:04d}"


def insert_use_request(conn, req):
    ts = now_str()
    conn.execute(
        """INSERT INTO use_requests
           (request_id, session_id, interview_id, requester_role, purpose, media, audience,
            quote_words, attribution, use_date, decision, status, reasons, conditions,
            consent_version, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            req["request_id"], req.get("session_id"), req["interview_id"], req.get("requester_role"),
            req.get("purpose"), req.get("media"), req.get("audience"), req.get("quote_words"),
            req.get("attribution"), req.get("use_date"), req["decision"], req["status"],
            json.dumps(req.get("reasons", [])), json.dumps(req.get("conditions", [])),
            req.get("consent_version"), ts, ts,
        ),
    )


def _request_row(row):
    if row is None:
        return None
    d = dict(row)
    d["reasons"] = json.loads(d["reasons"] or "[]")
    d["conditions"] = json.loads(d["conditions"] or "[]")
    return d


def get_use_request(conn, request_id):
    row = conn.execute("SELECT * FROM use_requests WHERE request_id = ?", (request_id.upper(),)).fetchone()
    return _request_row(row)


def list_use_requests(conn, interview_id=None, status=None):
    sql = "SELECT * FROM use_requests WHERE 1=1"
    params = []
    if interview_id:
        sql += " AND interview_id = ?"
        params.append(interview_id.upper())
    if status:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY request_id"
    return [_request_row(r) for r in conn.execute(sql, params).fetchall()]


def update_request_status(conn, request_id, new_status, extra_reason=None):
    req = get_use_request(conn, request_id)
    reasons = req["reasons"] if req else []
    if extra_reason:
        reasons.append(extra_reason)
    conn.execute(
        "UPDATE use_requests SET status = ?, reasons = ?, updated_at = ? WHERE request_id = ?",
        (new_status, json.dumps(reasons), now_str(), request_id.upper()),
    )


# ---------------- audit + sessions ----------------

def write_audit(conn, actor, action, target, status, detail=""):
    conn.execute(
        "INSERT INTO audit_log (logged_at, actor, action, target, status, detail) VALUES (?,?,?,?,?,?)",
        (now_str(), actor, action, target, status, detail),
    )


def get_audit(conn, limit=50):
    rows = conn.execute("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def load_session(conn, session_id):
    row = conn.execute("SELECT state_json FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    return json.loads(row["state_json"]) if row else None


def save_session(conn, session_id, state):
    conn.execute(
        """INSERT INTO sessions (session_id, state_json, updated_at) VALUES (?,?,?)
           ON CONFLICT(session_id) DO UPDATE SET state_json = excluded.state_json,
                                                updated_at = excluded.updated_at""",
        (session_id, json.dumps(state), now_str()),
    )
    conn.commit()


def add_turn(conn, session_id, speaker, message, intent=None):
    conn.execute(
        "INSERT INTO turns (session_id, speaker, message, intent, created_at) VALUES (?,?,?,?,?)",
        (session_id, speaker, message, intent, now_str()),
    )
    conn.commit()


def get_turns(conn, session_id):
    rows = conn.execute(
        "SELECT speaker, message, intent, created_at FROM turns WHERE session_id = ? ORDER BY turn_id",
        (session_id,),
    ).fetchall()
    return [dict(r) for r in rows]
