"""Unit tests for the consent rule engine (Navin Kumar)."""
from oralbot import db
from oralbot.consent_rules import evaluate_use_request, find_requests_broken_by, FULL_TRANSCRIPT


def _req(**kw):
    base = {"media": "transcript", "audience": "education", "quote_words": 40, "attribution": None, "use_date": None}
    base.update(kw)
    return base


def test_short_quote_within_limit_is_approved(conn):
    consent = db.get_current_consent(conn, "OH-2019-003")
    res = evaluate_use_request(consent, _req(quote_words=40), today="2026-01-01")
    assert res["outcome"] == "APPROVED"
    assert res["consent_version"] == 1


def test_quote_over_limit_is_denied_with_suggestion(conn):
    consent = db.get_current_consent(conn, "OH-2019-003")
    res = evaluate_use_request(consent, _req(quote_words=80))
    assert res["outcome"] == "DENIED"
    assert "over the short-quote limit of 50" in res["reasons"][0]
    assert any("50 words" in s for s in res["suggestions"])


def test_audience_not_in_consent_is_denied(conn):
    consent = db.get_current_consent(conn, "OH-2020-011")
    res = evaluate_use_request(consent, _req(media="audio", audience="exhibition", quote_words=None))
    assert res["outcome"] == "DENIED"
    assert "museum exhibition" in res["reasons"][0]


def test_media_not_in_consent_is_denied(conn):
    consent = db.get_current_consent(conn, "OH-2021-007")
    res = evaluate_use_request(consent, _req(media="video", audience="research", quote_words=None))
    assert res["outcome"] == "DENIED"
    assert "'video'" in res["reasons"][0]


def test_embargo_blocks_until_date(conn):
    consent = db.get_current_consent(conn, "OH-2022-015")
    before = evaluate_use_request(consent, _req(audience="research", quote_words=20), today="2026-12-01")
    after = evaluate_use_request(consent, _req(audience="research", quote_words=20, use_date="2028-01-01"))
    assert before["outcome"] == "DENIED" and "embargo" in before["reasons"][0]
    # after embargo it is fine, but must stay anonymous
    assert after["outcome"] == "APPROVED_WITH_CONDITIONS"
    assert any("name" in c for c in after["conditions"])


def test_withdrawn_consent_denies_everything(conn):
    consent = db.get_current_consent(conn, "OH-2018-002")
    res = evaluate_use_request(consent, _req(audience="research", quote_words=5))
    assert res["outcome"] == "DENIED"
    assert "withdrawn" in res["reasons"][0].lower()


def test_no_consent_on_file(conn):
    consent = db.get_current_consent(conn, "OH-2017-009")
    assert consent is None
    res = evaluate_use_request(consent, _req())
    assert res["outcome"] == "DENIED"
    assert res["consent_version"] is None


def test_broadcast_needs_review_even_if_allowed(conn):
    consent = db.get_current_consent(conn, "OH-2021-007")
    res = evaluate_use_request(consent, _req(media="audio", audience="broadcast", quote_words=None))
    assert res["outcome"] == "NEEDS_REVIEW"


def test_full_transcript_needs_full_scope(conn):
    limited = db.get_current_consent(conn, "OH-2021-007")
    full = db.get_current_consent(conn, "OH-2023-020")
    assert evaluate_use_request(limited, _req(quote_words=FULL_TRANSCRIPT))["outcome"] == "DENIED"
    assert evaluate_use_request(full, _req(quote_words=FULL_TRANSCRIPT))["outcome"] == "APPROVED"


def test_named_credit_on_pseudonym_consent_becomes_condition(conn):
    consent = db.get_current_consent(conn, "OH-2020-011")
    res = evaluate_use_request(consent, _req(audience="research", quote_words=100, attribution="named"))
    assert res["outcome"] == "APPROVED_WITH_CONDITIONS"
    assert "pseudonym" in res["conditions"][0]


def test_partial_withdrawal_breaks_only_affected_clearances(conn):
    db.insert_consent_version(conn, "OH-2021-007",
                              {"audiences_allowed": ["research", "education", "exhibition", "broadcast"]},
                              "test withdrawal of public_web")
    new_consent = db.get_current_consent(conn, "OH-2021-007")
    history = db.get_consent_history(conn, "OH-2021-007")
    broken = find_requests_broken_by(new_consent, db.list_use_requests(conn, "OH-2021-007"), history)
    ids = [b[0] for b in broken]
    assert ids == ["REQ-0001"]           # website feature is broken
    assert "REQ-0002" not in ids         # exhibition audio still fine
    assert "withdrawn" in broken[0][1]
