import json
import sqlite3
import time
from pathlib import Path


class Memory:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS facts(
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS voice_timings(
                id INTEGER PRIMARY KEY,
                ts REAL NOT NULL,
                data TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS history(
                id INTEGER PRIMARY KEY,
                ts REAL NOT NULL,
                user TEXT NOT NULL,
                reply TEXT NOT NULL,
                tier TEXT NOT NULL,
                ms INTEGER NOT NULL
            );
            """
        )
        self.db.commit()

    def remember(self, key: str, value: str) -> str:
        self.db.execute(
            "INSERT INTO facts(key, value, updated) VALUES(?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated=excluded.updated",
            (key.strip().lower(), value.strip(), time.time()),
        )
        self.db.commit()
        return f"Nimekumbuka: {key} → {value}"

    def recall(self, query: str, limit: int = 10) -> list[tuple[str, str]]:
        q = f"%{query.strip().lower()}%"
        return self.db.execute(
            "SELECT key, value FROM facts WHERE key LIKE ? OR lower(value) LIKE ? "
            "ORDER BY updated DESC LIMIT ?",
            (q, q, limit),
        ).fetchall()

    def all_facts(self, limit: int = 30) -> list[tuple[str, str]]:
        return self.db.execute(
            "SELECT key, value FROM facts ORDER BY updated DESC LIMIT ?", (limit,)
        ).fetchall()

    def log(self, user: str, reply: str, tier: str, ms: int) -> None:
        self.db.execute(
            "INSERT INTO history(ts, user, reply, tier, ms) VALUES(?, ?, ?, ?, ?)",
            (time.time(), user, reply, tier, ms),
        )
        self.db.commit()

    def recent_exchanges(self, n: int = 4) -> list[tuple[str, str]]:
        """Mazungumzo n ya mwisho (user, reply), ya zamani kwanza. Makosa hayajumuishwi."""
        rows = self.db.execute(
            "SELECT user, reply FROM history WHERE tier != 'error' ORDER BY id DESC LIMIT ?", (n,)
        ).fetchall()
        return [(u, r) for u, r in reversed(rows) if u.strip() and r.strip()]

    def log_timing(self, data: dict) -> None:
        self.db.execute("INSERT INTO voice_timings(ts, data) VALUES(?, ?)", (time.time(), json.dumps(data)))
        self.db.commit()
