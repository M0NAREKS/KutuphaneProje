# Backend — Akıllı Kütüphane Sistemi

FastAPI + SQLite merkezi sunucu. API sözleşmesi: [`docs/api-contract.md`](../docs/api-contract.md),
mimari: [`docs/architecture.md`](../docs/architecture.md), test senaryoları: [`docs/test-scenarios.md`](../docs/test-scenarios.md).

## Kurulum ve çalıştırma

[Windows görevli bilgisayarı kılavuzu](../docs/install-windows.md) native Python kurulumunu, cihaz kaydı ve LAN başlatma komutlarını içerir. [WSL2 komutları](../README.md#wsl2-üzerinde-başlatma) geliştirme için örnek veriyi kullanır.

| Ayar | Açıklama |
|---|---|
| `DEVICE_ID` | Kayıtlı kapı cihazının kimliği |
| `DEVICE_API_KEY` | Cihazın `X-Device-Key` başlığında göndereceği anahtar |
| `DATABASE_PATH` | Varsayılan `data/library.db`. Göreli yollar `backend/` altındadır. |

Ayarlar `backend/.env` dosyasından okunur. `init_db --register-device` şemayı ve kapı kaydını oluşturur. `seed_db` komutu deneme verilerini ve yapılandırılmış cihazı ekler. Her iki komut mevcut kayıtları korur.

FastAPI, `frontend/` dizini varsa paneli kök adresten sunar. `/api/v1` ve `/docs` uygulama yollarıdır. Görevli API uçları loopback ile sınırlıdır.

## Testler

`backend/requirements-dev.txt` dosyasını test ortamına yükleyip depo kökünden `python -m pytest backend/tests` çalıştırın. [Test kılavuzu](../docs/testing.md)

## Ortak LAN testi (Pi ile)

Bu test Pi ve sunucu bilgisayarı aynı yerel ağdayken birlikte yapılır. Sunucu yalnız test süresince LAN'a açılır.

Örnek kataloğun yüklü olduğu deneme veritabanını ve `GATE_01` kimliğini kullanın. PowerShell komutlarındaki `python`, backend sanal ortamındaki yorumlayıcıyı ifade eder.

1. Wi-Fi/Ethernet ağ profilinin **Özel** olduğunu kontrol edin (Ayarlar → Ağ ve İnternet → ağın özellikleri).
   Ortak (kafe, okul misafir ağı vb.) ağlarda bu testi yapmayın.
2. IPv4 adresini bulun: `ipconfig` (ör. `192.168.1.100`).
3. Sunucuyu LAN'a açık başlatın:

   ```powershell
   python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --no-proxy-headers
   ```

4. Windows Güvenlik Duvarı izin sorarsa **yalnız "Özel ağlar"** seçeneğini işaretleyin, "Ortak ağlar"ı işaretlemeyin.

**Pi'de (bash):** `SERVER=http://192.168.1.100:8000` ve `KEY=<anahtar>` değişkenlerini tanımlayın, sonra:

| # | Komut | Beklenen |
|---|---|---|
| 1 | `curl -s $SERVER/api/v1/health` | `{"status":"ok"}` |
| 2 | `curl -s -X POST $SERVER/api/v1/gate/verify -H "X-Device-Key: $KEY" -H "Content-Type: application/json" -d '{"device_id":"GATE_01","request_id":"550e8400-e29b-41d4-a716-446655440000","rfid_tags":["E20000000000000000000001","E20000000000000000000002"]}'` | 200, `"decision":"DENY"`, iki sonuç (0001 ALLOW, 0002 DENY) |
| 3 | 2. komut `X-Device-Key: yanlis` ile | 401 `Invalid device credentials` |
| 4 | `curl -s -o /dev/null -w "%{http_code}\n" $SERVER/api/v1/books` | `403` (görevli uçları LAN'a kapalı) |
| 5 | `curl -s -o /dev/null -w "%{http_code}\n" -H "X-Forwarded-For: 127.0.0.1" $SERVER/api/v1/books` | `403` (proxy başlığına güvenilmez) |
| 6 | `curl -s -X POST $SERVER/api/v1/devices/heartbeat -H "X-Device-Key: $KEY" -H "Content-Type: application/json" -d '{"device_id":"GATE_01","reader_mode":"MOCK"}'` | `{"ok":true}` |
| 7 | Pi'nin olay gövdesini (`docs/api-contract.md` 6.3) `POST /api/v1/gate/events` ile iki kez gönderin | Önce 201 `duplicate:false`, sonra 200 `duplicate:true` |

**Sunucu bilgisayarında kontrol:** <http://127.0.0.1:8000/api/v1/devices> → `GATE_01` için `is_online: true`; Pi'nin
heartbeat'i durdurulduktan 30 saniyeden fazla sonra `false`. <http://127.0.0.1:8000/api/v1/gate/events> → gönderilen olay.

Ardından PDF sayfa 9'daki test sırası Pi'nin gerçek akışıyla tekrarlanır (BK0001 ALLOW, BK0002 DENY, karışık DENY;
BK0002 ödünç verilince ALLOW; BK0001 iade edilince DENY).

**Test bitince:** sunucuyu `Ctrl+C` ile durdurun ve normal kullanımda yeniden `--host 127.0.0.1` ile başlatın.
Test için güvenlik duvarına bir kural eklendiyse kaldırın.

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
