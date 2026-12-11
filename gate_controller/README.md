# Kapı denetleyicisi

Raspberry Pi için bağımsız Python uygulaması. Görevli bilgisayarına REST API ile bağlanır, tarama kararlarını simüle eder ve olayları yerel SQLite kuyruğunda tutar.

- [Raspberry Pi kurulumu ve başlangıç komutları](../docs/install-raspberry-pi.md)
- [Katılım, olay ve heartbeat API sözleşmesi](../docs/api-contract.md#6-kapı-cihaz-uçları)
- [Test komutları](../docs/testing.md)

`--env-file PATH` ile alternatif ayar dosyası seçilebilir. Kabuk ortamındaki ayarlar dosyadaki değerlerin önüne geçer. CLI üzerindeki `--mode` seçeneği okuyucu moduna öncelik verir.

EPC'ler varsayılan olarak 500 ms boyunca gruplanır. Yeniden taramak için aynı EPC'yi en az 2 saniye okutmayın. Bağlantı geri geldiğinde bekleyen kayıtlar aynı olay kimlikleriyle gönderilir. Başarısız schema veya çakışma yanıtları, kuyruk veritabanında `FAILED` olarak incelenebilir. Kuyruk dosyasını güncellemeler arasında koruyun.

Mock okuyucu terminal girdisiyle çalışır. Bu sürümde systemd birimi yerine etkileşimli başlatma kullanılır. Gerçek donanım bağdaştırıcıları sonraki aşamaya aittir.
