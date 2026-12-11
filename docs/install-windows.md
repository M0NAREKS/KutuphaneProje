# Windows 11 görevli bilgisayarı kurulumu

Windows Python 3.12 ve Python Launcher gerekir. `backend/` ile `frontend/` aynı, görevli hesabına ait yerel NTFS dizininde bulunmalıdır. Komutları bu dizinden PowerShell ile çalıştırın.

```powershell
py -3.12 -m venv .venv-backend
.\.venv-backend\Scripts\python.exe -m pip install -r backend\requirements.txt
```

## HTTPS ve ilk kurulum

Yerel ağ için güvenilen bir CA tarafından imzalanmış sunucu sertifikası kullanın. Sertifikanın SAN alanına görevli tarayıcısı için `127.0.0.1` IP adresini ve Pi'nin kullanacağı Windows LAN IP adresini veya DNS adını ekleyin. Sunucu sertifikası ile ara sertifikaları PEM biçiminde hazırlayın. Özel anahtarı depo dışında, Windows görevli hesabıyla sınırlı bir dizinde saklayın. Özel CA kullanıyorsanız yalnız açık kök sertifikasını Windows'un güvenilen köklerine ve Pi'ye kurun.

Yeni kurulumda aşağıdaki komut güvenli profili ve rastgele cihaz anahtarını oluşturur. v0.1.0'dan geçiyorsanız mevcut `.env` dosyanızı koruyun, `STAFF_AUTH_MODE=secure` ekleyin ve cihaz anahtarını 64 onaltılık karakterden oluşan yeni bir rastgele değerle değiştirmek gerekiyorsa Pi'deki karşılığını da güncelleyin.

```powershell
if (-not (Test-Path backend\.env)) {
    $key = .\.venv-backend\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
    @("STAFF_AUTH_MODE=secure", "DEVICE_ID=GATE_01", "DEVICE_API_KEY=$key") |
        Set-Content -Encoding ascii backend\.env
}
```

Mevcut kurulum için önce [çevrimiçi yedek](database-operations.md) alın. Ardından sunucuyu durdurun ve şemayı yükseltin. Yeni kurulumda aşağıdaki komutlar boş katalog, cihaz kaydı ve bir görevli hesabı hazırlar. Parolayı komut satırına yazmak yerine etkileşimli istemlerde girin.

```powershell
.\.venv-backend\Scripts\python.exe -m backend.scripts.init_db --register-device
.\.venv-backend\Scripts\python.exe -m backend.scripts.create_staff gorevli
```

Yalnız yetkili Windows hesabına `backend/.env`, merkezi SQLite dosyası, yedekler ve TLS özel anahtarına okuma/yazma izni verin. Anahtar ve cihaz kimliğini Pi operatörüne güvenli bir kanaldan iletin. İsteğe bağlı `DATABASE_PATH` merkezi veritabanının yerini değiştirir. Varsayılan dosya `backend/data/library.db` konumundadır.

## Başlatma

PEM dosya yollarını kurulumunuza göre değiştirin.

```powershell
.\.venv-backend\Scripts\python.exe -m uvicorn backend.app.main:app `
  --host 0.0.0.0 --port 8000 --no-proxy-headers --no-access-log --timeout-graceful-shutdown 5 `
  --ssl-certfile C:\SmartLibrarySecrets\library-chain.pem `
  --ssl-keyfile C:\SmartLibrarySecrets\library.key
```

[Görevli panelini](https://127.0.0.1:8000/) sunucu bilgisayarında açın ve görevli hesabıyla giriş yapın. Pi tarafına Windows LAN adresini verin. Windows güvenlik duvarında TCP 8000 girişini özel ağ ve Pi'nin adresiyle sınırlayın. Görevli paneli ve API'leri yalnız aynı bilgisayardan erişilir. Sunucuyu durdurmak için Ctrl+C kullanın.

Yalnız bu bilgisayarda izole geliştirme için `STAFF_AUTH_MODE=development` seçin ve Uvicorn'u `--host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log` ile başlatın. Bu profilde yerel API HTTP üzerinden ve oturum gerektirmeden çalışır. Üretim verilerini bu profilde kullanmayın.

## Hesap yönetimi ve görevli RFID girişi

`backend.scripts.create_staff` komutuna kullanıcı adından sonra `--reset-password`, `--disable` veya `--enable` verilebilir. Parola sıfırlama ve hesabı devre dışı bırakma mevcut oturumları iptal eder.

RFID Eşleştirme ekranında fiziksel kopyayı barkodla bulun, EPC alanına onaltılık etiketi girin ve eşleştirmeyi kaydedin. Alan, klavye girdisi üreten bir okuyucunun yazdığı metni de alabilir. Fiziksel okuyucu doğrulaması sonraki geliştirme aşamasındadır.
