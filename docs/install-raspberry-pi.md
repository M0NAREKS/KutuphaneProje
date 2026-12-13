# Raspberry Pi 4 kapı denetleyicisi kurulumu

Raspberry Pi OS üzerinde Python 3.11 veya 3.12 ve `venv` modülü gerekir. Gerekirse sistem paket yöneticisinden `python3-venv` kurun. `gate_controller/` klasörünü bir üst dizine kopyalayın ve komutları o dizinden çalıştırın.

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

## v0.2.0 donanım seçenekleri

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
