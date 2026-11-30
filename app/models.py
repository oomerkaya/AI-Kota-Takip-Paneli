from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal


@dataclass(frozen=True)
class Reading:
    source: str
    group: str | None
    window_id: str
    label: str
    used_percent: float | None
    resets_at: datetime | None
    observed_at: datetime


@dataclass
class CollectorResult:
    source: str
    plan: str | None
    status: Literal["ok", "stale", "error"]
    message: str | None
    readings: list[Reading]
    extra: dict = field(default_factory=dict)
    retry_after_s: int | None = None


def parse_time(value: str | int | float | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, timezone.utc)
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def reading_key(r: Reading) -> str:
    return f"{r.source}|{r.group or ''}|{r.window_id}"
