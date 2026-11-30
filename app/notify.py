import logging
from dataclasses import dataclass
from datetime import timedelta, timezone
from typing import Callable, Literal

from .models import Reading, reading_key
from .store import Store

log=logging.getLogger(__name__)


@dataclass
class Event:
    kind: Literal["threshold","reset"]
    reading: Reading
    title: str
    body: str


def _cycle(resets_at):
    # resets_at her sorguda saniye/dakika kayabiliyor; döngüyü en yakın saate yuvarla.
    if not resets_at: return ""
    t=resets_at.astimezone(timezone.utc)+timedelta(minutes=30)
    return t.replace(minute=0,second=0,microsecond=0).isoformat()


def _event_key(kind, reading):
    return f"{kind}|{reading_key(reading)}|{_cycle(reading.resets_at)}"


def _is_reset(old: Reading, r: Reading) -> bool:
    # Kullanılmamış pencerede (≈%0) resetTime kayar ama bu sıfırlanma değildir.
    if old.used_percent is None or old.used_percent < 1: return False
    dropped = r.used_percent is not None and old.used_percent-r.used_percent>=30
    jumped = bool(r.resets_at and old.resets_at and r.resets_at-old.resets_at>=timedelta(hours=1))
    return dropped or jumped


def detect(prev: dict[str,Reading], curr: list[Reading], threshold: float=80.0) -> list[Event]:
    events=[]
    for r in curr:
        old=prev.get(reading_key(r))
        if old and _is_reset(old,r):
            reset=r.resets_at.astimezone().strftime("%H:%M") if r.resets_at else "bilinmiyor"
            events.append(Event("reset",r,f"{r.source.title()} — {r.label} sıfırlandı",f"Sıfırlanma: {reset}"))
        elif r.used_percent is not None and r.used_percent>=threshold:
            events.append(Event("threshold",r,f"{r.source.title()} — {r.label} %{r.used_percent:g}",f"Sıfırlanma: {r.resets_at.astimezone().strftime('%H:%M') if r.resets_at else 'bilinmiyor'}"))
    return events


def toast_send(title: str, body: str) -> None:
    from windows_toasts import WindowsToaster, Toast
    toaster=WindowsToaster("AI Kota Paneli")
    toast=Toast(); toast.text_fields=[title,body]; toaster.show_toast(toast)


class Notifier:
    def __init__(self, store: Store, send: Callable[[str,str],None]=toast_send):
        self.store=store; self.send=send

    def process(self, prev: dict[str,Reading], curr: list[Reading]) -> list[Event]:
        sent=[]
        for event in detect(prev,curr):
            key=_event_key(event.kind,event.reading)
            if self.store.was_notified(key): continue
            try: self.send(event.title,event.body)
            except Exception: log.exception("Windows bildirimi gönderilemedi"); continue
            self.store.mark_notified(key); sent.append(event)
        return sent
