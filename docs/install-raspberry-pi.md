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
| `DEVICE_API_KEY` | Windows görevlisi tarafından sağlanan cihaz anahtarı |
| `API_BASE_URL` | Windows bilgisayarının LAN adresi, örneğin `http://192.168.1.100:8000` |
| `READER_MODE` | `MOCK` |
| `EVENT_QUEUE_PATH`, `LOG_PATH` | İsteğe bağlı kalıcı ve yazılabilir konumlar. Göreli yollar `gate_controller/` altındadır. |

```bash
.venv-gate/bin/python -m gate_controller.main --mode mock
```

Her satırda bir EPC veya virgülle ayrılmış EPC listesi girin. Örnek verilerle `E20000000000000000000001` ALLOW, `E20000000000000000000002` DENY ve `00FF` REVIEW üretir. Çıktılar terminalde simüle edilir. Ctrl+D veya Ctrl+C ile kapatın.

Eski dal yerleşiminden geçiyorsanız, eski denetleyiciyi durdurun ve `EVENT_QUEUE_PATH` değerini mevcut `events.db` dosyasının mutlak yoluna ayarlayın. Böylece bekleyen olaylar yeni kurulumda da gönderilebilir.

HTTP erişimini Pi üzerinde `curl --fail http://192.168.1.100:8000/api/v1/health` ile doğrulayın. Görevli ekranında cihazın çevrimiçi göründüğünü kontrol edin. Bağlantı kesildiğinde yeni taramalar ERROR üretir. Yerel kuyruğun yazılabilir ve kalıcı kaldığı kurulumlarda bekleyen olaylar süreç yeniden başladığında da korunur. Bağlantı kurulunca olaylar kendi kimlikleriyle tekrar gönderilir.
