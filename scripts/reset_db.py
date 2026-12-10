"""Delete the SQLite db so the next start re-seeds clean synthetic data.
Run this before recording the demo / generating evidence so REQ ids match."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from oralbot import config, db  # noqa: E402

p = Path(config.DB_PATH)
if p.exists():
    p.unlink()
    print("removed", p)
conn = db.get_conn()
db.init_db(conn)
print("fresh database seeded at", p)
