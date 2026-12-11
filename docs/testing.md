# Test kurulumu ve kapsamı

Python testleri geçici SQLite veritabanları ve cihaz anahtarları kullanır. Komutları depo kökünden çalıştırın. WSL2 örneği Python 3.12 ve tarayıcı testleri için Node.js 24 kullanır.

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
| Backend | Kitap, üye, fiziksel kopya, RFID, ödünç/iade, eşzamanlı ödünç koruması, cihaz kimlik doğrulaması, karar önceliği, idempotent olay yazımı, heartbeat süresi ve süreç yeniden başlatma sonrası SQLite kalıcılığı |
| Kapı | EPC normalleştirme, okuma gruplama, tekrar filtreleme, HTTP sözleşmesi, bağlantı hataları, olay kuyruğu ve çalışanların kapanması |
| İki uygulama | Ayrı çalışma dizinlerinde Uvicorn ve mock gate CLI, canlı HTTP ile ALLOW/DENY/REVIEW, birden fazla EPC, yetkisiz cihaz, tekrar olay gönderimi, heartbeat zaman aşımı, sunucu kapalıyken ERROR, iki süreç de yeniden başladıktan sonra olay ve ödünç kalıcılığı, aynı kopya için eşzamanlı HTTP ödünç istekleri |
| Playwright | Ana panel, kitap/kopya yönetimi, üyeler, RFID eşleştirme, ödünç, iade, kapı olayları ve cihazlar. Test sunucusu gerçek SQLite ve REST API kullanır. |

GitHub Actions, backend testlerini Ubuntu ve Windows'ta, kapıyı Ubuntu/Python 3.11'de, entegrasyonu ve Chromium testlerini Ubuntu'da çalıştırır. CI için gerçek cihaz anahtarı gerekmez.

## v0.1.0 entegrasyon doğrulaması

WSL2 üzerinde 351 backend, 39 kapı, 3 iki-uygulama ve 6 Chromium testi geçti. Aynı 351 backend testi yerel Windows Python 3.12 üzerinde de geçti. Windows çalışma ortamı ayrıca boş veritabanı kurulumu, tekrarlanabilir cihaz kaydı, panel açılışı ve kimlik doğrulamalı heartbeat ile doğrulandı. GitHub iş akışı yerel `actionlint` doğrulamasından geçti.

Windows'ta yerel çalışan FastAPI ile WSL2'de çalışan gate CLI, WSL sanal Ethernet bağlantısı üzerinden ayrıca sınandı. Windows sunucusu heartbeat'i kabul etti ve ALLOW olayını `201` ile kaydetti. Aynı ağ bağlantısından gelen görevli API isteği `403` aldı.

Cihaz üzerinde kabul testi için [Windows](install-windows.md) ve [Raspberry Pi](install-raspberry-pi.md) kurulumlarını kullanın. Gerçek ağda heartbeat, ALLOW, DENY, REVIEW ve bağlantı kesilip geri geldiğinde ERROR olayının sisteme tek kez yazılması gözlenebilir. [Örnek EPC ve karar sırası](test-scenarios.md)
