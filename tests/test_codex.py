import shutil
from datetime import datetime, timezone, timedelta
from pathlib import Path

from app.collectors.codex import collect
from app.models import parse_time

FIX = Path(__file__).parent / "fixtures" / "codex"


def fixture_home(tmp_path):
    dest = tmp_path / ".codex" / "sessions"
    shutil.copytree(FIX, dest)
    return tmp_path


def test_reads_latest_rate_limits(tmp_path):
    result = collect(fixture_home(tmp_path), datetime(2026,11,29,15,tzinfo=timezone.utc))
    assert result.plan == "Free" and result.readings[0].used_percent == 64.0
    assert result.readings[0].label == "30 gün"
    assert result.readings[0].resets_at == parse_time(1796428800)


def test_skips_null_and_walks_back(tmp_path):
    result = collect(fixture_home(tmp_path), datetime(2026,11,29,15,tzinfo=timezone.utc))
    assert result.readings[0].used_percent == 64.0


def test_skips_corrupt_lines(tmp_path):
    assert collect(fixture_home(tmp_path), datetime(2026,11,29,15,tzinfo=timezone.utc)).readings


def test_reset_passed_sets_zero(tmp_path):
    result = collect(fixture_home(tmp_path), datetime(2026,12,10,tzinfo=timezone.utc))
    assert result.readings[0].used_percent == 0


def test_no_data_is_stale(tmp_path):
    assert collect(tmp_path, datetime.now(timezone.utc)).status == "stale"
