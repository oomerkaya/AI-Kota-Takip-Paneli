from datetime import datetime, timezone

from app.models import parse_time


def test_parse_time_variants():
    a = parse_time("2026-11-29T15:39:59.557107+00:00")
    b = parse_time("2026-11-29T17:01:11Z")
    c = parse_time(1796428800)
    assert all(x.tzinfo is not None for x in (a, b, c))
    assert b == datetime(2026, 11, 29, 17, 1, 11, tzinfo=timezone.utc)
    assert parse_time(None) is None
