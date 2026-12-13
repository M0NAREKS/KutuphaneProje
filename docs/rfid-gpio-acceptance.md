# GPIO ve RFID donanım kabulü

v0.2.0 yazılımı sahte pinlerle, GPIO Zero MockFactory ile ve Linux sanal seri terminaliyle test edilir. Aşağıdaki fiziksel kabul adımları beklemededir. [Raspberry Pi kurulumu](install-raspberry-pi.md) · [RGM6001 USB teşhisi](rgm6001-diagnostics.md)

## Önce hazırlık

- [ ] Pi 4 üzerinde GPIO Zero ve lgpio erişimi, cihazı çalıştıracak kullanıcıyla doğrulandı.
- [ ] Güç kapalıyken saha şeması, ayrı BCM numaraları, her çıkışın aktif seviyesi ve LED/buzzer sürücü devresi doğrulandı. Fiziksel pin numaraları ile BCM numaraları ayrı kaydedildi.
- [ ] Üç çıkışın açılış, işlem başlamadan önceki süre ve işlem durduktan sonraki elektriksel durumu gözlemlendi. GPIO serbest bırakıldığında güvenli seviyeyi harici devre belirliyor.
- [ ] Okuyucu, veri kablosu, anten ve güç bağlantısı kontrol edildi. USB topolojisi, VID:PID, arayüz ve düğüm keşif çıktısına kaydedildi.

## Çıkış testi

- [ ] RFID okuyucu bağlanmadan `READER_MODE=MOCK` ve `OUTPUT_MODE=GPIO` ile güvenli test ortamında başlatıldı.
- [ ] Bilinen test verileriyle ALLOW yalnız yeşil, DENY kırmızı ve buzzer, REVIEW kısa kırmızı ve buzzer, ERROR yalnız kırmızı üretti.
- [ ] Aynı EPC arka arkaya görüldüğünde alarm tekrar tetiklenmedi. Yoğun taramada iki alarm çakışmadı. Uyarı yeşil göstergeden öncelikliydi ve bekleme süresi ayarlandığı gibi uygulandı.
- [ ] API kapalıyken ve doğrulama yanıtı bozukken yeni yeşil bildirim oluşmadı. Ağ geri geldiğinde bekleyen olaylar aynı kimlikle gönderildi.
- [ ] Aktif alarm sırasında Ctrl+C ve SIGTERM denenerek çıkışların pasif seviyeye dönmesi gözlemlendi. Bir pin/sürücü arızasında diğer çıkışlar ve hizmet davranışı kontrol edildi.

## RFID testi

- [ ] Boş ortam, bilinen iki ayrı EPC, çoklu etiket, tekrar ve bağlantı kopması için ham kayıtlar toplandı.
- [ ] EPC çıktı biçimi, seri ayarlar veya HID rapor biçimi ham kayıtla doğrulandı. Uygun genel profil seçildi veya doğrulanmış protokol için ayrı ayrıştırıcı yazıldı.
- [ ] Okuyucu çıkarılıp aynı konuma yeniden takıldı. Yarım mesajın bir sonraki bağlantıya taşınmadığı ve tam bir yeni taramanın işlendiği gözlemlendi.
- [ ] Olay geçmişi, yerel kuyruk ve pin gözlemi karşılaştırıldı. Kullanılan donanım, işletim sistemi, ayarlar ve test sonuçları kaydedildi.
