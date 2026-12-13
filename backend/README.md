# Backend — Akıllı Kütüphane Sistemi

FastAPI + SQLite merkezi sunucu. API sözleşmesi: [`docs/api-contract.md`](../docs/api-contract.md),
mimari: [`docs/architecture.md`](../docs/architecture.md), test senaryoları: [`docs/test-scenarios.md`](../docs/test-scenarios.md).

## Kurulum ve çalıştırma

[Windows görevli bilgisayarı kılavuzu](../docs/install-windows.md) native Python kurulumunu, cihaz kaydı ve LAN başlatma komutlarını içerir. [WSL2 komutları](../README.md#wsl2-üzerinde-başlatma) geliştirme için örnek veriyi kullanır.

| Ayar | Açıklama |
|---|---|
| `STAFF_AUTH_MODE` | LAN kurulumu için `secure`, izole loopback geliştirme için `development`. Alan yoksa güvenli profil kullanılır. |
| `DEVICE_ID` | Kayıtlı kapı cihazının kimliği |
| `DEVICE_API_KEY` | Cihazın `X-Device-Key` başlığında göndereceği anahtar |
| `DATABASE_PATH` | Varsayılan `data/library.db`. Göreli yollar `backend/` altındadır. |

Ayarlar `backend/.env` dosyasından okunur. `init_db --register-device` şemayı ve kapı kaydını oluşturur. `seed_db` komutu deneme verilerini ve yapılandırılmış cihazı ekler. Her iki komut mevcut kayıtları korur.

FastAPI, `frontend/` dizini varsa paneli kök adresten sunar. `/api/v1` ve `/docs` uygulama yollarıdır. Görevli paneli ve API uçları loopback ile sınırlıdır. Güvenli profil ayrıca TLS, oturum ve değişiklik isteklerinde CSRF başlığı gerektirir.

## Testler

`backend/requirements-dev.txt` dosyasını test ortamına yükleyip depo kökünden `python -m pytest backend/tests` çalıştırın. [Test kılavuzu](../docs/testing.md)

## LAN bağlantısı ve veritabanı işlemleri

[Windows](../docs/install-windows.md) ve [Raspberry Pi](../docs/install-raspberry-pi.md) kılavuzları birlikte doğrudan TLS, cihaz anahtarı ve sertifika doğrulamasını kapsar. Deneme veritabanında heartbeat ve kapı olaylarını panelde izleyebilirsiniz.

Şema geçişleri, tutarlı çevrimiçi yedek ve yeni bir dosyaya geri yükleme için [veritabanı kılavuzunu](../docs/database-operations.md) kullanın.

## Sorun giderme

- **Git, Python veya pip "engellendi" hatası:** Windows *Akıllı Uygulama Denetimi* (Smart App Control) açıksa bu araçların
  bileşenlerini engelleyebilir; Windows Güvenliği → Uygulama ve tarayıcı denetimi bölümünden kontrol edin.
- **`Settings file not found`:** `backend/.env` oluşturulmamış; Kurulum bölümündeki `Copy-Item` adımı.
- **İstekler 500 dönüyor:** `init_db` çalıştırılmamış olabilir. [Kurulum kılavuzu](../docs/install-windows.md)

## Klasör yapısı

```
backend/
  app/
    main.py          Uygulama, router kaydı, frontend statik servisi
    config.py        backend/.env yükleme ve iş kuralı sabitleri
    database.py      SQLite bağlantısı ve transaction yönetimi
    security.py      Loopback kontrolü ve cihaz anahtarı doğrulaması
    dependencies.py  İstek başına DB bağlantısı ve sunucu saati
    errors.py        İş hataları ve HTTP karşılıkları (400/404/409/500)
    epc.py           EPC normalleştirme
    time_utils.py    UTC ISO 8601 zaman yardımcıları
    routers/         HTTP uçları
    schemas/         Pydantic şemaları
    services/        İş kuralları
    repositories/    SQL erişimi
  scripts/           Veritabanı kurulum ve örnek veri betikleri
  data/              SQLite dosyası (Git dışında)
  tests/             Pytest testleri
```
