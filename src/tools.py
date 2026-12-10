"""
Backend "tools" the chatbot can call.

Every tool returns an ActionResult with ONE of four statuses, and the bot
prints that status word to the user. The assignment asks that the bot never
says something was done when it wasn't, so we are strict about this:

  EXECUTED          - really written to the database
  SIMULATED         - we only pretended (e.g. no email server in phase 1)
  FAILED            - tried and it did not work, nothing changed
  PENDING_APPROVAL  - saved, but waiting for an archivist to sign off

Every call also goes into audit_log, including the failed ones.

Owner: Sravani Saluru
"""
import logging
from dataclasses import dataclass, field

from . import config, db
from .consent_rules import evaluate_use_request, find_requests_broken_by, VALID_AUDIENCES, VALID_MEDIA

log = logging.getLogger("oralbot.tools")

EXECUTED = "EXECUTED"
SIMULATED = "SIMULATED"
FAILED = "FAILED"
PENDING_APPROVAL = "PENDING_APPROVAL"


@dataclass
class ActionResult:
    status: str
    message: str
    data: dict = field(default_factory=dict)

    def to_dict(self):
        return {"status": self.status, "message": self.message, "data": self.data}


def check_and_record_use(conn, session_id, role, slots):
    """Run the rule engine and store the decision as a use request."""
    interview_id = slots["interview_id"]
    try:
        consent = db.get_current_consent(conn, interview_id)
        history = db.get_consent_history(conn, interview_id)
        decision = evaluate_use_request(consent, slots, history=history)

        status_map = {
            "APPROVED": "cleared",
            "APPROVED_WITH_CONDITIONS": "cleared",
            "DENIED": "denied",
            "NEEDS_REVIEW": "pending_approval",
        }
        req_id = db.next_request_id(conn)
        db.insert_use_request(conn, {
            "request_id": req_id,
            "session_id": session_id,
            "interview_id": interview_id,
            "requester_role": role,
            "purpose": slots.get("purpose"),
            "media": slots.get("media"),
            "audience": slots.get("audience"),
            "quote_words": slots.get("quote_words"),
            "attribution": slots.get("attribution"),
            "use_date": slots.get("use_date"),
            "decision": decision["outcome"],
            "status": status_map[decision["outcome"]],
            "reasons": decision["reasons"],
            "conditions": decision["conditions"],
            "consent_version": decision["consent_version"],
        })
        tool_status = PENDING_APPROVAL if decision["outcome"] == "NEEDS_REVIEW" else EXECUTED
        db.write_audit(conn, role, "check_use_request", req_id, tool_status, decision["outcome"])
        conn.commit()
        decision["request_id"] = req_id
        return ActionResult(tool_status, f"Request {req_id} recorded with decision {decision['outcome']}.", decision)
    except Exception as exc:  # never crash the chat because of the DB
        conn.rollback()
        log.exception("check_and_record_use failed")
        _safe_audit(conn, role, "check_use_request", interview_id, FAILED, str(exc))
        return ActionResult(FAILED, "Could not save the clearance decision - nothing was recorded.", {"error": str(exc)})


def record_withdrawal(conn, actor, interview_id, audiences=None, media=None, full=False, note=None):
    """
    Write a new consent version that removes the withdrawn permissions.
      full=True        -> whole consent withdrawn
      audiences=[...]  -> only these audiences removed
      media=[...]      -> only these media removed
    Then re-check earlier clearances and revoke the ones that are now broken.
    All in one transaction - either everything is saved or nothing.
    """
    try:
        current = db.get_current_consent(conn, interview_id)
        if current is None:
            return ActionResult(FAILED, f"No consent record exists for {interview_id}, so there is nothing to withdraw.")
        if current["status"] == "withdrawn":
            return ActionResult(FAILED, f"Consent for {interview_id} was already fully withdrawn (version {current['version']}).")

        audiences = [a for a in (audiences or []) if a in VALID_AUDIENCES]
        media = [m for m in (media or []) if m in VALID_MEDIA]

        if full:
            new_vals = {"status": "withdrawn"}
            what = "full withdrawal of consent"
        else:
            new_aud = [a for a in current["audiences_allowed"] if a not in audiences]
            new_media = [m for m in current["media_allowed"] if m not in media]
            if new_aud == current["audiences_allowed"] and new_media == current["media_allowed"]:
                return ActionResult(
                    FAILED,
                    "Those permissions are not part of the current consent, so nothing changed.",
                    {"current": current},
                )
            new_vals = {"audiences_allowed": new_aud, "media_allowed": new_media, "status": "active"}
            parts = []
            if audiences:
                parts.append("audiences: " + ", ".join(audiences))
            if media:
                parts.append("media: " + ", ".join(media))
            what = "partial withdrawal (" + "; ".join(parts) + ")"

        change_note = note or f"Narrator {what}, recorded via assistant by {actor}"
        new_version = db.insert_consent_version(conn, interview_id, new_vals, change_note)
        new_consent = db.get_current_consent(conn, interview_id)
        history = db.get_consent_history(conn, interview_id)

        earlier = db.list_use_requests(conn, interview_id=interview_id)
        broken = find_requests_broken_by(new_consent, earlier, history=history)
        for req_id, why in broken:
            db.update_request_status(conn, req_id, "revoked", f"Revoked after consent v{new_version}: {why}")
            db.write_audit(conn, actor, "revoke_clearance", req_id, EXECUTED, f"consent v{new_version}")

        db.write_audit(conn, actor, "record_withdrawal", interview_id, EXECUTED, what)
        conn.commit()
        return ActionResult(
            EXECUTED,
            f"Consent version {new_version} saved for {interview_id} ({what}).",
            {"new_version": new_version, "revoked": [b[0] for b in broken], "what": what},
        )
    except Exception as exc:
        conn.rollback()
        log.exception("record_withdrawal failed")
        _safe_audit(conn, actor, "record_withdrawal", interview_id, FAILED, str(exc))
        return ActionResult(FAILED, "The withdrawal could NOT be saved. Consent is unchanged - please try again.", {"error": str(exc)})


def approve_pending_request(conn, actor_role, request_id):
    """Archivist sign-off. Re-checks consent first because it may have changed
    since the request was made (e.g. a withdrawal in between)."""
    if actor_role != "archivist":
        _safe_audit(conn, actor_role, "approve_request", request_id, FAILED, "not authorised")
        return ActionResult(FAILED, "Only an archivist can approve a pending request. Your role is "
                                    f"'{actor_role}', so nothing was approved.")
    req = db.get_use_request(conn, request_id)
    if req is None:
        return ActionResult(FAILED, f"I could not find request {request_id}.")
    if req["status"] != "pending_approval":
        return ActionResult(FAILED, f"{request_id} is '{req['status']}', not pending approval - nothing to approve.")
    try:
        consent = db.get_current_consent(conn, req["interview_id"])
        history = db.get_consent_history(conn, req["interview_id"])
        recheck = evaluate_use_request(consent, dict(req, use_date=None), history=history)
        if recheck["outcome"] == "DENIED":
            db.update_request_status(conn, request_id, "denied", "Re-check at approval time failed: " + recheck["reasons"][0])
            db.write_audit(conn, actor_role, "approve_request", request_id, FAILED, "consent changed")
            conn.commit()
            return ActionResult(FAILED, f"Consent changed since {request_id} was raised, so it was denied instead: "
                                        + recheck["reasons"][0])
        db.update_request_status(conn, request_id, "cleared", "Approved by archivist.")
        db.write_audit(conn, actor_role, "approve_request", request_id, EXECUTED, "")
        conn.commit()
        return ActionResult(EXECUTED, f"{request_id} approved by archivist and is now cleared.")
    except Exception as exc:
        conn.rollback()
        _safe_audit(conn, actor_role, "approve_request", request_id, FAILED, str(exc))
        return ActionResult(FAILED, f"Approval of {request_id} failed, status unchanged.", {"error": str(exc)})


def notify_narrator(conn, actor, interview_id, message_text):
    # no email/SMS gateway in phase 1 -> we only log it and say SIMULATED clearly
    interview = db.get_interview(conn, interview_id)
    if interview is None:
        return ActionResult(FAILED, f"Unknown interview {interview_id}, no notification sent.")
    if config.NOTIFY_MODE != "simulate":
        return ActionResult(FAILED, "Notification gateway is not configured, nothing was sent.")
    _safe_audit(conn, actor, "notify_narrator", interview_id, SIMULATED, message_text[:200])
    return ActionResult(
        SIMULATED,
        f"(Simulation) A notice to the narrator of {interview_id} was written to the audit log. "
        "No real message was sent.",
        {"to": interview["pseudonym"], "text": message_text},
    )


def export_media_clip(conn, actor, interview_id, request_id=None):
    # the media server is a phase 2 thing - this is here so we can show the
    # "tool unavailable" path is handled without lying to the user
    if not config.MEDIA_EXPORT_ENABLED:
        _safe_audit(conn, actor, "export_media_clip", interview_id, FAILED, "media export service unavailable")
        return ActionResult(FAILED, "The media export service is not available right now, so no clip was exported.")
    return ActionResult(FAILED, "Media export is not implemented in Phase I.")


def _safe_audit(conn, actor, action, target, status, detail):
    try:
        db.write_audit(conn, actor, action, target, status, detail)
        conn.commit()
    except Exception:  # audit must never be the thing that crashes us
        log.warning("could not write audit row for %s %s", action, target)
