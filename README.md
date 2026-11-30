# AI Kota Paneli

**Claude**, **ChatGPT (Codex)** ve **Gemini (Antigravity)** kotalarını tek bir yerel sayfada gösteren küçük bir Windows uygulaması. Panelde her penceredeki kullanım yüzdesi, ne zaman sıfırlanacağı, her kartta son 7 günlük geçmiş grafiği ve kota dolmak üzereyken gelen Windows bildirimleri bulunur.

Limitler ve plan adları elle girilmez. Hepsi bilgisayarında zaten kurulu olan araçların kendi verisinden okunur. Panel sadece bu bilgisayarda çalışır ve verini hiçbir yere göndermez.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/panel-koyu.png">
  <img alt="AI Kota Paneli ekran görüntüsü: Claude, Codex ve Antigravity kartları ve son 7 günün grafiği" src="docs/panel-acik.png">
</picture>

<sub>Ekran görüntüsündeki tüm değerler demo verisidir.</sub>

---

## Özellikler

- **Üç servis, tek sayfa.** Her kartta plan rozeti, her kota penceresi için doluluk çubuğu, kalan yüzde, sıfırlanma saati ve canlı geri sayım bulunur.
  - **Claude:** 5 saatlik oturum ve haftalık limit. Haftalık kullanımın Claude Code, Chats ve Cowork arasındaki dağılımı da görünür.
  - **Codex:** hesabının planına göre birincil ve ikincil pencereler (5 saat, haftalık ya da 30 gün).
  - **Antigravity:** her model grubu için haftalık ve 5 saatlik pencere.
- **Her kartta 7 günlük geçmiş.** Her servisin kendi küçük grafiği var; çizgi uçlarında güncel değer yazar. Eksen verinin başladığı yerden şimdiye kadar uzanır (en fazla 7 gün). Panelin 15 dakikadan uzun kapalı kaldığı süreler boşluk olarak görünür. Renkler renk körlüğü simülasyonundan geçirildi ve her seri ayrıca farklı çizgi deseniyle çiziliyor.
- **Bildirimler.** Bir pencere %80'i geçince ya da sıfırlanınca Windows bildirimi gelir. Her döngüde en fazla bir kez gelir, panel yeniden başlasa da tekrarlamaz.
- **Hataya dayanıklı.** Bir kaynak bozulursa sadece onun kartında uyarı çıkar ve son bilinen değer görünmeye devam eder.
- **Açık ve koyu tema.** Sistem temasına uyar. İnternetten hiçbir dosya yüklenmez.

## Nasıl çalışır

![Çalışma mantığı: yerel kaynaklar → okuyucular → zamanlayıcı → SQLite ve bildirimler → yerel API → tarayıcı](docs/mimari.svg)

1. **Okuyucular** (`app/collectors/`) her servisin verisini bilgisayardaki kendi konumundan okur:

   | Servis | Veri nereden okunur | Sıklık |
   |---|---|---|
   | Claude | `~/.claude/.credentials.json` içindeki oturum token'ıyla `api.anthropic.com/api/oauth/usage` | 5 dk |
   | Codex | `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl` dosyalarındaki son `rate_limits` kaydı (ağ isteği yok) | 2 dk |
   | Antigravity | `~/.gemini/antigravity/daemon/hub_*.json` dosyasında adı geçen yerel `agy` hub'ının `RetrieveUserQuotaSummary` uç noktası | 2 dk |

   Her okuyucu sonucu aynı biçime çevirir: plan, pencere, kullanılan yüzde, sıfırlanma zamanı.
2. **Zamanlayıcı** (`app/scheduler.py`) okuyucuları birbirinden bağımsız çalıştırır. Bir okuyucu hata verirse son başarılı değeri saklar ve beklemeyi 5 dakikadan başlayıp en fazla 60 dakikaya kadar artırır.
3. **Depo ve bildirimler.** Okumalar `data/history.db` dosyasına yazılır ve 30 gün tutulur (`app/store.py`). Eşik ve sıfırlanma bildirimleri `app/notify.py` içinde üretilir.
4. **Yerel API** (`app/main.py`) yalnızca `127.0.0.1:8765` adresinde dinler. Tarayıcıdaki sayfa (`web/`) durumu 30 saniyede, grafikleri 2 dakikada bir yeniler.

## Gereksinimler

- Windows 10 veya 11
- Python 3.14 (`py` başlatıcısıyla birlikte)
- İzlemek istediğin araçlardan en az biri kurulu ve giriş yapılmış olmalı: Claude Code, Codex CLI ya da Antigravity

## Kurulum

```powershell
git clone https://github.com/oomerkaya/AI-Kota-Takip-Paneli.git
cd AI-Kota-Takip-Paneli
powershell -ExecutionPolicy Bypass -File kurulum.ps1
```

`kurulum.ps1` bir sanal ortam (`.venv`) oluşturur, sabit sürümlü bağımlılıkları kurar, masaüstüne **AI Kota Paneli** kısayolunu ekler ve paneli **Windows açılışında otomatik başlatılacak** şekilde ayarlar (yönetici izni gerekmez).

Açılışta otomatik başlatmayı kapatmak için:

```powershell
powershell -ExecutionPolicy Bypass -File kurulum.ps1 -OtomatikBaslatmaYok
```

## Kullanım

- **Açılışta:** Windows açılınca panel arka planda, konsol ve tarayıcı penceresi açmadan başlar. Bildirimler ve geçmiş kaydı bu sayede kendiliğinden çalışır.
- **Paneli görmek:** masaüstündeki **AI Kota Paneli** kısayoluna çift tıkla; panel `http://127.0.0.1:8765` adresinde açılır. Sunucu herhangi bir sebeple kapalıysa kısayol önce onu başlatır.
- **Bildirimler** yalnızca sunucu çalışırken gelir.
- **Kapatmak:** Görev Yöneticisi'nde `pythonw.exe` sürecini sonlandır.

### Kartlardaki uyarılar

| Uyarı | Ne yapmalı |
|---|---|
| Token süresi doldu — Claude Code'u açın | Claude Code'u bir kez aç. Token yenilenince kart kendiliğinden düzelir. |
| Antigravity kapalı | Antigravity'yi aç. Kart en geç 2 dakika içinde güncellenir. |
| Codex verisi yok | Son 14 günde Codex kullanılmamış. Codex'i bir kez kullan. |
| Sıfırlandı (Codex açılınca doğrulanır) | Pencerenin süresi dolmuş. Yeni değer Codex bir sonraki kullanıldığında gelir. |
| 8765 portunu başka bir uygulama kullanıyor | O uygulamayı kapatıp kısayolu yeniden çalıştır. |

Hatalar `data/panel.log` dosyasına yazılır.

## Güvenlik ve gizlilik

- **Her şey yerel.** Sunucu yalnızca `127.0.0.1` adresine bağlanır ve `Host` başlığı `127.0.0.1:8765` ya da `localhost:8765` olmayan istekleri reddeder (DNS rebinding'e karşı).
- **Token'lar yalnızca bellekte.** Claude oturum token'ı ve Antigravity'nin CSRF token'ı yalnızca istek anında kullanılır. Loglanmaz, diske yazılmaz, sayfaya gönderilmez. Ad ve e-posta alanları atılır.
- **Salt okunur.** Panel hiçbir kimlik dosyasına yazmaz ve Claude token'ını asla yenilemez; Claude Code oturumun etkilenmez.
- **Token sızıntısına karşı.**
  - Token taşıyan istekler yönlendirme takip etmez. Python'un `urllib` modülü yönlendirmede `Authorization` başlığını yeni adrese de gönderir; panel buna izin vermez.
  - Yanıtlar 2 MB ile sınırlıdır.
  - Antigravity token'ı yalnızca süreci gerçekten `agy.exe` olan hub'a gönderilir. Windows ölen süreçlerin PID'lerini yeniden kullandığı için bu kontrol gerekli.
- **Sertleştirilmiş web katmanı.**
  - Sıkı bir Content-Security-Policy ve `nosniff`, `no-referrer`, `X-Frame-Options: DENY` başlıkları.
  - Yalnızca GET istekleri kabul edilir; `/docs` ve `/openapi.json` kapalıdır.
  - Ekrana basılan bütün metinler HTML kaçışından geçer.
- **Tedarik zinciri.**
  - Bağımlılıklar `requirements.txt` içinde sabit sürümlüdür.
  - `web/chart.umd.js` Chart.js 4.4.7'nin npm paketindeki orijinal dosyasıdır ve npm'in sha512 imzasıyla doğrulanmıştır (sha256 `2812cb8825fdc57469eb2f7bb055e9429244e599920511ee477e828499b632cb`).

> **Uyarı:** Üç veri kaynağı da resmî olarak belgelenmemiş arayüzlerdir. Bir güncellemeden sonra bir kart "hata" gösterebilir; diğerleri çalışmaya devam eder.

## Klasör yapısı

```
├── app/
│   ├── main.py            web sunucusu, API, güvenlik başlıkları
│   ├── scheduler.py       periyodik okuma, hata yalıtımı, geri çekilme
│   ├── notify.py          %80 ve sıfırlanma bildirimleri
│   ├── store.py           SQLite geçmişi
│   ├── net.py             güvenli HTTP (yönlendirme yok, boyut sınırı)
│   ├── models.py          ortak veri modeli, zaman dönüşümü
│   └── collectors/        claude.py · codex.py · antigravity.py
├── web/                   index.html · app.js · style.css · chart.umd.js
├── tests/                 birim testleri ve uydurma değerli örnek yanıtlar
├── docs/                  README görselleri
├── baslat.vbs             konsolsuz başlatıcı (kısayollar bunu çalıştırır; /sessiz = tarayıcısız)
├── kurulum.ps1            sanal ortam, bağımlılıklar, kısayollar, açılışta başlatma
└── requirements.txt       sabit sürümlü bağımlılıklar
```

`data/` klasörü (geçmiş ve log) ilk çalıştırmada oluşur ve git'e eklenmez.

## Geliştirme

```powershell
.venv\Scripts\python -m pytest -q      # testler
.venv\Scripts\python -m app.main       # sunucuyu konsolda çalıştır
```

## Lisans

[MIT](LICENSE)
