# Oral-History Archive Consent & Quotation-Clearance Assistant

Repository: https://github.com/jitendra-bits-pilani/ConvAI-OralHistoryConsent-Phase-1

**Group 40 · Conversational AI (S1-26_AIMLCZG521) · Assignment 1 – Phase I (Core Implementation)**

A conversational assistant for an oral-history archive. Researchers, teachers and curators ask in plain
English whether they may use a piece of an interview ("Can I quote 40 words from OH-2019-003 in a
class handout?"). The bot checks the narrator's **consent by media, audience and quotation scope**,
explains the decision, and records it. Archivists can record a **withdrawal of consent**: the bot
saves it as a new consent version, revokes earlier clearances that depended on it, and every later
request is checked against the new version.

> All narrators, interviews and consent forms in this repo are **synthetic** (made up by the team).

---

## 1. Team

| # | Member | Registration No. | Module owned |
|---|--------|------------------|--------------|
| 1 | Jitendra Rajput (coordinator) | 2025AA05145 | API layer + dialogue manager (`main.py`, `dialogue.py`, `config.py`) |
| 2 | Ghanshyam Desai | 2025AA05217 | NLU: intents + slots (`nlu.py`) |
| 3 | Navin Kumar | 2025AA05872 | Consent rule engine (`consent_rules.py`) |
| 4 | Sravani Saluru | 2025AB05184 | Data layer + tools (`db.py`, `seed_data.py`, `tools.py`) |

Details: [CONTRIBUTIONS.md](CONTRIBUTIONS.md)

## 2. Architecture (short)

```
Web UI / CLI / Swagger ──HTTP──> FastAPI (main.py)
                                   │ handle(session, text, role)
                                   ▼
                          Dialogue Manager (dialogue.py)
                     state · slot filling · clarification · confirmation
                    │ parse()                         │ tool call
                    ▼                                 ▼
               NLU (nlu.py)                    Tools (tools.py) ──> Consent rules (consent_rules.py)
                                                      │
                                                      ▼
                                        SQLite: consents (versioned), use_requests,
                                        audit_log, sessions, turns
```

Diagrams: `docs/fig1_architecture.png`, `docs/fig2_components.png`, `docs/fig3_pipeline.png`,
`docs/fig4_data_model.png`.

Every tool result carries an explicit status, and the bot prints it as one of these tags:
`[EXECUTED]`, `[SIMULATED]`, `[FAILED]`, `[PENDING APPROVAL]`. The bot never says something was
done unless it was.

## 3. Prerequisites

* Python 3.10+ (developed and tested on **Python 3.13.1**, Windows 11; pure Python, so it should run the same on BITS Prayogshala Linux - run `python -m pytest` there once and keep the screenshot)
* No API keys, no GPU, no internet needed. The NLU and rules run locally and give the same output every time.

## 4. Setup

```bash
git clone https://github.com/jitendra-bits-pilani/ConvAI-OralHistoryConsent-Phase-1.git
cd ./ConvAI-OralHistoryConsent-Phase-1
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/Prayogshala: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # optional, defaults work
```

## 5. Run

```bash
# API + web chat UI  ->  http://127.0.0.1:8000/   (Swagger: /docs)
uvicorn oralbot.main:app --app-dir src --port 8000

# or chat in the terminal (no server needed)
python scripts/chat_cli.py --role teacher
python scripts/chat_cli.py --role archivist --fresh     # --fresh = clean seeded db
```

The database `data/oralbot.db` is created and seeded on first start. To reset it, run `python scripts/reset_db.py`.

### Example input / output

```
you> Can I quote 40 words from OH-2019-003 in a class handout?
bot> Decision for REQ-0004 - 40-word transcript quote from OH-2019-003 for teaching / classroom: **APPROVED**
     Reasons:
       - Media 'transcript' is permitted.
       - Audience 'education' is permitted.
       - Quote length 40 words is within the 50-word limit.
     [EXECUTED] Decision saved to the clearance register as REQ-0004 (checked against consent v1).
you> what about 80 words?
bot> (Keeping the other details from your last request.) Decision for REQ-0005 ... **DENIED**
       - Quote of 80 words is over the short-quote limit of 50 words.
```

API call:

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" \
     -d '{"message":"show consent for OH-2021-007","role":"curator"}'
```

### Seeded interviews (synthetic)

| ID | Narrator | What makes it interesting |
|----|----------|---------------------------|
| OH-2019-003 | Meera Kulkarni | short quotes ≤ 50 words, no broadcast |
| OH-2020-011 | Meera Kulkarni | 2nd interview of same narrator (ambiguity), pseudonym only |
| OH-2021-007 | Joseph DSouza | broad consent incl. broadcast, has earlier clearances REQ-0001/0002 |
| OH-2022-015 | Harpreet Gill | embargo until 2027-06-30, anonymous |
| OH-2018-002 | Anil Verma | consent already withdrawn (v2) |
| OH-2023-020 | Lakshmi Iyer | full release incl. commercial |
| OH-2017-009 | Rafiq Shaikh | legacy tape, no consent form |

## 6. Tests and evidence

```bash
python -m pytest                                  # 71 tests (unit + scenario + API)
python scripts/run_use_cases.py                   # needs the server running; writes evidence/transcripts/
python scripts/run_use_cases.py --inproc          # same, without a server
python scripts/evaluate.py --repeats 5            # metrics -> evidence/metrics.json
python scripts/make_diagrams.py                   # re-draw docs/*.png   (pip install -r requirements-docs.txt)
python report/build_report.py                     # rebuild the PDF report
```

To get the same request IDs as in the report, run `python scripts/reset_db.py` before starting the server and generating evidence.

| Folder | Content |
|--------|---------|
| `src/oralbot/` | application code |
| `tests/` | pytest suites (one per module + scenario + API) |
| `evidence/transcripts/` | 9 generated conversation transcripts (5 use cases + negatives) |
| `evidence/screenshots/` | browser screenshots of those sessions + Swagger |
| `evidence/pytest_output.txt`, `evidence/metrics.json` | test log and evaluation numbers |
| `data/eval/nlu_eval.json` | labelled evaluation set (normal + stress) |
| `docs/` | diagrams |
| `report/` | report PDF, proposal PDF (for faculty approval) + build scripts |
| `docs/PROJECT_PROPOSAL.md` | title, users, problem, 5 use cases, architecture, Phase II plan |

## 7. Limitations (Phase I)

* NLU is rule based. It reaches 100% on our in-domain eval set but only **25% on the stress set** (indirect wording,
  Hinglish, multi-intent). Most misses fall back to "please rephrase", so the failure is safe but annoying.
* English only, ISO dates only (`2027-03-15`, `in 2028`), no relative dates like "next month".
* Notification is simulated only, and media export is not available (reported as `[FAILED]`).
* Roles are self-declared in the request. There is no login yet.
* One SQLite connection with a lock. That is fine for a demo, but it won't scale to many users at once.
* No transcript search yet. The bot cannot check *which* words are being quoted, only how many.

## 8. Phase II plan

Transcript search with citations (embedding retrieval over transcript segments), consent-aware retrieval
(segments a user is not cleared for are filtered *before* retrieval), a reviewer approval workflow with
proper auth, and an LLM/embedding fallback for intents the rules miss.

## 9. AI assistance disclosure

We used Claude (Anthropic) as an assistant for:

- **Analysis and design:** discussing consent rules, use cases and dialogue design.
- **Code:** syntax help, debugging and code suggestions.
- **Test data:** preparing synthetic seed data, the NLU evaluation set and test cases.
- **Report:** formatting, layout and wording.
- **Prayogshala setup:** troubleshooting the Jupyter proxy and startup commands.

The team reviewed, ran and tested all the work.

## 10. References

See the report (`report/Group_40_A1_PhaseI_Report.pdf`, section 13).
