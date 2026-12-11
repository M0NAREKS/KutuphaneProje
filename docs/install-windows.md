# Windows 11 görevli bilgisayarı kurulumu

Windows için Python 3.12 ve Python Launcher gerekir. `backend/` ile `frontend/` aynı üst dizinde bulunmalıdır. Windows üzerinde yerel bir dizinde PowerShell açın. Başlangıç komutları bu dizinden çalışır.

```powershell
py -3.12 -m venv .venv-backend
.\.venv-backend\Scripts\python.exe -m pip install -r backend\requirements.txt
if (-not (Test-Path backend\.env)) {
    Copy-Item backend\.env.example backend\.env
    $key = .\.venv-backend\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
    (Get-Content backend\.env) -replace '^DEVICE_API_KEY=.*$', "DEVICE_API_KEY=$key" |
        Set-Content -Encoding ascii backend\.env
}
.\.venv-backend\Scripts\python.exe -m backend.scripts.init_db --register-device
```

`backend/.env` içindeki cihaz kimliği ve anahtarını kapı yapılandırmasına güvenli bir kanaldan aktarın. Varsayılan merkezi veritabanı `backend/data/library.db` konumundadır. `DATABASE_PATH` ile başka bir konum seçilebilir. İlk kurulum komutu boş kataloğu hazırlar ve yapılandırılmış kapıyı kaydeder. Örnek kataloğu yalnız bir deneme veritabanı için `python -m backend.scripts.seed_db` ile yükleyin.

## Başlatma

```powershell
.\.venv-backend\Scripts\python.exe -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --no-proxy-headers
```

Görevli bilgisayarında [paneli](http://127.0.0.1:8000/) ve [OpenAPI arayüzünü](http://127.0.0.1:8000/docs) açın. Kapı bağlantısı gerekmediğinde yalnız yerel dinleme için `--host 127.0.0.1` kullanın. Durdurmak için Ctrl+C tuşlarına basın.

Pi ve Windows bilgisayarını aynı güvenilir özel ağa bağlayın. Windows Defender Güvenlik Duvarı'nda TCP 8000 girişini özel ağ profiliyle ve mümkünse Pi'nin IP adresiyle sınırlandırın. `ipconfig` ile Windows'un LAN IPv4 adresini bulun ve bunu Pi'deki `API_BASE_URL` alanına yazın. Görevli işlemleri loopback bağlantısında kalır. Kapı istemcisi kendi API anahtarını HTTP üzerinden gönderdiği için bu sürümü izole test ağı ve test verileriyle kullanın.

## Görevli RFID girişi

RFID Eşleştirme ekranında kopyayı barkodla bulun, EPC alanına onaltılık etiketi girin ve eşleştirmeyi kaydedin. Alan, klavye girdisi üreten bir okuyucunun yazdığı metni de alabilir. Model bazlı okuyucu yapılandırması ve fiziksel cihaz doğrulaması sonraki aşamaya aittir.
