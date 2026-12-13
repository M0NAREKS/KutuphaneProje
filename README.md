# KutuphaneProje — Akıllı Kütüphane Sistemi

RFID etiketli fiziksel kitap kopyalarını, üyeleri, ödünçleri ve kapı olaylarını izleyen sistem. Görevli bilgisayarı karar verir. Raspberry Pi, yerel ağdaki REST API üzerinden kararı alır ve kapı olayını bildirir.

| Dağıtım | Çalışan bileşenler | Kurulum |
|---|---|---|
| Windows 11 görevli bilgisayarı | FastAPI, SQLite, aynı origin üzerinden sunulan HTML/CSS/JS paneli | [Windows kılavuzu](docs/install-windows.md) |
| Raspberry Pi 4 | Bağımsız Python kapı denetleyicisi, simüle okuyucu ve GPIO, yerel SQLite olay kuyruğu | [Raspberry Pi kılavuzu](docs/install-raspberry-pi.md) |

WSL2 geliştirme ve test ortamıdır. Windows bileşenleri PowerShell üzerinden yerel olarak, kapı denetleyicisi Raspberry Pi OS üzerinde kendi sanal ortamında çalışır. v0.4.1 için fiziksel RFID ve GPIO kabulü beklemededir. LAN kurulumunda HTTPS ve görevli hesabı kullanılır.

```text
KutuphaneProje/
├── backend/            FastAPI, merkezi SQLite, veritabanı komutları ve testler
├── frontend/           Sekiz görevli ekranı ve isteğe bağlı mock API
├── gate_controller/    Bağımsız kapı uygulaması, arayüzler ve testler
├── docs/               Kurulum, mimari, API ve test belgeleri
├── scripts/            Tarayıcı ve iki uygulama testi
├── .github/workflows/  CI
├── README.md
├── CHANGELOG.md
└── .gitignore
```

## WSL2 üzerinde başlatma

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

- [Mimari](docs/architecture.md)
- [REST API sözleşmesi](docs/api-contract.md)
- [Test kurulumu ve komutları](docs/testing.md)
- [SQLite yedekleme ve yükseltme](docs/database-operations.md)
- [TLS ve sertifika kurulumu](docs/site-tls.md)
- [Dağıtım kontrol listesi](docs/deployment-checklist.md)
- [İşletim sorunlarını giderme](docs/troubleshooting.md)
- [Test senaryoları ve örnek EPC'ler](docs/test-scenarios.md)
- [Sürüm notları](CHANGELOG.md)
