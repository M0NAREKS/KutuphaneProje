# Windows 11 görevli bilgisayarı kurulumu

Windows Python 3.12 ve Python Launcher (`py`) gerekir. Dağıtımı görevli hesabına ait yerel bir NTFS dizinine çıkarın. Komutları bu dizinde ve aynı Windows hesabıyla çalıştırın.

## Güvenli kurulum ve yükseltme

Sertifikayı [site TLS kılavuzuna](site-tls.md) göre hazırlayın. Görevli tarayıcısı için `127.0.0.1` IP adresi, Pi için kullanılacak Windows LAN adı veya IP adresi sertifika SAN alanında yer almalıdır. PEM sertifikası ile özel anahtarı ayrı dosyalarda tutun.

```powershell
.\scripts\windows\staff.ps1 Install -Certificate 'C:\SmartLibrarySecrets\server.pem' -PrivateKey 'C:\SmartLibrarySecrets\server.key' -Lan
```

Kurulum sanal ortamı ve bağımlılıkları hazırlar, yeni kurulumda rastgele cihaz anahtarı üretir, SQLite şemasını yükseltir ve geçerli cihazı kaydeder. Güvenli profilde etkin görevli hesabı bulunmuyorsa parola gizli istemle alınır. Varsayılan hesap adı `gorevli`, yeni hesap adı için seçenek `-StaffUser` değeridir. Pi bulunmuyorsa `-Lan` seçeneğini çıkararak HTTPS dinleyicisini loopback ile sınırlayın. `-DesktopLauncher` masaüstüne başlatıp paneli açan isteğe bağlı kısayolu ekler.

Mevcut bir kurulumu yükseltmeden önce çalışan görevli uygulamasını durdurun. Bileşen dosyalarını güncelleyin ve aynı dizinde `Install` komutunu yeniden çalıştırın. Kurulum mevcut `backend/.env` ve `backend/windows-listener.json` dosyalarını korur. Şema geçişi gerekiyorsa önce mevcut veritabanının doğrulanmış çevrimiçi kopyasını `backend/.staff-runtime/backups/` altında oluşturur. Yükseltme veritabanı dosyasını değiştirmek yerine mevcut şemaya geçiş uygular. İlk kurulumda belirtilen port, dinleme adresi ve TLS dosya yolları daha sonra yalnız `backend/windows-listener.json` dosyası düzenlenerek değiştirilir.

`backend/.env`, SQLite dosyası, yedekler ve TLS özel anahtarının NTFS erişimini yetkili Windows hesabıyla sınırlandırın. Anahtar ve cihaz kimliğini Pi operatörüne güvenli kanaldan iletin. `DATABASE_PATH` belirlenirse merkezi veritabanı konumu değişir. Varsayılan yol `backend/data/library.db`.

## Günlük komutlar

```powershell
.\scripts\windows\staff.ps1 Start
.\scripts\windows\staff.ps1 Status
.\scripts\windows\staff.ps1 Check
.\scripts\windows\staff.ps1 Restart
.\scripts\windows\staff.ps1 Stop
.\scripts\windows\staff.ps1 Panel
```

`Panel` gerektiğinde yerel uygulamayı başlatır ve varsayılan tarayıcıyı açar. `Check` dinleyici ayarını, TLS anahtar çiftini ve şemayı kontrol eder. Güvenli varsayılan panel adresi `https://127.0.0.1:8000/`. Görevli paneli ve API istekleri doğrudan loopback bağlantısı gerektirir. Başlatma ve kapatma ayrıntıları `backend/.staff-runtime/staff.log` dosyasına yazılır. Stop yalnız bu kurulumun denetlediği sürece kontrollü kapanma ister.

## İsteğe bağlı özel ağ güvenlik duvarı

Aşağıdaki komutu yalnız Pi için ağ erişimi onaylandıysa yükseltilmiş PowerShell penceresinde çalıştırın. Örnekteki IP'yi Pi'nin gerçek adresiyle değiştirin.

```powershell
.\scripts\windows\staff.ps1 Firewall -GateAddress 192.168.1.50 -ConfirmFirewall
```

Kural yalnız `Private` ağ profilinde tek Pi IPv4 adresinden, yapılandırılmış HTTPS portuna ve ilgili Python programına gelen TCP trafiğini açar. Farklı bir Pi adresine geçmeden önce önceki kurala ihtiyacınız olup olmadığını gözden geçirin. Komut var olan kuralları otomatik olarak değiştirmez. [Windows Firewall kural seçenekleri](https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallrule)

## İzole geliştirme ve hesap yönetimi

Yeni ve ayrı bir deneme kurulumunda `Install -Development` ile loopback HTTP seçilebilir. Bu profil test verileri içindir. Çalışan bir kurulumun profili kurulum tekrarıyla değiştirilmez.

Parolayı sıfırlamak veya bir hesabı devre dışı bırakmak için aşağıdaki yönetim komutuna `--reset-password`, `--disable` veya `--enable` verin. Parola sıfırlama ve devre dışı bırakma mevcut oturumları iptal eder.

```powershell
.\.venv-backend\Scripts\python.exe -m backend.scripts.create_staff gorevli --reset-password
```
