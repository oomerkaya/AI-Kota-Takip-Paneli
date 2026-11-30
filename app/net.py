"""Token taşıyan istekler için güvenli HTTP yardımcısı.

- Yönlendirmeler takip edilmez: urllib varsayılan olarak Authorization/CSRF başlıklarını
  yönlendirilen (başka) adrese de gönderir; bu, token sızıntısı demektir.
- Yanıt boyutu sınırlıdır; bozuk ya da kötü niyetli dev yanıt belleği şişiremez.
- Hata mesajları hiçbir zaman başlıkları (token) içermez.
"""
import json
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_BYTES = 2_000_000


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # urllib bunu HTTPError(3xx) olarak yükseltir


_OPENER = build_opener(_NoRedirect)


def request_json(url: str, headers: dict, data: bytes | None = None, timeout: float = 15) -> tuple[int, dict | None]:
    """(status, json|None) döner. 3xx, 4xx, 5xx ve fazla büyük yanıtlarda payload None'dır."""
    req = Request(url, headers=headers, data=data, method="POST" if data is not None else "GET")
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            body = resp.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                return resp.status, None
            try:
                return resp.status, json.loads(body)
            except ValueError:
                return resp.status, None
    except HTTPError as exc:
        exc.close()
        return exc.code, None
