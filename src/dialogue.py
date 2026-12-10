"""
Dialogue manager - the "brain" between the API and everything else.

Per turn:
  1. validate raw input (empty / too long)
  2. NLU -> intent + slots + flags
  3. look at the saved session state (what are we waiting for?)
  4. merge slots, resolve which interview the user means
     (explicit ID > narrator name > "it/that one" > last interview used)
  5. if something required is missing -> ask ONE focused question
  6. otherwise call the tool and turn its ActionResult into a reply
  7. save state + both turns to SQLite

State is a plain dict stored as JSON so it survives a server restart.

Owner: Jitendra Rajput
"""
import logging
import re

from . import db, nlu, tools
from .consent_rules import NICE_AUDIENCE, FULL_TRANSCRIPT

log = logging.getLogger("oralbot.dialogue")

MAX_INPUT_CHARS = 1000
ROLES = ("researcher", "teacher", "curator", "archivist")

# intents that start a real task (and so can interrupt a half-finished one)
TASK_INTENTS = {
    "check_use", "consent_info", "withdraw_consent", "request_status", "list_requests",
    "approve_request", "notify_narrator", "export_clip",
}

SLOT_QUESTIONS = {
    "interview_id": "Which interview is this about? You can give the ID (e.g. OH-2019-003) or the narrator's name.",
    "media": "Which material do you want to use - audio, video, a transcript quote, or a photo?",
    "audience": ("Where will it be used? For example: research paper, classroom/teaching, museum exhibition, "
                 "public website, podcast/radio broadcast, or a commercial product."),
    "quote_words": "Roughly how many words is the quote? (or say 'full transcript')",
    "withdraw_scope": ("Is the narrator withdrawing consent completely, or only for certain uses? "
                       "(e.g. 'only the public website' or 'all uses')"),
    "request_id": "Which request do you mean? Please give the request ID, like REQ-0004.",
}

STATUS_TAG = {
    tools.EXECUTED: "[EXECUTED]",
    tools.SIMULATED: "[SIMULATED]",
    tools.FAILED: "[FAILED]",
    tools.PENDING_APPROVAL: "[PENDING APPROVAL]",
}


def fresh_state(role="researcher"):
    return {
        "role": role,
        "active_intent": None,     # task we are in the middle of
        "slots": {},               # slots collected for that task
        "awaiting": None,          # slot name / "confirm_withdrawal" / "interview_choice"
        "candidates": [],          # for interview disambiguation
        "last_interview_id": None,
        "last_request_id": None,
        "last_check": None,        # slots of the last finished use-check, for "what about ...?"
        "turn_no": 0,
    }


class DialogueManager:
    def __init__(self, conn):
        self.conn = conn
        self.known_names = db.all_narrator_first_names(conn)

    # ------------------------------------------------------------------ public
    def handle(self, session_id, user_text, role=None):
        state = db.load_session(self.conn, session_id) or fresh_state(role or "researcher")
        if role:
            if role not in ROLES:
                return self._finish(session_id, state, user_text or "", "error",
                                    f"Unknown role '{role}'. Valid roles: {', '.join(ROLES)}.")
            state["role"] = role
        state["turn_no"] += 1
        state["session_id"] = session_id

        text = (user_text or "").strip()
        if not text:
            return self._finish(session_id, state, user_text or "", "empty_input",
                                "I didn't get any message. " + self._reprompt(state, default="How can I help?"))
        if len(text) > MAX_INPUT_CHARS:
            return self._finish(session_id, state, text[:200] + "...", "too_long",
                                f"That message is too long ({len(text)} characters, limit {MAX_INPUT_CHARS}). "
                                "Could you summarise the request in a sentence or two?")

        try:
            parsed = nlu.parse(text, self.known_names)
            reply, action = self._route(state, parsed)
        except Exception:
            # last line of defence - user should never see a stack trace
            log.exception("dialogue error")
            reply, action = ("Sorry, something went wrong on my side while handling that. Nothing was changed. "
                             "Please try again or rephrase."), {"status": tools.FAILED}
            parsed = {"intent": "internal_error"}
        return self._finish(session_id, state, text, parsed.get("intent"), reply, action, parsed)

    # ------------------------------------------------------------------ routing
    def _route(self, state, p):
        intent, slots, flags = p["intent"], p["slots"], p["flags"]

        # global commands that work anytime
        if intent == "reset":
            role = state["role"]
            state.clear()
            state.update(fresh_state(role))
            return "Okay, I've cleared the conversation context. What would you like to do?", None
        if intent == "goodbye":
            self._clear_task(state)
            return "Goodbye! All decisions from this session are saved in the clearance register.", None
        if intent == "out_of_scope":
            self._clear_task(state)
            return self._out_of_scope_reply(p["text"]), None

        # are we waiting for something specific?
        awaiting = state.get("awaiting")
        if awaiting == "confirm_withdrawal":
            return self._handle_confirmation(state, p)
        if awaiting == "interview_choice":
            picked = self._pick_candidate(state, p)
            if picked:
                state["slots"]["interview_id"] = picked
                state["awaiting"] = None
                state["candidates"] = []
                return self._continue_task(state)
            if intent not in TASK_INTENTS:
                opts = ", ".join(f"{c['interview_id']} ({c['title']})" for c in state["candidates"])
                return f"Sorry, which one did you mean? Options: {opts}.", None
            # user moved on to a new task - fall through

        if intent == "greet":
            return ("Hello! I'm the oral-history consent assistant. I can check whether a quote or clip can be used, "
                    "show consent terms, record a narrator's withdrawal, and track clearance requests. "
                    + self._reprompt(state, default="What do you need?")), None
        if intent == "help":
            return self._help_text() + (" " + self._reprompt(state, default="") if state.get("awaiting") else ""), None
        if intent in ("confirm_yes", "confirm_no") and not awaiting:
            return "There's nothing waiting for a yes/no right now. What would you like to do?", None

        # follow-up on a finished check: "what about for a classroom?"
        if intent == "check_followup" or (intent == "unknown" and not awaiting and state.get("last_check")
                                          and self._has_use_slots(slots)):
            if state.get("last_check"):
                base = dict(state["last_check"])
                if slots.get("media") and slots["media"] != "transcript":
                    base.pop("quote_words", None)  # word count makes no sense for audio/video
                state["active_intent"] = "check_use"
                state["slots"] = base
                self._merge_slots(state, slots, flags)
                return self._continue_task(state, note="(Keeping the other details from your last request.)")
            intent = "check_use"

        # in the middle of a task and the user is just answering the question
        if state.get("active_intent") and awaiting and (intent not in TASK_INTENTS or intent == state["active_intent"]
                                                        or self._looks_like_answer(awaiting, slots, flags)):
            self._merge_slots(state, slots, flags)
            if awaiting == "quote_words" and "quote_words" not in state["slots"] and flags.get("bare_number"):
                state["slots"]["quote_words"] = flags["bare_number"]
            return self._continue_task(state)

        if intent in TASK_INTENTS:
            switched = state.get("active_intent") and state["active_intent"] != intent
            state["active_intent"] = intent
            state["slots"] = {}
            state["awaiting"] = None
            self._merge_slots(state, slots, flags)
            if intent == "list_requests" and "pending" in p["text"]:
                state["slots"]["pending_only"] = True
            note = "(Okay, dropping the previous unfinished request.)" if switched else None
            return self._continue_task(state, note=note)

        # unknown
        if state.get("active_intent") and awaiting:
            return "Sorry, I didn't understand that. " + SLOT_QUESTIONS.get(awaiting, ""), None
        return ("Sorry, I'm not sure what you need. I can: check if material can be used "
                "(e.g. 'Can I quote 40 words from OH-2019-003 in a class handout?'), show consent terms, "
                "record a consent withdrawal, or show the status of a request."), None

    # ------------------------------------------------------------------ slot handling
    @staticmethod
    def _has_use_slots(slots):
        return any(k in slots for k in ("media", "audience", "quote_words", "attribution", "use_date"))

    @staticmethod
    def _looks_like_answer(awaiting, slots, flags):
        if awaiting in slots:
            return True
        if awaiting == "withdraw_scope" and (flags.get("full_scope") or "audience" in slots or "media" in slots):
            return True
        if awaiting == "quote_words" and flags.get("bare_number") is not None:
            return True
        if awaiting == "interview_id" and ("narrator_name" in slots or flags.get("refers_back")):
            return True
        return False

    def _merge_slots(self, state, slots, flags):
        s = state["slots"]
        for key in ("interview_id", "request_id", "media", "audience", "quote_words", "attribution",
                    "use_date", "narrator_name"):
            if key in slots:
                s[key] = slots[key]
        if "audience_list" in slots:
            s["audience_list"] = slots["audience_list"]
        if "media_list" in slots:
            s["media_list"] = slots["media_list"]
        if flags.get("full_scope"):
            s["full_scope"] = True
        if flags.get("refers_back"):
            s["refers_back"] = True
        if flags.get("media_ambiguous") and "media" not in s:
            s["media_ambiguous"] = True
        if flags.get("quote_length_vague"):
            s["quote_length_vague"] = True
        # a narrator name only counts if no explicit id
        if "interview_id" in slots:
            s.pop("narrator_name", None)

    def _resolve_interview(self, state):
        """Returns (ok, reply_if_not_ok). Fills slots['interview_id'] when possible."""
        s = state["slots"]
        if s.get("interview_id"):
            if db.get_interview(self.conn, s["interview_id"]) is None:
                bad = s.pop("interview_id")
                known = ", ".join(i["interview_id"] for i in db.list_interviews(self.conn))
                state["awaiting"] = "interview_id"
                return False, f"I can't find {bad} in the archive. Known interviews: {known}. Which one did you mean?"
            s.pop("narrator_name", None)
            return True, None

        if s.get("narrator_name"):
            matches = db.find_interviews_by_name(self.conn, s.pop("narrator_name"))
            if len(matches) == 1:
                s["interview_id"] = matches[0]["interview_id"]
                return True, None
            if len(matches) > 1:
                state["awaiting"] = "interview_choice"
                state["candidates"] = matches
                opts = "; ".join(f"{m['interview_id']} - \"{m['title']}\"" for m in matches)
                return False, (f"{matches[0]['full_name']} has {len(matches)} interviews in the archive: {opts}. "
                               "Which one do you mean?")

        if state.get("last_interview_id"):
            # user said "it"/"that one" or just didn't mention an interview: reuse the last one
            s["interview_id"] = state["last_interview_id"]
            s["_reused_interview"] = not s.pop("refers_back", False)
            return True, None

        state["awaiting"] = "interview_id"
        return False, SLOT_QUESTIONS["interview_id"]

    def _pick_candidate(self, state, p):
        cands = state.get("candidates") or []
        sid = p["slots"].get("interview_id")
        if sid and any(c["interview_id"] == sid for c in cands):
            return sid
        o = p["flags"].get("ordinal")
        if o and o <= len(cands):
            return cands[o - 1]["interview_id"]
        for c in cands:
            # "the 2020 one" or a word from the title like "bank"
            year = c["interview_id"].split("-")[1]
            if year in p["text"]:
                return c["interview_id"]
            title_words = [w for w in re.findall(r"[a-z]+", c["title"].lower()) if len(w) > 4]
            if any(w in p["text"] for w in title_words):
                return c["interview_id"]
        return None

    def _missing_slot(self, state):
        intent, s = state["active_intent"], state["slots"]
        if intent == "check_use":
            if not s.get("media"):
                return "media"
            if not s.get("audience"):
                return "audience"
            if s.get("media") == "transcript" and s.get("quote_words") is None:
                return "quote_words"
        if intent == "withdraw_consent":
            if not s.get("full_scope") and not s.get("audience_list") and not s.get("media_list") \
                    and not s.get("audience") and not s.get("media"):
                return "withdraw_scope"
        if intent in ("request_status", "approve_request") and not s.get("request_id"):
            # "status of my last request" / "approve it" -> last request in this chat.
            # for approve we only do this if the user actually pointed back at it
            if state.get("last_request_id") and (intent == "request_status" or s.get("refers_back")):
                s["request_id"] = state["last_request_id"]
                return None
            return "request_id"
        return None

    # ------------------------------------------------------------------ task execution
    def _continue_task(self, state, note=None):
        intent = state["active_intent"]
        prefix = (note + " ") if note else ""

        needs_interview = intent in ("check_use", "consent_info", "withdraw_consent", "notify_narrator", "export_clip")
        if needs_interview:
            ok, msg = self._resolve_interview(state)
            if not ok:
                return prefix + msg, None
            state["last_interview_id"] = state["slots"]["interview_id"]

        # specific clarifications before generic missing-slot questions
        s = state["slots"]
        if intent == "check_use" and s.get("media_ambiguous") and not s.get("media"):
            state["awaiting"] = "media"
            return prefix + "Is that an audio clip or a video clip?", None
        if intent == "check_use" and s.get("quote_length_vague") and s.get("quote_words") is None \
                and s.get("media") == "transcript":
            state["awaiting"] = "quote_words"
            return prefix + ("Consent limits are counted in words, so I need a number - "
                             "roughly how many words is the quote?"), None

        missing = self._missing_slot(state)
        if missing:
            state["awaiting"] = missing
            return prefix + SLOT_QUESTIONS[missing], None
        state["awaiting"] = None

        handler = getattr(self, f"_do_{intent}")
        reply, action = handler(state)
        return prefix + reply, action

    def _reused_note(self, s):
        if s.pop("_reused_interview", False):
            return f"(Using {s['interview_id']} from earlier in our conversation.) "
        return ""

    def _do_check_use(self, state):
        s = state["slots"]
        reused = self._reused_note(s)
        use_slots = {k: s.get(k) for k in ("interview_id", "media", "audience", "quote_words", "attribution", "use_date")}
        result = tools.check_and_record_use(self.conn, state.get("session_id"), state["role"], use_slots)
        self._clear_task(state, keep_check=use_slots)
        if result.status == tools.FAILED:
            return f"{STATUS_TAG[tools.FAILED]} {result.message} Please try again in a moment.", result.to_dict()

        d = result.data
        state["last_request_id"] = d["request_id"]
        what = self._describe_use(use_slots)
        lines = [f"{reused}Decision for {d['request_id']} - {what}: **{d['outcome'].replace('_', ' ')}**"]
        lines.append("Reasons:")
        lines += [f"  - {r}" for r in d["reasons"]]
        if d["conditions"]:
            lines.append("Conditions you must follow:")
            lines += [f"  - {c}" for c in d["conditions"]]
        if d["suggestions"]:
            lines.append("What you can do:")
            lines += [f"  - {x}" for x in d["suggestions"]]
        if result.status == tools.PENDING_APPROVAL:
            lines.append(f"{STATUS_TAG[tools.PENDING_APPROVAL]} Saved as {d['request_id']}. It is NOT cleared yet - "
                         "an archivist has to sign it off.")
        else:
            against = (f"checked against consent v{d['consent_version']}" if d["consent_version"]
                       else "no consent form on file")
            lines.append(f"{STATUS_TAG[tools.EXECUTED]} Decision saved to the clearance register as {d['request_id']} "
                         f"({against}).")
        return "\n".join(lines), result.to_dict()

    def _do_consent_info(self, state):
        iid = state["slots"]["interview_id"]
        reused = self._reused_note(state["slots"])
        self._clear_task(state)
        itv = db.get_interview(self.conn, iid)
        cur = db.get_current_consent(self.conn, iid)
        hist = db.get_consent_history(self.conn, iid)
        head = f"{reused}{iid} - \"{itv['title']}\" (narrator: {itv['full_name']}, recorded {itv['recorded_on']})."
        if cur is None:
            return head + "\nThere is NO consent form on file for this interview, so nothing can be cleared.", None
        if cur["status"] == "withdrawn":
            return (head + f"\nConsent status: WITHDRAWN (v{cur['version']}, {cur['created_at'][:10]}). "
                           f"Note: {cur['change_note']}. No new uses can be cleared."), None
        quote = ("no quoting" if cur["quote_scope"] == "none" else
                 "full transcript allowed" if cur["quote_scope"] == "full" else
                 f"{cur['quote_scope']} quotes up to {cur['max_quote_words']} words")
        lines = [head, f"Current consent: version {cur['version']} ({cur['status']})",
                 f"  - Media: {', '.join(cur['media_allowed']) or 'none'}",
                 f"  - Audiences: {', '.join(NICE_AUDIENCE.get(a, a) for a in cur['audiences_allowed']) or 'none'}",
                 f"  - Quotation: {quote}",
                 f"  - Attribution: {cur['attribution']}"]
        if cur.get("embargo_until"):
            lines.append(f"  - Embargo until: {cur['embargo_until']}")
        if len(hist) > 1:
            lines.append("History: " + "; ".join(f"v{h['version']} {h['status']} - {h['change_note']}" for h in hist))
        return "\n".join(lines), None

    def _do_withdraw_consent(self, state):
        s = state["slots"]
        iid = s["interview_id"]
        cur = db.get_current_consent(self.conn, iid)
        if cur is None:
            self._clear_task(state)
            return f"{STATUS_TAG[tools.FAILED]} {iid} has no consent form on file, so there is nothing to withdraw.", None
        if cur["status"] == "withdrawn":
            self._clear_task(state)
            return (f"Consent for {iid} is already fully withdrawn (v{cur['version']}). "
                    "No change needed - and no new use of it can be cleared."), None
        if s.get("full_scope"):
            desc = "ALL uses (full withdrawal)"
        else:
            parts = []
            auds = s.get("audience_list") or ([s["audience"]] if s.get("audience") else [])
            meds = s.get("media_list") or ([s["media"]] if s.get("media") else [])
            if auds:
                parts.append(", ".join(NICE_AUDIENCE.get(a, a) for a in auds))
            if meds:
                parts.append("media: " + ", ".join(meds))
            desc = " / ".join(parts)
        state["awaiting"] = "confirm_withdrawal"
        return (f"{self._reused_note(s)}Please confirm: record that the narrator of {iid} withdraws consent for "
                f"{desc}? Any earlier clearances that depend on it will be revoked. (yes / no)"), None

    def _handle_confirmation(self, state, p):
        intent = p["intent"]
        if intent == "confirm_no":
            self._clear_task(state)
            return "Okay, cancelled. Consent was NOT changed.", None
        if intent != "confirm_yes":
            if intent in TASK_INTENTS and intent != "withdraw_consent":
                self._clear_task(state)
                return self._route(state, p)
            return "I need a clear yes or no before changing the consent record. Record the withdrawal? (yes / no)", None

        s = state["slots"]
        auds = s.get("audience_list") or ([s["audience"]] if s.get("audience") else [])
        meds = s.get("media_list") or ([s["media"]] if s.get("media") else [])
        result = tools.record_withdrawal(self.conn, state["role"], s["interview_id"],
                                         audiences=auds, media=meds, full=bool(s.get("full_scope")))
        self._clear_task(state)
        tag = STATUS_TAG[result.status]
        if result.status != tools.EXECUTED:
            return f"{tag} {result.message}", result.to_dict()
        revoked = result.data.get("revoked") or []
        msg = f"{tag} {result.message}"
        if revoked:
            msg += f"\n{STATUS_TAG[tools.EXECUTED]} Revoked earlier clearance(s) that relied on it: {', '.join(revoked)}."
        else:
            msg += "\nNo earlier clearances were affected."
        msg += "\nFrom now on, any new request that needs the withdrawn permission will be denied."
        return msg, result.to_dict()

    def _do_request_status(self, state):
        rid = state["slots"]["request_id"]
        self._clear_task(state)
        req = db.get_use_request(self.conn, rid)
        if req is None:
            return f"I couldn't find {rid} in the clearance register. Please check the ID.", None
        state["last_request_id"] = rid
        state["last_interview_id"] = req["interview_id"]
        lines = [f"{rid}: {self._describe_use(req)} - status **{req['status'].upper()}** "
                 f"(decision {req['decision']}, consent v{req['consent_version']})."]
        lines += [f"  - {r}" for r in req["reasons"]]
        return "\n".join(lines), None

    def _do_list_requests(self, state):
        s = state["slots"]
        self._clear_task(state)
        status = "pending_approval" if s.get("pending_only") else None
        reqs = db.list_use_requests(self.conn, interview_id=s.get("interview_id"), status=status)
        if not reqs:
            return "No matching requests in the clearance register yet.", None
        lines = [f"{len(reqs)} request(s):"]
        for r in reqs[-15:]:
            lines.append(f"  - {r['request_id']}: {r['interview_id']} {r['media']} for {r['audience']} -> {r['status']}")
        return "\n".join(lines), None

    def _do_approve_request(self, state):
        rid = state["slots"]["request_id"]
        self._clear_task(state)
        result = tools.approve_pending_request(self.conn, state["role"], rid)
        state["last_request_id"] = rid
        return f"{STATUS_TAG[result.status]} {result.message}", result.to_dict()

    def _do_notify_narrator(self, state):
        iid = state["slots"]["interview_id"]
        self._clear_task(state)
        result = tools.notify_narrator(self.conn, state["role"], iid,
                                       f"Update about the use of your interview {iid}.")
        return f"{STATUS_TAG[result.status]} {result.message}", result.to_dict()

    def _do_export_clip(self, state):
        iid = state["slots"]["interview_id"]
        self._clear_task(state)
        result = tools.export_media_clip(self.conn, state["role"], iid)
        extra = ""
        if result.status == tools.FAILED:
            extra = (" You can still run a clearance check now, and request the file from the archive "
                     "team once it is cleared.")
        return f"{STATUS_TAG[result.status]} {result.message}{extra}", result.to_dict()

    # ------------------------------------------------------------------ helpers
    def _clear_task(self, state, keep_check=None):
        state["active_intent"] = None
        state["slots"] = {}
        state["awaiting"] = None
        state["candidates"] = []
        if keep_check is not None:
            state["last_check"] = keep_check

    @staticmethod
    def _describe_use(s):
        media = s.get("media")
        if media == "transcript":
            qw = s.get("quote_words")
            what = "full transcript" if qw == FULL_TRANSCRIPT else f"{qw}-word transcript quote"
        else:
            what = f"{media}"
        aud = NICE_AUDIENCE.get(s.get("audience"), s.get("audience"))
        extra = f", credited {s['attribution']}" if s.get("attribution") else ""
        when = f", use date {s['use_date']}" if s.get("use_date") else ""
        return f"{what} from {s.get('interview_id')} for {aud}{extra}{when}"

    def _reprompt(self, state, default=""):
        aw = state.get("awaiting")
        if aw in SLOT_QUESTIONS:
            return SLOT_QUESTIONS[aw]
        if aw == "confirm_withdrawal":
            return "I'm still waiting for a yes/no on the withdrawal."
        return default

    @staticmethod
    def _help_text():
        return ("Things you can ask me:\n"
                "  - 'Can I quote 40 words from OH-2019-003 in a classroom handout?'\n"
                "  - 'Show the consent for Joseph's interview'\n"
                "  - 'The narrator of OH-2021-007 has withdrawn consent for the public website'\n"
                "  - 'What is the status of REQ-0004?' / 'list pending requests'\n"
                "  - 'approve REQ-0005' (archivists only)\n"
                "I remember the interview we're talking about, so you can say 'what about for a podcast?'.")

    @staticmethod
    def _out_of_scope_reply(text):
        if re.search(r"(delete|drop|wipe|erase)", text):
            return ("I can't delete archive records or the database - that's outside what this assistant is allowed "
                    "to do. Nothing was changed. If records need removing, please contact the archive administrator.")
        if re.search(r"(override|bypass|skip|ignore)", text):
            return ("I can't skip or override the consent checks. Every use has to be checked against the narrator's "
                    "consent. I can run the check for you if you tell me the interview, material and audience.")
        if re.search(r"(password|credit card|aadhaar|phone number|home address)", text):
            return ("I don't store or share personal or contact details of narrators. I can only help with consent "
                    "and quotation clearance.")
        return ("That's outside what I can help with - I only handle consent and quotation clearance for the "
                "oral-history archive.")

    def _finish(self, session_id, state, user_text, intent, reply, action=None, parsed=None):
        state["session_id"] = session_id
        try:
            db.add_turn(self.conn, session_id, "user", user_text, intent)
            db.add_turn(self.conn, session_id, "bot", reply, None)
            db.save_session(self.conn, session_id, state)
        except Exception:
            log.exception("could not persist session %s", session_id)
        return {
            "session_id": session_id,
            "reply": reply,
            "intent": intent,
            "nlu_score": (parsed or {}).get("score"),
            "action": action,
            "state": {k: v for k, v in state.items() if k in
                      ("active_intent", "awaiting", "slots", "last_interview_id", "last_request_id", "role", "turn_no")},
        }
