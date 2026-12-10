"""Tests for the tool layer and DB (Sravani Saluru).
Main thing we check: the status returned matches what really happened."""
from oralbot import config, db, tools


def test_check_and_record_use_saves_request(conn):
    res = tools.check_and_record_use(conn, "t1", "teacher", {
        "interview_id": "OH-2019-003", "media": "transcript", "audience": "education", "quote_words": 30})
    assert res.status == tools.EXECUTED
    saved = db.get_use_request(conn, res.data["request_id"])
    assert saved["status"] == "cleared" and saved["decision"] == "APPROVED"


def test_review_audience_returns_pending_approval(conn):
    res = tools.check_and_record_use(conn, "t1", "researcher", {
        "interview_id": "OH-2021-007", "media": "audio", "audience": "broadcast"})
    assert res.status == tools.PENDING_APPROVAL
    assert db.get_use_request(conn, res.data["request_id"])["status"] == "pending_approval"


def test_partial_withdrawal_creates_version_and_revokes(conn):
    res = tools.record_withdrawal(conn, "archivist", "OH-2021-007", audiences=["public_web"])
    assert res.status == tools.EXECUTED
    assert res.data["new_version"] == 2
    assert res.data["revoked"] == ["REQ-0001"]
    hist = db.get_consent_history(conn, "OH-2021-007")
    assert [h["status"] for h in hist] == ["superseded", "active"]
    assert "public_web" not in hist[-1]["audiences_allowed"]
    assert db.get_use_request(conn, "REQ-0001")["status"] == "revoked"
    assert db.get_use_request(conn, "REQ-0002")["status"] == "cleared"


def test_full_withdrawal_revokes_everything(conn):
    res = tools.record_withdrawal(conn, "archivist", "OH-2021-007", full=True)
    assert res.status == tools.EXECUTED
    assert sorted(res.data["revoked"]) == ["REQ-0001", "REQ-0002"]
    assert db.get_current_consent(conn, "OH-2021-007")["status"] == "withdrawn"


def test_withdrawal_db_failure_is_reported_and_rolled_back(conn, monkeypatch):
    def broken_insert(*a, **kw):
        raise RuntimeError("disk I/O error (simulated)")
    monkeypatch.setattr(db, "insert_consent_version", broken_insert)
    res = tools.record_withdrawal(conn, "archivist", "OH-2021-007", audiences=["public_web"])
    assert res.status == tools.FAILED
    assert "could NOT be saved" in res.message
    # nothing changed
    cur = db.get_current_consent(conn, "OH-2021-007")
    assert cur["version"] == 1 and "public_web" in cur["audiences_allowed"]
    assert db.get_use_request(conn, "REQ-0001")["status"] == "cleared"
    assert db.get_audit(conn, 1)[0]["status"] == tools.FAILED


def test_withdrawing_something_not_granted_changes_nothing(conn):
    res = tools.record_withdrawal(conn, "archivist", "OH-2019-003", audiences=["commercial"])
    assert res.status == tools.FAILED
    assert db.get_current_consent(conn, "OH-2019-003")["version"] == 1


def test_only_archivist_can_approve_and_recheck_happens(conn):
    pending = tools.check_and_record_use(conn, "t1", "researcher", {
        "interview_id": "OH-2021-007", "media": "audio", "audience": "broadcast"}).data["request_id"]
    assert tools.approve_pending_request(conn, "researcher", pending).status == tools.FAILED
    ok = tools.approve_pending_request(conn, "archivist", pending)
    assert ok.status == tools.EXECUTED
    assert db.get_use_request(conn, pending)["status"] == "cleared"


def test_approval_denied_if_consent_changed_meanwhile(conn):
    pending = tools.check_and_record_use(conn, "t1", "researcher", {
        "interview_id": "OH-2021-007", "media": "audio", "audience": "broadcast"}).data["request_id"]
    # the pending one gets revoked by the withdrawal itself...
    tools.record_withdrawal(conn, "archivist", "OH-2021-007", audiences=["broadcast"])
    res = tools.approve_pending_request(conn, "archivist", pending)
    assert res.status == tools.FAILED
    assert db.get_use_request(conn, pending)["status"] == "revoked"


def test_notify_is_simulated_and_export_fails_cleanly(conn, monkeypatch):
    n = tools.notify_narrator(conn, "curator", "OH-2019-003", "hello")
    assert n.status == tools.SIMULATED and "No real message" in n.message
    monkeypatch.setattr(config, "MEDIA_EXPORT_ENABLED", False)
    e = tools.export_media_clip(conn, "curator", "OH-2019-003")
    assert e.status == tools.FAILED and "not available" in e.message


def test_session_state_persists(conn):
    db.save_session(conn, "abc", {"last_interview_id": "OH-2019-003"})
    assert db.load_session(conn, "abc")["last_interview_id"] == "OH-2019-003"
