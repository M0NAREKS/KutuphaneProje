# RGM6001 USB teşhisi

Raspberry Pi 4 ve Raspberry Pi OS üzerinde depo kökünden çalıştırın. Teşhis komutları Python 3.11+ standart kütüphanesini kullanır. Backend veya gate servisi gerektirmez.

[Resmi RGM6001 veri sayfası](https://static.ticimax.cloud/54431/uploads/dosyalar/rgm6001.pdf) RS232 ve USB arayüzlerini, opsiyonel RJ45'i ve birden fazla çalışma modunu listeler. USB VID:PID, USB sınıfı, seri hat ayarları ve EPC mesaj biçimi için ayrıntı vermez. EPC Gen2 desteği okuyucunun etiketle olan iletişimini tanımlar. USB mesaj biçimi ayrıca doğrulanmalıdır.

## 1. Bağlantı ve keşif

1. Okuyucunun enerjisi kesikken AN6060 anteni uygun RF bağlantısı ve kablosuyla takın. Okuyucuyu kendi etiketi ve üretici kurulumuna uygun güç kaynağıyla besleyin.
2. Takılı USB aygıtlarının listesini alın. Okuyucuyu Mini USB Type-B veri kablosuyla Pi'ye bağlayıp listeyi tekrar alın.
3. Yeni aygıtın `device` adı, `vid`, `pid`, `bus`, `address`, arayüz sınıfı, sürücü, endpoint ve `nodes` alanlarını karşılaştırın.

```bash
umask 077
CAPTURE_DIR="$HOME/rgm6001-capture"
mkdir -p "$CAPTURE_DIR"
python3 -m gate_controller.usb_diagnostics discover > "$CAPTURE_DIR/before.json"
# Okuyucuyu USB'ye bağlayın.
python3 -m gate_controller.usb_diagnostics discover > "$CAPTURE_DIR/after.json"
diff -u "$CAPTURE_DIR/before.json" "$CAPTURE_DIR/after.json"
```

USB'yi yeniden bağladıktan sonra `after.json` dosyasını yeniden alın. `ttyUSB*` veya `ttyACM*` seri arayüzü, `hidraw*` HID'i gösterir. Aynı aygıtta birkaç arayüz olabilir. `ff` üreticiye özgü USB sınıfıdır ve bir `ttyUSB*` düğümüyle de görülebilir. Sürücü ve düğüm bilgisine birlikte bakın. Listeye aygıt eklenmiyorsa güç, veri kablosu ve USB bağlantısını kontrol edin. Gerekirse aşağıdaki komutlarla bağlantı olayını ve sürücü ağacını inceleyin. `lsusb`, `usbutils` paketinin parçasıdır.

```bash
udevadm monitor --kernel --subsystem-match=usb
lsusb -t
```

## 2. Ham veri yakalama

Örneklerdeki aygıt adını ve düğümü kendi keşif çıktınızdan alın. Önce ortamda etiket yokken, sonra yalnız bir deneme etiketiyle, ardından farklı bir etiketle ayrı kayıtlar alın. Aynı etiketi anten alanında tutup çıkarın ve yeniden okutun. Alana birden fazla etiket girdiğinde gözlemi ayrıca kaydedin.

### HID

```bash
USB_DEVICE=1-4
HID_NODE=/dev/hidraw1
python3 -m gate_controller.usb_diagnostics capture --device "$USB_DEVICE" --node "$HID_NODE" \
  --seconds 15 --limit 1000 > "$CAPTURE_DIR/hid-tag-a.rfid.jsonl"
```

Araç yalnız seçilen USB aygıtına ait `hidraw` düğümünü açar ve gelen raporları olduğu gibi hex biçiminde kaydeder. Okuma izni gerekirse Pi yöneticisiyle yalnız ilgili aygıta erişim verin.

HID rapor tanımlayıcısını Linux sysfs'ten alın.

```bash
HID_PARENT=$(readlink -f "/sys/class/hidraw/${HID_NODE##*/}/device")
od -An -tx1 -v "$HID_PARENT/report_descriptor" > "$CAPTURE_DIR/hid-descriptor.hex"
```

### Seri, üreticiye özgü USB veya alternatif pasif kayıt

USB monitörü, işletim sistemindeki mevcut USB trafiğini gözlemler. Seri düğüm açılmadığı için araç DTR/RTS hatlarını ve termios ayarlarını değiştirmez. Veri için kernel sürücüsünün veya mevcut, doğrulanmış okuyucu yazılımının USB okumaları yapması gerekir. Cihaz yanıt veya tetikleme modundaysa boş kayıt mümkün. Bu durumda çalıştığı bilinen kurulum ve üreticinin salt okuma protokolü gerekir.

```bash
sudo modprobe usbmon
sudo ls /sys/kernel/debug/usb/usbmon
USB_DEVICE=1-4
sudo /usr/bin/python3 -m gate_controller.usb_diagnostics capture-usbmon --device "$USB_DEVICE" \
  --seconds 15 --limit 1000 > "$CAPTURE_DIR/usb-tag-a.rfid.jsonl"
```

Pi imajında debugfs henüz bağlı değilse yönetici `sudo mount -t debugfs none /sys/kernel/debug` komutuyla bağlayabilir. Araç, yalnız seçilen bus ve aygıt adresine ait başarılı Bulk, Interrupt ve Control IN veri kayıtlarını çıktı dosyasına yazar. Usbmon metin arayüzü veriyi kısaltabilir. `truncated: true` eksik veri anlamına gelir. Tam kayıt gerekirse mevcut, doğrulanmış kurulumdan seçili aygıta ait tam paket yakalaması veya üreticinin ham mesaj günlüğü gerekir. [Linux usbmon belgesi](https://docs.kernel.org/usb/usbmon.html) · [Linux hidraw belgesi](https://docs.kernel.org/hid/hidraw.html)

JSONL kayıtlarında `start` aygıt ve kaynak bilgilerini, `data` ham hex verisini ve host monotonik zamanını, `end` durma nedenini içerir. Zaman damgası okuyucu saati değildir. Yakalama aynı veriyi tekrarlayan veya parçalara bölünen okumaları korur. Araç aygıt ayrıldığında `disconnected` ile çıkar. Yeniden takınca keşfi tekrarlayıp yeni dosyaya yakalama başlatın. Kayıtları Git dışında tutun ve yalnız deneme etiketlerini kullanın.

Seri aygıtın udev özelliklerini, portu açmadan toplamak için keşif çıktısındaki düğümle `udevadm info --query=property --name=/dev/ttyUSB0` çalıştırın. Bu çıktı seri hat ayarlarını göstermez.

## 3. Adaptör için gerekli kanıt

- `after.json` ve hangi modelin/hangi USB portunun kullanıldığı.
- Etiketsiz kayıt, bilinen iki ayrı EPC için kayıt, tekrarlı ve çoklu okuma kayıtları. Her kayıtla hangi etiketin ne zaman gösterildiğini yazın.
- USB seri çıkıyorsa çalıştığı doğrulanmış seri ayarları (baud, veri biti, parite, stop biti, akış kontrolü). HID çıkıyorsa ilgili HID rapor tanımlayıcısı veya üretici rapor belgesi. Özel USB çıkıyorsa gelen endpoint, tam veri ve üreticinin okuma çerçevesi.
- Okuyucu kendiliğinden veri vermiyorsa üreticinin belgelenmiş salt okuma işlemi veya mevcut çalışan istemciden doğrulanmış kayıt.

Kanıt geldiğinde taşıma ve çerçeve ayrıştırma kodu `BaseReader` arayüzüne bağlanabilir. Adaptör, doğrulanmış EPC'leri mevcut filtre ve karar döngüsüne verir. Pi üzerinde yeniden bağlanma, aynı EPC'nin bastırılması ve yerel olay kuyruğunun toparlanması ardından birlikte sınanır. MOCK varsayılandır. Genel REAL profilleri yalnız yakalama verisi [belgelenen biçime](install-raspberry-pi.md#rfid-giriş-ayarları) uyduğunda seçilir.
