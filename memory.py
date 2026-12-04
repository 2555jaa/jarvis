import json
import sqlite3
import threading
import time
from pathlib import Path


class Memory:
    """SQLite: facts, history, voice_timings, projects. Salama kwa threads (daemon + dashboard)."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.RLock()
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
            CREATE TABLE IF NOT EXISTS projects(
                name TEXT PRIMARY KEY,
                path TEXT NOT NULL,
                stack TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT ''
            );
            """
        )
        self.db.commit()

    def _q(self, sql: str, params: tuple = (), commit: bool = False) -> list[tuple]:
        with self.lock:
            rows = self.db.execute(sql, params).fetchall()
            if commit:
                self.db.commit()
            return rows

    # ---------- facts ----------
    def remember(self, key: str, value: str) -> str:
        self._q(
            "INSERT INTO facts(key, value, updated) VALUES(?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated=excluded.updated",
            (key.strip().lower(), value.strip(), time.time()), commit=True,
        )
        return f"Nimekumbuka: {key} → {value}"

    def recall(self, query: str, limit: int = 10) -> list[tuple[str, str]]:
        q = f"%{query.strip().lower()}%"
        return self._q(
            "SELECT key, value FROM facts WHERE key LIKE ? OR lower(value) LIKE ? ORDER BY updated DESC LIMIT ?",
            (q, q, limit),
        )

    def all_facts(self, limit: int = 30) -> list[tuple[str, str]]:
        return self._q("SELECT key, value FROM facts ORDER BY updated DESC LIMIT ?", (limit,))

    # ---------- history ----------
    def log(self, user: str, reply: str, tier: str, ms: int) -> None:
        self._q("INSERT INTO history(ts, user, reply, tier, ms) VALUES(?, ?, ?, ?, ?)",
                (time.time(), user, reply, tier, ms), commit=True)

    def recent_exchanges(self, n: int = 4) -> list[tuple[str, str]]:
        """Mazungumzo n ya mwisho (user, reply), ya zamani kwanza. Makosa hayajumuishwi."""
        rows = self._q("SELECT user, reply FROM history WHERE tier != 'error' ORDER BY id DESC LIMIT ?", (n,))
        return [(u, r) for u, r in reversed(rows) if u.strip() and r.strip()]

    def recent_history(self, n: int = 20) -> list[dict]:
        rows = self._q("SELECT ts, user, reply, tier, ms FROM history ORDER BY id DESC LIMIT ?", (n,))
        return [dict(zip(("ts", "user", "reply", "tier", "ms"), r)) for r in rows]

    def tier_stats(self, since: float) -> dict:
        rows = self._q("SELECT tier, COUNT(*), AVG(ms) FROM history WHERE ts >= ? GROUP BY tier", (since,))
        total = sum(r[1] for r in rows) or 1
        return {t: {"count": c, "pct": round(100 * c / total, 1), "avg_ms": int(a or 0)} for t, c, a in rows}

    def repeated_local(self, since: float, min_count: int = 2, limit: int = 15) -> list[tuple[str, int]]:
        """Amri za tier 2 zinazojirudia: wagombea wa pattern mpya ya tier 1."""
        return self._q(
            "SELECT lower(trim(user)) u, COUNT(*) c FROM history WHERE tier='local' AND ts >= ? "
            "GROUP BY u HAVING c >= ? ORDER BY c DESC LIMIT ?", (since, min_count, limit))

    def log_timing(self, data: dict) -> None:
        self._q("INSERT INTO voice_timings(ts, data) VALUES(?, ?)", (time.time(), json.dumps(data)), commit=True)

    # ---------- projects ----------
    def add_project(self, name: str, path: str, stack: str = "", notes: str = "") -> None:
        self._q(
            "INSERT INTO projects(name, path, stack, notes) VALUES(?, ?, ?, ?) ON CONFLICT(name) DO UPDATE SET "
            "path=excluded.path, stack=excluded.stack, notes=CASE WHEN excluded.notes='' THEN projects.notes "
            "ELSE excluded.notes END", (name.lower(), path, stack, notes), commit=True)

    def get_project(self, name: str) -> dict | None:
        """Jina kamili, au bila '-', '_' na nafasi ("vuka pay" == "vuka-pay" == "vukapay")."""
        norm = lambda s: "".join(c for c in s.lower() if c.isalnum())  # noqa: E731
        for row in self.list_projects():
            if norm(row["name"]) == norm(name):
                return row
        return None

    def list_projects(self) -> list[dict]:
        rows = self._q("SELECT name, path, stack, notes FROM projects ORDER BY name")
        return [dict(zip(("name", "path", "stack", "notes"), r)) for r in rows]
