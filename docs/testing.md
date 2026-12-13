# Test kurulumu ve kapsamı

Python testleri geçici SQLite veritabanları ve cihaz anahtarları kullanır. Komutları depo kökünden çalıştırın. WSL2 örneği Python 3.12 ve tarayıcı testleri için Node.js 24 kullanır. HTTPS testleri geçici sertifika üretmek için `openssl` komutunu kullanır.

```bash
python3.12 -m venv .venv-backend
python3.12 -m venv .venv-gate
.venv-backend/bin/python -m pip install -r backend/requirements-dev.txt
.venv-gate/bin/python -m pip install -r gate_controller/requirements-dev.txt

.venv-backend/bin/python -m pytest backend/tests
.venv-gate/bin/python -m pytest gate_controller/tests
GATE_PYTHON=.venv-gate/bin/python .venv-backend/bin/python -m pytest -v scripts/integration

source .venv-backend/bin/activate
npm ci --prefix scripts/browser
npm --prefix scripts/browser exec -- playwright install --with-deps chromium
npm test --prefix scripts/browser
```

Playwright'in sistem bağımlılıkları için kurulum komutu Linux'ta paket yöneticisi erişimi isteyebilir. Bağımlılıklar hazırsa kurulumda `--with-deps` seçeneğini çıkarın.

| Test paketi | Kapsam |
|---|---|
| Backend | Kitap, üye, kopya, RFID, ödünç/iade, cihaz ve görevli doğrulaması, CSRF, oturum iptali, giriş sınırı, eşzamanlı SQLite işlemleri, şema yükseltme, yedekleme ve geri yükleme |
| Kapı | EPC normalleştirme, okuma gruplama, tekrar filtreleme, HTTP sözleşmesi, bağlantı hataları, olay kuyruğu ve çalışanların kapanması |
| İki uygulama | Ayrı çalışma dizinlerinde Uvicorn ve mock gate CLI, yerel HTTP ve sertifikası güvenilen HTTPS, dört karar, heartbeat zaman aşımı, yeniden başlatma sonrası olay ve oturum kalıcılığı, aynı kopya için eşzamanlı ödünç istekleri |
| Playwright | Sekiz yönetim ekranı, 320 px görünüm, klavyeyle gezinme, çift gönderim, cihaz bağlantısı kurtarma ve HTTPS üzerinde görevli girişi, CSRF ve çıkış |

GitHub Actions, backend testlerini Ubuntu ve Windows'ta, kapıyı Ubuntu/Python 3.11'de, entegrasyonu ve Chromium testlerini Ubuntu'da çalıştırır. CI için gerçek cihaz anahtarı gerekmez.

## v0.1.1 doğrulaması

v0.1.0 tabanı WSL2 üzerinde 351 backend, 39 kapı, 3 iki-uygulama ve 6 Chromium testiyle tekrar doğrulandı. Taban backend paketi Windows'ta da 351 test geçti.

v0.1.1 için WSL2 üzerinde 393 backend, Linux/Python 3.11 üzerinde 69 kapı, 4 iki-uygulama ve 17 Chromium testi geçti. Yerel Windows Python 3.12 çalıştırmasında 392 test geçti ve POSIX dosya izinlerine özel 1 test atlandı. GitHub iş akışı yerel `actionlint` doğrulamasından geçti.

Windows'ta yerel çalışan FastAPI ile WSL2'de çalışan gate CLI, WSL sanal Ethernet bağlantısı üzerinden özel bir test CA'sı ile sınandı. Windows sunucusu heartbeat'i kabul etti ve ALLOW olayını kaydetti. Güvenilmeyen sertifika reddedildi. Aynı bağlantıdan görevli API'si ve panel `403` döndü.

### Yerel performans ölçümleri

WSL2 üzerinde Python 3.12 ile 500 tekrarlı, 256 benzersiz EPC içeren örnek veritabanı ölçümünde her doğrulama 256 SQL `SELECT` yerine 1 sorgu çalıştırdı. Medyan süre 0,664 ms'den 0,322 ms'ye düştü. Linux/Python 3.11 üzerinde 10.000 sıradaki olay ve erişilemeyen sunucu ile yapılan beş tekrarlı ölçümde bir yeniden gönderim geçişi 127,67 ms'den 0,29 ms'ye, tepe Python bellek ayırması yaklaşık 30 MiB'den 10,3 KiB'ye düştü. Bunlar yerel sentetik ölçümlerdir.

Cihaz üzerinde kabul testi için [Windows](install-windows.md) ve [Raspberry Pi](install-raspberry-pi.md) kurulumlarını kullanın. Gerçek ağda heartbeat, ALLOW, DENY, REVIEW ve bağlantı kesilip geri geldiğinde ERROR olayının sisteme tek kez yazılması gözlenebilir. [Örnek EPC ve karar sırası](test-scenarios.md)

## v0.3.0 ve v0.4.0 dağıtım doğrulaması

| Ortam ve paket | Sonuç |
|---|---:|
| Ubuntu WSL2 backend | 401 geçti |
| Linux/Python 3.11 gate | 111 geçti |
| Ayrı süreç entegrasyonu ve dağıtım araçları | 8 geçti |
| Chromium Playwright | 18 geçti |
| Pi kurulum simülasyonu | 6 geçti |
| Yerel Windows Python 3.12 backend | 400 geçti, 1 POSIX testi atlandı |
| Yerel Windows PowerShell dağıtım regresyonu | 1 geçti |

Windows'ta tekrar kurulum, v2 şemasından yükseltme, konfigürasyon kontrolü ve süreç yeniden başlatma çalıştırıldı. Ayrı bir Windows denemesinde site CA'sıyla HTTPS, oturum açma ve cihaz heartbeat'i doğrulandı. Geçici Pi staging dizininde gerçek sanal ortam kuruldu, tekrar kurulum ve sürüm geçişi denendi. Taşınan systemd birimi `systemd-analyze verify` ile kontrol edildi. Staging uygulaması giriş terminali olmadan çalıştı, SIGTERM ile durdu ve yeniden başlatıldığında SQLite dosyasını korudu. Fiziksel Pi, udev/ACL uygulaması ve GPIO/RFID kabulü beklemededir.

`fc3aba1` kaynak koduyla oluşturulan v2 SQLite veritabanının yedeği doğrulandı. Yeni bir v3 dosyasına geri yüklemede kitap ve ödünç kayıtları korundu. GitHub Actions iş akışı yerel `actionlint` doğrulamasından geçti.

Sürüm paketini yalnız Git commit'inden üretmek için ebeveyn dizini var olan yeni bir hedef verin.

```bash
python3 scripts/deployment/package_release.py /yol/SmartLibrary-v0.4.0.zip --ref HEAD
```

## v0.4.0 sürüm adayı doğrulaması

| Ortam ve paket | Sonuç |
|---|---:|
| Ubuntu WSL2 backend | 401 geçti |
| Linux/Python 3.11 gate (Pi bağımlılıklarıyla) | 111 geçti |
| Ayrı süreç entegrasyonu, dağıtım araçları ve Pi kurulumu | 14 geçti |
| Chromium Playwright (HTTP ve HTTPS) | 18 geçti |
| Yerel Windows Python 3.12, temiz `git archive` dışa aktarımı: backend ve PowerShell dağıtımı | 401 geçti, 1 POSIX testi atlandı |

Yedek, doğrulama ve geri yükleme gerçek CLI ile denendi: şema sürümü 3 korundu, ödünç kaydı geri geldi, var olan hedefin üzerine yazma reddedildi. Fiziksel Pi, udev/ACL, GPIO ve RGM6001 kabulü beklemededir (`docs/hardware-acceptance.md`).

## v0.4.1 dağıtım doğrulaması

| Ortam ve paket | Sonuç |
|---|---:|
| Ubuntu WSL2 Python 3.14 backend | 401 geçti |
| Linux x86_64 Python 3.13 (uv): backend, gate ve Pi kurucusu | 518 geçti (öncesi: kurucu 6 test) |
| Gate (Python 3.12, Pi bağımlılıklarıyla) | 111 geçti |
| Ayrı süreç entegrasyonu, dağıtım araçları ve Pi kurucusu (10 test) | 19 geçti |
| Chromium Playwright | 18 geçti |

Yeni testler: platform ve mimari raporu, eksik apt paketleri, eski Python reddi, `--break-system-packages` yokluğu, apt/pip manifest seçimi, Pi ve Windows paketlerinin ayrılması. Windows yerel testleri bu sürümde yeniden çalıştırılmadı (Windows kodu değişmedi; v0.4.0'da 401 geçti). Python 3.13 CI matrisi GitHub Actions'ta henüz çalıştırılmadı.

Sınırlar: Gerçek Debian trixie, Raspberry Pi OS 13.8 ve ARM üzerinde kurulum bu ortamda denenmedi (Docker bu WSL'de yok). `--check` ve kurulum yalnız Ubuntu x86_64 üzerinde ve `--stage` ile simüle edildi; apt paket adlarının (`python3-gpiozero`, `python3-lgpio`, `acl`, `python3-venv`) trixie'deki varlığı sistemde doğrulanmadı. RGM6001 ve GPIO uyumluluğu için fiziksel kanıt yoktur.
