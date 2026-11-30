import json
from datetime import datetime, timezone
from pathlib import Path

from app.collectors.antigravity import collect, find_hubs, parse_plan, parse_quota

FIX=Path(__file__).parent/"fixtures"
NOW=datetime(2026,11,29,16,tzinfo=timezone.utc)


def test_parse_quota_groups():
    payload=json.loads((FIX/"ag_quota.json").read_text())
    readings=parse_quota(payload,NOW)
    assert len(readings)==4 and readings[0].label=="Haftalık"
    assert readings[0].used_percent==0.1
    assert readings[1].used_percent==0


def test_parse_plan_pro():
    assert parse_plan(json.loads((FIX/"ag_user_status.json").read_text()))=="Pro"


def make_hub(path,port,pid,token):
    path.write_text(json.dumps({"httpPort":port,"pid":pid,"csrfToken":token}))


def test_picks_live_hub(tmp_path):
    d=tmp_path/".gemini/antigravity/daemon"; d.mkdir(parents=True)
    for i in (1,2,3): make_hub(d/f"hub_{i}.json",8000+i,i,f"secret{i}")
    got=[]
    result=collect(tmp_path,NOW,lambda p,m,t:(got.append((p,m,t)) or (200,json.loads((FIX/"ag_quota.json").read_text())) if m=="RetrieveUserQuotaSummary" else (200,json.loads((FIX/"ag_user_status.json").read_text()))),lambda pid:pid==2)
    assert result.status=="ok" and got[0][0]==8002 and len({x[0] for x in got})==1


def test_no_live_hub_stale(tmp_path):
    assert collect(tmp_path,NOW,pid_alive=lambda pid:False).status=="stale"


def test_unauthenticated_tries_next(tmp_path):
    d=tmp_path/".gemini/antigravity/daemon"; d.mkdir(parents=True)
    make_hub(d/"hub_1.json",8001,1,"secret1"); make_hub(d/"hub_2.json",8002,2,"secret2")
    calls=[]
    def post(port,method,token):
        calls.append(port)
        if port==8001: return 401,None
        path=FIX/("ag_quota.json" if method=="RetrieveUserQuotaSummary" else "ag_user_status.json")
        return 200,json.loads(path.read_text())
    assert collect(tmp_path,NOW,post,lambda pid:True).status=="ok"
    assert 8002 in calls


def test_token_never_in_result(tmp_path):
    d=tmp_path/".gemini/antigravity/daemon"; d.mkdir(parents=True)
    make_hub(d/"hub_1.json",8001,1,"secret-token")
    result=collect(tmp_path,NOW,lambda p,m,t:(200,json.loads((FIX/("ag_quota.json" if m.startswith("Retrieve") else "ag_user_status.json")).read_text())),lambda pid:True)
    assert "secret-token" not in repr(result)
