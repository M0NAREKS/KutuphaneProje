# SmartLibrarySystem - Gate Controller

Kütüphane RFID kapı kontrol birimi.

## Kurulum

Depo kök dizininde (`SmartLibrarySystem/`) sanal ortamı oluşturup bağımlılıkları yükleyin ve `.env` dosyasını hazırlayın:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r gate_controller/requirements.txt
copy gate_controller\.env.example gate_controller\.env

```

```bash
python -m gate_controller.main --mode mock
```

## Testler

```bash
python -m pytest gate_controller/tests
```