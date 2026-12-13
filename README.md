# Akıllı Kütüphane Sistemi

[![Sürüm](https://img.shields.io/badge/s%C3%BCr%C3%BCm-v0.4.1%20%C3%B6n%20s%C3%BCr%C3%BCm-orange)](https://github.com/M0NAREKS/KutuphaneProje/releases/tag/v0.4.1)
[![CI](https://github.com/M0NAREKS/KutuphaneProje/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/M0NAREKS/KutuphaneProje/actions/workflows/ci.yml)

RFID etiketli kitapların ödünç alma, iade ve izinsiz çıkış kontrolünü sağlayan kütüphane otomasyonu.

> **Proje durumu:** v0.4.1 ön sürümü, simülasyon (MOCK) modunda çalışıyor. Gerçek Raspberry Pi 4, RGM6001 okuyucu ve GPIO kabul testleri henüz tamamlanmadı.

## İndir — v0.4.1

| Cihaz | İndirme | Kurulum kılavuzu |
| --- | --- | --- |
| Windows 11 | [**Windows ZIP'i indir**](https://github.com/M0NAREKS/KutuphaneProje/releases/download/v0.4.1/SmartLibrary-Windows-v0.4.1.zip) | [Windows kurulumu](docs/install-windows.md) |
| Raspberry Pi 4 | [**Raspberry Pi ZIP'i indir**](https://github.com/M0NAREKS/KutuphaneProje/releases/download/v0.4.1/SmartLibrary-Pi-v0.4.1.zip) | [Raspberry Pi kurulumu](docs/install-raspberry-pi-trixie.md) |

[Sağlama toplamları (SHA256SUMS.txt)](https://github.com/M0NAREKS/KutuphaneProje/releases/download/v0.4.1/SHA256SUMS.txt) · [Sürüm notları ve tüm dosyalar](https://github.com/M0NAREKS/KutuphaneProje/releases/tag/v0.4.1)

**Git veya depo klonlama gerekli değildir.** Cihazınıza uygun ZIP'i indirip çıkarın ve kurulum adımlarını izleyin.

## 1. Sistem nasıl çalışır?

**Tek depo, iki bağımsız uygulama.** Windows ve Raspberry Pi aynı yerel ağda çalışır.

| Windows — Görevli bilgisayarı | Raspberry Pi 4 — Kapı |
| --- | --- |
| Kitap ve üye yönetimi | RFID etiketi okuma |
| Ödünç alma, iade ve RFID eşleştirme | Etiketleri sunucuya iletme |
| Geçiş kararları ve olay geçmişi | LED ve buzzer çıkışları |
| FastAPI, SQLite, web paneli | Python, systemd, yerel olay kuyruğu |

```mermaid
flowchart LR
    A["RFID okuyucu"] --> B["Raspberry Pi 4"]
    B <-->|HTTPS| C["Windows sunucusu"]
    C --- D["SQLite"]
    C --- E["Görevli paneli"]
    B --> F["LED / Buzzer"]
```

Kapı, okunan etiketleri Windows sunucusuna gönderir. Sunucu ödünç durumunu kontrol eder ve kapı kararını döndürür. Bağlantı kesilirse olaylar Pi üzerinde saklanır ve yeniden gönderilir.

## 2. Kurulum

**Önce Windows'u, ardından Raspberry Pi'yi kurun.**

### Dosyaları edinin

Yukarıdaki indirme bölümünden cihazınıza uygun ZIP'i edinin. Git kurulumu veya depo klonlama gerekmez.

<details>
<summary>Alternatif: kaynak kodu Git ile klonlama (geliştiriciler için)</summary>

```bash
git clone https://github.com/M0NAREKS/KutuphaneProje.git
cd KutuphaneProje
```

</details>

Depo özeldir; GitHub erişimi ve kimlik doğrulaması gerekir. ZIP kullanıyorsanız indirdiğiniz dosyayı `SHA256SUMS.txt` ile doğrulayıp ayrı bir klasöre çıkarın. Aşağıdaki komutları proje veya çıkarılan paket klasöründe çalıştırın.

<details>
<summary>ZIP sağlama toplamını kontrol etme</summary>

Windows (PowerShell):

```powershell
Get-FileHash .\SmartLibrary-Windows-v0.4.1.zip -Algorithm SHA256
```

Çıktıyı `SHA256SUMS.txt` ile karşılaştırın.

Raspberry Pi (ZIP ve sağlama toplamı aynı klasördeyken):

```bash
sha256sum -c --ignore-missing SHA256SUMS.txt
```

İlgili ZIP için `OK` sonucu beklenir.

</details>

### A. Windows 11

**Gereksinimler:** Python 3.12, Python Launcher (`py`), PowerShell.

1. [TLS sertifikasını hazırlayın](docs/site-tls.md).
2. PowerShell'de kurulumu çalıştırın. Örnek sertifika yollarını kendi dosyalarınıza göre değiştirin.

```powershell
.\scripts\windows\staff.ps1 Install -Certificate 'C:\SmartLibrarySecrets\server.pem' -PrivateKey 'C:\SmartLibrarySecrets\server.key' -Lan
```

3. Yönetim panelini açın:

```powershell
.\scripts\windows\staff.ps1 Panel
```

Panel adresi: **https://127.0.0.1:8000/** (Windows üzerinde).

Kurulum sırasında oluşturulan cihaz kimliği ve anahtarı Pi için gereklidir. Ağ erişimi, güvenlik duvarı, sertifika güveni ve isteğe bağlı masaüstü kısayolu için [Windows kurulum kılavuzunu](docs/install-windows.md) izleyin.

### B. Raspberry Pi 4

**Hedef sistem:** Raspberry Pi OS 13.8 (Debian 13 Trixie), Python 3.11 veya üzeri.

1. Paket klasöründe ön kontrolü ve kurulumu çalıştırın:

```bash
bash scripts/pi/install.sh --check
sudo bash scripts/pi/install.sh
```

2. Windows sunucusunun bağlantı bilgilerini ayarlayın:

```bash
sudoedit /etc/smartlibrary-gate/gate.env
```

`DEVICE_ID`, `DEVICE_API_KEY`, `API_BASE_URL` ve `TLS_CA_FILE` alanlarını yapılandırın. API adresi Windows bilgisayarının yerel ağ adresidir; sertifika doğrulaması için uygun CA dosyasını kullanın.

3. Hizmeti etkinleştirin ve durumunu kontrol edin:

```bash
sudo bash scripts/pi/install.sh --activate
sudo systemctl status smartlibrary-gate
```

Varsayılan kurulum MOCK okuyucu ve MOCK GPIO kullanır. Kurulum için internet erişimi gerekir. [Ayrıntılı Raspberry Pi kurulum kılavuzu](docs/install-raspberry-pi-trixie.md).

## 3. Proje durumu

| Bileşen | Durum |
| --- | --- |
| Windows yönetim paneli ve backend | Yazılım testleri tamamlandı |
| Windows ve Pi kurulum betikleri | Test edildi; Pi kurucusu gerçek ARM/Trixie üzerinde henüz denenmedi |
| Güvenli HTTPS, cihaz doğrulama, yedekleme | Yazılım testleri tamamlandı |
| Kapı kontrolü (MOCK) | Uçtan uca test edildi |
| RGM6001 gerçek RFID okuma | Ham USB/EPC verisi bekleniyor |
| GPIO, LED ve buzzer | Fiziksel kabul bekleniyor |

Gerçek donanımı etkinleştirmeden önce [donanım kabul kılavuzunu](docs/hardware-acceptance.md) ve [RGM6001 USB teşhisini](docs/rgm6001-diagnostics.md) izleyin. Hedef tek kapı cihazı ve tek merkezi veritabanıdır. Görevli paneli yalnız Windows bilgisayarında yerel erişime açıktır.

## 4. Belgeler

| Kullanıcı ve kurulum | Geliştirme ve test |
| --- | --- |
| [Windows kurulumu](docs/install-windows.md) | [Mimari](docs/architecture.md) |
| [Raspberry Pi OS 13 kurulumu](docs/install-raspberry-pi-trixie.md) | [API sözleşmesi](docs/api-contract.md) |
| [Pi servis ve donanım ayarları](docs/install-raspberry-pi.md) | [Testler](docs/testing.md) |
| [TLS sertifikası](docs/site-tls.md) | [Test senaryoları](docs/test-scenarios.md) |
| [Veritabanı yedekleme](docs/database-operations.md) | [RGM6001 teşhisi](docs/rgm6001-diagnostics.md) |
| [Dağıtım kontrol listesi](docs/deployment-checklist.md) | [RFID/GPIO kabulü](docs/rfid-gpio-acceptance.md) |
| [Sorun giderme](docs/troubleshooting.md) | [Kapı sağlığı](docs/gate-health.md) |
| [Fiziksel kabul](docs/hardware-acceptance.md) | [Sürüm geçmişi](CHANGELOG.md) |

<details>
<summary>Depo yapısı ve teknoloji detayları</summary>

| Klasör | İçerik |
| --- | --- |
| `backend/` | FastAPI, SQLite, iş kuralları, API |
| `frontend/` | HTML/CSS/JS yönetim paneli |
| `gate_controller/` | RFID, GPIO, olay kuyruğu |
| `scripts/` | Kurulum, paketleme ve entegrasyon testleri |
| `docs/` | Teknik belgeler |
| `.github/workflows/` | Otomatik testler |

Güvenlik: Argon2id parolalar, iptal edilebilir oturumlar, CSRF, giriş sınırı, cihaz anahtarları ve doğrulanan HTTPS. Kapı kararları `ALLOW`, `DENY`, `REVIEW` ve `ERROR` olarak üretilir. RFID EPC verisi kopyayla eşleştirilir; ödünç durumu etikete yazılmaz.

</details>

<details>
<summary>Geliştiriciler için WSL2 / MOCK çalıştırma</summary>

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

</details>
