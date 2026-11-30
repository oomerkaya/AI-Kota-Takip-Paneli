from datetime import datetime, timezone, timedelta

from app.models import Reading, reading_key
from app.notify import Notifier, detect
from app.store import Store

NOW=datetime(2026,11,29,tzinfo=timezone.utc)


def r(used, reset=NOW+timedelta(hours=5)):
    return Reading("claude",None,"session","5 saatlik oturum",used,reset,NOW)


def test_threshold_once(tmp_path):
    sent=[]; n=Notifier(Store(tmp_path/"db"),lambda *a:sent.append(a))
    assert len(n.process({},[r(85)]))==1
    assert n.process({},[r(85)])==[] and len(sent)==1


def test_below_threshold_none(tmp_path):
    assert Notifier(Store(tmp_path/"db"),lambda *a:None).process({},[r(79)])==[]


def test_reset_then_no_repeat_threshold(tmp_path):
    n=Notifier(Store(tmp_path/"db"),lambda *a:None)
    prev={reading_key(r(99)):r(99)}
    assert [e.kind for e in n.process(prev,[r(2,NOW+timedelta(days=1))])]==["reset"]
    assert [e.kind for e in n.process({},[r(85,NOW+timedelta(days=1))])]==["threshold"]


def test_first_run_no_reset(tmp_path):
    assert all(e.kind!="reset" for e in detect({},[r(85)]))


def test_unused_window_drift_no_event(tmp_path):
    # Antigravity: kullanılmayan pencerede resetTime her sorguda ileri kayar.
    n=Notifier(Store(tmp_path/"db"),lambda *a:None)
    old=r(0.0); new=r(0.0,old.resets_at+timedelta(minutes=2))
    assert n.process({reading_key(old):old},[new])==[]


def test_subsecond_drift_threshold_once(tmp_path):
    # Claude: resets_at her çağrıda milisaniye/saniye kayar.
    sent=[]; n=Notifier(Store(tmp_path/"db"),lambda *a:sent.append(a))
    base=NOW+timedelta(hours=4,minutes=59,seconds=59); prev={}  # gerçek veri: 19:59:59.557 ↔ 20:00:00
    for i in range(3):
        cur=r(85,base+timedelta(seconds=i))
        n.process(prev,[cur]); prev={reading_key(cur):cur}
    assert len(sent)==1


def test_real_reset_once(tmp_path):
    n=Notifier(Store(tmp_path/"db"),lambda *a:None)
    old=r(99); new=r(2,old.resets_at+timedelta(hours=5))
    assert [e.kind for e in n.process({reading_key(old):old},[new])]==["reset"]


def test_persists_across_instances(tmp_path):
    store=Store(tmp_path/"db"); calls=[]
    Notifier(store,lambda *a:calls.append(a)).process({},[r(85)])
    Notifier(Store(tmp_path/"db"),lambda *a:calls.append(a)).process({},[r(85)])
    assert len(calls)==1
