# KutuphaneProje — Akıllı Kütüphane Sistemi

[![CI](https://github.com/M0NAREKS/KutuphaneProje/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/M0NAREKS/KutuphaneProje/actions/workflows/ci.yml)
![Sürüm](https://img.shields.io/badge/s%C3%BCr%C3%BCm-v0.4.1%20pre--release-orange)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![Donanım](https://img.shields.io/badge/fiziksel%20donan%C4%B1m-do%C4%9Frulanmad%C4%B1-lightgrey)

RFID etiketli kitapların ödünç takibi ve kapı (geçiş) kontrolü için sistem. Görevli bilgisayarındaki merkezi sunucu kararı verir, kapıdaki Raspberry Pi uygular. Ödünç durumu etikete yazılmaz.

> **Durum: v0.4.1 pre-release.** Yazılım mock okuyucu ve mock GPIO ile uçtan uca test edilmiştir. **Raspberry Pi 4, RFgate RGM6001 RFID okuyucu ve GPIO (LED, buzzer, kapı) için fiziksel kabul testleri henüz yapılmamıştır**; donanım uyumluluğu iddia edilmez. Ayrıntı için [Sınırlamalar](#sınırlamalar).

## Özellikler

- Kitap, kopya, üye ve ödünç/iade yönetimi; kopyaya RFID EPC bağlama.
- Kapı kararı: `ALLOW`, `DENY`, `REVIEW`, `ERROR` (öncelik `DENY > REVIEW > ALLOW`); çoklu etiket tek kararda değerlendirilir.
- Sekiz ekranlı görevli paneli (ana panel, kitaplar, üyeler, ödünç verme, iade, RFID bağlama, olay geçmişi, cihazlar).
- Görevli hesapları (Argon2id), iptal edilebilir oturum, CSRF, giriş sınırı; LAN'da HTTPS ve cihaz anahtarı (`X-Device-Key`).
- Kapıda yerel SQLite olay kuyruğu: bağlantı kesilince olaylar saklanır, kimlikleriyle yeniden gönderilir; yinelenen kayıt oluşmaz.
- Cihaz sağlığı (okuyucu, GPIO, kuyruk, heartbeat) panelde görünür.
- SQLite sürümlü şema geçişi, çevrimiçi yedek, doğrulama ve yalnız yeni dosyaya geri yükleme.
- Windows için PowerShell dağıtımı, Raspberry Pi için systemd hizmeti ve en az yetkili hizmet hesabı.

## Mimari

```text
┌─────────── Windows görevli bilgisayarı ───────────┐        ┌────── Raspberry Pi 4 ──────┐
│ FastAPI + SQLite (merkezi karar)                   │  HTTPS │ gate_controller (systemd)  │
│ Aynı origin'den sunulan HTML/CSS/JS yönetim paneli │◀──────▶│ RFID okuyucu (MOCK / REAL) │
│ Görevli: yalnız loopback (127.0.0.1)               │  REST  │ GPIO çıkışı (MOCK / GPIO)  │
└────────────────────────────────────────────────────┘        │ Yerel SQLite olay kuyruğu  │
                                                              └────────────────────────────┘
```

Katmanlar: `repositories/` (SQL) → `services/` (iş kuralları) → `routers/` (HTTP). Tüm yollar `/api/v1` önekli, tarihler ISO 8601 UTC. Ayrıntı: [mimari](docs/architecture.md), [API sözleşmesi](docs/api-contract.md).

## Kurulum

Kullanıma hazır paketler [GitHub Releases](https://github.com/M0NAREKS/KutuphaneProje/releases) sayfasındadır (depo özeldir; erişim için oturum açın). Her indirmeyi `SHA256SUMS.txt` ile doğrulayın.

### Windows (görevli bilgisayarı)

`SmartLibrary-Windows-v0.4.1.zip` dosyasını görevli hesabına ait yerel bir NTFS dizinine çıkarın. Python 3.12 ve `py` başlatıcısı gerekir. Sertifikayı [site TLS kılavuzuna](docs/site-tls.md) göre hazırlayın, sonra PowerShell'de:

```powershell
Get-FileHash .\SmartLibrary-Windows-v0.4.1.zip -Algorithm SHA256   # SHA256SUMS.txt ile karşılaştırın
.\scripts\windows\staff.ps1 Install -Certificate 'C:\SmartLibrarySecrets\server.pem' -PrivateKey 'C:\SmartLibrarySecrets\server.key' -Lan
.\scripts\windows\staff.ps1 Start
.\scripts\windows\staff.ps1 Panel
```

Ayrıntılar, yükseltme ve güvenlik duvarı: [Windows kılavuzu](docs/install-windows.md).

### Raspberry Pi 4 (Raspberry Pi OS, Debian 13 "trixie")

`SmartLibrary-Pi-v0.4.1.zip` dosyasını Pi'ye aktarın (veya depoyu klonlayın):

```bash
sha256sum -c --ignore-missing SHA256SUMS.txt
unzip SmartLibrary-Pi-v0.4.1.zip && cd SmartLibrary-Pi-v0.4.1
bash scripts/pi/install.sh --check            # değişiklik yapmaz
sudo bash scripts/pi/install.sh               # MOCK okuyucu ve MOCK GPIO ile kurar
sudoedit /etc/smartlibrary-gate/gate.env      # DEVICE_ID, DEVICE_API_KEY, API_BASE_URL, TLS_CA_FILE
sudo bash scripts/pi/install.sh --activate
```

Ayrıntılar, servis yönetimi, RFID teşhisi ve sorun giderme: [Raspberry Pi OS 13.8 kılavuzu](docs/install-raspberry-pi-trixie.md). Python 3.11+ desteklenir; kurucu sistem pip'ine dokunmaz (PEP 668).

## Sınırlamalar

- Fiziksel Raspberry Pi 4, RGM6001 okuyucu ve GPIO (LED, buzzer, kilit) kabulü bekliyor: [donanım kabul kılavuzu](docs/hardware-acceptance.md).
- RGM6001 USB protokolü belgelenmemiştir; gerçek okuyucu adaptörü ham veri yakalaması olmadan yazılmaz. Genel seri/HID profilleri yalnız yakalanan veri biçime uyarsa kullanılabilir ([teşhis](docs/rgm6001-diagnostics.md)).
- Pi kurucusu gerçek Debian trixie ve ARM üzerinde henüz denenmedi; x86 simülasyonu ile test edildi.
- Kurulum sırasında apt ve PyPI erişimi gerekir (yerel paket deposu yok).
- Görevli arayüzü yalnız loopback'ten erişilebilir; çok kullanıcılı uzaktan yönetim kapsam dışıdır.
- Tek kapı cihazı ve tek merkezi SQLite veritabanı hedeflenmiştir.

## Geliştirme ortamı (WSL2, mock)

Python 3.12 ile depo kökünden sanal ortamları oluşturun. Bu örnek yerel test veritabanı ve ortak bir geliştirme anahtarı kullanır.

```bash
python3.12 -m venv .venv-backend
.venv-backend/bin/python -m pip install -r backend/requirements.txt
python3.12 -m venv .venv-gate
.venv-gate/bin/python -m pip install -r gate_controller/requirements.txt
cp -n backend/.env.example backend/.env
cp -n gate_controller/.env.example gate_controller/.env
```

Backend ayarlarında `STAFF_AUTH_MODE=development` kullanın. İki `.env` dosyasında aynı `DEVICE_ID=GATE_01` ve aynı gizli `DEVICE_API_KEY` değerini ayarlayın. Gate dosyasında `API_BASE_URL=http://127.0.0.1:8000` kullanın. Örnek veriyi yalnız deneme veritabanına yükleyin.

```bash
.venv-backend/bin/python -m backend.scripts.seed_db
.venv-backend/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

İkinci terminalde kapı denetleyicisini açın.

```bash
.venv-gate/bin/python -m gate_controller.main --mode mock
```

Görevli paneli [127.0.0.1:8000](http://127.0.0.1:8000/) üzerinde varsayılan olarak gerçek API'yi kullanır. Mock panel için `/?mode=mock`, gerçek bağlantıya dönmek için `/?mode=live` açın. Kapı terminalinde `E20000000000000000000001,E20000000000000000000002` girerek iki etiketli örnek bir tarama yapın.

## Belgeler

| Konu | Belge |
|---|---|
| Mimari ve veri modeli | [architecture.md](docs/architecture.md) |
| REST API sözleşmesi | [api-contract.md](docs/api-contract.md) |
| Windows kurulumu | [install-windows.md](docs/install-windows.md) |
| Raspberry Pi kurulumu (trixie) | [install-raspberry-pi-trixie.md](docs/install-raspberry-pi-trixie.md) |
| Raspberry Pi ayrıntıları (GPIO, RFID ayarları, systemd) | [install-raspberry-pi.md](docs/install-raspberry-pi.md) |
| TLS ve sertifika | [site-tls.md](docs/site-tls.md) |
| SQLite yedekleme ve yükseltme | [database-operations.md](docs/database-operations.md) |
| Dağıtım kontrol listesi | [deployment-checklist.md](docs/deployment-checklist.md) |
| Kapı sağlığı | [gate-health.md](docs/gate-health.md) |
| Sorun giderme | [troubleshooting.md](docs/troubleshooting.md) |
| RGM6001 USB teşhisi | [rgm6001-diagnostics.md](docs/rgm6001-diagnostics.md) |
| GPIO/RFID fiziksel kabulü | [rfid-gpio-acceptance.md](docs/rfid-gpio-acceptance.md), [hardware-acceptance.md](docs/hardware-acceptance.md) |
| Test kurulumu ve sonuçlar | [testing.md](docs/testing.md), [test-scenarios.md](docs/test-scenarios.md) |
| Sürüm notları | [CHANGELOG.md](CHANGELOG.md) |

## Depo yapısı

```text
backend/            FastAPI, merkezi SQLite, veritabanı komutları ve testler
frontend/           Sekiz görevli ekranı ve isteğe bağlı mock API
gate_controller/    Bağımsız kapı uygulaması, arayüzler ve testler
scripts/            Windows ve Pi kurulumu, sertifika/paketleme araçları, tarayıcı ve entegrasyon testleri
docs/               Kurulum, mimari, API ve test belgeleri
.github/workflows/  CI (Ubuntu/Windows, Python 3.11–3.13, Chromium)
```
