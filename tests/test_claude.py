import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from app.collectors.claude import collect, parse_usage

FIX = Path(__file__).parent / "fixtures"
NOW = datetime(2026,11,29,16,tzinfo=timezone.utc)


def credentials(tmp_path, expiry=4102444800000):
    d=tmp_path/".claude"; d.mkdir()
    (d/".credentials.json").write_text(json.dumps({"claudeAiOauth":{"accessToken":"FAKE-TOKEN-DO-NOT-LEAK","expiresAt":expiry,"subscriptionType":"pro"}}))


def test_parse_limits_array():
    payload=json.loads((FIX/"claude_usage.json").read_text())
    readings, extra=parse_usage(payload,NOW)
    assert [r.label for r in readings] == ["5 saatlik oturum","Haftalık"]
    assert extra["breakdown"][0]["name"] == "Claude Code"


def test_parse_fallback_five_hour():
    p=json.loads((FIX/"claude_usage.json").read_text()); p.pop("limits")
    assert len(parse_usage(p,NOW)[0]) == 2


def test_expired_token_no_request(tmp_path):
    credentials(tmp_path,1)
    def fail(*args): raise AssertionError("request should not run")
    assert collect(tmp_path,NOW,fail).status == "stale"


def test_401_sets_retry(tmp_path):
    credentials(tmp_path)
    result=collect(tmp_path,NOW,lambda *a:(401,None))
    assert result.status == "error" and result.retry_after_s == 1800


def test_credentials_unreadable(tmp_path):
    d=tmp_path/".claude"; d.mkdir(); (d/".credentials.json").write_text("{")
    assert collect(tmp_path,NOW).status == "error"


def test_token_never_in_result(tmp_path):
    shutil.copytree(FIX/"claude_credentials.json",tmp_path/"bad",dirs_exist_ok=True) if False else None
    (tmp_path/".claude").mkdir(); shutil.copyfile(FIX/"claude_credentials.json",tmp_path/".claude"/".credentials.json")
    result=collect(tmp_path,NOW,lambda *a:(200,json.loads((FIX/"claude_usage.json").read_text())))
    assert "FAKE-TOKEN-DO-NOT-LEAK" not in repr(result)
