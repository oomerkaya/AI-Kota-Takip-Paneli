import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .collectors import antigravity, claude, codex
from .scheduler import Job, Scheduler
from .store import Store

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/"web"
PORT=8765
ALLOWED_HOSTS={f"127.0.0.1:{PORT}",f"localhost:{PORT}"}
# Sayfaya yalnız bilinen, token içermeyen ek alanlar gider.
PUBLIC_EXTRA={"breakdown","last_seen","updated_at","stale_since"}
SECURITY_HEADERS={
    "Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                              "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
                              "form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options":"nosniff",
    "Referrer-Policy":"no-referrer",
    "X-Frame-Options":"DENY",
    "Cross-Origin-Opener-Policy":"same-origin",
    "Cross-Origin-Resource-Policy":"same-origin",
    "Cache-Control":"no-store",
}


def _iso(dt): return dt.isoformat() if dt else None


def create_app(scheduler:Scheduler,store:Store)->FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        task=asyncio.create_task(scheduler.run_forever())
        yield
        task.cancel()
        try: await task
        except asyncio.CancelledError: pass
    app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)

    @app.middleware("http")
    async def guard(request:Request,call_next):
        # DNS rebinding'e karşı: yalnız yerel Host başlığı.
        if request.headers.get("host","").lower() not in ALLOWED_HOSTS:
            response=Response("Bad Host",status_code=400)
        else:
            response=await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.get("/api/health")
    def health(): return {"ok":True,"app":"ai-kota-paneli"}

    @app.get("/api/status")
    def status():
        sources=[]
        for result in list(scheduler.latest.values()):  # zamanlayıcı iş parçacığı yazarken kopya üzerinde gez
            sources.append({"source":result.source,"plan":result.plan,"status":result.status,"message":result.message,
                "updated_at":result.extra.get("updated_at"),
                "extra":{k:v for k,v in result.extra.items() if k in PUBLIC_EXTRA},
                "readings":[{"key":f"{r.source}|{r.group or ''}|{r.window_id}","group":r.group,"label":r.label,
                             "used_percent":r.used_percent,"resets_at":_iso(r.resets_at)} for r in result.readings]})
        return {"sources":sources}

    @app.get("/api/history")
    def history(source:str=Query(...,pattern="^(claude|codex|antigravity)$"),days:int=Query(7,ge=1,le=30)):
        since=datetime.now(timezone.utc)-timedelta(days=days); series={}; labels={}
        for row in store.history(source,since):
            series.setdefault(row["key"],[]).append({"t":row["observed_at"],"v":row["used_percent"]}); labels[row["key"]]=row["label"]
        return {"series":series,"labels":labels}

    if WEB.exists():
        app.mount("/static",StaticFiles(directory=WEB),name="static")
        @app.get("/")
        def index(): return FileResponse(WEB/"index.html")
    return app


def _default_scheduler():
    home=Path.home(); store=Store(ROOT/"data"/"history.db")
    now=lambda:datetime.now(timezone.utc)
    jobs=[Job("claude",lambda:claude.collect(home,now()),300),
          Job("codex",lambda:codex.collect(home,now()),120),
          Job("antigravity",lambda:antigravity.collect(home,now()),120)]
    return Scheduler(jobs,store),store


scheduler,store=_default_scheduler()
app=create_app(scheduler,store)

if __name__=="__main__":
    import sys
    if sys.stdout is None or sys.stderr is None:
        # pythonw (konsolsuz) altında akışlar None olur; uyarı/hatalar dosyaya gitsin.
        log_file=open(ROOT/"data"/"panel.log","a",encoding="utf-8",buffering=1)
        sys.stdout=sys.stdout or log_file; sys.stderr=sys.stderr or log_file
    import uvicorn
    # access_log kapalı: her 30 sn'lik istek logu dosyayı sınırsız büyütür.
    uvicorn.run(app,host="127.0.0.1",port=PORT,access_log=False,log_level="warning",server_header=False)
