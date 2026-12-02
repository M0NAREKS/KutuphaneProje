# CLAUDE.md — KutuphaneProje (Akıllı Kütüphane Sistemi)

Bu depo, PDF'te "SmartLibrarySystem" olarak geçen projenin GitHub deposudur; gerçek depo adı **KutuphaneProje**'dir.
Görev tanımının tamamı `docs/01_Backend_ve_Veritabani.pdf` dosyasındadır. Belirsiz bir konuda önce bu PDF'e bak;
PDF'te olmayan bir şeyi (özellikle donanım protokolünü) tahmin etme, sor.

## Projenin amacı

RFID etiketli kitaplar için ödünç takibi ve kapı (geçiş) kontrolü. Görevli bilgisayarında FastAPI + SQLite merkezi
sunucu ve aynı origin'den sunulan HTML/CSS/JS yönetim paneli; kapıda Raspberry Pi Python servisi. Ana bilgisayar karar
verir, Pi uygular; ödünç durumu etikete yazılmaz. v0.1 donanımsız çalışır (MOCK okuyucu, yalnız örnek veri).

## Rol ve sorumluluk sınırı

- Bu depodaki çalışma **1. kişi / Backend** rolüne aittir: FastAPI + SQLite, ödünç ve geçiş (gate) kararı.
- 2. kişi Raspberry Pi kapı servisi (`feature/gate-controller`), 3. kişi frontend (`feature/frontend`) üzerinde çalışır.
- **Yalnızca `backend/` ve `docs/` altında değişiklik yap.** Frontend tasarımı ve GPIO/RFID sürücüsü bu rolün işi değildir.
  Bu iki klasörün dışında bir değişiklik gerekiyorsa önce kullanıcıya sor.
  (İstisna: depo kökündeki `CLAUDE.md`, `.gitignore` ve kök `README.md` depo kurulumunun parçasıdır.)
- `docs/api-contract.md` iki ekip için bağlayıcıdır. Sözleşmeyi değiştiren her şey kullanıcıya açıkça bildirilmelidir.
- **Depo sahibi Oğuzhan'dır (GitHub: M0NAREKS); depoya davetleri o yapar.** PDF'teki "depo sahibi 1. kişidir,
  diğer kişileri davet et" maddesi bu ekipte 1. kişinin görevi değildir; açık madde olarak raporlanmaz.
- `frontend/` klasörü 3. kişinin alanıdır; oraya dosya yazılmaz. Backend yalnız onu (varsa) statik olarak sunar.

## Klasör yapısı

```
backend/
  app/            main.py, config.py, database.py, security.py, dependencies.py, errors.py, epc.py, time_utils.py
    routers/      HTTP uçları          schemas/       Pydantic modelleri
    services/     İş kuralları         repositories/  SQL (yalnız parametreli sorgu)
  scripts/        init_db.py, seed_db.py
  data/           SQLite dosyası (Git dışında)
  tests/          Pytest; conftest.py her teste geçici .env + temiz seed'li DB verir
docs/             01_Backend_ve_Veritabani.pdf, api-contract.md, architecture.md, test-scenarios.md
```

## Dil kuralları

- Kod, değişken, fonksiyon, sınıf, dosya ve tablo/sütun isimleri **İngilizce**. API hata mesajları ve CLI çıktıları İngilizce.
- Kod içi açıklamalar (yorumlar, docstring'ler), `README` dosyaları ve `docs/` belgeleri **Türkçe**.
- Commit mesajları kısa ve açıklayıcı olsun.

## Çalışma ortamı

- İşletim sistemi Windows, kabuk **Windows PowerShell**. Kullanıcıya verilen komutlar PowerShell sözdiziminde olmalı.
- Python araçlarını **her zaman `python -m` ile** çalıştır; doğrudan `pip`, `uvicorn`, `pytest` çağırma.
- Sanal ortam depo kökünde `.venv`. Tüm komutlar **depo kökünden** çalıştırılır.
- `requirements.txt` içindeki sürümler, çalıştığı doğrulanmış değerlerle sabitlenir (`==`).
- **Not:** Windows'ta *Akıllı Uygulama Denetimi* (Smart App Control) açıksa Git ve Python bileşenlerini engelliyor.
  Git/Python/pip beklenmedik şekilde "engellendi" hatası verirse önce bunu kontrol et ve kullanıcıya bildir.

## Çalıştırma ve test komutları

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
Copy-Item backend/.env.example backend/.env   # sonra DEVICE_API_KEY'i değiştir
python -m backend.scripts.init_db
python -m backend.scripts.seed_db
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
python -m pytest backend/tests
```

API dokümanı: `http://127.0.0.1:8000/docs`. LAN testi: `--host 0.0.0.0 --no-proxy-headers`.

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
- Backend çalışması `feature/backend` dalında yapılır; her çalışan değişiklikte commit, kendi dalına push,
  `develop` için Pull Request.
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
| 6 | Frontend ve Pi ile ortak test (gerçek LAN testi dahil), `develop` PR | **Sıradaki** |

Gerçek LAN testi (`--host 0.0.0.0`) yalnız Pi ile ortak testte, kullanıcıyla birlikte yapılır; sunucu kendiliğinden
0.0.0.0'da açılmaz ve güvenlik duvarı ayarlarına dokunulmaz. Adımlar: `backend/README.md` → "Ortak LAN testi".

Bir commit kendi kodunu içeremediği için son aşamanın commit kodu bir sonraki aşamanın güncellemesinde yazılır.

## Mimari özet (ayrıntı docs/'ta)

- Katmanlar: `repositories/` (SQL) → `services/` (iş kuralları) → `routers/` (HTTP); `schemas/` (doğrulama).
- `database.py`: her bağlantıda `PRAGMA foreign_keys=ON`; çok adımlı işlemler `transaction()` (BEGIN IMMEDIATE) içinde.
- Tek aktif ödünç: `one_active_loan` koşullu UNIQUE index (`loans(copy_id) WHERE returned_at IS NULL`).
- Tüm yollar `/api/v1` önekli. Karar önceliği `DENY > REVIEW > ALLOW`. Tarihler ISO 8601 UTC (`...Z`).
- HTTP: POST oluşturma 201, diğer başarılar 200; 400 iş kuralı, 401 cihaz, 403 erişim, 404, 409 çakışma, 422 veri.
