# Site TLS kurulumu

Kurumunuzun CA'sı varsa sunucu sertifikasını onunla imzalatın. Küçük bir özel ağ için ayrı bir site CA'sı oluşturmak da mümkündür. Aşağıdaki komutları OpenSSL 3 bulunan, anahtar saklamaya uygun Linux veya WSL ortamında ve depo ya da kurulum paketi kökünde çalıştırın. Örnek adresleri sahadaki adreslerle değiştirin. Sunucu sertifikası, Windows paneli için `127.0.0.1` ve Pi'nin bağlanacağı gerçek IP veya DNS adını SAN alanında içermelidir.

```bash
umask 077
work="$(mktemp -d)"
python3 scripts/deployment/site_tls.py create-ca "$work/site-ca"
python3 scripts/deployment/site_tls.py issue "$work/site-ca" "$work/staff-server" --host 192.168.1.100
python3 scripts/deployment/site_tls.py verify "$work/site-ca/ca.pem" \
  "$work/staff-server/server.pem" "$work/staff-server/server.key" \
  --host 127.0.0.1 --host 192.168.1.100
```

CA özel anahtarını şifreli ve çevrimdışı saklayın. Windows'a sunucu sertifikası ve özel anahtarı, Windows tarayıcısına ve Pi'ye yalnız doğrulanmış açık CA sertifikası verilir. Sunucu özel anahtarını Windows'ta görevli hesabıyla sınırlı yerel bir dizinde tutun. Kurum sertifikasında Windows'a sunucu ve ara sertifikalardan oluşan PEM zincirini verin.

Windows'ta görevli hesabının Current User güven deposuna site CA'sı eklenecekse dosya parmak izini güvenli kaynaktan doğrulayıp komutu o hesapla çalıştırın. Windows'un güncel sürümünde PEM X.509 sertifikası gerekirse önce DER .cer biçimine çevrilebilir.

```bash
openssl x509 -in "$work/site-ca/ca.pem" -outform DER -out "$work/site-ca/ca.cer"
```

```powershell
Import-Certificate -FilePath 'C:\SmartLibrarySecrets\ca.cer' -CertStoreLocation Cert:\CurrentUser\Root
```

Pi ayarlarında `API_BASE_URL=https://192.168.1.100:8000` ve `TLS_CA_FILE=/uygun/yol/ca.pem` kullanın. Bağlantıyı Pi'den sınayın.

```bash
curl --fail --cacert /uygun/yol/ca.pem https://192.168.1.100:8000/api/v1/health
```

Araç mevcut CA ve sunucu dizinlerinin üzerine yazmaz. Yenileme için aynı CA ile yeni bir çıktı dizinine sertifika üretip doğrulayın. Windows hizmetini durdurup doğrulanan sertifika ve anahtarı yapılandırılmış konuma taşıyın; ardından başlatıp Pi üzerinden yeniden sınayın. Windows hizmetini yalnız özel ağa ve gereken Pi adresine açık olacak şekilde yapılandırın. [Windows kurulumu](install-windows.md) · [Raspberry Pi kurulumu](install-raspberry-pi.md) · [Microsoft sertifika deposu belgesi](https://learn.microsoft.com/en-us/powershell/module/pki/import-certificate) · [OpenSSL doğrulama belgesi](https://docs.openssl.org/master/man1/openssl-verification-options/)
