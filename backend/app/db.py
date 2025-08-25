# app/db.py
import os, json, sqlite3
from typing import Dict, Any

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data.db")

# one shared connection (ok for this simple app)
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
conn.execute("""
CREATE TABLE IF NOT EXISTS preferences (
  session_id TEXT NOT NULL,
  key        TEXT NOT NULL,
  value      TEXT NOT NULL,
  PRIMARY KEY (session_id, key)
)
""")
conn.commit()

def set_pref(session_id: str, key: str, value: Any) -> None:
    payload = json.dumps(value)
    conn.execute(
        "INSERT INTO preferences(session_id,key,value) VALUES(?,?,?) "
        "ON CONFLICT(session_id,key) DO UPDATE SET value=excluded.value",
        (session_id, key, payload),
    )
    conn.commit()

def get_prefs(session_id: str) -> Dict[str, Any]:
    rows = conn.execute(
        "SELECT key, value FROM preferences WHERE session_id=?", (session_id,)
    ).fetchall()
    out: Dict[str, Any] = {}
    for k, v in rows:
        try:
            out[k] = json.loads(v)
        except Exception:
            out[k] = v
    return out
