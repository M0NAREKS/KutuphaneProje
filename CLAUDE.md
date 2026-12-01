# CLAUDE.md — KutuphaneProje (Akıllı Kütüphane Sistemi)

Bu depo, PDF'te "SmartLibrarySystem" olarak geçen projenin GitHub deposudur; gerçek depo adı **KutuphaneProje**'dir.
Görev tanımının tamamı `docs/01_Backend_ve_Veritabani.pdf` dosyasındadır. Belirsiz bir konuda önce bu PDF'e bak;
PDF'te olmayan bir şeyi (özellikle donanım protokolünü) tahmin etme, sor.

## Rol ve sorumluluk sınırı

- Bu depodaki çalışma **1. kişi / Backend** rolüne aittir: FastAPI + SQLite, ödünç ve geçiş (gate) kararı.
- 2. kişi Raspberry Pi kapı servisi (`feature/gate-controller`), 3. kişi frontend (`feature/frontend`) üzerinde çalışır.
- **Yalnızca `backend/` ve `docs/` altında değişiklik yap.** Frontend tasarımı ve GPIO/RFID sürücüsü bu rolün işi değildir.
  Bu iki klasörün dışında bir değişiklik gerekiyorsa önce kullanıcıya sor.
  (İstisna: depo kökündeki `CLAUDE.md`, `.gitignore` ve kök `README.md` depo kurulumunun parçasıdır.)
- `docs/api-contract.md` iki ekip için bağlayıcıdır. Sözleşmeyi değiştiren her şey kullanıcıya açıkça bildirilmelidir.

## Dil kuralları

- Kod, değişken, fonksiyon, sınıf, dosya ve tablo/sütun isimleri **İngilizce**.
- Kod içi açıklamalar (yorumlar, docstring'ler), `README` dosyaları ve `docs/` belgeleri **Türkçe**.
- Commit mesajları kısa ve açıklayıcı olsun.

## Çalışma ortamı

- İşletim sistemi Windows, kabuk **Windows PowerShell**. Kullanıcıya verilen komutlar PowerShell sözdiziminde olmalı.
- Python araçlarını **her zaman `python -m` ile** çalıştır; doğrudan `pip`, `uvicorn`, `pytest` çağırma:
  - `python -m pip install -r backend/requirements.txt`
  - `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`
  - `python -m pytest backend/tests`
- Sanal ortam depo kökünde `.venv`:
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  python -m pip install -r backend/requirements.txt
  ```
- Tüm komutlar **depo kökünden** çalıştırılır (`python -m backend.scripts.init_db` gibi).
- `requirements.txt` içindeki sürümler, çalıştığı doğrulanmış değerlerle sabitlenir (`==`).

## Test ve doğrulama kuralları

- **Her aşamanın sonunda `python -m pytest backend/tests` çalıştır** ve sonucu (geçen/kalan test sayısı) raporla.
- **Çalıştırılmamış bir testi veya doğrulanmamış bir adımı "tamamlandı" diye raporlama.** Bir şey çalıştırılamadıysa
  ya da test başarısızsa bunu açıkça, çıktısıyla birlikte söyle.
- Testler yalnızca örnek (seed) verilerle ve izole/temiz bir test veritabanıyla çalışır; geliştirme DB'sine dokunmaz.
- Testlerin geçmesi için test ya da iş kuralı gevşetilmez; hata kodda düzeltilir.

## Git kuralları

- `main` yalnızca kararlı sürümdür. `develop` entegrasyon dalıdır.
- Backend çalışması `feature/backend` dalında yapılır; her çalışan değişiklikte commit, kendi dalına push,
  `develop` için Pull Request.
- `.env`, `.venv`, SQLite dosyaları, loglar ve `__pycache__` Git dışında tutulur. Gerçek `DEVICE_API_KEY` asla commit edilmez.
- Commit/push yalnızca kullanıcı istediğinde yapılır.

## Mimari özet (ayrıntı PDF'te)

- Katmanlar: `repositories/` (SQL, yalnız parametreli sorgu) → `services/` (iş kuralları) → `routers/` (HTTP);
  `schemas/` (Pydantic giriş/çıkış doğrulaması).
- `database.py`: her bağlantıda `PRAGMA foreign_keys=ON`; DB dosyası `backend/data/` altında; işlemler transaction içinde.
- `init_db.py` tekrar çalıştırılabilir, mevcut veriyi silmez. `seed_db.py` tekrar çalıştırıldığında mükerrer kayıt
  veya ödünç durumu değişikliği üretmez.
- Tek aktif ödünç: `CREATE UNIQUE INDEX IF NOT EXISTS one_active_loan ON loans(copy_id) WHERE returned_at IS NULL;`
- Tüm yollar `/api/v1` önekli. Görevli (staff) uçları yalnız loopback'ten (127.0.0.1 / ::1) kabul edilir.
  Cihaz uçları `X-Device-Key` başlığı ister; anahtar `.env`'den yüklenir ve `device_id` ile eşleşmelidir.
- Geçiş kararı önceliği: `DENY > REVIEW > ALLOW`. Ana bilgisayar karar verir, Pi uygular; ödünç durumu etikete yazılmaz.
- Tarihler ISO 8601 UTC (`2026-12-01T15:00:00Z`). Varsayılan ödünç süresi 14 gün. Heartbeat 30 sn'den eskiyse offline.
- HTTP kodları: POST oluşturma 201, diğer başarılar 200; 400 iş kuralı, 401 cihaz anahtarı, 403 yetkisiz erişim,
  404 bulunamadı, 409 çakışma, 422 geçersiz veri.
