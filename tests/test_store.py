from datetime import datetime, timedelta, timezone

from app.models import CollectorResult, Reading
from app.store import Store


def reading(at, used=42.5):
    return Reading("claude", None, "session", "5 saatlik oturum", used,
                   at + timedelta(hours=2), at)


def test_store_roundtrip(tmp_path):
    now = datetime.now(timezone.utc)
    store = Store(tmp_path / "history.db")
    store.record(CollectorResult("claude", "Pro", "ok", None, [reading(now)], {}))
    row, = store.history("claude", now - timedelta(minutes=1))
    assert row["used_percent"] == 42.5
    assert row["label"] == "5 saatlik oturum"


def test_store_notified_flags(tmp_path):
    store = Store(tmp_path / "history.db")
    assert not store.was_notified("k")
    store.mark_notified("k")
    assert store.was_notified("k")
    assert Store(tmp_path / "history.db").was_notified("k")


def test_store_prune(tmp_path):
    now = datetime.now(timezone.utc)
    store = Store(tmp_path / "history.db")
    store.record(CollectorResult("claude", None, "ok", None,
                  [reading(now - timedelta(days=31)), reading(now - timedelta(days=1))], {}))
    store.prune(now - timedelta(days=30))
    rows = store.history("claude", now - timedelta(days=35))
    assert len(rows) == 1
