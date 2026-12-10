"""
Terminal chat - talks to the dialogue manager directly (no server needed).

    python scripts/chat_cli.py                 # uses data/oralbot.db
    python scripts/chat_cli.py --role archivist
    python scripts/chat_cli.py --fresh         # start from a clean seeded db
"""
import argparse
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from oralbot import config, db  # noqa: E402
from oralbot.dialogue import DialogueManager  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", default="researcher")
    ap.add_argument("--db", default=config.DB_PATH)
    ap.add_argument("--fresh", action="store_true", help="delete the db file and re-seed")
    args = ap.parse_args()

    if args.fresh and Path(args.db).exists():
        Path(args.db).unlink()
    conn = db.get_conn(args.db)
    db.init_db(conn)
    bot = DialogueManager(conn)
    sid = "cli-" + uuid.uuid4().hex[:6]
    print(f"Oral-history consent assistant (session {sid}, role {args.role}). Type 'quit' to exit.\n")
    while True:
        try:
            text = input("you> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text.strip().lower() in ("quit", "exit"):
            break
        out = bot.handle(sid, text, role=args.role)
        print("bot> " + out["reply"].replace("\n", "\n     "))
        tag = (out["action"] or {}).get("status")
        print(f"     (intent={out['intent']}, score={out['nlu_score']}{', tool=' + tag if tag else ''})\n")


if __name__ == "__main__":
    main()
