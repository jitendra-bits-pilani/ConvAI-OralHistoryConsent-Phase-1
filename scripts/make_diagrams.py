"""
Draws the architecture / component / flow / data diagrams for the report
into docs/. Plain matplotlib boxes and arrows so anyone can re-generate them.

    python scripts/make_diagrams.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

NL_CH = chr(10)


def NL_JOIN(parts):
    return NL_CH.join(parts)


OUT = Path(__file__).resolve().parents[1] / "docs"
OUT.mkdir(exist_ok=True)

C_UI, C_API, C_DM, C_NLU, C_RULE, C_TOOL, C_DB = ("#dbe9f6", "#e8e0f4", "#fde9c8", "#d9f0d9",
                                                  "#f9d6d5", "#e2f0f3", "#ececec")


def box(ax, x, y, w, h, text, color, fs=9, bold_first=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=color, ec="#444", lw=1.1))
    lines = text.split("\n")
    if bold_first:
        ax.text(x + w / 2, y + h - 0.22, lines[0], ha="center", va="top", fontsize=fs + 1, weight="bold")
        ax.text(x + w / 2, y + h - 0.55, "\n".join(lines[1:]), ha="center", va="top", fontsize=fs - 0.5,
                linespacing=1.35)
    else:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs)


def arrow(ax, x1, y1, x2, y2, label="", color="#333", style="-|>", ls="-", lx=0, ly=0.12):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, color=color, lw=1.3, linestyle=ls))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, ha="center", fontsize=7.5, color="#222",
                bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.5))


def new_ax(w, h, title):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w * 1.0)
    ax.set_ylim(0, h * 1.0)
    ax.axis("off")
    ax.set_title(title, fontsize=12, weight="bold", pad=8)
    return fig, ax


def high_level():
    fig, ax = new_ax(13, 7.5, "Figure 1 - High-level architecture: Oral-History Consent & Quotation-Clearance Assistant")
    box(ax, 0.3, 5.3, 2.4, 1.5, "Users\nresearcher / teacher\ncurator / archivist", C_UI)
    box(ax, 0.3, 3.2, 2.4, 1.5, "Clients\nWeb chat UI (index.html)\nCLI (chat_cli.py)\nSwagger /docs", C_UI)
    box(ax, 3.4, 3.2, 2.5, 1.5, "FastAPI layer\nPOST /chat\nGET /interviews, /requests\n/sessions, /audit, /health", C_API)
    box(ax, 6.6, 3.0, 2.7, 1.9, "Dialogue Manager\nstate tracking, slot filling\ncoreference, clarification\nconfirmation, response\ngeneration", C_DM)
    box(ax, 6.6, 5.5, 2.7, 1.4, "NLU\npreprocess, intent scoring\nslot extraction", C_NLU)
    box(ax, 10.0, 5.5, 2.7, 1.4, "Consent Rule Engine\nmedia / audience / quote\nembargo / withdrawal", C_RULE)
    box(ax, 10.0, 3.0, 2.7, 1.9, "Tool layer\ncheck_and_record_use\nrecord_withdrawal\napprove / notify (sim)\nexport (unavailable)", C_TOOL)
    box(ax, 6.6, 0.4, 6.1, 1.8, "SQLite (data/oralbot.db)\nnarrators, interviews, consent_records (versioned)\nuse_requests, audit_log, sessions, turns", C_DB)

    arrow(ax, 1.5, 5.3, 1.5, 4.7, "types message")
    arrow(ax, 2.7, 3.95, 3.4, 3.95, "HTTP/JSON")
    arrow(ax, 5.9, 3.95, 6.6, 3.95, "handle()")
    arrow(ax, 7.95, 4.9, 7.95, 5.5, "parse()")
    arrow(ax, 9.3, 3.95, 10.0, 3.95, "tool call")
    arrow(ax, 11.35, 4.9, 11.35, 5.5, "evaluate()")
    arrow(ax, 11.35, 3.0, 11.35, 2.2, "txn + audit")
    arrow(ax, 7.95, 3.0, 7.95, 2.2, "load/save state")
    arrow(ax, 6.6, 3.4, 5.9, 3.4, "reply + status tag", color="#1b5e20", lx=0, ly=-0.32)
    ax.text(0.3, 1.9, "Status tags returned to user:\n[EXECUTED]  [SIMULATED]\n[FAILED]  [PENDING APPROVAL]",
            fontsize=8.5, va="top", bbox=dict(fc="#fffbe6", ec="#c9a400"))
    ax.text(0.3, 0.55, "All data synthetic. No LLM / API key needed (offline, deterministic).", fontsize=8, style="italic")
    fig.savefig(OUT / "fig1_architecture.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


def components():
    fig, ax = new_ax(13, 6.6, "Figure 2 - Component diagram with module interfaces and owners")
    top_y, top_h, bot_y, bot_h = 3.9, 2.1, 0.5, 2.0
    comps = [
        (0.3, top_y, top_h, "main.py  (Jitendra)", ["create_app(db_path)", "POST /chat -> ChatOut", "GET /sessions/{id}", "GET /interviews/{id}/consent", "GET /requests, /audit"], C_API),
        (3.5, top_y, top_h, "dialogue.py  (Jitendra)", ["DialogueManager.handle(", "  session_id, text, role) -> dict", "_route / _merge_slots", "_resolve_interview", "_continue_task / _do_<intent>"], C_DM),
        (6.7, top_y, top_h, "nlu.py  (Ghanshyam)", ["preprocess(text)", "classify_intent(text)", "  -> (intent, score)", "extract_slots(text, names)", "parse(text) -> dict"], C_NLU),
        (9.9, top_y, top_h, "consent_rules.py  (Navin)", ["evaluate_use_request(", "  consent, request,", "  history, today) -> decision", "find_requests_broken_by(", "  new_consent, requests)"], C_RULE),
        (3.5, bot_y, bot_h, "tools.py  (Sravani)", ["ActionResult(status, msg, data)", "check_and_record_use()", "record_withdrawal()", "approve_pending_request()", "notify_narrator() / export_media_clip()"], C_TOOL),
        (6.7, bot_y, bot_h, "db.py + seed_data.py (Sravani)", ["get_conn / init_db / load_seed", "get_current_consent / history", "insert_consent_version", "insert/list/update use_requests", "load/save_session, write_audit"], C_DB),
        (0.3, bot_y, bot_h, "config.py  (Jitendra)", ["DB_PATH, REVIEW_AUDIENCES", "MEDIA_EXPORT_ENABLED", "NOTIFY_MODE, INTENT_MIN_SCORE", "(read from .env / env vars)"], "#f5f5f5"),
        (9.9, bot_y, bot_h, "tests/ (all members)", ["test_nlu.py (Ghanshyam)", "test_consent_rules.py (Navin)", "test_tools.py (Sravani)", "test_dialogue_scenarios.py,", "test_api.py (Jitendra)"], "#fff7e0"),
    ]
    for x, y, h, head, body, col in comps:
        box(ax, x, y, 2.9, h, NL_JOIN([head] + body), col, fs=8.3)
    mid = top_y + top_h / 2
    arrow(ax, 3.2, mid, 3.5, mid)
    arrow(ax, 6.4, mid, 6.7, mid)
    arrow(ax, 4.6, top_y, 4.6, bot_y + bot_h, "calls tools", lx=0.55, ly=0)
    arrow(ax, 6.4, bot_y + 1.0, 6.7, bot_y + 1.0)
    arrow(ax, 6.4, bot_y + bot_h - 0.05, 9.9, top_y, "evaluate / re-check", lx=0.9, ly=0.2)
    arrow(ax, 5.9, top_y, 7.0, bot_y + bot_h, "session state", lx=-0.35, ly=-0.25)
    arrow(ax, 1.75, bot_y + bot_h, 1.75, top_y, "settings", lx=0.45, ly=0)
    fig.savefig(OUT / "fig2_components.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


def pipeline():
    fig, ax = new_ax(16.6, 5.6, "Figure 3 - User-to-response pipeline for one turn (with clarification and confirmation loops)")
    steps = [
        ("1. Validate", ["empty input?", "> 1000 chars?"]),
        ("2. Preprocess", ["lowercase, quotes,", "typo fixes"]),
        ("3. Intent", ["weighted regex cues", "score < 1.0 = unknown"]),
        ("4. Slots", ["ID, media, audience,", "words, credit, date"]),
        ("5. Merge state", ["ID > name > 'it'", "> last interview"]),
        ("6. Clarify?", ["missing/ambiguous:", "ask ONE question"]),
        ("7. Confirm?", ["state change needs", "explicit yes / no"]),
        ("8. Tool + rules", ["SQLite transaction,", "audit row"]),
        ("9. Respond", ["decision, reasons,", "status tag"]),
    ]
    w, gap = 1.6, 0.2
    cols = [C_API, C_NLU, C_NLU, C_NLU, C_DM, C_DM, C_DM, C_TOOL, C_DM]
    for i, (h, b) in enumerate(steps):
        x = 0.3 + i * (w + gap)
        box(ax, x, 2.0, w, 1.7, NL_JOIN([h] + b), cols[i], fs=8.3)
        if i < len(steps) - 1:
            arrow(ax, x + w, 2.85, x + w + gap, 2.85)
    x6 = 0.3 + 5 * (w + gap) + w / 2
    x7 = 0.3 + 6 * (w + gap) + w / 2
    ax.annotate("", xy=(x6 - 0.35, 2.0), xytext=(x6 + 0.35, 2.0),
                arrowprops=dict(arrowstyle="-|>", connectionstyle="arc3,rad=-1.2", color="#b3261e", lw=1.3))
    ax.text(x6, 1.05, "clarification loop: user answers ->" + NL_CH + "merge slots -> check again", ha="center",
            fontsize=8, color="#b3261e")
    ax.annotate("", xy=(x7 - 0.35, 3.7), xytext=(x7 + 0.35, 3.7),
                arrowprops=dict(arrowstyle="-|>", connectionstyle="arc3,rad=1.2", color="#1d4ed8", lw=1.3))
    ax.text(x7, 4.35, "'no' -> cancelled," + NL_CH + "nothing changed", ha="center", fontsize=8, color="#1d4ed8")
    ax.text(0.3, 0.35, "Session state (JSON in sessions table): active_intent, slots, awaiting, candidates, last_interview_id, "
                       "last_request_id, last_check, role, turn_no. Every turn is also stored in the turns table.",
            fontsize=8.5, style="italic")
    fig.savefig(OUT / "fig3_pipeline.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


def data_model():
    fig, ax = new_ax(13, 6.6, "Figure 4 - Data model (SQLite) and data flow of a consent withdrawal")
    box(ax, 0.3, 3.6, 2.6, 2.4, "narrators\nnarrator_id (PK)\nfull_name, pseudonym\ncommunity", C_DB, fs=8.5)
    box(ax, 3.4, 3.6, 2.8, 2.4, "interviews\ninterview_id (PK)\nnarrator_id (FK)\ntitle, recorded_on\ncollection, summary", C_DB, fs=8.5)
    box(ax, 6.7, 3.2, 3.0, 2.8, "consent_records\nconsent_id, interview_id\nversion (unique per itv)\nmedia_allowed, audiences\nquote_scope, max_words\nattribution, embargo\nstatus: active|withdrawn\n|superseded", C_RULE, fs=8.2)
    box(ax, 10.2, 3.2, 2.6, 2.8, "use_requests\nrequest_id REQ-nnnn\ninterview, media,\naudience, words\ndecision, status:\ncleared|denied|\npending|revoked", C_TOOL, fs=8.2)
    box(ax, 6.7, 0.4, 3.0, 2.0, "audit_log\nactor, action, target\nstatus EXECUTED|SIMULATED\n|FAILED|PENDING_APPROVAL", "#f5f5f5", fs=8.2)
    box(ax, 10.2, 0.4, 2.6, 2.0, "sessions / turns\nstate_json per session\nevery user/bot message", C_DM, fs=8.2)
    arrow(ax, 2.9, 4.8, 3.4, 4.8, "1:N")
    arrow(ax, 6.2, 4.8, 6.7, 4.8, "1:N")
    arrow(ax, 9.7, 4.6, 10.2, 4.6, "checked vs")
    ax.text(0.3, 2.6, "Withdrawal flow (one transaction):\n"
                      " a) current version -> 'superseded'\n"
                      " b) insert version n+1 without the\n     withdrawn audience/media\n"
                      " c) re-evaluate every cleared/pending\n     request -> 'revoked' if now denied\n"
                      " d) audit rows; commit (rollback on error)",
            fontsize=8.5, va="top", bbox=dict(fc="#fffbe6", ec="#c9a400"))
    fig.savefig(OUT / "fig4_data_model.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    high_level()
    components()
    pipeline()
    data_model()
    print("diagrams written to", OUT)
