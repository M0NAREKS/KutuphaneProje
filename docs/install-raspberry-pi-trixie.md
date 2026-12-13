# Raspberry Pi OS 13.8 (Debian trixie) kurulumu

Hedef: Raspberry Pi 4, Raspberry Pi OS (Debian 13 "trixie", sistem Python 3.13), Windows görevli bilgisayarı ve RFgate RGM6001. Kurulum varsayılan olarak **MOCK okuyucu ve MOCK GPIO** ile gelir. Fiziksel RGM6001 ve GPIO uyumluluğu henüz doğrulanmamıştır; bu belge yalnız yazılım kurulumunu ve teşhis adımlarını verir. Daha ayrıntılı seçenekler için [install-raspberry-pi.md](install-raspberry-pi.md).

Kurucu sistem pip'ine dokunmaz (PEP 668); `--break-system-packages` kullanılmaz. Uygulama `/opt/smartlibrary-gate/releases/*/venv` altındaki sanal ortamda çalışır. Donanım kipinde GPIO Zero ve lgpio apt paketlerinden (`python3-gpiozero`, `python3-lgpio`) gelir ve sanal ortam `--system-site-packages` ile oluşturulur.

## 1. Paketi edinme

**GitHub'dan (Pi internete bağlıysa):**

```bash
sudo apt update && sudo apt install -y git
git clone --branch development/v0.4.1 --depth 1 https://github.com/M0NAREKS/KutuphaneProje.git
cd KutuphaneProje
```

**ZIP ile (Windows'tan aktarım):** `SmartLibrary-Pi-v0.4.1.zip` ve `SHA256SUMS.txt` dosyalarını USB bellek veya `scp` ile Pi'ye kopyalayın.

```bash
sha256sum -c --ignore-missing SHA256SUMS.txt
sudo apt install -y unzip
unzip SmartLibrary-Pi-v0.4.1.zip && cd SmartLibrary-Pi-v0.4.1
```

ZIP kurulumunda Git gerekmez. Kurulum sırasında apt ve PyPI'a erişim yine gerekir (`httpx`, `python-dotenv`, `pyserial` indirilir). Tam çevrimdışı kurulum için yerel paket deposu bu sürümde yoktur.

## 2. Ön kontrol (değişiklik yapmaz)

```bash
bash scripts/pi/install.sh --check
```

İşletim sistemi, mimari, Python sürümü ve eksik apt paketleri raporlanır. `Not an ARM machine` uyarısı x86 simülasyonu olduğunu gösterir; donanım doğrulaması sayılmaz. Python 3.11 veya üzeri gerekir (Debian 12 ve 13 desteklenir).

## 3. Kurulum (MOCK)

```bash
sudo bash scripts/pi/install.sh
sudoedit /etc/smartlibrary-gate/gate.env
sudo bash scripts/pi/install.sh --activate
```

`gate.env` içinde en az `DEVICE_ID`, `DEVICE_API_KEY` (Windows'ta üretilen 64 haneli anahtar, özel kanaldan iletilir), `API_BASE_URL` (örn. `https://192.168.1.100:8000`) ve özel CA için `TLS_CA_FILE` ayarlanır. Kurulum tekrar çalıştırılırsa ayarlar, anahtar ve olay kuyruğu korunur; yalnız yeni uygulama sürümü eklenir. Ayarı değiştirdikten sonra `--activate` ön kontrolü çalıştırır, başarısızsa etkin sürüm değişmez.

## 4. Hizmet yönetimi

```bash
sudo systemctl status smartlibrary-gate
sudo systemctl restart smartlibrary-gate
sudo systemctl stop smartlibrary-gate
sudo journalctl -u smartlibrary-gate -n 80 --no-pager
cd /opt/smartlibrary-gate/current
sudo -u smartlibrary-gate ./venv/bin/python -m gate_controller.preflight --env-file /etc/smartlibrary-gate/gate.env
sudo -u smartlibrary-gate env STATUS_PATH=/var/lib/smartlibrary-gate/status.json \
  ./venv/bin/python -m gate_controller.health --env-file /etc/smartlibrary-gate/gate.env
```

Windows panelinde "Cihazlar" ekranında heartbeat güncel ve kuyruk 0 görünmelidir.

## 5. Fiziksel RFID teşhisi (okuyucu bağlıyken)

Komutları paket kökünden, `python3` ile çalıştırın. Servisi ve ayarları değiştirmezler. Protokolü tahmin etmeyin; yalnız yakalanan ham veri adaptör için kanıt olur.

```bash
sudo apt install -y usbutils
umask 077; CAPTURE_DIR="$HOME/rgm6001-capture"; mkdir -p "$CAPTURE_DIR"
python3 -m gate_controller.usb_diagnostics discover > "$CAPTURE_DIR/before.json"
# Okuyucuyu Mini USB ile bağlayın, sonra:
python3 -m gate_controller.usb_diagnostics discover > "$CAPTURE_DIR/after.json"
diff -u "$CAPTURE_DIR/before.json" "$CAPTURE_DIR/after.json"
lsusb -t
```

Çıktıdaki `device` (örn. `1-4`), `vid:pid` ve düğümü (`/dev/hidrawN` veya `/dev/ttyUSB*`/`ttyACM*`) not edin. Ardından ortamda etiket yokken, tek etiketle (A), ikinci etiketle (B) ve çoklu etiketle ayrı kayıt alın.

```bash
USB_DEVICE=1-4; HID_NODE=/dev/hidraw1   # keşif çıktısına göre değiştirin
python3 -m gate_controller.usb_diagnostics capture --device "$USB_DEVICE" --node "$HID_NODE" \
  --seconds 15 --limit 1000 > "$CAPTURE_DIR/hid-tag-a.rfid.jsonl"
# HID okuma izni yoksa veya seri/özel USB ise pasif usbmon:
sudo modprobe usbmon
sudo /usr/bin/python3 -m gate_controller.usb_diagnostics capture-usbmon --device "$USB_DEVICE" \
  --seconds 15 --limit 1000 > "$CAPTURE_DIR/usb-tag-a.rfid.jsonl"
```

Kayıtlar Git dışında kalır. Adaptör için gereken kanıt listesi: [rgm6001-diagnostics.md](rgm6001-diagnostics.md).

## 6. Donanım kabulü

Yalnız ham kayıt belgelenen genel profile uyuyorsa (veya doğrulanmış adaptör yazıldıysa) `gate.env` içinde `READER_MODE=REAL`, `RFID_TRANSPORT`, `RFID_PARSER`, `RFID_USB_DEVICE`, `RFID_USB_VID_PID` ve (GPIO için) `OUTPUT_MODE=GPIO` ile BCM pinleri girilir. Sonra düğümlere özel erişim verilir:

```bash
ls -l /dev/gpiochip* /dev/hidraw* /dev/ttyUSB* /dev/ttyACM* 2>/dev/null
sudo bash scripts/pi/install.sh --hardware --reader-device /dev/hidraw1 --gpio-device /dev/gpiochip0 --activate
cd /opt/smartlibrary-gate/current
sudo -u smartlibrary-gate ./venv/bin/python -m gate_controller.preflight \
  --env-file /etc/smartlibrary-gate/gate.env --require-hardware
```

Aygıt yolları örnektir; kendi keşif çıktınızı kullanın. Ardından [fiziksel kabul listesi](rfid-gpio-acceptance.md) ve [hardware-acceptance.md](hardware-acceptance.md) adım adım doldurulur. Tüm maddeler geçmeden uyumluluk beyan edilmez.

## 7. Sorun giderme

| Belirti | Çözüm |
|---|---|
| `externally-managed-environment` | Sistem pip'i kullanmayın; `install.sh` sanal ortam kurar. `--break-system-packages` kullanmayın. |
| `python3-venv is missing` | `sudo apt install python3-venv` veya `install.sh` (otomatik kurar). |
| `Missing system packages` | `sudo apt update` sonra `install.sh` yeniden. Paketin apt adayı yoksa pip yedeği kullanılır. |
| `Not an ARM machine` | x86 simülasyonu; `--hardware` yalnız Raspberry Pi'de çalışır. |
| Hizmet başlamıyor | `journalctl -u smartlibrary-gate`; `preflight` komutu eksik ayarı söyler. |
| Panelde cihaz çevrim dışı | `API_BASE_URL`, CA dosyası ve `DEVICE_API_KEY` (401) kontrol edilir; `curl --cacert ... /api/v1/health`. |
| `Permission denied` hidraw/ttyUSB | Düğümle `--reader-device` ayarlı yeniden kurun; aygıt numarası değiştiyse yeniden keşfedin. |
| Okuyucu görünmüyor | Güç ve veri kablosu; `lsusb -t`; `udevadm monitor --kernel --subsystem-match=usb`. |
