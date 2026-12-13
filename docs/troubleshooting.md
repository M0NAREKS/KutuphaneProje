# İşletim sorunlarını giderme

| Belirti | İnceleme |
|---|---|
| Windows paneli açılmıyor | Windows yönetim aracında `Status` ve `Check` çalıştırın. TLS dosyalarına görevli hesabının erişimini, portun dolu olup olmadığını ve SQLite şemasını kontrol edin. |
| Sertifika adı uyuşmuyor | `site_tls.py verify` ile SAN ve zinciri denetleyin. `API_BASE_URL` adresi sertifikadaki IP veya DNS adıyla eşleşmelidir. |
| Pi cihaz anahtarı reddediliyor | Windows ve Pi ayarlarında aynı cihaz kimliğinin kayıtlı olduğunu doğrulayın. Anahtarı loga veya terminal çıktısına eklemeden iki tarafın ayarını kontrol edin. |
| Pi hizmeti başlatılamıyor | `systemctl status smartlibrary-gate` ve `journalctl -u smartlibrary-gate -n 50` ile ilk doğrulama hatasını bulun. [Pi kurulum kılavuzu](install-raspberry-pi.md) |
| Kuyruk büyüyor | Gate sağlık çıktısı ve Windows cihaz ekranından backend bağlantısını, son heartbeat'i ve başarısız olay sayısını kontrol edin. Yeniden gönderim için aynı kuyruk dosyasını koruyun. [Sağlık komutları](gate-health.md) |
| Okuyucu görünmüyor | Raspberry Pi üzerinde `python3 -m gate_controller.usb_diagnostics discover` ile VID:PID, arayüz ve düğümü karşılaştırın. [RGM6001 teşhisi](rgm6001-diagnostics.md) |
| Şema sürümü eski veya yedek geçersiz | Önce `manage_db verify` ile kullanacağınız kopyayı kontrol edin. [SQLite işlemleri](database-operations.md) |
