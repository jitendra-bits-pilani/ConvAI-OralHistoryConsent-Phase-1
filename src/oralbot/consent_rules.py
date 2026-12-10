"""
Consent rule engine.

Given the current consent record of an interview and a proposed use
(media + audience + how much is quoted + how the narrator is credited),
decide if the use is allowed and WHY.

We kept this deterministic on purpose (no LLM here): an archive has to be
able to explain every yes/no later, and the same input must always give the
same answer. The dialogue layer only turns the result into a sentence.

Outcomes:
  APPROVED                  - all checks pass
  APPROVED_WITH_CONDITIONS  - allowed but e.g. must use pseudonym
  NEEDS_REVIEW              - consent allows it but audience needs archivist sign-off
  DENIED                    - at least one hard rule fails (all failures are listed)

Owner: Navin Kumar
"""
from datetime import date

from . import config

VALID_MEDIA = ["audio", "video", "transcript", "photo"]
VALID_AUDIENCES = ["research", "education", "exhibition", "public_web", "broadcast", "commercial"]

# higher number = narrator is more identifiable
ATTRIBUTION_LEVEL = {"anonymous": 0, "pseudonym": 1, "named": 2}

FULL_TRANSCRIPT = -1  # special value for quote_words meaning "the whole thing"

NICE_AUDIENCE = {
    "research": "academic research",
    "education": "teaching / classroom",
    "exhibition": "museum exhibition",
    "public_web": "public website / online",
    "broadcast": "radio / TV / podcast broadcast",
    "commercial": "commercial product",
}


def _to_date(val):
    if val is None:
        return None
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _when_was_removed(history, field, value):
    """Look through older versions to see if `value` used to be allowed and
    find the version where it got removed. Returns (version, date) or None."""
    if not history:
        return None
    was_allowed = False
    for ver in history:  # history is sorted by version asc
        if value in ver.get(field, []):
            was_allowed = True
        elif was_allowed:
            return ver["version"], ver["signed_on"]
    return None


def evaluate_use_request(consent, request, history=None, today=None):
    """
    consent : dict from db.get_current_consent (or None)
    request : dict with media, audience, quote_words, attribution, use_date
    history : optional list of all consent versions (to explain withdrawals)
    """
    today = _to_date(today) or date.today()
    reasons_fail = []
    reasons_ok = []
    conditions = []
    suggestions = []

    if consent is None:
        return {
            "outcome": "DENIED",
            "reasons": ["No consent form is on file for this interview, so no use can be cleared."],
            "conditions": [],
            "suggestions": ["Contact the archive team to trace or re-collect the release form."],
            "consent_version": None,
        }

    version = consent["version"]

    # 1. full withdrawal beats everything
    if consent["status"] == "withdrawn":
        return {
            "outcome": "DENIED",
            "reasons": [
                f"Consent was withdrawn (version {version}, effective {consent['signed_on']}). "
                f"Note: {consent.get('change_note') or 'no note'}."
            ],
            "conditions": [],
            "suggestions": ["Withdrawn interviews cannot be used for any new purpose."],
            "consent_version": version,
        }

    media = request.get("media")
    audience = request.get("audience")
    quote_words = request.get("quote_words")
    use_date = _to_date(request.get("use_date")) or today

    # 2. embargo
    embargo = _to_date(consent.get("embargo_until"))
    if embargo and use_date <= embargo:
        reasons_fail.append(f"Interview is under embargo until {embargo.isoformat()}.")
        suggestions.append(f"Plan the use after {embargo.isoformat()} and ask again.")
    elif embargo:
        reasons_ok.append(f"Embargo ended on {embargo.isoformat()}.")

    # 3. media
    if media not in consent["media_allowed"]:
        removed = _when_was_removed(history, "media_allowed", media)
        if removed:
            reasons_fail.append(f"'{media}' use was withdrawn in consent version {removed[0]} ({removed[1]}).")
        else:
            reasons_fail.append(f"Consent does not cover '{media}' (allowed: {', '.join(consent['media_allowed'])}).")
    else:
        reasons_ok.append(f"Media '{media}' is permitted.")

    # 4. audience
    if audience not in consent["audiences_allowed"]:
        removed = _when_was_removed(history, "audiences_allowed", audience)
        nice = NICE_AUDIENCE.get(audience, audience)
        if removed:
            reasons_fail.append(
                f"Use for {nice} was withdrawn by the narrator in consent version {removed[0]} ({removed[1]})."
            )
        else:
            reasons_fail.append(
                f"Consent does not cover {nice} (allowed: {', '.join(consent['audiences_allowed'])})."
            )
    else:
        reasons_ok.append(f"Audience '{audience}' is permitted.")

    # 5. quotation scope - only matters for text quotes
    if media == "transcript" and quote_words is not None:
        scope = consent["quote_scope"]
        max_words = consent["max_quote_words"]
        if scope == "none":
            reasons_fail.append("Narrator did not allow any quotation from the transcript.")
        elif quote_words == FULL_TRANSCRIPT:
            if scope != "full":
                reasons_fail.append(
                    f"Full transcript release needs 'full' scope, but consent only allows {scope} quotes "
                    f"(max {max_words} words)."
                )
                suggestions.append(f"Use excerpts of at most {max_words} words instead.")
            else:
                reasons_ok.append("Full transcript release is permitted.")
        elif quote_words > max_words:
            reasons_fail.append(
                f"Quote of {quote_words} words is over the {scope}-quote limit of {max_words} words."
            )
            suggestions.append(f"Trim the quote to {max_words} words or fewer and it can be re-checked.")
        else:
            reasons_ok.append(f"Quote length {quote_words} words is within the {max_words}-word limit.")

    # 6. attribution - this is a condition, not a hard fail
    wanted_attr = request.get("attribution") or consent["attribution"]
    allowed_attr = consent["attribution"]
    if ATTRIBUTION_LEVEL.get(wanted_attr, 0) > ATTRIBUTION_LEVEL[allowed_attr]:
        conditions.append(
            f"Narrator must be credited as '{allowed_attr}' (not '{wanted_attr}')."
        )
    if allowed_attr == "pseudonym" and not any("pseudonym" in c for c in conditions):
        conditions.append("Credit the narrator by pseudonym only.")
    if allowed_attr == "anonymous" and not any("anonymous" in c for c in conditions):
        conditions.append("Do not include the narrator's name or identifying details.")

    if reasons_fail:
        outcome = "DENIED"
        reasons = reasons_fail
        conditions = []  # no point listing conditions for something that is not allowed anyway
    elif audience in config.REVIEW_AUDIENCES:
        outcome = "NEEDS_REVIEW"
        reasons = reasons_ok + [
            f"Consent allows it, but {NICE_AUDIENCE.get(audience, audience)} use needs archivist sign-off."
        ]
    elif conditions:
        outcome = "APPROVED_WITH_CONDITIONS"
        reasons = reasons_ok
    else:
        outcome = "APPROVED"
        reasons = reasons_ok

    return {
        "outcome": outcome,
        "reasons": reasons,
        "conditions": conditions,
        "suggestions": suggestions,
        "consent_version": version,
    }


def find_requests_broken_by(new_consent, previous_requests, history=None, today=None):
    """After a consent change, re-run every still-valid clearance against the
    new consent. Returns the ids that are no longer allowed (so they can be
    revoked). This is how a withdrawal is respected for *later* uses too."""
    broken = []
    for req in previous_requests:
        if req["status"] not in ("cleared", "pending_approval"):
            continue
        # we don't care about the original use date here - if the use is
        # still ongoing it must stop, so check as of today
        check = dict(req)
        check["use_date"] = None
        result = evaluate_use_request(new_consent, check, history=history, today=today)
        if result["outcome"] == "DENIED":
            broken.append((req["request_id"], result["reasons"][0]))
    return broken
