
# SmartLibrary — Frontend ve Yönetim Paneli

## 1. Proje Hakkında

SmartLibrary, RFID tabanlı akıllı kütüphane yönetim
sisteminin görevli arayüzüdür.

Frontend, kütüphanedeki kitapların, fiziksel kitap
kopyalarının, üyelerin, ödünç ve iade işlemlerinin
yönetilmesini sağlar.

Ayrıca RFID kontrol olaylarının ve kapı cihazlarının
durumlarının takip edilmesine olanak tanır.

## 2. Kullanılan Teknolojiler

- HTML5
- CSS3
- CSS Grid
- Flexbox
- Vanilla JavaScript
- JavaScript ES Modules
- Fetch API
- JSON
- LocalStorage
- Git ve GitHub

Frontend herhangi bir JavaScript framework'ü
kullanılmadan geliştirilmiştir.

## 3. Yönetim Paneli Ekranları

| Dosya | Ekran | Görevi |
|---|---|---|
| index.html | Ana Panel | Sistem istatistikleri ve son olaylar |
| books.html | Kitaplar | Kitap ve fiziksel kopya yönetimi |
| members.html | Üyeler | Üye kayıtları ve aktif ödünçler |
| loans.html | Ödünç Alma | Kitap ödünç verme |
| returns.html | İade | Kitap iade işlemleri |
| rfid.html | RFID Eşleştirme | Fiziksel kopyalara EPC tanımlama |
| devices.html | Cihazlar | Kapı cihazlarının durum takibi |
| events.html | Geçiş Geçmişi | RFID kontrol olaylarının incelenmesi |

## 4. Klasör Yapısı

```text
frontend/
├── index.html
├── books.html
├── members.html
├── loans.html
├── returns.html
├── rfid.html
├── devices.html
├── events.html
├── css/
│   ├── main.css
│   ├── components.css
│   └── responsive.css
├── js/
│   ├── api.js
│   ├── app.js
│   ├── dashboard.js
│   ├── books.js
│   ├── members.js
│   ├── loans.js
│   ├── returns.js
│   ├── rfid.js
│   ├── devices.js
│   └── events.js
├── mock/
│   └── mock_api.js
└── README.md
```

## 5. Çalışma Modları

Frontend iki farklı çalışma modunu destekler.

### 5.1. Mock API Modu

Gerçek backend çalıştırılmadan frontend
geliştirme ve test işlemleri yapılabilir.

js/api.js dosyasında:

```javascript
export const USE_MOCK = true;
```

Örnek kitap, üye ve ödünç kayıtları kullanılır.
Yapılan kayıt değişiklikleri tarayıcının
LocalStorage alanında saklanır.

RFID olayları ve cihaz bilgileri temsilidir.
Gerçek RFID donanımından alınmaz.

### 5.2. Gerçek API Modu

FastAPI backend ile iletişim kurmak için:

```javascript
export const USE_MOCK = false;
```

API adresi:

```javascript
const API_BASE_URL = "/api/v1";
```

Frontend ve backend aynı sunucu üzerinden çalışır.

Gerçek API entegrasyonunda backend kurulum
talimatları takip edilmelidir.

Görevli API uçlarına yalnızca yerel bilgisayarın
loopback adreslerinden erişilebilir.

## 6. Frontend Kurulumu ve Çalıştırılması

Mock modunda Python HTTP sunucusu kullanılabilir.

Projenin ana klasöründe terminal açılır.

```powershell
python -m http.server 5500 --bind 127.0.0.1 --directory frontend
```

Tarayıcıdan aşağıdaki adres açılır:

http://127.0.0.1:5500/

Sunucuyu durdurmak için Ctrl+C kullanılır.

Gerçek API modunda frontend, FastAPI sunucusu
üzerinden açılır:

http://127.0.0.1:8000/

API dokümantasyonu:

http://127.0.0.1:8000/docs

## 7. API İletişimi

Tüm API istekleri js/api.js dosyasında
merkezi olarak yönetilir.

Desteklenen API işlemleri:

| Metot | Endpoint |
|---|---|
| GET | /dashboard |
| GET | /books |
| POST | /books |
| PATCH | /books/{id} |
| GET | /copies |
| POST | /copies |
| GET | /copies/by-barcode/{barcode} |
| PATCH | /copies/{id}/rfid |
| GET | /members |
| POST | /members |
| PATCH | /members/{id} |
| GET | /members/by-card/{uid} |
| GET | /loans |
| POST | /loans/borrow |
| POST | /loans/return |
| GET | /devices |
| GET | /gate/events |

Tüm endpoint'lerde /api/v1 öneki kullanılır.

API hata yönetimi HTTP durum kodlarını,
doğrulama hatalarını, bağlantı sorunlarını
ve geçersiz JSON yanıtlarını kapsar.

## 8. RFID Eşleştirme Kuralları

- Her fiziksel kitap kopyasına bir EPC atanabilir.
- EPC değerleri benzersiz olmalıdır.
- EPC değerleri metin olarak saklanır.
- Başlangıçtaki sıfırlar korunur.
- EPC büyük harfe dönüştürülür.
- Yalnızca 0-9 ve A-F karakterleri kabul edilir.
- Ödünçteki kitabın EPC değeri değiştirilemez.
- Mevcut EPC tekrar gönderilebilir.
- Nihai işlem kararı backend tarafından verilir.

Bir RFID kontrol olayı birden fazla fiziksel
kitabın etiketini içerebilir.

## 9. RFID Kontrol Kararları

| Karar | Açıklama |
|---|---|
| ALLOW | Onaylandı |
| DENY | Reddedildi |
| REVIEW | Manuel kontrol gerekli |
| ERROR | Bağlantı veya sistem hatası |

Genel karar backend ve kapı servisi tarafından
belirlenir.

Frontend karar üretmez. API'den alınan kararları
ve gerekçeleri kullanıcıya gösterir.

Çoklu RFID etiketi içeren olayların ayrıntıları
ayrı kartlar halinde görüntülenebilir.

RFID kontrol olayları fiziksel geçişin veya
geçiş yönünün kesin kanıtı değildir.

## 10. Otomatik Güncelleme

Aşağıdaki ekranlar otomatik olarak yenilenir:

- Ana Panel
- Cihazlar
- RFID Kontrol Geçmişi

Her API isteği tamamlandıktan sonra 5 saniye
beklenerek yeni sorgu gerçekleştirilir.

Bağlantı hatası oluştuğunda son başarılı
sorgudan alınan veriler korunur ve kullanıcıya
eski veri uyarısı gösterilir.

## 11. Örnek Test Verileri

### Fiziksel Kitap Kopyaları

| Kitap | Barkod | Başlangıç Durumu |
|---|---|---|
| Suç ve Ceza | BK0001 | Ödünçte |
| 1984 | BK0002 | Mevcut |
| Sefiller | BK0003 | Mevcut |
| Simyacı | BK0004 | Mevcut |

### Üyeler

| Kart Kodu | Üye Durumu |
|---|---|
| MEM0001 | Aktif |
| MEM0002 | Aktif |
| MEM0003 | Pasif |

### Kapı Cihazı

- Cihaz kimliği: GATE_01
- Örnek okuyucu modu: MOCK

Bu bilgiler başlangıç test verileridir.
Kayıt işlemleri sonucunda değişebilir.

## 12. Manuel Test Senaryoları

| Test | Beklenen Sonuç |
|---|---|
| Yeni kitap oluşturma | Kitap kaydedilir |
| Kitap bilgisi düzenleme | Bilgiler güncellenir |
| Fiziksel kopya oluşturma | Kopya listelenir |
| Mükerrer barkod | İşlem reddedilir |
| Yeni üye oluşturma | Üye kaydedilir |
| Mükerrer üye kartı | İşlem reddedilir |
| Aktif üyeye mevcut kitap verme | Ödünç kaydı oluşur |
| Pasif üyeye kitap verme | İşlem reddedilir |
| Ödünçteki kitabı tekrar verme | İşlem reddedilir |
| Kitap iadesi | Aktif ödünç kaydı kapatılır |
| Geçersiz EPC | İşlem reddedilir |
| Mükerrer EPC | İşlem reddedilir |
| Ödünçteki kitabın EPC değişikliği | İşlem reddedilir |
| Mevcut EPC'nin tekrar gönderilmesi | İşlem başarılı olur |
| Karar filtresi | Uygun olaylar listelenir |
| Tarih filtresi | Tarih aralığındaki olaylar listelenir |
| Çoklu RFID olayı | Etiket ayrıntıları gösterilir |
| Cihaz bağlantı hatası | Eski veri uyarısı gösterilir |
| Otomatik yenileme | Veriler yeniden sorgulanır |

## 13. Güvenlik ve Sorumluluk Sınırları

- Frontend doğrudan veritabanına erişmez.
- RFID donanımını doğrudan kontrol etmez.
- Cihaz API anahtarlarını içermez.
- API verileri güvenli DOM yöntemleriyle gösterilir.
- Kayıt işlemlerinde çift gönderim engellenir.
- Backend iş kurallarında nihai otoritedir.
- v0.1 izole yerel ağ ve test verileri içindir.

## 14. Geliştirme Durumu

- Sekiz yönetim ekranının kaynak kodları hazırlandı.
- Mock API oluşturuldu.
- API sözleşmesine yönelik düzenlemeler yapıldı.
- Temel arayüz kontrolleri gerçekleştirildi.
- Kapsamlı manuel testler devam etmektedir.
- Gerçek FastAPI entegrasyon testleri beklemektedir.
- Raspberry Pi ile ortak sistem testi beklemektedir.

## 15. Git Çalışma Yapısı

Frontend geliştirme dalı:

feature/frontend

Ortak entegrasyon dalı:

develop

Kararlı sürüm dalı:

main

Frontend değişiklikleri feature/frontend
dalında geliştirilir.

Ortak testler ve ekip onayı sonrasında
Pull Request üzerinden entegrasyon yapılır.

## 16. Proje Sorumlulukları

Frontend ve Yönetim Paneli:

- Kullanıcı arayüzünün geliştirilmesi
- API entegrasyonu
- Kitap ve üye yönetimi ekranları
- Ödünç ve iade ekranları
- RFID eşleştirme ekranı
- Cihaz ve olay takibi
- Frontend testleri ve dokümantasyon
