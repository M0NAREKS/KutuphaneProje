# Backend — Akıllı Kütüphane Sistemi

FastAPI + SQLite merkezi sunucu. API sözleşmesi: [`docs/api-contract.md`](../docs/api-contract.md),
mimari: [`docs/architecture.md`](../docs/architecture.md), test senaryoları: [`docs/test-scenarios.md`](../docs/test-scenarios.md).

> Durum: **Aşama 5** — sözleşmedeki tüm uçlar hazır (kitap/kopya/üye, RFID bağlama, ödünç/iade, kapı doğrulama,
> olay kaydı, heartbeat, cihaz listesi, dashboard). Görevli uçları yalnız bu bilgisayardan (127.0.0.1 / ::1), cihaz
> uçları `X-Device-Key` başlığıyla erişilebilir. `frontend/` klasörü varsa aynı adresten sunulur.

## Gereksinimler

- Git ve Python 3.14 (sürümler bu sürümle doğrulandı)
- Windows PowerShell (komutlar PowerShell içindir)

## Kurulum

Depoyu klonlayın ve backend dalına geçin (backend `develop`'a birleşene kadar):

```powershell
git clone https://github.com/M0NAREKS/KutuphaneProje.git
cd KutuphaneProje
git switch feature/backend
```

Bundan sonraki tüm komutlar **depo kökünden** (`KutuphaneProje` klasörü) çalıştırılır.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

`Activate.ps1` "running scripts is disabled" hatası verirse yalnız bu PowerShell penceresi için izin verin ve tekrar
deneyin (kalıcı bir ayar değiştirmez):

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Ayar dosyasını oluşturun ve `DEVICE_API_KEY` için rastgele, gizli bir anahtar yazın:

```powershell
Copy-Item backend/.env.example backend/.env
$key = python -c "import secrets; print(secrets.token_hex(32))"
(Get-Content -Encoding utf8 backend/.env) -replace '^DEVICE_API_KEY=.*', "DEVICE_API_KEY=$key" | Set-Content -Encoding utf8 backend/.env
```

`backend/.env` Git'e eklenmez. Gerçek anahtar Pi geliştiricisine özel kanaldan iletilir; sohbet gruplarına yapıştırılmaz.

| Değişken | Zorunlu | Açıklama |
|---|---|---|
| `DEVICE_ID` | Evet | Kapı cihazının kimliği (`GATE_01`). |
| `DEVICE_API_KEY` | Evet | Cihazın `X-Device-Key` başlığında göndereceği anahtar. |
| `DATABASE_PATH` | Hayır | SQLite dosyası. Göreli yol `backend/` klasörüne göre çözülür. Varsayılan `data/library.db`. |

Uygulama `.env` dosyasını çalışma dizininden değil, her zaman `backend/.env` konumundan okur.

## Veritabanı

```powershell
python -m backend.scripts.init_db
python -m backend.scripts.seed_db
```

- `init_db` tabloları ve index'leri oluşturur. Tekrar çalıştırmak güvenlidir; mevcut veri silinmez.
- `seed_db` ortak örnek verileri (4 kitap/kopya, 3 üye, `GATE_01`, BK0001'in ödüncü) ekler. Tekrar çalıştırıldığında
  mükerrer kayıt oluşturmaz, var olan kayıtları ve ödünç durumlarını değiştirmez. Şema yoksa önce oluşturur.
- Veritabanı dosyası varsayılan olarak `backend/data/library.db` konumundadır ve Git'e eklenmez. Veri, sunucu kapatılıp
  açıldığında korunur.
- Sıfırdan başlamak için sunucuyu durdurup bu dosyayı silin ve iki komutu yeniden çalıştırın.

## Çalıştırma

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

- Sağlık kontrolü: <http://127.0.0.1:8000/api/v1/health> → `{"status":"ok"}`
- API dokümanı: <http://127.0.0.1:8000/docs>
- Yönetim paneli: <http://127.0.0.1:8000/> (yalnız depo kökünde `frontend/` klasörü varsa)
- Durdurmak için: `Ctrl+C`

### Frontend'in sunulması

Depo kökündeki `frontend/` klasörü (3. kişinin alanı) API yollarından **sonra** kök adrese bağlanır: `/api/v1/...` ve
`/docs` her zaman API'ye gider, diğer yollar `frontend/` içindeki dosyalardan sunulur ve `/` adresi `index.html`'i açar.
Böylece panel ile API aynı origin'dedir; panel API'yi `/api/v1/...` göreli yollarıyla çağırabilir. Klasör yoksa
sunucu yalnız API olarak çalışır ve başlangıçta bir uyarı yazar.

## Testler

```powershell
python -m pytest backend/tests
```

Testler gerçek `backend/.env` dosyasını, geliştirme veritabanını ve `frontend/` klasörünü kullanmaz; her test geçici
bir klasörde kendi ayar dosyasını, veritabanını ve gerekirse frontend dosyalarını oluşturur. Kalıcılık testi gerçek bir
sunucu sürecini (yalnız 127.0.0.1 üzerinde) başlatıp zorla kapatır ve yeniden açar.

## Pi geliştiricisi için

- Sunucu adresi: aynı PC'de `http://127.0.0.1:8000`, LAN'da sunucu bilgisayarının IP'si (ör. `http://192.168.1.100:8000`).
- Her cihaz POST isteğinde `X-Device-Key: <backend/.env içindeki DEVICE_API_KEY>` başlığı gönderilir; gövdedeki
  `device_id` `GATE_01` olmalıdır. Anahtar özel kanaldan iletilir.
- Uçlar ve gövde biçimleri: [`docs/api-contract.md`](../docs/api-contract.md) bölüm 6.

## Ortak LAN testi (Pi ile)

Bu test Pi ve sunucu bilgisayarı aynı yerel ağdayken birlikte yapılır. Sunucu yalnız test süresince LAN'a açılır.

**Sunucu bilgisayarında (PowerShell):**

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

- **"running scripts is disabled":** yukarıdaki `Set-ExecutionPolicy -Scope Process ...` komutu.
- **Git, Python veya pip "engellendi" hatası:** Windows *Akıllı Uygulama Denetimi* (Smart App Control) açıksa bu araçların
  bileşenlerini engelleyebilir; Windows Güvenliği → Uygulama ve tarayıcı denetimi bölümünden kontrol edin.
- **`Settings file not found`:** `backend/.env` oluşturulmamış; Kurulum bölümündeki `Copy-Item` adımı.
- **İstekler 500 dönüyor:** `init_db` çalıştırılmamış olabilir; Veritabanı bölümü.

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
