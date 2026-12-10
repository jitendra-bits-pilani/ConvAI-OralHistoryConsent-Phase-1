"""
Synthetic seed data. All narrators, interviews and consent forms below are
made up by the team for testing - no real people or real archive records.

We tried to cover the interesting cases on purpose:
  - normal active consent with a short-quote limit         (OH-2019-003)
  - same narrator has two interviews -> ambiguity testing   (OH-2019-003 / OH-2020-011)
  - broad consent incl. broadcast, with earlier clearances  (OH-2021-007)
  - embargoed interview                                     (OH-2022-015)
  - consent already withdrawn                               (OH-2018-002)
  - everything allowed incl. commercial                     (OH-2023-020)
  - legacy interview with no consent form at all            (OH-2017-009)

Owner: Sravani Saluru
"""
import json

from .db import now_str

NARRATORS = [
    ("N001", "Meera Kulkarni", "Narrator M", "Textile mill workers, Mumbai"),
    ("N002", "Joseph DSouza", "Narrator J", "Fishing village, Konkan coast"),
    ("N003", "Harpreet Gill", "Narrator H", "Partition-era families, Punjab"),
    ("N004", "Anil Verma", "Narrator A", "Railway workshop, Jamalpur"),
    ("N005", "Lakshmi Iyer", "Narrator L", "Temple music, Thanjavur"),
    ("N006", "Rafiq Shaikh", "Narrator R", "Dockworkers, Kolkata"),
]

INTERVIEWS = [
    ("OH-2019-003", "N001", "The 1982 mill strike", "2019-08-14", "Labour Histories",
     "Memories of the Great Bombay Textile Strike and its effect on families."),
    ("OH-2020-011", "N001", "Starting a women's cooperative bank", "2020-02-02", "Labour Histories",
     "How a group of mill workers' wives set up a savings cooperative."),
    ("OH-2021-007", "N002", "Rebuilding after the 2004 tsunami", "2021-11-20", "Coastal Lives",
     "Boats, debts and rebuilding a fishing village."),
    ("OH-2022-015", "N003", "Crossing the border in 1947", "2022-06-30", "Partition Voices",
     "Childhood memories of migration during Partition."),
    ("OH-2018-002", "N004", "Forty years in the loco shed", "2018-03-09", "Railway Workers",
     "Daily work and union life in a steam locomotive workshop."),
    ("OH-2023-020", "N005", "Nagaswaram lessons from my grandfather", "2023-01-17", "Living Traditions",
     "Learning temple music in a hereditary family of musicians."),
    ("OH-2017-009", "N006", "Night shifts at the docks", "2017-12-01", "Labour Histories",
     "Cargo handling and the 1990s port strikes. (Legacy tape - consent form missing.)"),
]

# interview_id, version, signed_on, media, audiences, quote_scope, max_words, attribution, embargo, status, note
CONSENTS = [
    ("OH-2019-003", 1, "2019-08-14", "audio,transcript", "research,education,exhibition,public_web",
     "short", 50, "named", None, "active", "Original release form"),
    ("OH-2020-011", 1, "2020-02-02", "audio,video,transcript", "research,education",
     "extended", 200, "pseudonym", None, "active", "Original release form"),
    ("OH-2021-007", 1, "2021-11-20", "audio,transcript,photo",
     "research,education,exhibition,public_web,broadcast", "extended", 150, "named", None, "active",
     "Original release form"),
    ("OH-2022-015", 1, "2022-06-30", "transcript", "research", "short", 30, "anonymous", "2027-06-30",
     "active", "Narrator asked for 5 year embargo"),
    ("OH-2018-002", 1, "2018-03-09", "audio,transcript", "research,education,public_web", "extended", 120,
     "named", None, "superseded", "Original release form"),
    ("OH-2018-002", 2, "2024-05-02", "audio,transcript", "research,education,public_web", "extended", 120,
     "named", None, "withdrawn", "Family withdrew consent after narrator passed away"),
    ("OH-2023-020", 1, "2023-01-17", "audio,video,transcript,photo",
     "research,education,exhibition,public_web,broadcast,commercial", "full", 100000, "named", None,
     "active", "Full release incl. commercial use"),
]

# a couple of older clearances so that withdrawal has something to revoke
OLD_REQUESTS = [
    ("REQ-0001", "OH-2021-007", "researcher", "Coastal Lives website feature", "transcript", "public_web", 60,
     "named", "2025-01-10", "APPROVED", "cleared", ["All consent checks passed (v1)."], [], 1),
    ("REQ-0002", "OH-2021-007", "curator", "Museum exhibition audio booth", "audio", "exhibition", 0,
     "named", "2025-03-01", "APPROVED", "cleared", ["All consent checks passed (v1)."], [], 1),
    ("REQ-0003", "OH-2019-003", "teacher", "Class reading pack", "transcript", "education", 40,
     "named", "2025-02-15", "APPROVED", "cleared", ["All consent checks passed (v1)."], [], 1),
]


def load_seed(conn):
    ts = now_str()
    conn.executemany("INSERT INTO narrators VALUES (?,?,?,?)", NARRATORS)
    conn.executemany("INSERT INTO interviews VALUES (?,?,?,?,?,?)", INTERVIEWS)
    for c in CONSENTS:
        conn.execute(
            """INSERT INTO consent_records
               (interview_id, version, signed_on, media_allowed, audiences_allowed, quote_scope,
                max_quote_words, attribution, embargo_until, status, change_note, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (*c, ts),
        )
    for r in OLD_REQUESTS:
        (rid, iid, role, purpose, media, aud, words, attr, use_date, decision, status,
         reasons, conds, ver) = r
        conn.execute(
            """INSERT INTO use_requests
               (request_id, session_id, interview_id, requester_role, purpose, media, audience,
                quote_words, attribution, use_date, decision, status, reasons, conditions,
                consent_version, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (rid, "seed", iid, role, purpose, media, aud, words, attr, use_date, decision, status,
             json.dumps(reasons), json.dumps(conds), ver, ts, ts),
        )
    conn.execute(
        "INSERT INTO audit_log (logged_at, actor, action, target, status, detail) VALUES (?,?,?,?,?,?)",
        (ts, "system", "seed_database", "all", "EXECUTED", "Loaded synthetic seed data"),
    )
    conn.commit()
