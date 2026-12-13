# CLAUDE.md — KutuphaneProje (Akıllı Kütüphane Sistemi)

Bu depo, PDF'te "SmartLibrarySystem" olarak geçen projenin GitHub deposudur; gerçek depo adı **KutuphaneProje**'dir.
Görev tanımının tamamı `docs/01_Backend_ve_Veritabani.pdf` dosyasındadır. Belirsiz bir konuda önce bu PDF'e bak;
PDF'te olmayan bir şeyi (özellikle donanım protokolünü) tahmin etme, sor.

## Projenin amacı

RFID etiketli kitaplar için ödünç takibi ve kapı (geçiş) kontrolü. Görevli bilgisayarında FastAPI + SQLite merkezi
sunucu ve aynı origin'den sunulan HTML/CSS/JS yönetim paneli; kapıda Raspberry Pi Python servisi. Ana bilgisayar karar
verir, Pi uygular; ödünç durumu etikete yazılmaz. v0.1 donanımsız çalışır (MOCK okuyucu, yalnız örnek veri).

## Uygulamalar ve sorumluluklar

Windows görevli bilgisayarı `backend/` ve `frontend/` dizinlerini birlikte kullanır. Raspberry Pi `gate_controller/`
uygulamasını kendi Python ortamında çalıştırır. Ortak REST sözleşmesi `docs/api-contract.md` dosyasındadır.
Test komutları `docs/testing.md`, kurulum komutları `README.md` ve işletim sistemine özel kılavuzlarda bulunur.

## Dil kuralları

- Kod, değişken, fonksiyon, sınıf, dosya ve tablo/sütun isimleri **İngilizce**. API hata mesajları ve CLI çıktıları İngilizce.
- Kod içi açıklamalar (yorumlar, docstring'ler), `README` dosyaları ve `docs/` belgeleri **Türkçe**.
- Commit mesajları kısa ve açıklayıcı olsun.

## Çalışma ortamı

WSL2 geliştirme ortamıdır. Windows kurulumu PowerShell, Raspberry Pi kurulumu Linux kabuğu kullanır. Komutları depo
kökünden ve ilgili sanal ortamın Python yorumlayıcısı ile çalıştırın.

## Test ve doğrulama kuralları

- **Her aşamanın sonunda `python -m pytest backend/tests` çalıştır** ve sonucu (geçen/kalan test sayısı) raporla.
- **Çalıştırılmamış bir testi veya doğrulanmamış bir adımı "tamamlandı" diye raporlama.** Bir şey çalıştırılamadıysa
  ya da test başarısızsa bunu açıkça, çıktısıyla birlikte söyle.
- Her aşamada önce testler yazılır, sonra kod.
- Testler yalnızca örnek (seed) verilerle ve izole/temiz bir test veritabanıyla çalışır; geliştirme DB'sine dokunmaz.
- Sunucu saati `backend.app.dependencies.get_now` bağımlılığından gelir; testler `clock` fixture'ı ile saati sabitler.
- Canlı sunucu denemelerinde geliştirme DB'sini değiştiren istek atılmaz (yalnız GET ve reddedilmesi beklenen istekler).
- Testlerin geçmesi için test ya da iş kuralı gevşetilmez; hata kodda düzeltilir.

## Git kuralları

- `main` yalnızca kararlı sürümdür. `develop` entegrasyon dalıdır.
- v0.1.0 entegrasyonu `integration/v0.1.0` dalındadır. Katkı dalları Git geçmişinde korunur.
- `.env`, `.venv`, SQLite dosyaları, loglar ve `__pycache__` Git dışında tutulur. Gerçek `DEVICE_API_KEY` asla commit edilmez.
- Commit/push yalnızca kullanıcı istediğinde yapılır.
- **Her aşamanın sonunda bu dosyanın "Aşamalar" bölümünü güncelle ve aşama commit'ine dahil et.**

## Alınan kararlar

**Kütüphaneler** (Python **3.14** — makinede kurulu sürüm 3.14.10; tüm sürümler bununla kurulup test edildi):
fastapi 0.165.0, uvicorn 0.55.0, pydantic 2.14.4, python-dotenv 1.2.4, pytest 9.2.0, httpx 0.29.0.
SQLite için standart kütüphane `sqlite3`. Starlette'in "httpx yerine httpx2" uyarısı bilerek bırakıldı.

**.env düzeni:** Uygulama ayarları her zaman `backend/.env` konumundan okur (çalışma dizininden bağımsız), içerik
`os.environ`'a yazılmaz. Anahtarlar: `DEVICE_ID`, `DEVICE_API_KEY` (zorunlu), `DATABASE_PATH` (isteğe bağlı, varsayılan
`backend/data/library.db`). `DEVICE_API_KEY` `secrets.token_hex(32)` ile üretilir, Git dışındadır; Pi geliştiricisine
özel kanaldan iletilir. Şablon: `backend/.env.example`.

**Ekip kararları:**
- Gövdedeki `device_id` anahtarın cihazıyla eşleşmezse **401**.
- `devices` tablosunda kayıtlı olmayan cihaz **401** (heartbeat dahil).
- `GET /health` LAN'dan açık; diğer tüm görevli uçları yalnız loopback (`127.0.0.1`, `::1`), aksi halde **403**.
- `POST /gate/events`: yeni kayıtta **201**, aynı gövdeyle tekrarda **200** (`duplicate: true`), farklı gövdede 409.

**Onaylanan 6 öneri:**
1. Kayıtsız cihaz için 401 kuralı `gate/verify` ve `gate/events` uçlarına da uygulanır.
2. `GET /gate/events` tarih filtresi ve sıralaması `observed_at` alanına göre (aralık dahil, en yeni önce).
3. `POST /gate/events` durum kodları 201/200 (Pi ikisini de başarı sayar).
4. `PATCH /copies/{id}/rfid` v0.1'de eşleme kaldırmayı (`null`) desteklemez.
5. `GET /loans` `borrowed_at` azalan; verify sonuç sırası EPC'nin istekte ilk görüldüğü sıra.
6. Seed: BK0001'in başlangıç ödüncü üye 1 (Test Öğrenci) adına; kitapların `isbn` değeri `null`.

Ayrıntılar: `docs/api-contract.md` (sözleşme), `docs/architecture.md` (mimari, veri modeli), `docs/test-scenarios.md`.

## Aşamalar

| Aşama | Kapsam | Durum |
|---|---|---|
| Hazırlık | Depo, CLAUDE.md, docs/ (sözleşme, mimari, test senaryoları) | Tamam — `b8a3d6e` |
| 0 | İskelet, `.env` yükleme, `GET /health`, pytest altyapısı | Tamam — 21 test geçti, `2ab345c` |
| 1 | `database.py`, `init_db`, `seed_db`, UTC zaman yardımcıları | Tamam — 71 test geçti, `281ba03` |
| 2 | Kitap/kopya/üye API'si, RFID bağlama, görevli uçlarında loopback kontrolü | Tamam — 171 test geçti, `282eea5` |
| 3 | Ödünç/iade (`loan_service`), `GET /loans`, test saati (`get_now`) | Tamam — 206 test geçti, `fac8eb9` |
| 4 | Gate verify/events, heartbeat, cihazlar, dashboard, cihaz anahtarı (`X-Device-Key`) | Tamam — 326 test geçti, `1aabc7d` |
| 5 | 500 davranışı, frontend statik servis, yeniden başlatmada kalıcılık, LAN test adımları (README), temiz klonla README denemesi | Tamam — 344 test geçti, "Stage 5" commit'i (`git log`) |
| 6 | v0.1.0 entegrasyonu, otomatik gate/API ve tarayıcı testleri | `integration/v0.1.0` |
| 7 | v0.1.1 görevli güvenliği, LAN TLS, SQLite işlemleri ve tarayıcı kalitesi | `development/v0.1.1`, doğrulama `docs/testing.md` |
| 8 | v0.3.0 Windows/Pi kurulumu, cihaz sağlığı, site TLS, yedek/geri yükleme, sürüm paketi, CI | `development/v0.3.0` — backend 401, gate 111, entegrasyon+Pi 14 test geçti; fiziksel Pi/RGM6001 beklemede |
| 9 | v0.4.0 donanımsız son sürüm adayı: Windows/Chromium doğrulaması, güvenlik taraması, donanım kabul kılavuzu (`docs/hardware-acceptance.md`) | `development/v0.4.0` — sonuçlar `docs/testing.md`; fiziksel Pi/RGM6001/GPIO beklemede |
| 10 | v0.4.1: Trixie uyumlu Pi kurucusu (`--check`, apt, `install.sh`), ayrı Pi/Windows paketleri, Python 3.13 CI, Türkçe trixie kılavuzu | `development/v0.4.1` — origin'e itildi; gerçek trixie/ARM/RGM6001 doğrulaması beklemede |

Gerçek LAN testi (`--host 0.0.0.0`) yalnız Pi ile ortak testte, kullanıcıyla birlikte yapılır; sunucu kendiliğinden
0.0.0.0'da açılmaz ve güvenlik duvarı ayarlarına dokunulmaz. Adımlar: `backend/README.md` → "Ortak LAN testi".

Bir commit kendi kodunu içeremediği için son aşamanın commit kodu bir sonraki aşamanın güncellemesinde yazılır.

## Mimari özet (ayrıntı docs/'ta)

- Katmanlar: `repositories/` (SQL) → `services/` (iş kuralları) → `routers/` (HTTP); `schemas/` (doğrulama).
- `database.py`: her bağlantıda `PRAGMA foreign_keys=ON`; çok adımlı işlemler `transaction()` (BEGIN IMMEDIATE) içinde.
- Tek aktif ödünç: `one_active_loan` koşullu UNIQUE index (`loans(copy_id) WHERE returned_at IS NULL`).
- Tüm yollar `/api/v1` önekli. Karar önceliği `DENY > REVIEW > ALLOW`. Tarihler ISO 8601 UTC (`...Z`).
- HTTP: POST oluşturma 201, diğer başarılar 200; 400 iş kuralı, 401 cihaz, 403 erişim, 404, 409 çakışma, 422 veri.

## Çalışma kuralları

- Prioritize token efficiency.
- Do not use subagents or agent teams.
- Inspect only task-relevant files.
- Avoid redundant analysis and verbose tool outputs.
- Run targeted tests during implementation.
- Run full regression tests before release commits.
- Do not rewrite functional code unnecessarily.
- Make routine technical decisions autonomously.
- Keep responses concise and report in Turkish.
- Preserve unfinished work and commit completed milestones.
- Do not push to remote repositories without explicit authorization.
- During context compaction, preserve task progress, technical decisions, modified files, test results and remaining blockers.
