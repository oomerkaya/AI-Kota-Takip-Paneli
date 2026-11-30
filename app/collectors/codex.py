import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

from ..models import CollectorResult, Reading, parse_time

DAYS = 14
TAIL_BYTES = 4_000_000  # oturum dosyaları büyüyebilir; son rate_limits kaydı dosya sonundadır


def _recent_files(root: Path, now: datetime) -> list[Path]:
    """Yalnız son DAYS günün YYYY/MM/DD klasörleri; tüm geçmişi her seferinde taramaz."""
    files = []
    day = now.astimezone(timezone.utc).date()
    for i in range(DAYS + 1):
        d = day - timedelta(days=i)
        folder = root / f"{d.year:04d}" / f"{d.month:02d}" / f"{d.day:02d}"
        if folder.is_dir():
            files.extend(p for p in folder.glob("rollout-*.jsonl") if p.is_file())
    return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)


def _tail_lines(path: Path) -> list[str]:
    with path.open("rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - TAIL_BYTES))
        data = f.read()
    lines = data.decode("utf-8", errors="replace").splitlines()
    return lines[1:] if size > TAIL_BYTES else lines  # ilk satır yarım kesilmiş olabilir


def collect(home: Path, now: datetime) -> CollectorResult:
    root = Path(home) / ".codex" / "sessions"
    candidate = timestamp = None
    for path in _recent_files(root, now) if root.is_dir() else []:
        try:
            lines = _tail_lines(path)
        except OSError:
            continue
        for line in reversed(lines):
            try:
                obj = json.loads(line)
                limits = obj.get("payload", {}).get("rate_limits")
            except (ValueError, AttributeError):
                continue
            if isinstance(limits, dict) and limits:
                candidate, timestamp = limits, obj.get("timestamp")
                break
        if candidate:
            break
    if not candidate:
        return CollectorResult("codex", None, "stale", "Codex verisi yok", [], {})
    readings, message = [], None
    for name in ("primary", "secondary"):
        limit = candidate.get(name)
        if not isinstance(limit, dict):
            continue
        mins = limit.get("window_minutes")
        label = {300: "5 saat", 10080: "Haftalık", 43200: "30 gün"}.get(mins, f"{mins} dk")
        try:
            reset = parse_time(limit.get("resets_at"))
        except (ValueError, TypeError, OverflowError, OSError):
            reset = None
        used = limit.get("used_percent")
        used = float(used) if isinstance(used, (int, float)) else None
        if reset and reset < now:
            used, message = 0.0, "Sıfırlandı (Codex açılınca doğrulanır)"
        readings.append(Reading("codex", None, name, label, used, reset, now))
    plan = candidate.get("plan_type")
    try:
        seen = parse_time(timestamp)
    except (ValueError, TypeError, AttributeError):
        seen = None
    return CollectorResult("codex", plan.title() if isinstance(plan, str) else None, "ok", message,
                           readings, {"last_seen": seen.isoformat() if seen else None})
