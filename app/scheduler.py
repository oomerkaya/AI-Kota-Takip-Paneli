import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable

from .models import CollectorResult, Reading
from .notify import Notifier
from .store import Store

log=logging.getLogger(__name__)


@dataclass
class Job:
    name: str
    fn: Callable[[],CollectorResult]
    interval_s: int


def backoff(errors: int) -> int:
    return min(300 * (2 ** max(0,errors-1)),3600) if errors else 0


class Scheduler:
    def __init__(self,jobs:list[Job],store:Store,notifier:Notifier|None=None):
        self.jobs={j.name:j for j in jobs}; self.store=store; self.notifier=notifier or Notifier(store)
        self.latest:dict[str,CollectorResult]={}; self.failures={}; self.next_wait={}

    def run_once(self,name:str)->CollectorResult:
        job=self.jobs[name]
        try: result=job.fn()
        except Exception:
            log.exception("Collector %s failed",name)
            previous=self.latest.get(name)
            result=CollectorResult(name,previous.plan if previous else None,"error","Beklenmeyen hata",previous.readings if previous else [],dict(previous.extra) if previous else {})
            if previous: result.extra["stale_since"]=previous.extra.get("updated_at")
            self.failures[name]=self.failures.get(name,0)+1
            self.next_wait[name]=backoff(self.failures[name])
            self.latest[name]=result
            return result
        if result.status=="ok":
            previous=self.latest.get(name)
            prev={f"{r.source}|{r.group or ''}|{r.window_id}":r for r in previous.readings} if previous else {}
            self.store.record(result); self.notifier.process(prev,result.readings)
            result.extra.setdefault("updated_at",datetime.now(timezone.utc).isoformat())
            self.failures[name]=0; self.next_wait[name]=job.interval_s
        else:
            previous=self.latest.get(name)
            if previous and previous.readings and not result.readings:
                # Spec: kaynak bozulunca son başarılı değer ve zamanı kartta kalır.
                result.readings=previous.readings
                result.plan=result.plan or previous.plan
                result.extra={**previous.extra,**result.extra}
            self.failures[name]=self.failures.get(name,0)+1
            self.next_wait[name]=result.retry_after_s or backoff(self.failures[name])
        self.latest[name]=result
        return result

    async def run_forever(self):
        async def loop(name,job):
            while True:
                await asyncio.to_thread(self.run_once,name)
                await asyncio.sleep(self.next_wait.get(name,job.interval_s))
        async def prune_loop():
            while True:
                cutoff=datetime.now(timezone.utc)-timedelta(days=30)
                await asyncio.to_thread(self.store.prune,cutoff)
                await asyncio.sleep(86400)
        await asyncio.gather(*(loop(n,j) for n,j in self.jobs.items()),prune_loop())
