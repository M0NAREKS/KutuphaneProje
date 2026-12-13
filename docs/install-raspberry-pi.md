# Raspberry Pi 4 kapı denetleyicisi kurulumu

Bu belge ayrıntı kılavuzudur. Hizmet kurulumu için önce [trixie kılavuzuna](install-raspberry-pi-trixie.md) bakın. Aşağıdaki ilk bölüm yalnız geliştirme amaçlı elle çalıştırmadır.

Raspberry Pi OS 13.8 (trixie) için kısa kılavuz: [install-raspberry-pi-trixie.md](install-raspberry-pi-trixie.md). Raspberry Pi OS üzerinde Python 3.11, 3.12 veya 3.13 ve `venv` modülü gerekir. Gerekirse sistem paket yöneticisinden `python3-venv` kurun. `gate_controller/` klasörünü bir üst dizine kopyalayın ve komutları o dizinden çalıştırın.

```bash
python3 -m venv .venv-gate
.venv-gate/bin/python -m pip install -r gate_controller/requirements.txt
cp -n gate_controller/.env.example gate_controller/.env
chmod 600 gate_controller/.env
```

`gate_controller/.env` dosyasında aşağıdaki değerleri yapılandırın.

| Ayar | Değer |
|---|---|
| `DEVICE_ID` | Windows'ta kayıtlı kimlik, örneğin `GATE_01` |
| `DEVICE_API_KEY` | Windows görevlisi tarafından sağlanan 64 haneli onaltılık cihaz anahtarı |
| `API_BASE_URL` | Sertifikadaki LAN adı veya IP adresi, örneğin `https://192.168.1.100:8000` |
| `TLS_CA_FILE` | Özel CA kullanılıyorsa açık PEM kök sertifikasının yolu |
| `READER_MODE` | `MOCK` |
| `EVENT_QUEUE_PATH`, `LOG_PATH` | İsteğe bağlı kalıcı ve yazılabilir konumlar. Göreli yollar `gate_controller/` altındadır. |

Pi üzerinde `curl --fail --cacert /yol/ca.pem https://192.168.1.100:8000/api/v1/health` ile ağ ve sertifika erişimini doğrulayın. Genel bir CA kullanılıyorsa `--cacert` seçeneği gerekmez. Sunucu adresinin sertifikayla eşleşmesi gerekir. Windows anahtar dosyası Pi'ye aktarılmaz.

```bash
.venv-gate/bin/python -m gate_controller.main --mode mock
```

Her satırda bir EPC veya virgülle ayrılmış EPC listesi girin. Örnek verilerle `E20000000000000000000001` ALLOW, `E20000000000000000000002` DENY ve `00FF` REVIEW üretir. Mock çıktı terminalde simüle edilir. Ctrl+D, Ctrl+C veya SIGTERM ile kapatabilirsiniz. Varsayılan heartbeat aralığı 10 saniyedir; son bildirim 30 saniyeden eskiyse panel cihazı çevrim dışı gösterir.

Bağlantı kesildiğinde yeni taramalar ERROR üretir. Sıradaki olaylar süreç yeniden başlasa da yerel SQLite dosyasında kalır ve özgün olay kimlikleriyle yeniden gönderilir. Gönderilemeyen geçersiz kayıtlar `FAILED` olarak dosyada kalır. Yükseltme sırasında eski denetleyiciyi durdurup `EVENT_QUEUE_PATH` değerini mevcut kuyruk dosyasına yönlendirerek bekleyen olayları koruyabilirsiniz.

## RGM6001 USB teşhisi

USB arayüzünü belirlemek ve deneme etiketlerinin ham çıktısını toplamak için [RGM6001 teşhis kılavuzunu](rgm6001-diagnostics.md) kullanın.

## Donanım seçenekleri (GPIO ve RFID)

Varsayılanlar `READER_MODE=MOCK` ve `OUTPUT_MODE=MOCK`. Okuyucu ve çıkış ayrı seçilebilir. Bu nedenle ilk elektrik testi, gerçek RFID devreye alınmadan mock okuyucu ve GPIO çıkışıyla yapılabilir.

Gerçek arayüzler seçileceğinde Raspberry Pi OS üzerinde lgpio sistem paketini kurun ve sistem paketlerini gören ayrı bir sanal ortam oluşturun. Çalıştıran kullanıcının seçilen GPIO çipi ve USB düğümü için gerekli erişime sahip olduğunu doğrulayın.

```bash
sudo apt install python3-lgpio
python3 -m venv --system-site-packages .venv-gate-hardware
.venv-gate-hardware/bin/python -m pip install -r gate_controller/requirements-hardware.txt
.venv-gate-hardware/bin/python -c "import lgpio, gpiozero, serial"
.venv-gate-hardware/bin/python -m gate_controller.main --mode mock
```

### GPIO ayarları

| Ayar | İşlev |
|---|---|
| `OUTPUT_MODE` | `MOCK` veya `GPIO` |
| `GPIO_GREEN_PIN`, `GPIO_RED_PIN`, `GPIO_BUZZER_PIN` | Kuruluma ait üç ayrı BCM numarası |
| `GPIO_GREEN_ACTIVE_HIGH`, `GPIO_RED_ACTIVE_HIGH`, `GPIO_BUZZER_ACTIVE_HIGH` | Her çıkış için açıkça `true` veya `false` |
| `GREEN_LED_DURATION_SECONDS`, `RED_LED_DURATION_SECONDS`, `BUZZER_DURATION_SECONDS` | ALLOW yeşil süresi; DENY kırmızı ve buzzer süreleri bağımsız; ERROR için kırmızı süresi |
| `SHORT_BLINK_SECONDS` | REVIEW kısa kırmızı ve buzzer darbesi |
| `GPIO_COOLDOWN_SECONDS` | Uyarı bittiğinde yeni bildirime kadar bekleme, varsayılan 1 saniye |

GPIO işçisi pinleri pasif durumda açar ve tek seferde tek bildirim uygular. Bir uyarı yeşil bildirimi kesebilir. Etkin uyarı veya uyarı bekleme süresi içinde gelen yeni bildirimler bastırılır; backend kararları ve olay kayıtları bu sırada işlenmeye devam eder. GPIO hatasında işçi çıkışları pasifleştirmeyi dener, tutamaçları kapatır ve yeni bir karar geldiğinde yeniden bağlantı kurabilir. Kapanışta LED ve buzzer pasif duruma alınıp pinler serbest bırakılır. Açılışta ve pinler serbestken güvenli elektrik seviyesini saha devresi sağlamalıdır.

### RFID giriş ayarları

`READER_MODE=REAL` seçimi açıkça doğrulanmış bir giriş profili gerektirir. `RFID_USB_DEVICE` ve `RFID_USB_VID_PID` keşif çıktısından alınır. `RFID_USB_INTERFACE` alanına arayüz adının iki nokta üst üste sonrasındaki bölümü yazılır. Örneğin keşif adı `1-4:1.0` ise aygıt `1-4`, arayüz `1.0` olur.

| Taşıma | Ayrıştırıcı | Kabul edilen örnek biçim |
|---|---|---|
| `RFID_TRANSPORT=serial` | `RFID_PARSER=hex-lines` | LF veya CRLF ile biten her satırda tek ASCII hex EPC |
| `RFID_TRANSPORT=hid` | `RFID_PARSER=hex-report` | Her HID raporunun tamamında tek ASCII hex EPC |

Seri profil için `RFID_SERIAL_BAUD`, `RFID_SERIAL_BITS`, `RFID_SERIAL_PARITY` (N/E/O/M/S), `RFID_SERIAL_STOP_BITS` ve `RFID_SERIAL_FLOW` (none/xonxoff/rtscts/dsrdtr) zorunludur. Doğrulanmış değerleri girin. Seri port açılışında DTR ve RTS yazılım tarafından pasif istenir. Açılışta oluşabilecek sürücü geçişleri ve gerçek donanımın kontrol hattı gereksinimleri fiziksel kabulde kontrol edilmelidir.

Bu iki genel biçim RGM6001'e özgü değildir. Ham kayıt bunlardan birine uyuyorsa yapılandırılmış okuyucuyla başlatın.

```bash
.venv-gate-hardware/bin/python -m gate_controller.main --mode real
```

Okuyucu kopunca bekleyen eksik tarama ve ayrıştırıcı tamponu temizlenir. Yazılım yaklaşık iki saniyede bir yalnız yapılandırılmış USB konumu, VID:PID ve arayüzü yeniden açmayı dener. Okuyucu ve GPIO durumları `hardware=rfid` ve `hardware=gpio` alanlarıyla kayda geçer. [Fiziksel kabul listesi](rfid-gpio-acceptance.md)

## systemd hizmet kurulumu

Depo veya Raspberry Pi dağıtım paketinin kökünde çalışın. Raspberry Pi OS üzerinde Python 3.11 veya üzeri, `python3-venv` ve systemd gerekir. Kurulum sanal ortama Python paketlerini yükler. Yeni ayar dosyası yalnız ilk kurulumda oluşturulur. Sonraki kurulumlar mevcut ayarları, kuyruk veritabanını, günlükleri ve sağlık durumunu korur.

```bash
sudo bash scripts/pi/install.sh
sudoedit /etc/smartlibrary-gate/gate.env
sudo bash scripts/pi/install.sh --activate
```

İlk kurulumda hazır bir dosya kullanmak için `--config /güvenli/yol/gate.env` verin. Yoksa şablon yüklenir. Şablondaki cihaz anahtarını geçerli anahtarla değiştirip HTTPS adresini belirtin. Özel CA kullanılıyorsa yalnız açık kök sertifikasını örneğin `/etc/smartlibrary-gate/library-root-ca.pem` altına koyun ve `TLS_CA_FILE` değerini bu dosyaya yönlendirin. Hizmet hesabı sertifikayı okuyabilmelidir. TLS ve cihaz kimliği önceki sürümle aynı kuralları izler.

Hizmet uygulama sürümlerini `/opt/smartlibrary-gate/releases/` altında tutar. `current` bağlantısı tamamlanmış sürüme atomik olarak geçirilir. Olay kuyruğu `/var/lib/smartlibrary-gate/events.db`, sağlık özeti `/var/lib/smartlibrary-gate/status.json` ve günlükler `/var/log/smartlibrary-gate/` altındadır. Bu yollar systemd tarafından ayarlanır.

### Eski manuel kurulumdan geçiş

Eski kapı sürecini normal şekilde durdurun. Yeni kurulumu `--activate` kullanmadan, ilk seferinde `--config /güvenli/yol/gate.env` ile hazırlayın. Eski yapılandırmadaki `EVENT_QUEUE_PATH` dosyasını belirleyin. Aşağıdaki kopya yalnız hedef hiç oluşturulmadıysa yerleşir. Hedefte önceden bir kuyruk varsa iki dosyayı da koruyun ve ayrı ayrı değerlendirin.

```bash
OLD_QUEUE=/eski/kurulum/storage/events.db
sudo sh -c '
  set -eu
  dir=/var/lib/smartlibrary-gate
  tmp=$(mktemp "$dir/.queue-import.XXXXXX")
  trap '\''rm -f "$tmp"'\'' EXIT
  cp "$1" "$tmp"
  chmod 600 "$tmp"
  chown smartlibrary-gate:smartlibrary-gate "$tmp"
  ln "$tmp" "$dir/events.db"
' sh "$OLD_QUEUE"
sudo python3 scripts/pi/install.py --activate
```

Systemd altında MOCK okuyucu terminal beklemeden çalışır. Heartbeat ve kuyruk yeniden denemeleri devam eder. Manuel mock taraması için ayrı bir deneme ortamı kullanın. Hizmet beklenmeyen hatada beş saniye sonra yeniden başlar ve iki dakikada beş başlangıçla sınırlanır. Yerel kapatma işlemi için yirmi saniye tanınır.

```bash
sudo systemctl status smartlibrary-gate
sudo systemctl restart smartlibrary-gate
sudo systemctl stop smartlibrary-gate
sudo systemctl start smartlibrary-gate
sudo journalctl -u smartlibrary-gate -n 80 --no-pager
cd /opt/smartlibrary-gate/current
sudo -u smartlibrary-gate ./venv/bin/python \
  -m gate_controller.preflight --env-file /etc/smartlibrary-gate/gate.env
sudo -u smartlibrary-gate env STATUS_PATH=/var/lib/smartlibrary-gate/status.json \
  ./venv/bin/python -m gate_controller.health --env-file /etc/smartlibrary-gate/gate.env
```

Ön kontrol TLS yapılandırmasını doğrular ve aygıt görünürlüğünü raporlar. Backend'e bağlanmaz ve çıkış pinlerini etkinleştirmez. `--require-hardware` seçeneği seçili donanım görünmüyorsa başarısız çıkış durumu verir.

### Fiziksel aygıta yetki

MOCK kurulumu fiziksel aygıt yetkisi vermez. Fiziksel kabul sırasında seçilen profil için yukarıdaki GPIO/RFID ayarlarını hazırlayın. Gerekirse `python3-lgpio` ve `acl` sistem paketlerini kurun. Kurulum seçeneklerine keşifte doğrulanan düğümleri verin. USB okuyucu ve GPIO bağımsızdır; sadece kullandığınız seçenekleri geçin.

```bash
sudo apt install python3-lgpio acl
# READER_NODE ve GPIO_NODE değişkenlerine keşifte doğrulanan /dev yollarını yazın.
sudo python3 scripts/pi/install.py --hardware --reader-device "$READER_NODE" \
  --gpio-device "$GPIO_NODE" --activate
```

Kurucu yalnız verilen düğümler için systemd aygıt izni ve hizmet hesabına özel ACL tanımlar. Kalıcı udev kuralı USB okuyucunun doğrulanan USB portunu, VID:PID kimliğini ve düğümünü eşleştirir. GPIO Zero seçilen gpiochip'i açar. Donanım servisten sonra takılırsa ya da çekirdek başka aygıt numarası atarsa yeniden keşif yapın, gerekirse yeni düğümle kurulum komutunu tekrarlayın ve hizmeti yeniden başlatın. Cihaz erişimi kart düzeyinde fiziksel olarak doğrulanmayı bekliyor. [Fiziksel kabul listesi](rfid-gpio-acceptance.md)

Güncelleme simülasyonu veya paket kontrolü için root yetkisi gerektirmeyen `python3 scripts/pi/install.py --stage /tmp/gate-staging` komutu vardır. Bu mod Python bağımlılıklarını yükler ve dosya yerleşimini hazırlar. Kullanıcı, ACL ve çalışan systemd ayarlarını değiştirmez.
