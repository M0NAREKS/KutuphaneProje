# API Sözleşmesi — Akıllı Kütüphane Sistemi v0.3.0

Bu belge Windows görevli uygulaması, Raspberry Pi kapı denetleyicisi ve tarayıcı arayüzü arasındaki sözleşmeyi tanımlar.
Kaynak: `docs/01_Backend_ve_Veritabani.pdf` sayfa 5–9 ve ekip kararları (bkz. [Ekip kararları](#ekip-kararları)).
Sözleşmede değişiklik ancak üç kişinin onayıyla yapılır.

## 1. Genel kurallar

| Konu | Kural |
|---|---|
| Önek | Tüm yollar `/api/v1` ile başlar. |
| Biçim | İstek ve yanıt gövdeleri JSON (`Content-Type: application/json`). |
| Kimlikler | Tüm `id` değerleri tamsayıdır. **İstisna:** cihaz kimliği metindir (`"GATE_01"`); `request_id` / `event_id` UUID metnidir. |
| Tarihler | ISO 8601 UTC, saniye hassasiyetinde, `Z` sonekiyle: `"2026-12-01T15:00:00Z"`. |
| Boş değerler | Boş RFID, boş ISBN ve iade edilmemiş kaydın iade tarihi `null` döner (boş metin değil). |
| Boolean | `is_active`, `is_borrowed`, `is_online`, `allowed` gerçek JSON boolean değerleridir (`true`/`false`). |
| Listeler | GET listeleme uçları doğrudan JSON **dizisi** döndürür (sarmalayıcı nesne yok). Tek kayıt uçları JSON **nesnesi** döndürür. |
| Başarı kodları | Kayıt oluşturan POST → `201`. Diğer tüm başarılı istekler → `200`. Oluşturma/güncelleme ilgili kaydın son halini döndürür. |
| URL parametreleri | İstemci yol ve sorgu parametrelerinde `encodeURIComponent` kullanır. |
| Arama/filtre | v0.1'de (aşağıda belirtilenler dışında) arama ve basit filtreler frontend tarafında yapılır. |
| Silme | v0.1'de hiçbir kaynak için silme (`DELETE`) ucu yoktur. |
| API dokümanı | Geliştirme profili için yerel `/docs`. Güvenli profilde HTTPS üzerinden yerel `/openapi.json`. |

## 2. Erişim ve güvenlik

Üç erişim sınıfı vardır:

| Sınıf | Uçlar | Kimden kabul edilir |
|---|---|---|
| **Açık** | `GET /health` | Herkes (loopback ve LAN). Pi bağlantı kontrolü için kullanır. |
| **Görevli (staff)** | Bölüm 4'teki tüm uçlar (`/health` hariç) | Yalnızca ana bilgisayarın loopback bağlantısı: istemci adresi `127.0.0.1` veya `::1`. Başka adresten gelen istek → **403** (gövde doğrulamasından önce; geçersiz gövdede de 403). |
| **Cihaz (device)** | `POST /gate/verify`, `POST /gate/events`, `POST /devices/heartbeat` | Güvenli profilde doğrudan HTTPS ve geçerli `X-Device-Key` ile. Geliştirme profilinde yalnız loopback üzerinden. |

### Cihaz kimlik doğrulaması

- Cihaz kimliği ve anahtarı sunucuda `backend/.env` dosyasından yüklenir: `DEVICE_ID`, `DEVICE_API_KEY`.
  Örnek değerler `backend/.env.example` dosyasındadır; gerçek anahtar Pi geliştiricisine özel olarak iletilir, Git'e girmez.
- Cihaz uçlarında aşağıdakilerin **hepsi** sağlanmalıdır; biri bile sağlanmazsa yanıt **401**:
  1. `X-Device-Key` başlığı mevcut ve yapılandırılmış anahtarla birebir aynı.
  2. Gövdedeki `device_id`, anahtarın ait olduğu cihaz kimliğiyle (`DEVICE_ID`) aynı.
  3. `device_id` sunucunun `devices` tablosunda kayıtlı (kayıtsız cihaz → 401; heartbeat dahil).
- 401 yanıtının `detail` metni her durumda `"Invalid device credentials"`'dır; hangi koşulun başarısız olduğunu
  açığa vurmaz (anahtar mı, cihaz mı ayrımı yapılmaz).
- Anahtar (1) gövde doğrulamasından **önce** kontrol edilir: yanlış anahtar + geçersiz gövde → 401.
  `device_id` kontrolleri (2, 3) gövde doğrulandıktan sonra yapılır: doğru anahtar + geçersiz gövde → 422.
- Anahtar karşılaştırması büyük/küçük harfe duyarlıdır ve sabit sürelidir.
- Sunucu, LAN testinde `--no-proxy-headers` ile çalışır; `X-Forwarded-For` gibi başlıklar istemci adresi olarak kabul edilmez.

Güvenli cihaz anahtarı `secrets.token_hex(32)` ile üretilmiş 64 onaltılık karakterdir. Birden fazla `X-Device-Key` başlığı kabul edilmez. [Dağıtım ve TLS ayarları](install-windows.md)

### Görevli oturumu

Görevli paneli, API ve giriş uçları yalnız loopback bağlantısı ve yerel `Host` kabul eder. Çapraz origin istekleri reddedilir. `STAFF_AUTH_MODE=development` yerel test verileriyle oturumsuz çalışır. Güvenli profilde doğrudan HTTPS ve geçerli oturum gerekir.

| Yöntem ve yol | İstek ve yanıt |
|---|---|
| `GET /api/v1/auth/session` | `200` ile `mode`, `authenticated`, `username`, `csrf_token`. Oturum açılmadan `username` ve `csrf_token` alanları `null`. |
| `POST /api/v1/auth/login` | JSON `username` ve `password`. Başarılı giriş `200`, oturum durumu ve `Secure`, `HttpOnly`, `SameSite=Strict` çerezi döndürür. Başarısız kimlik bilgileri `401`. |
| `POST /api/v1/auth/logout` | Oturum çerezi ve `X-CSRF-Token` gerekir. `204` döner ve oturumu iptal eder. |

Oturum 8 saat sonra sona erer. Güvenli profilde değişiklik istekleri `X-CSRF-Token` başlığını oturum bilgisinden alır. Çerez olmadan görevli API istekleri `401`, eksik veya geçersiz CSRF başlığıyla yapılan değişiklik istekleri `403` döner. 60 saniye içinde en fazla 8 giriş denemesi yapılabilir. Sınır aşıldığında `429` ve `Retry-After` döner.

## 3. Hata davranışı

| Kod | Anlamı |
|---|---|
| 400 | İş kuralı ihlali (ör. pasif üyeye ödünç). |
| 401 | Cihaz anahtarı / cihaz kimliği hatası. |
| 403 | Yetkisiz erişim (görevli ucuna loopback dışından istek). |
| 404 | Kayıt bulunamadı. |
| 409 | Çakışma (benzersizlik ihlali, aktif ödünç çakışması, aynı `event_id` ile farklı gövde vb.). |
| 413 | İstek gövdesi boyut sınırını aşıyor. Genel sınır 256 KiB, giriş sınırı 4 KiB. |
| 422 | Geçersiz veri (şema, tip, boş zorunlu alan, geçersiz EPC, geçersiz UUID vb.). |
| 429 | Giriş denemesi sınırı. `Retry-After` başlığı bulunur. |
| 500 | Sunucu hatası. |
| 503 | Geçici SQLite kilit çakışması. `Retry-After` başlığı bulunur. |

Hata gövdesi FastAPI biçimindedir ve her zaman `detail` alanını içerir:

```json
{"detail": "Member is not active"}
```

Şema doğrulama hatasında `detail` konum, mesaj ve tip içerir. Ham girdi yanıt gövdesine eklenmez. Kimlik bilgisi biçim hatası sabit bir `detail` metni kullanır.

```json
{"detail": [{"loc": ["body", "copy_id"], "msg": "Field required", "type": "missing"}]}
```

Frontend `detail` içeriğini **güvenli metin** olarak gösterir (HTML olarak yorumlamaz).
Beklenmeyen sunucu hatalarında gövde her zaman `{"detail": "Internal server error"}`'dır; iç ayrıntı istemciye verilmez.
Pi; HTTP 500'ü ve zaman aşımını bağlantı/servis hatası olarak değerlendirir.

## 4. Görevli uçları

Tümü `/api/v1` önekli ve yalnız loopback'ten kabul edilir (`/health` hariç).

| Metot ve yol | İstek | Başarılı yanıt |
|---|---|---|
| `GET /health` | — | `200` `{"status": "ok"}` |
| `GET /books` | — | `200` `Book[]` |
| `POST /books` | `title`, `author`, `isbn` (nullable) | `201` `Book` |
| `PATCH /books/{id}` | Değişen `title`, `author`, `isbn` alanları | `200` `Book` |
| `GET /copies` | — | `200` `Copy[]` |
| `POST /copies` | `book_id`, `barcode` | `201` `Copy` |
| `GET /copies/by-barcode` | Sorgu parametresi `barcode` | `200` `Copy` |
| `GET /copies/by-barcode/{barcode}` | — | `200` `Copy` |
| `PATCH /copies/{id}/rfid` | `rfid_epc` | `200` `Copy` |
| `GET /members` | — | `200` `Member[]` |
| `POST /members` | `full_name`, `card_uid`, `is_active` | `201` `Member` |
| `PATCH /members/{id}` | Değişen `full_name`, `card_uid`, `is_active` alanları | `200` `Member` |
| `GET /members/by-card` | Sorgu parametresi `card_uid` | `200` `Member` |
| `GET /members/by-card/{uid}` | — | `200` `Member` |
| `GET /loans` | — | `200` `LoanListItem[]` |
| `POST /loans/borrow` | `member_id`, `copy_id` | `201` `Loan` |
| `POST /loans/return` | `copy_id` | `200` `Loan` |
| `GET /devices` | — | `200` `Device[]` |
| `GET /devices/health` | — | `200` `{id, state, health}[]` |
| `GET /gate/events` | Sorgu: `limit`, `decision`, `from`, `to` | `200` `GateEvent[]` |
| `GET /dashboard` | — | `200` `Dashboard` |

Barkod ve kart kodu aramalarında tarayıcı panosu sorgu parametresi kullanır. Bu biçim `/`, `.` ve `..` gibi kodları URL yolu olarak yorumlanmadan iletir. Önceki yol biçimleri de desteklenir.

### 4.1 Kitaplar

- `title` ve `author` zorunlu, trim edilir; boş metin olamaz → aksi halde 422. `isbn` isteğe bağlı; boş veya yalnız
  boşluktan oluşan ISBN `null` olarak saklanır.
- ISBN bir yayın kimliğidir; benzersiz değildir (aynı kitabın birden fazla fiziksel kopyası olabilir).
- `PATCH /books/{id}`: yalnız gönderilen alanlar değişir; boş gövde mevcut kaydı döndürür. `title`/`author` için `null`
  → 422; `isbn: null` ISBN'i temizler. Kitap yoksa 404.

```json
POST /api/v1/books
{"title": "Suç ve Ceza", "author": "Fyodor Dostoyevski", "isbn": null}
```

### 4.2 Fiziksel kopyalar

- `POST /copies`: `barcode` trim edilir. `book_id` yoksa 404; `barcode` zaten kullanılıyorsa 409.
  Yeni kopyanın `rfid_epc` değeri `null`.
- `GET /copies/by-barcode/{barcode}`: `barcode` trim edilerek aranır; bulunamazsa 404.
- `PATCH /copies/{id}/rfid`:
  - EPC [Bölüm 6.1](#61-epc-normalleştirme)'deki kurala göre normalize edilir; boş veya geçersiz hex → 422.
  - Kopya yoksa → 404.
  - Kopyaya zaten bağlı olan EPC tekrar gönderilirse eşleme değişmez → 200 (kopya ödünçte olsa bile).
  - Kopya şu an ödünçteyse (aktif ödünç kaydı varsa) RFID eşlemesi değiştirilemez → 409.
  - EPC başka bir kopyaya bağlıysa → 409.
  - v0.1'de eşleme kaldırma (`null` gönderme) kapsamda yoktur; `rfid_epc` zorunludur.
- Barkod ve EPC kopya bazında benzersizdir ve metin olarak tutulur (baştaki sıfırlar korunur).
- `is_borrowed` saklanmaz; aktif ödünç kaydından türetilir.

```json
PATCH /api/v1/copies/2/rfid
{"rfid_epc": "E20000000000000000000002"}
```

### 4.3 Üyeler

- `card_uid` baştaki/sondaki boşluklardan arındırılır (trim) ve benzersiz olmalıdır → çakışmada 409. Trim sonrası boşsa 422.
- `full_name` zorunlu, trim edilir, boş olamaz. `is_active` zorunlu ve gerçek JSON boolean olmalıdır
  (`1`, `"true"` gibi değerler → 422).
- `PATCH /members/{id}`: yalnız gönderilen alanlar değişir; aktiflik durumu da buradan değişir. Gönderilen alan `null`
  olamaz (422). Kart kodu başka üyedeyse 409; üyenin kendi kodu tekrar gönderilebilir. Üye yoksa 404.
- `GET /members/by-card/{uid}`: `uid` trim edilerek aranır; bulunamazsa 404.

### 4.4 Ödünç ve iade

`POST /loans/borrow` — gövde: `{"member_id": 1, "copy_id": 2}`

Kontrol sırası ve sonuçları:

1. Üye yoksa veya kopya yoksa → **404**
2. Üye pasifse → **400**
3. Kopyanın aktif ödünç kaydı varsa → **409**
4. Aksi halde transaction içinde kayıt oluşturulur → **201** `Loan`:
   `borrowed_at` = işlem anı (UTC), `due_at` = `borrowed_at` + 14 gün, `returned_at` = `null`.

Eşzamanlı iki ödünç isteğinde veritabanındaki `one_active_loan` koşullu UNIQUE index'i ikinciyi reddeder; yanıt yine 409'dur.

`POST /loans/return` — gövde: `{"copy_id": 2}`

1. Kopya yoksa → **404**
2. Kopyanın aktif ödünç kaydı yoksa → **409**
3. Aksi halde aktif kaydın `returned_at` değeri işlem anıyla (UTC) doldurulur → **200** `Loan`.

**Aktif ödünç** = `returned_at` değeri `null` olan kayıt. Son iade tarihi geçmiş olsa bile iade edilmemiş kayıt aktiftir.
Ödünç ve RFID eşlemesi değişiklikleri bir sonraki `verify` isteğine anında yansır.

`GET /loans`: aktif ve geçmiş tüm kayıtlar, `borrowed_at` değerine göre en yeni önce (eşitlikte `id` azalan).

Kontrol sırası birden fazla koşul aynı anda sağlanmadığında önemlidir: ör. pasif üye + olmayan kopya → 404;
pasif üye + ödünçteki kopya → 400. Bir üye aynı anda birden fazla kopya ödünç alabilir (v0.1'de üst sınır yok).
Tüm zamanlar sunucu saatiyle üretilir; istemci zaman göndermez.

### 4.5 Kapı olayları listesi

`GET /gate/events?limit=50&decision=DENY&from=2026-12-01T00:00:00Z&to=2026-12-01T23:59:59Z`

| Parametre | Kural |
|---|---|
| `limit` | Varsayılan 50, en az 1, en çok 100. Aralık dışı → 422. |
| `decision` | İsteğe bağlı; `ALLOW`, `DENY`, `REVIEW`, `ERROR`. Başka değer → 422. |
| `from`, `to` | İsteğe bağlı, saat dilimi içeren ISO 8601 (ör. `2026-12-01T10:00:00Z`; saat dilimsiz değer → 422). `observed_at` alanına uygulanır; **aralık dahildir** (`from <= observed_at <= to`). `+` içeren değerler URL'de kodlanmalıdır (`%2B`). |

Sıralama: en yeni olay önce (`observed_at` azalan; eşitlikte `received_at` azalan). Hiç olay yoksa boş dizi `[]`.

### 4.6 Dashboard

Tüm değerler o anki veritabanı durumundan hesaplanır:

| Alan | Hesap |
|---|---|
| `total_copies` | Toplam fiziksel kopya sayısı |
| `active_loans` | `returned_at` değeri `null` olan ödünç sayısı |
| `active_members` | `is_active = true` olan üye sayısı |
| `denied_events` | Kararı `DENY` olan toplam olay sayısı |
| `online_devices` | `is_online = true` olan cihaz sayısı |
| `total_devices` | Toplam cihaz sayısı |

## 5. Yanıt nesneleri

Aşağıdaki alan adları ve tipleri bağlayıcıdır.

| Nesne | Alanlar |
|---|---|
| `Book` | `id` int, `title` str, `author` str, `isbn` str\|null |
| `Copy` | `id` int, `book_id` int, `title` str, `author` str, `isbn` str\|null, `barcode` str, `rfid_epc` str\|null, `is_borrowed` bool |
| `Member` | `id` int, `full_name` str, `card_uid` str, `is_active` bool |
| `Loan` | `id` int, `member_id` int, `copy_id` int, `borrowed_at` str, `due_at` str, `returned_at` str\|null |
| `LoanListItem` | `Loan` alanları + `member_name` str, `book_title` str, `barcode` str |
| `Device` | `id` str, `name` str, `last_seen_at` str\|null, `reader_mode` `"MOCK"`\|`"REAL"`, `is_online` bool |
| `GateEvent` | `event_id` str, `device_id` str, `rfid_tags` str[], `decision` str, `reason` str\|null, `results` `GateResult[]`, `observed_at` str, `received_at` str |
| `GateResult` | `rfid_epc` str, `copy_id` int\|null, `book_title` str\|null, `decision` str, `reason` str |
| `Dashboard` | `total_copies`, `active_loans`, `active_members`, `denied_events`, `online_devices`, `total_devices` (hepsi int) |
| `Health` | `status`: `"ok"` |

Örnek `Loan`:

```json
{"id": 2, "member_id": 1, "copy_id": 2,
 "borrowed_at": "2026-12-01T15:00:00Z",
 "due_at": "2026-12-15T15:00:00Z", "returned_at": null}
```

## 6. Kapı (cihaz) uçları

Ana sunucu adresi yapılandırmadan alınır. Yerel geliştirmede `http://127.0.0.1:8000`, LAN'da örneğin `https://192.168.1.100:8000` kullanılır.
Tüm cihaz POST isteklerinde `X-Device-Key` başlığı gönderilir ([Bölüm 2](#cihaz-kimlik-doğrulaması)).

| Metot ve yol | Görev |
|---|---|
| `GET /api/v1/health` | Bağlantı kontrolü; `{"status": "ok"}`. Anahtar gerekmez. |
| `POST /api/v1/gate/verify` | Yetki sorgusu. **Kayıt işlemi değildir**; veritabanında hiçbir şey değiştirmez. |
| `POST /api/v1/gate/events` | Pi'nin uyguladığı kontrol sonucunu kaydeder. |
| `POST /api/v1/devices/heartbeat` | 10 saniyede bir durum bildirimi. |

### 6.1 EPC normalleştirme

- Her EPC baştaki/sondaki boşluklardan arındırılır (trim) ve büyük harfe çevrilir.
- Normalize edilmiş değer boşsa veya yalnız onaltılık (`0-9`, `A-F`) karakterlerden oluşmuyorsa istek **422** ile reddedilir.
- EPC metin olarak işlenir; baştaki sıfırlar korunur.
- EPC başına en fazla 256 karakter, doğrulama ve olay isteği başına en fazla 256 etiket kabul edilir.
- Aynı kural `PATCH /copies/{id}/rfid` için de geçerlidir.

### 6.2 `POST /gate/verify`

İstek:

```json
{"device_id": "GATE_01",
 "request_id": "550e8400-e29b-41d4-a716-446655440000",
 "rfid_tags": ["E20000000000000000000001",
               "E20000000000000000000002"]}
```

- `request_id` tireli kanonik UUID biçiminde olmalı (`8-4-4-4-12` onaltılık; büyük/küçük harf serbest) → aksi halde 422.
  Yanıttaki `request_id`, istekte gönderilen metnin **birebir** aynısıdır.
- `rfid_tags` bir metin dizisi olmalı ve boş olamaz → boş liste 422. (Boş listeye izin kararı verilmez.)
  Listedeki tek bir geçersiz EPC bile tüm isteği 422 ile reddeder.
- EPC'ler normalize edilir ve **tekilleştirilir**; her benzersiz EPC için tam bir sonuç döner. Sonuç sırası, EPC'nin istekte ilk görüldüğü sıradır.
- Tüm etiketler aynı veritabanı anlık görüntüsü üzerinden değerlendirilir.

Etiket bazında karar:

| Durum | `decision` | `reason` | `copy_id` / `book_title` |
|---|---|---|---|
| Kayıtlı kopya, aktif ödünç var | `ALLOW` | `ACTIVE_LOAN` | dolu |
| Kayıtlı kopya, aktif ödünç yok | `DENY` | `NOT_BORROWED` | dolu |
| Tanımsız EPC | `REVIEW` | `UNKNOWN_TAG` | `null` / `null` |

Genel karar önceliği **DENY > REVIEW > ALLOW**:

- En az bir sonuç `DENY` ise genel karar `DENY`.
- `DENY` yok ve en az bir sonuç `REVIEW` ise genel karar `REVIEW`.
- Tüm sonuçlar `ALLOW` ise genel karar `ALLOW`.
- `allowed` yalnız genel karar `ALLOW` ise `true`.

Yanıt (HTTP 200):

```json
{"request_id": "550e8400-e29b-41d4-a716-446655440000",
 "decision": "DENY", "allowed": false,
 "results": [
   {"rfid_epc": "E20000000000000000000001", "copy_id": 1,
    "book_title": "Suç ve Ceza", "decision": "ALLOW", "reason": "ACTIVE_LOAN"},
   {"rfid_epc": "E20000000000000000000002", "copy_id": 2,
    "book_title": "1984", "decision": "DENY", "reason": "NOT_BORROWED"}
 ]}
```

`DENY` ve `REVIEW` geçerli iş kararlarıdır, HTTP hatası değildir (yanıt yine 200).
Yanıttaki `request_id` istektekiyle aynıdır. Tanımsız etiket hırsızlık anlamına gelmez.

Pi tarafı sorumluluğu (bilgi için): eksik/fazla sonuç, uyuşmayan UUID, bozuk şema veya tutarsız karar gördüğünde
`ERROR` üretir; bağlantı yokken eski kararları kullanarak onay vermez.

### 6.3 `POST /gate/events`

Pi, doğrulama sonucunu yerel kuyruğa yazar, çıktı davranışını (LED/buzzer) uygular ve olayı sunucuya gönderir. `event_id` olarak verify'daki `request_id` kullanılır.

```json
{"event_id": "550e8400-e29b-41d4-a716-446655440000",
 "device_id": "GATE_01",
 "rfid_tags": ["E20000000000000000000001"],
 "decision": "ALLOW", "reason": null,
 "results": [{"rfid_epc": "E20000000000000000000001",
              "copy_id": 1, "book_title": "Suç ve Ceza",
              "decision": "ALLOW", "reason": "ACTIVE_LOAN"}],
 "observed_at": "2026-12-01T15:10:00Z"}
```

Gövde kuralları (ihlal → 422):

- `event_id` tireli kanonik UUID. `decision` ∈ `ALLOW`, `DENY`, `REVIEW`, `ERROR`.
- `observed_at` saat dilimi içeren ISO 8601 zaman damgası (`Z` veya `+03:00` gibi); saat dilimi yoksa 422.
  Sunucu UTC'ye çevirip `...Z` biçiminde saklar.
- Başarılı sorgu olayında (`ALLOW`/`DENY`/`REVIEW`) `reason` = `null`, `rfid_tags` ve `results` boş olamaz;
  ayrıntılı gerekçeler `results` içindedir. `results` öğeleri verify cevabındaki biçimdedir.
- `ERROR` olayında `results` boş dizidir. Ağ, zaman aşımı ve HTTP 5xx hataları `API_UNAVAILABLE` üretir. Doğrulama isteğinin beklenmedik HTTP durumu veya bozuk/tutarsız yanıtı `INVALID_RESPONSE` üretir.
- `rfid_tags` Pi'nin gönderdiği haliyle saklanır (normalleştirilmez).
- Gövdedeki bilinmeyen alanlar (ör. istemcinin gönderdiği `received_at`) yok sayılır.

Sunucu olayı **yeniden değerlendirmez**; Pi'nin uyguladığı sonucu olduğu gibi kaydeder. `received_at` sunucuda (UTC) üretilir.

Yanıtlar:

| Durum | Kod | Gövde |
|---|---|---|
| Yeni `event_id` | `201` | `{"saved": true, "duplicate": false}` |
| Aynı `event_id`, aynı gövde | `200` | `{"saved": true, "duplicate": true}` (yeni kayıt oluşmaz) |
| Aynı `event_id`, farklı gövde | `409` | `{"detail": "..."}` |

Pi, `200` ve `201` kodlarının ikisini de başarı olarak kabul eder. Geçmiş olayların tekrar gönderilmesi yalnız kayıt
işlemidir; yeniden yetki sorgusu ve alarm üretmez. "Aynı gövde" karşılaştırması doğrulanmış alanların değerleri üzerinden
yapılır (`received_at` hariç): `event_id` büyük/küçük harfe duyarsızdır (küçük harfle saklanır), aynı anı gösteren
`observed_at` yazımları (`15:10:00Z` ve `18:10:00+03:00`) aynı kabul edilir. Tekrar gönderimde ilk kaydın `received_at`
değeri korunur.

Gate istemcisi olay gövdesini yerel SQLite kuyruğunda saklar. Ağ ve sunucu hatalarında, bozuk onay yanıtında veya hatalı cihaz kimlik bilgilerinde olay beklemede kalır. HTTP 409, 413 ve 422 alan olaylar inceleme için yerel veritabanında `FAILED` durumuna alınır.

### 6.4 `POST /devices/heartbeat`

```json
{"device_id": "GATE_01", "reader_mode": "MOCK"}
```

Yanıt `200` `{"ok": true}`.

Gate v0.3.0 isteğe bağlı `health` nesnesini heartbeat'e ekleyebilir. Nesne `reader`, `gpio`, `backend`, `heartbeat` ve `queue` bileşen durumlarını, `output_mode` (`mock` veya `gpio`) ve `pending`/`failed` kuyruk sayılarını taşır. Sayılar bilinmiyorsa `null` olabilir. Durumlar `unknown`, `healthy`, `degraded`, `disconnected` ve `unavailable` değerlerinden biridir. Paylaşım alanları sınırlıdır ve kimlik bilgisi içermez.

`GET /devices/health` aynı bilginin oturum korumalı görevli görünümüdür. Eski gate sürümleri `health` olmadan heartbeat gönderebilir. Cihaz çevrim dışı olduğunda son bileşen bilgisi güncelmiş gibi gösterilmez. Mevcut `/devices` ve heartbeat yanıt biçimleri korunur.

- `reader_mode` ∈ `MOCK`, `REAL` → aksi halde 422.
- Sunucu cihazın `last_seen_at` değerini **kendi UTC saatiyle** ve `reader_mode` değerini istektekiyle günceller.
- Daha eski bir heartbeat yeni bir `last_seen_at` kaydının üzerine yazılmaz.
- Kayıtsız cihaz → 401 (cihaz otomatik oluşturulmaz).
- `is_online`: `last_seen_at` `null` değilse ve şu andan en fazla 30 saniye önceyse `true`. 30 saniyeden eskiyse veya `null` ise `false`.
  Sınır: tam 30 saniye → `true`, 31 saniye → `false` (zaman damgaları saniye hassasiyetindedir).
- Gövdedeki bilinmeyen alanlar (ör. istemcinin gönderdiği `last_seen_at`) yok sayılır.

## Ekip kararları

PDF'te açık bırakılan noktalar için backend sahibinin kararları (02.12.2026):

1. Gövdedeki `device_id`, `X-Device-Key` anahtarının ait olduğu cihazla eşleşmezse **401** döner.
2. `GET /health` LAN'dan da açıktır; diğer tüm görevli uçları yalnız loopback'ten kabul edilir (aksi halde 403).
3. `devices` tablosunda kayıtlı olmayan cihazın heartbeat isteği **401** döner.

PDF'te belirtilmeyen ve backend sahibi tarafından onaylanan ek kararlar (02.12.2026):

- Kayıtsız cihaz için 401 kuralı tutarlılık için `gate/verify` ve `gate/events` uçlarına da uygulanır
  (`gate_events.device_id` zaten `devices` tablosuna yabancı anahtardır).
- `GET /gate/events` tarih filtresi ve sıralaması `observed_at` alanına uygulanır.
- `POST /gate/events` yeni kayıtta `201`, tekrar (duplicate) durumunda `200` döner.
- `PATCH /copies/{id}/rfid` v0.1'de eşleme kaldırmayı (`null`) desteklemez.
- `GET /loans` sıralaması `borrowed_at` azalan; verify sonuç sırası EPC'nin istekte ilk görüldüğü sıra.
