"""
Small settings module. We read everything from environment variables
(or a .env file if present) so nothing is hardcoded in the code.

Owner: Jitendra Rajput (integration / config)
"""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv(env_path):
    # tiny .env reader - didn't want to add python-dotenv just for this
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        # real env vars win over the file
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_dotenv(PROJECT_ROOT / ".env")


def _as_bool(val, default=False):
    if val is None:
        return default
    return str(val).strip().lower() in ("1", "true", "yes", "on")


DB_PATH = os.environ.get("ORALBOT_DB_PATH", str(PROJECT_ROOT / "data" / "oralbot.db"))
if DB_PATH != ":memory:" and not Path(DB_PATH).is_absolute():
    # relative paths in .env are taken from the project folder, not from wherever you ran the command
    DB_PATH = str(PROJECT_ROOT / DB_PATH)

# audiences that need an archivist sign-off even if consent allows them
# (public facing / money making uses are risky so a human has to look)
REVIEW_AUDIENCES = [
    a.strip() for a in os.environ.get("ORALBOT_REVIEW_AUDIENCES", "broadcast,commercial").split(",") if a.strip()
]

# phase 1: there is no real media export server and no email gateway
MEDIA_EXPORT_ENABLED = _as_bool(os.environ.get("ORALBOT_MEDIA_EXPORT_ENABLED"), False)
NOTIFY_MODE = os.environ.get("ORALBOT_NOTIFY_MODE", "simulate")  # only "simulate" is supported right now

# below this score the NLU says "not sure" and we ask the user to rephrase
INTENT_MIN_SCORE = float(os.environ.get("ORALBOT_INTENT_MIN_SCORE", "1.0"))

LOG_LEVEL = os.environ.get("ORALBOT_LOG_LEVEL", "INFO")
