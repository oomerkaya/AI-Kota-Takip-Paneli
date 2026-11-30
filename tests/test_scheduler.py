from datetime import datetime, timezone

from app.models import CollectorResult, Reading
from app.scheduler import Job, Scheduler
from app.store import Store


def ok():
    return CollectorResult("one","Pro","ok",None,[Reading("one",None,"w","Window",50,None,datetime.now(timezone.utc))],{})


def test_collector_exception_isolated(tmp_path):
    s=Scheduler([Job("bad",lambda:1/0,1),Job("good",ok,1)],Store(tmp_path/"db"))
    assert s.run_once("bad").status=="error" and s.run_once("good").status=="ok"


def test_keeps_last_good_readings(tmp_path):
    calls=iter([ok(),RuntimeError("fail")])
    def fn():
        value=next(calls)
        if isinstance(value,Exception): raise value
        return value
    s=Scheduler([Job("one",fn,1)],Store(tmp_path/"db"))
    good=s.run_once("one")
    failed=s.run_once("one")
    assert failed.status=="error"
    assert failed.readings==good.readings


def test_stale_result_keeps_last_good_readings(tmp_path):
    calls=iter([ok(),CollectorResult("one",None,"stale","Antigravity kapalı",[],{})])
    s=Scheduler([Job("one",lambda:next(calls),1)],Store(tmp_path/"db"))
    good=s.run_once("one")
    stale=s.run_once("one")
    assert stale.status=="stale" and stale.message=="Antigravity kapalı"
    assert stale.readings==good.readings and stale.plan=="Pro"
    assert stale.extra["updated_at"]==good.extra["updated_at"]


def test_backoff_grows_and_resets():
    from app.scheduler import backoff
    assert [backoff(i) for i in range(1,5)]==[300,600,1200,2400]
    assert backoff(0)==0
