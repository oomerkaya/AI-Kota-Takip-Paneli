import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from ..net import request_json
from ..models import CollectorResult, Reading, parse_time

URL = "https://api.anthropic.com/api/oauth/usage"


def default_http_get(url: str, headers: dict) -> tuple[int, dict | None]:
    return request_json(url, headers, timeout=15)


def parse_usage(payload: dict, now: datetime) -> tuple[list[Reading], dict]:
    readings=[]
    limits=payload.get("limits")
    if isinstance(limits,list) and limits:
        for item in limits:
            group=item.get("group") or ""
            label={"session":"5 saatlik oturum","weekly":"Haftalık"}.get(group,item.get("kind","Kota"))
            readings.append(Reading("claude",None,item.get("kind","unknown"),label,item.get("percent"),parse_time(item.get("resets_at")),now))
    else:
        for key, label, wid in (("five_hour","5 saatlik oturum","session"),("seven_day","Haftalık","weekly")):
            item=payload.get(key)
            if isinstance(item,dict): readings.append(Reading("claude",None,wid,label,item.get("utilization"),parse_time(item.get("resets_at")),now))
    rows=payload.get("seven_day_breakdown",{}).get("rows",[]) if isinstance(payload.get("seven_day_breakdown"),dict) else []
    return readings,{"breakdown":[{"name":r.get("display_name",""),"percent_of_limit":r.get("percent_of_limit",0)} for r in rows]}


def collect(home: Path, now: datetime, http_get: Callable[[str,dict],tuple[int,dict|None]]=default_http_get) -> CollectorResult:
    try:
        data=json.loads((Path(home)/".claude"/".credentials.json").read_text(encoding="utf-8"))
        oauth=data["claudeAiOauth"]; token=oauth["accessToken"]; expiry=oauth.get("expiresAt")
    except (OSError,ValueError,KeyError,TypeError):
        return CollectorResult("claude",None,"error","Claude kimlik dosyası okunamadı",[],{})
    try:
        expired = expiry is not None and float(expiry)/1000 <= now.timestamp()
    except (TypeError, ValueError):
        return CollectorResult("claude",None,"error","Claude kimlik dosyası okunamadı",[],{})
    if not token or expired:
        return CollectorResult("claude",None,"stale","Token süresi doldu — Claude Code'u açın",[],{})
    plan=oauth.get("subscriptionType")
    plan=plan.title() if plan else None
    try:
        status,payload=http_get(URL,{"Authorization":f"Bearer {token}","anthropic-beta":"oauth-2025-04-20","User-Agent":"quota-panel"})
    except Exception:
        return CollectorResult("claude",plan,"error","Claude isteği başarısız",[],{})
    if status in (401,403): return CollectorResult("claude",plan,"error","Claude kimlik doğrulaması başarısız",[],{},1800)
    if status==429 or status>=500: return CollectorResult("claude",plan,"error","Claude hizmeti geçici olarak kullanılamıyor",[],{})
    if status!=200 or not isinstance(payload,dict): return CollectorResult("claude",plan,"error","Claude yanıtı okunamadı",[],{})
    try: readings,extra=parse_usage(payload,now)
    except (AttributeError,TypeError,ValueError): return CollectorResult("claude",plan,"error","Claude yanıt biçimi beklenmiyor",[],{})
    if not readings:
        return CollectorResult("claude",plan,"error","Claude yanıt biçimi beklenmiyor",[],{})
    return CollectorResult("claude",plan,"ok",None,readings,extra)
