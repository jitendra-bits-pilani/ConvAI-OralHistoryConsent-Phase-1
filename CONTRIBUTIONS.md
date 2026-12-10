# Individual contribution matrix – Group 40

Coordinator: **Jitendra Rajput**

> Video timestamps are taken from the Microsoft Stream recording (see STREAM_LINK.txt).
> Fill the *Video timestamp* column after recording, and the *Commit IDs* column from `git log`.
> Each member should commit their own files from their own GitHub account so the history matches this table.

| Member | Registration No. | Technical contribution | Owned files / functions | Video timestamp | Demonstrated component | Repository evidence |
|--------|------------------|------------------------|-------------------------|-----------------|------------------------|---------------------|
| Jitendra Rajput | 2025AA05145 | FastAPI layer, dialogue manager (state, slot filling, clarification, confirmation, response generation), config, web UI, scenario + API tests | `src/oralbot/main.py` (`create_app`, `/chat`, `/sessions`), `src/oralbot/dialogue.py` (`DialogueManager.handle`, `_route`, `_resolve_interview`, `_continue_task`, `_do_*`), `src/oralbot/config.py`, `static/index.html`, `scripts/chat_cli.py`, `tests/test_dialogue_scenarios.py`, `tests/test_api.py` | 00:00–04:05, 17:46–24:01 | Intro, architecture, app startup; live demo of UC1–UC4 in the web UI (teacher, curator, archivist, researcher); test/evaluation summary; commit history; limitations | `5b3e53a`, `8009bdf`, `3a0ac4f`, `b8bb1dc`, `5bba4bd`, `c15a7c9`, `3f30dc1`, `7d27751`, `e65b356`, `bfe049d` |
| Ghanshyam Desai | 2025AA05217 | NLU: preprocessing, weighted intent classifier, slot extraction, ambiguity flags, eval set | `src/oralbot/nlu.py` (`preprocess`, `classify_intent`, `extract_slots`, `parse`), `tests/test_nlu.py`, `data/eval/nlu_eval.json`, `scripts/evaluate.py` (M1/M2) | 04:05–09:21 | nlu.py walkthrough (intents, slots, ambiguity), test_nlu.py run, evaluate.py metrics | `9581abd`, `ba6418e` |
| Navin Kumar | 2025AA05872 | Consent rule engine: media/audience/quote/embargo/attribution/withdrawal checks, explanation of reasons, re-validation after consent change | `src/oralbot/consent_rules.py` (`evaluate_use_request`, `find_requests_broken_by`, `_when_was_removed`), `tests/test_consent_rules.py`, decision set in `nlu_eval.json` (M3) | 09:21–14:22 | consent_rules.py walkthrough (checks in order, withdrawal history), test_consent_rules.py, docs/ diagrams | `9e85c77` |
| Sravani Saluru | 2025AB05184 | SQLite schema, versioned consent storage, seed data, tool layer with status semantics (EXECUTED/SIMULATED/FAILED/PENDING_APPROVAL), transactions + audit, evidence script | `src/oralbot/db.py`, `src/oralbot/seed_data.py`, `src/oralbot/tools.py` (`check_and_record_use`, `record_withdrawal`, `approve_pending_request`, `notify_narrator`, `export_media_clip`), `tests/test_tools.py`, `scripts/run_use_cases.py`, `scripts/reset_db.py` | 14:22–17:46 | db.py schema + versioned consent, tools.py status tags, transaction + DB-failure rollback test | `c78fb4f` |

## Challenge and resolution per member

**Jitendra – dialogue manager.** Short answers to a clarification question were classified as new intents.
For example, "ok and 50 words with her name?" starts with "ok", so it was treated as a *yes* to nothing.
We added the `_looks_like_answer` check: if we are waiting for a slot and the message contains that slot,
the message is an answer and gets merged. Yes/no is now only accepted for short replies. A follow-up like
"what about for a class?" copies the slots of the last check (`last_check`), so the user never repeats the interview ID.

**Ghanshyam – NLU.** Some words point to more than one media type. "Clip" can be audio or video, and
"a quote from the audio recording" mentions both transcript and audio. "Clip" alone now sets a
`media_ambiguous` flag and the bot asks. A word count in the message means the user wants a transcript quote.
Number words ("forty words") and loose IDs ("oh 2021 007") are normalised. The stress set showed the limits
of rules (25%), which is the main motivation for the Phase II embedding fallback.

**Navin – rule engine.** At first a denial only said "audience not allowed". That is wrong when the narrator
*withdrew* that permission, because the archive needs to know it was withdrawn and when. `_when_was_removed`
walks the consent version history and reports the version and date of removal. Attribution was made a
*condition* (use a pseudonym) instead of a denial, because the use is still allowed with the right credit line.

**Sravani – data + tools.** A withdrawal touches three things: it supersedes the old version, inserts the new
version, and revokes earlier clearances. A crash in the middle could leave a half-withdrawn consent while the bot
said "done". Everything now runs in one transaction with rollback, and the tool returns `FAILED` with "nothing
changed". `test_withdrawal_db_failure_is_reported_and_rolled_back` forces a DB error to prove this.

## Declaration

We declare that the identified contributions are accurate, code and evaluation evidence are authentic,
AI assistance is disclosed (README §9 / report §12), and every member can explain and reproduce their own work.

| Member | Registration No. | Owned source files / tasks | Commit IDs / evidence | Signature / date |
|--------|------------------|----------------------------|-----------------------|------------------|
| 1 Jitendra Rajput | 2025AA05145 | main.py, dialogue.py, config.py, UI, scenario/API tests | `5b3e53a`, `8009bdf`, `3a0ac4f`, `b8bb1dc`, `5bba4bd`, `c15a7c9`, `3f30dc1`, `7d27751`, `e65b356`, `bfe049d` | |
| 2 Ghanshyam Desai | 2025AA05217 | nlu.py, test_nlu.py, eval set | `9581abd`, `ba6418e` | |
| 3 Navin Kumar | 2025AA05872 | consent_rules.py, test_consent_rules.py | `9e85c77` | |
| 4 Sravani Saluru | 2025AB05184 | db.py, seed_data.py, tools.py, test_tools.py | `c78fb4f` | |
