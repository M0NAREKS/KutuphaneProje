# Backend — Akıllı Kütüphane Sistemi

FastAPI + SQLite merkezi sunucu. API sözleşmesi: [`docs/api-contract.md`](../docs/api-contract.md),
mimari: [`docs/architecture.md`](../docs/architecture.md), test senaryoları: [`docs/test-scenarios.md`](../docs/test-scenarios.md).

> Durum: **Aşama 0** — uygulama iskeleti, ayar yükleme ve `GET /api/v1/health`. Diğer uçlar sonraki aşamalarda eklenecek.

## Gereksinimler

- Python 3.14 (sürümler bu sürümle doğrulandı)
- Windows PowerShell (komutlar PowerShell içindir)

## Kurulum

Tüm komutlar **depo kökünden** çalıştırılır.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

Ayar dosyasını oluşturun ve `DEVICE_API_KEY` için yerel, gizli bir değer yazın:

```powershell
Copy-Item backend/.env.example backend/.env
```

`backend/.env` Git'e eklenmez. Gerçek anahtar Pi geliştiricisine özel kanaldan iletilir.

| Değişken | Zorunlu | Açıklama |
|---|---|---|
| `DEVICE_ID` | Evet | Kapı cihazının kimliği (`GATE_01`). |
| `DEVICE_API_KEY` | Evet | Cihazın `X-Device-Key` başlığında göndereceği anahtar. |
| `DATABASE_PATH` | Hayır | SQLite dosyası. Göreli yol `backend/` klasörüne göre çözülür. Varsayılan `data/library.db`. |

Uygulama `.env` dosyasını çalışma dizininden değil, her zaman `backend/.env` konumundan okur.

## Çalıştırma

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

- Sağlık kontrolü: <http://127.0.0.1:8000/api/v1/health> → `{"status":"ok"}`
- API dokümanı: <http://127.0.0.1:8000/docs>

LAN testi (Pi bağlantısı) için `--host 0.0.0.0 --no-proxy-headers` kullanın ve güvenlik duvarını özel ağla sınırlayın.

## Testler

```powershell
python -m pytest backend/tests
```

Testler gerçek `backend/.env` dosyasını ve geliştirme veritabanını kullanmaz; her test geçici bir klasörde kendi
ayar dosyasını oluşturur.

## Klasör yapısı

```
backend/
  app/
    main.py          Uygulama ve router kaydı
    config.py        backend/.env yükleme
    routers/         HTTP uçları
    schemas/         Pydantic şemaları
    services/        İş kuralları
    repositories/    SQL erişimi
  scripts/           Veritabanı kurulum ve örnek veri betikleri
  data/              SQLite dosyası (Git dışında)
  tests/             Pytest testleri
```
