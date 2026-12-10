"""
Evaluation script - produces the numbers in the report (section 8).

Metrics (why we picked them is explained in the report):
  M1 intent accuracy + macro-F1 on held-out labelled utterances
  M2 slot exact-match accuracy (per slot and per utterance)
  M3 rule-engine decision accuracy vs. hand-labelled expected outcomes
  M4 scenario task success rate (5 use cases + negatives) and turns per scenario
  M5 false-success rate: replies that say [EXECUTED] when the tool did not execute (must be 0)
  M6 response latency per turn (p50 / p95), repeated N times

    python scripts/evaluate.py --repeats 5
"""
import argparse
import json
import logging
import platform
import statistics
import sys
import tempfile
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from oralbot import db, nlu  # noqa: E402
from oralbot.consent_rules import evaluate_use_request  # noqa: E402
from run_use_cases import SCENARIOS  # noqa: E402

NAMES = ["meera", "joseph", "harpreet", "anil", "lakshmi", "rafiq"]
TAGS = {"EXECUTED": "[EXECUTED]", "SIMULATED": "[SIMULATED]", "FAILED": "[FAILED]",
        "PENDING_APPROVAL": "[PENDING APPROVAL]"}


def eval_intents(items):
    y_true, y_pred, errors = [], [], []
    for text, gold in items:
        pred = nlu.parse(text, NAMES)["intent"]
        y_true.append(gold)
        y_pred.append(pred)
        if pred != gold:
            errors.append({"text": text, "gold": gold, "pred": pred})
    acc = sum(a == b for a, b in zip(y_true, y_pred)) / len(y_true)
    f1s = []
    for label in sorted(set(y_true)):
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == label and p != label)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    return {"n": len(items), "accuracy": round(acc, 3), "macro_f1": round(statistics.mean(f1s), 3), "errors": errors}


def eval_slots(items):
    per_slot = defaultdict(lambda: [0, 0])
    full_ok = 0
    errors = []
    for text, gold in items:
        got = nlu.parse(text, NAMES)["slots"]
        all_ok = True
        for k, v in gold.items():
            per_slot[k][1] += 1
            if got.get(k) == v:
                per_slot[k][0] += 1
            else:
                all_ok = False
                errors.append({"text": text, "slot": k, "gold": v, "got": got.get(k)})
        full_ok += all_ok
    total_c = sum(c for c, _ in per_slot.values())
    total_n = sum(n for _, n in per_slot.values())
    return {"utterances": len(items), "utterance_exact_match": round(full_ok / len(items), 3),
            "slot_accuracy": round(total_c / total_n, 3),
            "per_slot": {k: f"{c}/{n}" for k, (c, n) in sorted(per_slot.items())}, "errors": errors}


def eval_decisions(items):
    conn = db.get_conn(":memory:")
    db.init_db(conn)
    ok, errors = 0, []
    for req, gold in items:
        consent = db.get_current_consent(conn, req["interview_id"])
        hist = db.get_consent_history(conn, req["interview_id"])
        got = evaluate_use_request(consent, req, history=hist, today="2026-12-05")["outcome"]
        if got == gold:
            ok += 1
        else:
            errors.append({"request": req, "gold": gold, "got": got})
    return {"n": len(items), "accuracy": round(ok / len(items), 3), "errors": errors}


def run_scenarios_once():
    from fastapi.testclient import TestClient
    from oralbot.main import create_app
    tmp = Path(tempfile.mkdtemp()) / "eval.db"
    client = TestClient(create_app(db_path=str(tmp)))
    latencies, results, false_success, tag_mismatch = [], [], 0, 0
    pending_req = None
    for sc_id, _title, role, turns, _ in SCENARIOS:
        passed = True
        for msg, must in turns:
            msg = msg.replace("{pending_req}", pending_req or "REQ-????")
            t0 = time.perf_counter()
            out = client.post("/chat", json={"session_id": sc_id, "message": msg, "role": role}).json()
            latencies.append((time.perf_counter() - t0) * 1000)
            status = (out.get("action") or {}).get("status")
            if status == "PENDING_APPROVAL":
                pending_req = out["action"]["data"]["request_id"]
            if "[EXECUTED]" in out["reply"] and status != "EXECUTED":
                false_success += 1
            if status and TAGS[status] not in out["reply"]:
                tag_mismatch += 1
            if must and must not in out["reply"]:
                passed = False
        results.append({"id": sc_id, "turns": len(turns), "pass": passed})
    return latencies, results, false_success, tag_mismatch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=5)
    args = ap.parse_args()
    logging.disable(logging.INFO)

    data = json.loads((ROOT / "data" / "eval" / "nlu_eval.json").read_text(encoding="utf-8"))
    report = {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "processor": platform.processor()},
        "M1_intent": eval_intents(data["intents"]),
        "M1b_intent_stress": eval_intents(data["intents_hard"]),
        "M2_slots": eval_slots(data["slots"]),
        "M3_decisions": eval_decisions(data["decisions"]),
    }

    all_lat, runs = [], []
    for _ in range(args.repeats):
        lat, res, fs, tm = run_scenarios_once()
        all_lat += lat
        runs.append({"pass": sum(r["pass"] for r in res), "total": len(res), "false_success": fs, "tag_mismatch": tm,
                     "mean_ms": statistics.mean(lat)})
    res_last = res
    lat_sorted = sorted(all_lat)
    report["M4_task_success"] = {
        "scenarios": len(res_last), "passed": sum(r["pass"] for r in res_last),
        "rate": round(sum(r["pass"] for r in res_last) / len(res_last), 3),
        "turns_per_scenario": {r["id"]: r["turns"] for r in res_last},
        "consistent_across_repeats": len({(r["pass"], r["total"]) for r in runs}) == 1,
    }
    report["M5_false_success"] = {"false_success_replies": sum(r["false_success"] for r in runs),
                                  "status_tag_mismatches": sum(r["tag_mismatch"] for r in runs),
                                  "turns_checked": len(all_lat)}
    report["M6_latency_ms"] = {
        "repeats": args.repeats, "turns_measured": len(all_lat),
        "p50": round(statistics.median(lat_sorted), 2),
        "p95": round(lat_sorted[int(0.95 * (len(lat_sorted) - 1))], 2),
        "max": round(lat_sorted[-1], 2),
        "mean_per_run": [round(r["mean_ms"], 2) for r in runs],
        "note": "In-process FastAPI TestClient incl. SQLite writes; no network.",
    }

    out_dir = ROOT / "evidence"
    (out_dir / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: (v if k.startswith("M") is False else {kk: vv for kk, vv in v.items() if kk != "errors"})
                      for k, v in report.items()}, indent=2))
    for e in report["M1b_intent_stress"]["errors"]:
        print(f"stress miss: {e['text']!r}  gold={e['gold']} pred={e['pred']}")


if __name__ == "__main__":
    main()
