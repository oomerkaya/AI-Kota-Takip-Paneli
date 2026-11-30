import json
import os
import ctypes
import logging
from pathlib import Path
from typing import Callable

from ..net import request_json
from ..models import CollectorResult, Reading, parse_time

log=logging.getLogger(__name__)


HUB_EXE = "agy.exe"


def default_pid_alive(pid: int) -> bool:
    """PID canlı VE Antigravity'ye (agy.exe) ait mi? Windows PID'leri yeniden kullanır;
    eski bir hub dosyasındaki PID başka bir sürece geçmiş olabilir ve token oraya gitmemeli."""
    if os.name != "nt":
        return False
    from ctypes import wintypes
    k32=ctypes.windll.kernel32
    k32.OpenProcess.restype=wintypes.HANDLE
    handle=k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle: return False
    try:
        buf=ctypes.create_unicode_buffer(1024); size=wintypes.DWORD(len(buf))
        if not k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)): return False
        return os.path.basename(buf.value).lower()==HUB_EXE
    finally:
        k32.CloseHandle(handle)


def find_hubs(home: Path, pid_alive: Callable[[int],bool]) -> list[tuple[int,str]]:
    root=Path(home)/".gemini"/"antigravity"/"daemon"
    found=[]
    if not root.exists(): return found
    for path in sorted(root.glob("hub_*.json"),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            data=json.loads(path.read_text(encoding="utf-8")); pid=int(data["pid"]); port=int(data["httpPort"]); token=data["csrfToken"]
            if isinstance(token,str) and token and 0<port<65536 and pid_alive(pid): found.append((port,token))
        except (OSError,ValueError,TypeError,KeyError): continue
    return found


def default_post(port: int, method: str, token: str) -> tuple[int,dict|None]:
    return request_json(f"http://127.0.0.1:{port}/exa.language_server_pb.LanguageServerService/{method}",
        {"Content-Type":"application/json","Connect-Protocol-Version":"1","x-antigravity-csrf-token":token},data=b"{}",timeout=8)


def _groups(payload):
    if isinstance(payload.get("response"),dict): return payload["response"].get("groups",[])
    return payload.get("groups",[])


def parse_quota(payload: dict, now) -> list[Reading]:
    readings=[]
    for item in _groups(payload):
        group=item.get("displayName")
        if not group or group.lower()=="redacted":
            desc=item.get("description","")
            group=desc.split("Models within this group:",1)[-1].strip() or "Modeller"
        for b in item.get("buckets",[]):
            window=b.get("window")
            if window not in ("weekly","5h"): continue
            try: used=round(100*(1-float(b["remainingFraction"])),1)
            except (KeyError,TypeError,ValueError): continue
            readings.append(Reading("antigravity",group,window,"Haftalık" if window=="weekly" else "5 saat",used,parse_time(b.get("resetTime")),now))
    return readings


def parse_plan(payload: dict) -> str|None:
    tier=payload.get("userStatus",{}).get("planStatus",{}).get("planInfo",{}).get("teamsTier")
    if not tier: return None
    name=tier.removeprefix("TEAMS_TIER_")
    return {"PRO":"Pro","PRO_ULTIMATE":"Ultra"}.get(name,name.replace("_"," ").title())


def collect(home: Path, now, post: Callable[[int,str,str],tuple[int,dict|None]]=default_post, pid_alive=default_pid_alive) -> CollectorResult:
    hubs=find_hubs(home,pid_alive)
    if not hubs: return CollectorResult("antigravity",None,"stale","Antigravity kapalı",[],{})
    for port,token in hubs:
        try: status,payload=post(port,"RetrieveUserQuotaSummary",token)
        except Exception as exc:  # sıradaki hub denenir; token loglanmaz
            log.warning("Antigravity hub %s yanıt vermedi: %s",port,type(exc).__name__); continue
        if status!=200 or not isinstance(payload,dict): continue
        error=payload.get("error",{})
        if isinstance(error,dict) and str(error.get("code","")).lower() in {"unauthenticated","unauthorized"}:
            continue
        readings=parse_quota(payload,now)
        if not readings: continue
        try: ps,pplan=post(port,"GetUserStatus",token); plan=parse_plan(pplan) if ps==200 and isinstance(pplan,dict) else None
        except Exception: plan=None
        return CollectorResult("antigravity",plan,"ok",None,readings,{})
    return CollectorResult("antigravity",None,"stale","Antigravity kapalı",[],{})
