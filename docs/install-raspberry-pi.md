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
