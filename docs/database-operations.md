# SQLite yedekleme, geçiş ve geri yükleme

Komutları görevli uygulamasının sanal ortamıyla ve depo kökünden çalıştırın. Windows'ta aşağıdaki `python` komutunu `.\.venv-backend\Scripts\python.exe` ile çalıştırabilirsiniz. Yedekler katalog, üyeler, ödünçler, kapı olayları ve tuzlu parola özetlerini içerir. Dosyaları yetkili görevli hesabıyla sınırlı ve uygun şekilde şifrelenmiş bir konumda saklayın.

## Çevrimiçi yedek

```text
python -m backend.scripts.manage_db backup PATH/TO/library-backup.sqlite3
```

Kaynak, `backend/.env` dosyasındaki `DATABASE_PATH` veya varsayılan merkezi veritabanıdır. SQLite'ın çevrimiçi yedek mekanizması tutarlı bir kopya oluşturur. Bütünlük ve yabancı anahtar kontrollerinden geçen dosya yeni bir hedefe yerleştirilir. Hedef dizin yerel ve hard link destekleyen bir dosya sisteminde olmalıdır. Aynı isimle mevcut dosyanın üzerine yazılmaz.

## Sürüm yükseltme

1. Merkezi veritabanının yedeğini alın.
2. Görevli uygulamasını durdurun.
3. `python -m backend.scripts.init_db --register-device` komutunu çalıştırın. Geçişler `PRAGMA user_version` üzerinden sıralanır. v0.3.0 şema sürümü 3, cihaz sağlık kayıtlarını ekler.
4. [Görevli hesabını oluşturun ve TLS ile başlatın](install-windows.md).

Sunucu geçerli şema olmadan başlamaz. Geçiş ve cihaz kaydı aynı SQLite işlemi içinde uygulanır. Geri dönüş için sakladığınız önceki yedeği ve önceki sürümün çalışma dizinini kullanın.

## Yedek doğrulama

```text
python -m backend.scripts.manage_db verify PATH/TO/library-backup.sqlite3
```

Komut kopyayı salt okunur açar. Sürüm, gerekli tablolar, SQLite bütünlüğü ve yabancı anahtarlar denetlenir.

## Geri yükleme

```text
python -m backend.scripts.manage_db restore PATH/TO/library-backup.sqlite3 PATH/TO/library-restored.sqlite3
```

Komut yeni hedef yolunu gösterir ve etkileşimli olarak `RESTORE` onayı ister. Otomasyonda hedefi açıkça belirleyip `--yes` kullanın. Geri yükleme önce kaynak yedeği doğrular. Gerekirse kopyayı geçerli şemaya yükseltir, oturumları iptal eder ve cihazların heartbeat durumunu temizler. Kaynak yedek ile çalışan veritabanı korunur. Görevli uygulamasını durdurun, `DATABASE_PATH` değerini doğrulanmış yeni dosyaya yönlendirin ve uygulamayı başlatın. Kullanıcılar tekrar giriş yapar, Pi yeni heartbeat ile çevrimiçi olur.

Pi'nin `EVENT_QUEUE_PATH` dosyası ayrıdır. Kuyruğun yedeğini almak için gate işlemini durdurduktan sonra dosyayı güvenli bir dizine kopyalayın. Yedeklemeden sonra oluşan merkezi kayıtlar eski bir yedek geri yüklenirken doğal olarak eksik kalır. Pi yalnız henüz teslim edilmeyen kendi olaylarını yeniden gönderebilir.
