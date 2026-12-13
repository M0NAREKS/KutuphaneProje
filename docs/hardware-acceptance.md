# Fiziksel donanım kabul kılavuzu (v0.4.0)

v0.4.0 donanımsız çalışan son sürüm adayıdır. Mock okuyucu tam çalışır. **RGM6001 okuyucu ve GPIO uyumluluğu fiziksel test yapılana kadar doğrulanmış sayılmaz.** Bu kılavuz kabul sırasında doldurulacak kısa bir kontrol listesidir; ayrıntılar için `docs/rgm6001-diagnostics.md` ve `docs/rfid-gpio-acceptance.md` dosyalarına bakın.

## 0. Ön koşullar

- Görevli bilgisayarında v0.4.0 kurulu, HTTPS ve görevli hesabı açık, `GET /health` başarılı.
- Pi'de `scripts/pi/install.py` ile kurulum yapılmış, site CA sertifikası güvenilir, `DEVICE_API_KEY` özel kanaldan iletilmiş.
- Güç kapalıyken kablolama gözle kontrol edilmiş. Röle, buzzer veya kapı kilidi için kaynak gerilimi ve akım sınırı doğrulanmış.
- Kayıt altında tutun: Pi modeli, işletim sistemi sürümü, okuyucu seri numarası, tarih, test eden kişi.

## 1. Kurulum ve hizmet

| Adım | Beklenen | Sonuç |
|---|---|---|
| `systemctl status smartlibrary-gate` | Ayrılmış kullanıcıyla `active (running)` | |
| Pi yeniden başlatılır | Hizmet kendiliğinden kalkar | |
| Cihaz ekranı | Heartbeat güncel, kuyruk 0 | |

## 2. GPIO çıkışları

Gerçek kapıyı bağlamadan önce yalnız LED veya ölçü aleti ile deneyin.

| Adım | Beklenen | Sonuç |
|---|---|---|
| ALLOW kararı | Doğru pin etkinleşir, süre dolunca kapanır | |
| DENY/REVIEW kararı | Alarm çıkışı çalışır, yeni karar alarmı keser | |
| Hizmet durdurulur (SIGTERM) | Tüm çıkışlar güvenli (kapalı) duruma döner | |
| Güç kesilip verilir | Çıkışlar açılışta kapalıdır | |

## 3. RGM6001 okuyucu

1. `docs/rgm6001-diagnostics.md` adımlarıyla USB arayüzünü keşfedin, ham veriyi yakalayın.
2. Yakalanan gerçek veri olmadan okuyucu adaptörünü yazmayın veya etkinleştirmeyin.
3. Adaptör yazıldıktan sonra: bilinen EPC'li etiket okunur, EPC normalleştirilir, aynı etiket tekrarında filtrelenir, çoklu etiket tek okuma grubunda toplanır.
4. Okuyucu USB'den çıkarılıp takılır: servis kendiliğinden toparlanır, çökme olmaz.
5. Okuma menzili ve kapı geçişi için gerçek kitap etiketleriyle en az 20 geçiş denenir. Kaçan ve yanlış okuma sayısı kaydedilir.

## 4. Uçtan uca senaryolar

| Senaryo | Beklenen karar |
|---|---|
| Ödünçte olmayan kitap | DENY |
| Ödünç verilmiş kitap | ALLOW |
| Tanımsız etiket | REVIEW |
| Karışık çoklu etiket | Öncelik `DENY > REVIEW > ALLOW` |

## 5. Arıza ve kurtarma

| Adım | Beklenen | Sonuç |
|---|---|---|
| Pi ağ kablosu çekilir, birkaç geçiş yapılır | Kapı eski kararla onay vermez (`ERROR`, `API_UNAVAILABLE`); olaylar yerel kuyrukta birikir | |
| Ağ geri takılır | Kuyruk boşalır, kayıp ve çift olay yok | |
| Sunucu durdurulup başlatılır | Heartbeat toparlanır | |
| Okuyucu sökülür | Cihaz ekranında donanım sorunu görünür | |

## 6. Kabul ve kayıt

Her satır geçti/kaldı olarak işaretlenir. Kalan her madde için kullanılan etiket, günlük çıktısı ve fotoğraf/ölçüm kaydı saklanır. Tüm bölümler geçmeden donanım uyumluluğu beyan edilmez; kaldığı noktada kalan engeller `docs/testing.md` içine yazılır.
