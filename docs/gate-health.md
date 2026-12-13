# Kapı sağlığı ve teşhis

Görevli panelindeki **Cihazlar** ekranı okuyucu, GPIO, sunucu bağlantısı, heartbeat ve kuyruk durumunu gösterir. GPIO mock modundaysa kart simülasyonu işaretler. Sağlık görünümü son heartbeat'teki gözlemi yansıtır. 30 saniye boyunca yeni bildirim alınmazsa cihaz bağlantısız görünür ve eski bileşen değerleri kaldırılır. Önceki sürümdeki gate uygulaması çevrimiçi görünmeye devam edebilir, ancak ayrıntılı sağlık bilgisi bilinmiyor olarak gösterilir.

| Durum | Anlamı |
|---|---|
| Sağlıklı | Bileşen son gözlemde çalışıyor. Simülasyonda bu, yazılım yolunun çalıştığını gösterir. |
| Kısıtlı | Örneğin geçersiz RFID paketi görüldü veya olay kuyruğunda bekleyen/başarısız kayıt var. |
| Bağlantı yok | Okuyucu veya sunucu ulaşılabilir durumda değil ya da sağlık kaydı zaman aşımına uğradı. |
| Kullanılamıyor | Örneğin GPIO başlatılamadı, heartbeat tamamlanamadı veya yerel veritabanı okunamadı. |
| Bilinmiyor | Bileşen için henüz bir gözlem yok. |

Sunucuya hiç bağlantı kurulamadığında ayrıntılı sağlık kaydı yalnız Pi'de güncellenebilir. Yerel teşhis komutu mevcut sağlık durumunu JSON olarak verir ve yalnız sağlıklı bir kayıtta 0 ile çıkar. Kullanılamayan, bağlantısız veya kısıtlı durumda 1 ile çıkar.

## Raspberry Pi systemd kurulumu

```bash
sudo systemctl status smartlibrary-gate
cd /opt/smartlibrary-gate/current
sudo -u smartlibrary-gate env STATUS_PATH=/var/lib/smartlibrary-gate/status.json \
  ./venv/bin/python -m gate_controller.health --env-file /etc/smartlibrary-gate/gate.env
sudo journalctl -u smartlibrary-gate -n 80 --no-pager
```

Doğrudan başlatılan gate için aynı komutu uygulama dizininde, aynı yorumlayıcı ve `--env-file` ile çalıştırın.

```bash
.venv-gate/bin/python -m gate_controller.health --env-file gate_controller/.env
```

Yerel sağlık dosyası her heartbeat denemesinde güncellenir. Gate kapalıysa ya da dosya yaş sınırını (varsayılan en az 30 saniye, daha uzun heartbeat aralığında aralığın iki katı) aştıysa önceki değerler gösterilmez. Sağlık dosyası olağan durum değerleri ve kuyruk adetlerini içerir. Okuyucu/GPIO bağlantı olayları mevcut dönen gate günlüklerinde `hardware=rfid` ve `hardware=gpio` alanlarıyla kaydedilir. Başarısız kuyruk kayıtları inceleme için saklanır.

- **Sunucu bağlantısı yoksa** Pi'den mevcut sağlık uç noktasını güvenilen HTTPS sertifikasıyla kontrol edin. Sunucu adı, port ve CA ayarları için [TLS kılavuzunu](site-tls.md) izleyin.
- **Okuyucu bağlantısı yoksa** USB konumunu ve VID:PID eşleşmesini [USB teşhisi](rgm6001-diagnostics.md) ile kontrol edin.
- **GPIO kullanılamıyorsa** hizmetin yalnız yapılandırılmış GPIO düğümüne eriştiğini, BCM pinlerini ve donanım bağımlılıklarını [Pi kurulumuyla](install-raspberry-pi.md) karşılaştırın.
