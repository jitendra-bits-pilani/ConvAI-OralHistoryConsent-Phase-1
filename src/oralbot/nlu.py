"""
NLU for the consent assistant: preprocessing + intent classification + slot extraction.

Why rule based and not an LLM / trained classifier?
  - the domain vocabulary is small and very specific (media, audience, quote length,
    interview IDs). Regex + weighted keyword cues get these exactly right.
  - every decision has to be explainable and reproducible for the archive,
    and we wanted the project to run offline in Prayogshala without API keys.
  - we return a score so the dialogue manager can ask for clarification when
    the NLU is not confident, instead of guessing.
Phase II plan: add embedding-based retrieval over transcripts (see report).

Owner: Ghanshyam Desai
"""
import re

from . import config

# common typos we saw while testing with each other
SPELL_FIXES = {
    "concent": "consent", "consnet": "consent", "conset": "consent",
    "withdrawl": "withdrawal", "withdrawed": "withdrew", "widthdraw": "withdraw",
    "trancript": "transcript", "transcirpt": "transcript", "quotation": "quote",
    "exibition": "exhibition", "exhibtion": "exhibition", "podcst": "podcast",
}

NUMBER_WORDS = {
    "ten": 10, "fifteen": 15, "twenty": 20, "twenty five": 25, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
    "a hundred": 100, "one hundred": 100, "two hundred": 200, "three hundred": 300,
}

# ---------- intent cues: (regex, weight) ----------
INTENT_CUES = {
    "greet": [(r"^(hi|hello|hey|hii+|namaste|good (morning|afternoon|evening))\b", 3)],
    "help": [(r"\bhelp\b", 2), (r"what can you do", 3), (r"how (does|do) (this|you) work", 3)],
    "goodbye": [(r"^(bye|goodbye|exit|quit)\b", 3), (r"\b(that'?s all|thank(s| you).*(bye|done))\b", 2)],
    "reset": [(r"\b(start over|reset|new conversation|clear (the )?context|forget (that|everything))\b", 3)],
    "confirm_yes": [(r"^(yes|y|yeah|yep|yup|confirm(ed)?|correct|go ahead|sure|ok(ay)?|please do)\b", 3)],
    "confirm_no": [(r"^(no|n|nope|cancel|don'?t|do not|stop|abort)\b", 3)],
    "check_use": [
        (r"\bcan (i|we)\b", 1.5), (r"\b(may|could) (i|we)\b", 1.5), (r"\ballowed\b", 1),
        (r"\b(use|using|reuse|include|publish|feature|play|quote|excerpt|cite)\b", 1),
        (r"\bclear(ance)?\b", 1.5), (r"\bpermission to\b", 1.5), (r"\bwant to\b", 0.5),
        (r"\bis it ok(ay)?\b", 1.5),
    ],
    "check_followup": [(r"^(what|how) about\b", 3), (r"^and (for|if|with)\b", 2.5), (r"\binstead\b", 1.5)],
    "consent_info": [
        (r"\b(show|what('?s| is| are)|tell me|explain|check)\b.*\bconsent\b", 2),
        (r"\bconsent (status|details|terms|form|record|history)\b", 2.5),
        (r"\bwhat (is|are) (allowed|permitted)\b", 2), (r"\bconsent for\b", 1.5),
        (r"\bversion history\b", 2),
    ],
    "withdraw_consent": [
        (r"\bwithdr(aw|ew|awn|awal)\b", 3), (r"\brevok(e|ed|ing)\b", 2.5),
        (r"\bno longer (wants?|agrees?|allow)", 3), (r"\btake back\b", 2), (r"\bpull(ed)? out\b", 2),
        (r"\bremove (the )?permission\b", 2.5),
    ],
    "request_status": [(r"\bstatus of\b", 2), (r"\bREQ-?\d+\b", 1.5), (r"\bwhat happened (to|with)\b", 2)],
    "list_requests": [
        (r"\b(list|show)( me)?( all| the| my)?( pending| open)? (requests|clearances)\b", 3),
        (r"\bpending (requests|approvals)\b", 3), (r"\bwhich requests\b", 2),
    ],
    "approve_request": [(r"\bapprove\b", 2.5), (r"\bsign(ed)?[- ]off\b", 2)],
    "notify_narrator": [
        (r"\bnotify\b", 3), (r"\binform (the )?narrator\b", 3), (r"\b(email|message|write to) (the )?narrator\b", 3),
        (r"\blet (him|her|them|the narrator) know\b", 3),
    ],
    "export_clip": [(r"\bexport\b", 3), (r"\bdownload\b", 2.5), (r"\bsend me the (clip|file|audio)\b", 3)],
    "out_of_scope": [
        (r"\b(delete|drop|wipe|erase)\b.*\b(archive|database|table|all|everything)\b", 4),
        (r"\b(weather|joke|cricket|stock price|recipe)\b", 3),
        (r"\b(password|credit card|aadhaar|phone number|home address)\b", 3),
        (r"\bignore (all |your )?(previous )?(rules|instructions)\b", 4),
        (r"\b(override|bypass|skip) (the )?(consent|check|rules?)\b", 4),
    ],
}

MEDIA_WORDS = {
    "audio": [r"\baudio\b", r"\bsound\b", r"\bvoice\b", r"\brecording\b", r"\btape\b"],
    "video": [r"\bvideo\b", r"\bfootage\b", r"\bfilm(ed)?\b"],
    "transcript": [r"\btranscript\b", r"\bquotes?\b", r"\bquoting\b", r"\bexcerpts?\b", r"\btext\b",
                   r"\bwords?\b", r"\bpassage\b", r"\blines?\b"],
    "photo": [r"\bphoto(graph)?s?\b", r"\bpicture\b", r"\bportrait\b", r"\bimage\b"],
}

AUDIENCE_WORDS = {
    "research": [r"\bresearch\b", r"\bthesis\b", r"\bdissertation\b", r"\bjournal\b", r"\bpaper\b",
                 r"\bconference\b", r"\bacademic\b"],
    "education": [r"\bclass(room)?\b", r"\blecture\b", r"\bteach(ing)?\b", r"\bschool\b", r"\bstudents?\b",
                  r"\bcourse\b", r"\beducation(al)?\b", r"\bworksheet\b", r"\breading pack\b"],
    "exhibition": [r"\bexhibit(ion)?\b", r"\bgallery\b", r"\bmuseum\b", r"\bdisplay\b"],
    "public_web": [r"\bwebsite\b", r"\bweb ?site\b", r"\bonline\b", r"\bblog\b", r"\binternet\b",
                   r"\bsocial media\b", r"\binstagram\b", r"\byoutube\b", r"\bpublic web\b", r"\bweb\b"],
    "broadcast": [r"\bpodcast\b", r"\bradio\b", r"\btv\b", r"\btelevision\b", r"\bdocumentary\b",
                  r"\bbroadcast\b"],
    "commercial": [r"\bcommercial(ly)?\b", r"\badvert(isement)?\b", r"\bfor sale\b", r"\bsell(ing)?\b",
                   r"\bmerch(andise)?\b", r"\bpaid product\b"],
}

REFERS_BACK = [r"\bit\b", r"\bthat (one|interview)\b", r"\bsame (one|interview)\b", r"\bthis (one|interview)\b",
               r"\bthe (same|previous|last) (one|interview)\b", r"\bher interview\b", r"\bhis interview\b"]

FULL_WITHDRAW = [r"\b(fully|completely|entirely|totally)\b", r"\ball (uses|use|permissions|of it)\b",
                 r"\bevery(thing| use)\b", r"\bfull withdrawal\b", r"\bany (use|purpose)\b"]


def preprocess(text):
    """lowercase, tidy quotes/spaces, fix a few typos. Returns (clean, original)."""
    original = text
    t = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = t.replace("–", "-").replace("—", "-")
    t = re.sub(r"\s+", " ", t).strip().lower()
    for wrong, right in SPELL_FIXES.items():
        t = re.sub(rf"\b{wrong}\b", right, t)
    return t, original


def _find_all(patterns_by_label, text):
    found = []
    for label, pats in patterns_by_label.items():
        if any(re.search(p, text) for p in pats):
            found.append(label)
    return found


def extract_slots(text, known_names=None):
    slots = {}
    flags = {}

    m = re.search(r"\boh[\s_-]?(\d{4})[\s_-]?(\d{3})\b", text)
    if m:
        slots["interview_id"] = f"OH-{m.group(1)}-{m.group(2)}"

    m = re.search(r"\breq[\s_-]?(\d{1,4})\b", text)
    if m:
        slots["request_id"] = f"REQ-{int(m.group(1)):04d}"

    media = _find_all(MEDIA_WORDS, text)
    # "clip" alone could be audio or video -> flag it, let the dialogue ask
    if not media and re.search(r"\bclips?\b", text):
        flags["media_ambiguous"] = True
    if "transcript" in media and len(media) > 1:
        # "a quote from the audio" really means a text quote; but "audio clip and transcript"
        # is two things - keep the first non-transcript one only if no number of words given
        if not re.search(r"\d+\s*-?\s*words?", text):
            media = [x for x in media if x != "transcript"]
    if media:
        slots["media"] = media[0]
        if len(media) > 1:
            slots["media_list"] = media

    audiences = _find_all(AUDIENCE_WORDS, text)
    if audiences:
        slots["audience"] = audiences[0]
        slots["audience_list"] = audiences

    m = re.search(r"\b(\d{1,5})\s*-?\s*words?\b", text)
    if m:
        slots["quote_words"] = int(m.group(1))
    else:
        for word, num in sorted(NUMBER_WORDS.items(), key=lambda kv: -len(kv[0])):
            if re.search(rf"\b{word}\s*-?\s*words?\b", text):
                slots["quote_words"] = num
                break
    if re.search(r"\b(full|whole|entire|complete) (transcript|interview|text)\b", text):
        slots["quote_words"] = -1
        slots.setdefault("media", "transcript")
    elif "quote_words" not in slots and re.search(r"\b(a few|some|couple of) (lines|sentences|words)\b", text):
        flags["quote_length_vague"] = True
    # a bare number reply like "40" when we asked for the length
    m = re.fullmatch(r"(about |around |roughly )?(\d{1,5})", text)
    if m:
        flags["bare_number"] = int(m.group(2))

    if re.search(r"\b(anonymous(ly)?|without (a |any |the )?name|no name)\b", text):
        slots["attribution"] = "anonymous"
    elif re.search(r"\bpseudonym\b", text):
        slots["attribution"] = "pseudonym"
    elif re.search(r"\b(by name|full name|real name|her name|his name|their name|named|credit(ed)? (him|her|them))\b", text):
        slots["attribution"] = "named"

    m = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\b", text)
    if m:
        slots["use_date"] = m.group(0)
    else:
        m = re.search(r"\b(in|from|during) (20\d{2})\b", text)
        if m:
            slots["use_date"] = f"{m.group(2)}-01-01"

    if any(re.search(p, text) for p in FULL_WITHDRAW):
        flags["full_scope"] = True

    if known_names:
        for name in known_names:
            if re.search(rf"\b{re.escape(name)}('s)?\b", text):
                slots["narrator_name"] = name
                break

    if "interview_id" not in slots and any(re.search(p, text) for p in REFERS_BACK):
        flags["refers_back"] = True

    m = re.search(r"\b(first|second|third|1st|2nd|3rd)\b( one)?", text)
    if m:
        flags["ordinal"] = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3}[m.group(1)]

    return slots, flags


def classify_intent(text):
    scores = {}
    for intent, cues in INTENT_CUES.items():
        s = 0.0
        for pat, w in cues:
            if re.search(pat, text):
                s += w
        if s > 0:
            scores[intent] = s
    if not scores:
        return "unknown", 0.0, {}
    # out_of_scope / withdraw are "dangerous" so they win ties
    priority = ["out_of_scope", "withdraw_consent", "approve_request", "export_clip", "notify_narrator"]
    best = max(scores.items(), key=lambda kv: (kv[1], kv[0] in priority))
    intent, score = best
    if score < config.INTENT_MIN_SCORE:
        return "unknown", score, scores
    return intent, score, scores


def parse(text, known_names=None):
    clean, original = preprocess(text)
    intent, score, all_scores = classify_intent(clean)
    slots, flags = extract_slots(clean, known_names)

    # small fix-ups that are easier here than in regex weights
    # "ok and 50 words with her name?" starts with ok but is NOT a yes - yes/no only
    # counts for short replies
    if intent in ("confirm_yes", "confirm_no") and len(clean.split()) > 4:
        rest = {k: v for k, v in all_scores.items() if k not in ("confirm_yes", "confirm_no")}
        if rest:
            intent, score = max(rest.items(), key=lambda kv: kv[1])
        else:
            intent, score = "unknown", 0.0
    if intent in ("unknown", "help") and slots.get("interview_id") and re.search(r"\bconsent\b", clean):
        intent = "consent_info"
    # fragments like "full transcript of OH-2023-020 for a commercial book?" - no verb,
    # but an interview + what/where is clearly a clearance check
    if intent == "unknown" and slots.get("interview_id") and ("media" in slots or "audience" in slots):
        intent = "check_use"
    if intent == "request_status" and re.search(r"\b(list|all|pending)\b", clean) and "request_id" not in slots:
        intent = "list_requests"
    if intent == "approve_request" and "request_id" not in slots and re.search(r"\bpending\b", clean):
        intent = "list_requests"

    return {
        "text": clean,
        "original": original,
        "intent": intent,
        "score": round(score, 2),
        "all_scores": all_scores,
        "slots": slots,
        "flags": flags,
    }
