# Backend — Akıllı Kütüphane Sistemi

FastAPI + SQLite merkezi sunucu. API sözleşmesi: [`docs/api-contract.md`](../docs/api-contract.md),
mimari: [`docs/architecture.md`](../docs/architecture.md), test senaryoları: [`docs/test-scenarios.md`](../docs/test-scenarios.md).

> Durum: **Aşama 4** — sözleşmedeki tüm uçlar hazır: kitap/kopya/üye, RFID bağlama, ödünç/iade, kapı doğrulama
> (`gate/verify`), olay kaydı (`gate/events`), heartbeat, cihaz listesi ve dashboard. Görevli uçları yalnız bu
> bilgisayardan (127.0.0.1 / ::1), cihaz uçları `X-Device-Key` başlığıyla erişilebilir. Frontend'in aynı origin'den
> sunulması sonraki aşamada eklenecek.

## Pi geliştiricisi için

- Sunucu adresi: aynı PC'de `http://127.0.0.1:8000`, LAN'da sunucu bilgisayarının IP'si (ör. `http://192.168.1.100:8000`).
- Her cihaz POST isteğinde `X-Device-Key: <backend/.env içindeki DEVICE_API_KEY>` başlığı gönderilir; gövdedeki
  `device_id` `GATE_01` olmalıdır. Anahtar özel kanaldan iletilir.
- Uçlar ve gövde biçimleri: [`docs/api-contract.md`](../docs/api-contract.md) bölüm 6.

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

Yerel bir anahtarı ekrana yazdırmadan üretmek için `.env` içindeki değeri şu komutun çıktısıyla değiştirebilirsiniz:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

## Veritabanı

```powershell
python -m backend.scripts.init_db
python -m backend.scripts.seed_db
```

- `init_db` tabloları ve index'leri oluşturur. Tekrar çalıştırmak güvenlidir; mevcut veri silinmez.
- `seed_db` ortak örnek verileri (4 kitap/kopya, 3 üye, `GATE_01`, BK0001'in ödüncü) ekler. Tekrar çalıştırıldığında
  mükerrer kayıt oluşturmaz, var olan kayıtları ve ödünç durumlarını değiştirmez. Şema yoksa önce oluşturur.
- Veritabanı dosyası varsayılan olarak `backend/data/library.db` konumundadır ve Git'e eklenmez.
- Sıfırdan başlamak için sunucuyu durdurup bu dosyayı silin ve iki komutu yeniden çalıştırın.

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
    config.py        backend/.env yükleme ve iş kuralı sabitleri
    database.py      SQLite bağlantısı ve transaction yönetimi
    time_utils.py    UTC ISO 8601 zaman yardımcıları
    routers/         HTTP uçları
    schemas/         Pydantic şemaları
    services/        İş kuralları
    repositories/    SQL erişimi
  scripts/           Veritabanı kurulum ve örnek veri betikleri
  data/              SQLite dosyası (Git dışında)
  tests/             Pytest testleri
```
