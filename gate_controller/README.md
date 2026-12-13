# Kapı denetleyicisi

Raspberry Pi için bağımsız Python uygulaması. Görevli bilgisayarına REST API ile bağlanır, tarama kararlarını simüle eder ve olayları yerel SQLite kuyruğunda tutar.

- [Raspberry Pi kurulumu ve başlangıç komutları](../docs/install-raspberry-pi.md)
- [Katılım, olay ve heartbeat API sözleşmesi](../docs/api-contract.md#6-kapı-cihaz-uçları)
- [Test komutları](../docs/testing.md)

`--env-file PATH` ile alternatif ayar dosyası seçilebilir. Kabuk ortamındaki ayarlar dosyadaki değerlerin önüne geçer. CLI üzerindeki `--mode` seçeneği okuyucu moduna öncelik verir.

LAN'da `API_BASE_URL=https://<sunucu-adı>:8000` ve Windows görevlisinin 64 onaltılık karakterden oluşan cihaz anahtarını kullanın. Özel CA kullanıyorsanız açık PEM kök sertifikasını Pi'ye kopyalayın ve `TLS_CA_FILE` yolunu girin. Sunucu adının veya IP adresinin sertifikadaki karşılığı doğrulanır. HTTP, Windows ve gate işlemlerinin aynı geliştirme ortamında `127.0.0.1` veya `::1` üzerinden çalışması için kullanılabilir. Gate istemcisi doğrudan bağlanır ve ortam proxy ayarlarını kullanmaz.

EPC'ler varsayılan olarak 500 ms boyunca gruplanır. Yeniden taramak için aynı EPC'yi en az 2 saniye okutmayın. Bir grupta en fazla 256 benzersiz EPC ve EPC başına en fazla 256 karakter kabul edilir. Boyutu aşan tarama grubunun tamamı ERROR ile kapanır.

Bağlantı geri geldiğinde bekleyen kayıtlar aynı olay kimlikleriyle gönderilir. Her yeniden deneme geçişi en fazla 100 kaydı ele alır. Çakışan, sunucu doğrulamasından geçemeyen veya okunamayan yerel kayıtlar kuyruk veritabanında `FAILED` olarak incelenebilir. Kuyruk dosyasını güncellemeler arasında koruyun. Yerel uygulama kayıtları 1 MiB dosyalar halinde döndürülür ve üç arşiv tutulur.

Mock okuyucu terminal girdisiyle çalışır. Bu sürümde systemd birimi yerine etkileşimli başlatma kullanılır. GPIO ve genel USB profilleri ayrı seçilir. RGM6001 uyumluluğu fiziksel kanıt bekliyor. [Donanım kurulumu](../docs/install-raspberry-pi.md#v020-donanım-seçenekleri) · [Fiziksel kabul](../docs/rfid-gpio-acceptance.md)
