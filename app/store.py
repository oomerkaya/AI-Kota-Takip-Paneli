import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .models import CollectorResult, reading_key


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS readings (observed_at TEXT, source TEXT, key TEXT, label TEXT, used_percent REAL, resets_at TEXT)")
            db.execute("CREATE INDEX IF NOT EXISTS readings_source_time ON readings(source, observed_at)")
            db.execute("CREATE TABLE IF NOT EXISTS notified (key TEXT PRIMARY KEY, at TEXT)")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def record(self, result: CollectorResult) -> None:
        with self._connect() as db:
            db.executemany("INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?)", [
                (r.observed_at.astimezone(timezone.utc).isoformat(), r.source, reading_key(r), r.label,
                 r.used_percent, r.resets_at.astimezone(timezone.utc).isoformat() if r.resets_at else None)
                for r in result.readings])

    def history(self, source: str, since: datetime) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT key,label,used_percent,observed_at FROM readings WHERE source=? AND observed_at>=? ORDER BY observed_at", (source, since.astimezone(timezone.utc).isoformat())).fetchall()
        return [dict(zip(("key", "label", "used_percent", "observed_at"), row)) for row in rows]

    def was_notified(self, key: str) -> bool:
        with self._connect() as db:
            return db.execute("SELECT 1 FROM notified WHERE key=?", (key,)).fetchone() is not None

    def mark_notified(self, key: str) -> None:
        with self._connect() as db:
            db.execute("INSERT OR IGNORE INTO notified VALUES (?, ?)", (key, datetime.now(timezone.utc).isoformat()))

    def prune(self, before: datetime) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM readings WHERE observed_at < ?", (before.astimezone(timezone.utc).isoformat(),))
