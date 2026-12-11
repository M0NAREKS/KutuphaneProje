# Değişiklik günlüğü

## v0.1.0 (sürüm adayı)

- Backend, web paneli ve kapı denetleyicisi Git geçmişleriyle entegrasyon dalında bir araya getirildi. Windows ve Raspberry Pi için bağımsız kurulumlar belgelendi.
- Görevli paneli varsayılan olarak aynı origin'deki REST API'ye bağlanır. Tarayıcı simülasyonu açık bir seçimle başlatılır.
- Kapı denetleyicisinde etiket filtresi okuma döngüsüne bağlandı. Cihaz ayarları, hata nedenleri, heartbeat, yerel olay kuyruğu ve kapatma davranışı sunucu sözleşmesiyle uyumlu hale getirildi.
- Gerçek API üzerinde sekiz ekranı kapsayan Playwright testleri ve ayrı staff/gate süreçleriyle ağ kesintisi, kurtarma ve kalıcılık sınamaları eklendi.
- Bağımsız çalışma bağımlılıkları ve GitHub Actions doğrulaması eklendi. Fiziksel RFID, GPIO ve mekanik kapı entegrasyonu sonraki aşamaya ayrıldı.
