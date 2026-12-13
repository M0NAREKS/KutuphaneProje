# Değişiklik günlüğü

## v0.4.1 (dağıtım sürümü)

- Pi kurucusuna işletim sistemi, ARM mimarisi, Python (3.11+) ve apt paketi denetimi eklendi. `--check` değişiklik yapmadan rapor verir, `--install-system-packages` eksik apt paketlerini kurar. Sistem pip'ine ve `--break-system-packages` seçeneğine hiç dokunulmaz.
- Donanım kipinde `python3-gpiozero` ve `python3-lgpio` apt paketleri `--system-site-packages` sanal ortamından kullanılır; yoksa önceki pip profili yedek olur. Varsayılan MOCK okuyucu ve MOCK GPIO olarak kaldı.
- `scripts/pi/install.sh` tek komutluk giriş sağlar. Paketleyici `--profile pi|windows|full` ile ayrı Pi ve Windows ZIP'leri üretir.
- CI'a Python 3.13 eklendi (backend Ubuntu/Windows, gate). Türkçe Raspberry Pi OS 13.8 (trixie) kurulum kılavuzu eklendi.
- Gerçek Debian trixie, ARM ve RGM6001/GPIO doğrulaması yapılmadı; x86 simülasyonu ve fiziksel ARM doğrulaması ayrı tutulur.

## v0.4.0 (donanımsız son sürüm adayı)

- Yerel Windows (PowerShell dağıtımı dahil 401 geçti, 1 POSIX testi atlandı) ve Chromium (18 test) doğrulaması tamamlandı. Yedek doğrulama, yeni dosyaya geri yükleme ve üzerine yazmayı reddetme gerçek CLI ile denendi.
- Kimlik doğrulama, TLS, SQL ve gizli bilgi kullanımı taranarak gözden geçirildi; kod düzeltmesi gerektiren bulgu çıkmadı.
- Türkçe fiziksel donanım kabul kılavuzu eklendi (`docs/hardware-acceptance.md`). RGM6001 ve GPIO uyumluluğu fiziksel test olmadan doğrulanmış sayılmaz.

## v0.3.0 (sürüm adayı)

- Windows ve Raspberry Pi için tekrar çalıştırılabilir kurulum ve yükseltme komutları eklendi.
- Pi hizmeti systemd altında ayrılmış kullanıcıyla çalışır. Cihaz ve olay kuyruğu sağlığı yerel teşhis çıktısına ve görevli paneline eklendi.
- Site sertifikası üretme ve doğrulama, çevrimiçi yedek doğrulama ve açık onaylı geri yükleme akışları eklendi.
- Dağıtım kontrol listesi, sorun giderme kılavuzu ve temiz kurulum ZIP'i iş akışı eklendi.

## v0.2.0 (geliştirme)

- Yapılandırılabilir GPIO Zero çıkışı, kesilebilir alarm zamanlaması ve bağlantı toparlamalı genel seri/HID okuma katmanı eklendi. Sahte donanım testleri ve fiziksel kabul listesi hazırlandı.

- Raspberry Pi OS için USB arayüz keşfi, seçili HID ve usbmon ham veri yakalama araçları ve RGM6001 teşhis kılavuzu eklendi. Gerçek okuyucu adaptörü USB protokolü ve donanım kanıtı bekliyor.

## v0.1.1 (sürüm adayı)

- Görevli hesapları, Argon2id parola özetleri, iptal edilebilir oturumlar, CSRF ve oturum açma sınırı eklendi. Görevli arayüzü loopback sınırını korur.
- LAN'da cihaz anahtarı ve sertifikası doğrulanan doğrudan HTTPS bağlantısı kullanılır. Yerel geliştirme profili loopback HTTP'yi destekler.
- Merkezi SQLite için sürümlü geçiş, çevrimiçi yedek, doğrulanmış geri yükleme ve geçici kilitlerde yeniden denenebilir HTTP 503 davranışı eklendi. Kapı, çoklu etiketi tek SQL sorgusunda değerlendirir.
- Kapı kuyruğu yeniden denemeleri sınırlar ve geçersiz kayıtları ayırır. Geçerli teslim onayı gelene kadar olay korunur. SIGTERM/SIGINT kapanışı ve log döndürme eklendi.
- Sekiz görevli ekranında klavye gezinmesi, dar ekranlar, hata kurtarma ve çift gönderim koruması iyileştirildi. Chromium kapsamına gerçek HTTPS giriş ve çıkış akışları eklendi.

## v0.1.0 (sürüm adayı)

- Backend, web paneli ve kapı denetleyicisi Git geçmişleriyle entegrasyon dalında bir araya getirildi. Windows ve Raspberry Pi için bağımsız kurulumlar belgelendi.
- Görevli paneli varsayılan olarak aynı origin'deki REST API'ye bağlanır. Tarayıcı simülasyonu açık bir seçimle başlatılır.
- Kapı denetleyicisinde etiket filtresi okuma döngüsüne bağlandı. Cihaz ayarları, hata nedenleri, heartbeat, yerel olay kuyruğu ve kapatma davranışı sunucu sözleşmesiyle uyumlu hale getirildi.
- Gerçek API üzerinde sekiz ekranı kapsayan Playwright testleri ve ayrı staff/gate süreçleriyle ağ kesintisi, kurtarma ve kalıcılık sınamaları eklendi.
- Bağımsız çalışma bağımlılıkları ve GitHub Actions doğrulaması eklendi. Fiziksel RFID, GPIO ve mekanik kapı entegrasyonu sonraki aşamaya ayrıldı.
