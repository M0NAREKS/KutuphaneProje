# v0.3.0 dağıtım kontrol listesi

- [ ] ZIP sağlama toplamını ve sürümünü doğrulayın. Görevli uygulamasını Windows'a, gate uygulamasını Pi'ye kendi kurulum kılavuzlarına göre yerleştirin.
- [ ] Yükseltmeden önce çalışan SQLite veritabanından yedek alın ve `manage_db verify` çalıştırın. Geri yükleme provasını yeni bir dosyaya yapın.
- [ ] Windows'ta kurulum komutunu çalıştırıp görevli hesabıyla paneli açın. Kurulumu ikinci kez çalıştırıp mevcut ayarlar ve verilerin korunmasını kontrol edin.
- [ ] Site sertifikasının hem Windows loopback adresi hem Pi'nin kullandığı ağ adresi için geçerli olduğunu doğrulayın. Özel ağ güvenlik duvarı kuralını yalnız yetkiliyseniz ve Pi adresiyle sınırlı olarak ekleyin.
- [ ] Pi hizmetinin dedicated kullanıcıyla başladığını, Windows API'ye HTTPS ile bağlandığını ve cihaz heartbeat'inin göründüğünü doğrulayın. Windows'a ağdan gelen görevli API isteği 403 dönmelidir.
- [ ] Sunucuyu kontrollü durdurup yeniden başlatın. Kapı bağlantısının toparlandığını, çevrimiçi durumunun güncellendiğini ve bekleyen olay kimliklerinin tekrarlanmadan teslim edildiğini kontrol edin.
- [ ] Fiziksel kurulum zamanı geldiğinde GPIO ve RFID testlerini ayrı [donanım kabul listesiyle](rfid-gpio-acceptance.md) tamamlayın.

[Windows kurulumu](install-windows.md) · [Raspberry Pi kurulumu](install-raspberry-pi.md) · [TLS](site-tls.md) · [SQLite işlemleri](database-operations.md) · [Sorun giderme](troubleshooting.md)
