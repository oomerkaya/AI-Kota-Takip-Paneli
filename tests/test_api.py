from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.models import CollectorResult, Reading
from app.scheduler import Job, Scheduler
from app.store import Store
from app.main import create_app


def setup(tmp_path):
    now=datetime.now(timezone.utc)
    result=CollectorResult("claude","Pro","ok",None,[Reading("claude",None,"session","5 saatlik oturum",45,None,now)],{})
    sched=Scheduler([Job("claude",lambda:result,300)],Store(tmp_path/"db")); sched.latest["claude"]=result
    return TestClient(create_app(sched,sched.store),base_url="http://127.0.0.1:8765")


def test_status_shape(tmp_path):
    data=setup(tmp_path).get("/api/status").json()
    assert data["sources"][0]["readings"][0]["label"]=="5 saatlik oturum"


def test_bad_host_rejected(tmp_path):
    assert setup(tmp_path).get("/api/health",headers={"host":"evil.com"}).status_code==400


def test_no_token_in_status(tmp_path):
    assert "FAKE-TOKEN-DO-NOT-LEAK" not in setup(tmp_path).get("/api/status").text


def test_history_series(tmp_path):
    client=setup(tmp_path); client.get("/api/history?source=claude&days=7")
