# Test Senaryoları — Akıllı Kütüphane Sistemi v0.1

Üç geliştirici de aynı örnek verileri ve aynı senaryoları kullanır. Backend bu verileri `seed_db.py` ile oluşturur;
frontend ve Pi aynı değerlerle mock/test senaryoları hazırlar.
Kaynak: `docs/01_Backend_ve_Veritabani.pdf` sayfa 9–10 ve `docs/api-contract.md`.

Testlerde yalnızca bu örnek veriler kullanılır. Her test grubu izole veya temiz bir test veritabanıyla başlar;
bir testin yaptığı ödünç/iade bir sonraki testi etkilemez.

## 1. Ortak örnek veriler

### Kitaplar ve kopyalar

Başlangıçta yalnız **BK0001** ödünçtedir. Kitap ve kopya ID'leri aynıdır (her kitabın bir kopyası var).

| ID | Kitap | Barkod | UHF EPC | Durum |
|---|---|---|---|---|
| 1 | Suç ve Ceza | BK0001 | `E20000000000000000000001` | Ödünçte |
| 2 | 1984 | BK0002 | `E20000000000000000000002` | Mevcut |
| 3 | Sefiller | BK0003 | `E20000000000000000000003` | Mevcut |
| 4 | Simyacı | BK0004 | `E20000000000000000000004` | Mevcut |

### Üyeler

| ID | Üye | Kart kodu | Durum |
|---|---|---|---|
| 1 | Test Öğrenci | MEM0001 | Aktif |
| 2 | Test Öğrenci 2 | MEM0002 | Aktif |
| 3 | Pasif Üye | MEM0003 | Pasif |

### Diğer sabitler

| Değer | |
|---|---|
| Tanımsız EPC | `E20000000000000000009999` |
| Cihaz | `GATE_01` (`reader_mode` = `MOCK`, `last_seen_at` = `null`) |
| Varsayılan ödünç süresi | 14 gün |
| Tarih biçimi | ISO 8601 UTC, ör. `2026-12-01T15:00:00Z` |
| Test anahtarı | `.env.example` değeri `replace_with_local_key`; testler kendi geçici anahtarını kullanır |

> Seed kararı (PDF'te belirtilmemiş, 02.12.2026'da onaylandı): BK0001'in başlangıç ödüncü **üye 1 (Test Öğrenci)**
> adına kayıtlıdır; kitapların `isbn` değeri `null`'dır.

## 2. Karar kuralları

| Karar | Gerekçe | Davranış |
|---|---|---|
| `ALLOW` | `ACTIVE_LOAN` | Tüm etiketlerde aktif ödünç kaydı var. |
| `DENY` | `NOT_BORROWED` | En az bir kayıtlı kitap ödünçte değil. |
| `REVIEW` | `UNKNOWN_TAG` | `DENY` yok, en az bir tanımsız EPC var. |
| `ERROR` | `API_UNAVAILABLE` / `INVALID_RESPONSE` | Bağlantı veya cevap hatası; onay yok (Pi tarafında üretilir). |

- Aktif ödünç = `returned_at` boş. Son iade tarihi geçmiş olsa bile iade edilmemiş kitap aktiftir.
- İade ile izin kalkar.
- Tanımsız etiket hırsızlık anlamına gelmez.
- Aynı EPC bir istekte bir kez değerlendirilir; boş listeye izin kararı verilmez.
- Öncelik: `DENY > REVIEW > ALLOW`.

## 3. Ana senaryo: PDF test sırası

Temiz seed ile başlar, adımlar **sırayla** aynı veritabanında çalışır. Tüm verify istekleri geçerli `X-Device-Key` ile
`device_id = GATE_01` gönderir.

| Adım | İşlem | Beklenen |
|---|---|---|
| TS-01 | verify `[E2…0001]` (BK0001) | 200, genel `ALLOW`, `allowed: true`; sonuç `ALLOW` / `ACTIVE_LOAN`, `copy_id: 1`, `book_title: "Suç ve Ceza"` |
| TS-02 | verify `[E2…0002]` (BK0002) | 200, genel `DENY`, `allowed: false`; sonuç `DENY` / `NOT_BORROWED`, `copy_id: 2`, `book_title: "1984"` |
| TS-03 | verify `[E2…0001, E2…0002]` (karışık grup) | 200, genel `DENY`, `allowed: false`; iki sonuç: 0001 `ALLOW`, 0002 `DENY` |
| TS-04 | `POST /loans/borrow` `{"member_id": 1, "copy_id": 2}` | 201, `returned_at: null`, `due_at = borrowed_at + 14 gün` |
| TS-05 | verify `[E2…0001, E2…0002]` | 200, genel `ALLOW`, `allowed: true`; iki sonuç da `ALLOW` / `ACTIVE_LOAN` |
| TS-06 | `POST /loans/return` `{"copy_id": 1}` | 200, `returned_at` dolu (UTC) |
| TS-07 | verify `[E2…0001]` | 200, genel `DENY`; sonuç `DENY` / `NOT_BORROWED` |

## 4. Geçiş kontrolü (verify) ek senaryoları

| ID | İşlem | Beklenen |
|---|---|---|
| GV-01 | verify `[E2…9999]` (tanımsız) | 200, genel `REVIEW`, `allowed: false`; sonuç `copy_id: null`, `book_title: null`, `REVIEW` / `UNKNOWN_TAG` |
| GV-02 | verify `[E2…0001, E2…9999]` | 200, genel `REVIEW` (DENY yok, tanımsız var) |
| GV-03 | verify `[E2…0002, E2…9999]` | 200, genel `DENY` (DENY, REVIEW'den önceliklidir) |
| GV-04 | verify `["  e20000000000000000000001  ", "E20000000000000000000001"]` | 200, tek sonuç (trim + büyük harf + tekilleştirme), `rfid_epc: "E20000000000000000000001"` |
| GV-05 | verify `[]` | 422 |
| GV-06 | verify `["   "]` (boş EPC) | 422 |
| GV-07 | verify `["E2000000000000000000000G"]` (geçersiz hex) | 422 |
| GV-08 | verify `request_id: "abc"` (UUID değil) | 422 |
| GV-09 | Yanıttaki `request_id` istektekiyle aynı | Eşit |
| GV-10 | verify sonrası `gate_events`, `loans`, `devices` tabloları | Değişmemiş (verify kayıt işlemi değildir) |
| GV-11 | `PATCH /copies/3/rfid` ile yeni EPC bağla, ardından verify o EPC | Yeni eşleme anında yansır (`DENY` / `NOT_BORROWED`, `copy_id: 3`) |
| GV-12 | Son iade tarihi geçmiş ama iade edilmemiş ödünç için verify | `ALLOW` / `ACTIVE_LOAN` |

## 5. Olay kaydı (events) senaryoları

| ID | İşlem | Beklenen |
|---|---|---|
| EV-01 | Yeni `event_id` ile geçerli olay gönder | 201, `{"saved": true, "duplicate": false}`; `received_at` sunucuda üretilmiş |
| EV-02 | Aynı `event_id`, birebir aynı gövde | 200, `{"saved": true, "duplicate": true}`; tabloda hâlâ tek kayıt |
| EV-03 | Aynı `event_id`, farklı gövde (ör. `decision` değişmiş) | 409; mevcut kayıt değişmemiş |
| EV-04 | `ERROR` olayı, `results: []`, `reason: "API_UNAVAILABLE"` | 201 |
| EV-05 | `ERROR` olayı, `results` dolu veya `reason` geçersiz | 422 |
| EV-06 | `ALLOW` olayı, `reason` `null` değil | 422 |
| EV-07 | `GET /gate/events` (loopback) | En yeni önce; varsayılan en fazla 50 kayıt |
| EV-08 | `GET /gate/events?limit=101` / `limit=0` | 422 |
| EV-09 | `GET /gate/events?decision=DENY` | Yalnız `DENY` olaylar |
| EV-10 | `from`/`to` sınırına tam denk gelen `observed_at` | Sonuca dahil (aralık kapalı) |
| EV-11 | `GET /dashboard` → `denied_events` | Toplam `DENY` olay sayısıyla eşit |

## 6. Cihaz ve heartbeat senaryoları

| ID | İşlem | Beklenen |
|---|---|---|
| HB-01 | Seed sonrası `GET /devices` | `GATE_01`, `last_seen_at: null`, `is_online: false` |
| HB-02 | Geçerli heartbeat `{"device_id": "GATE_01", "reader_mode": "MOCK"}` | 200 `{"ok": true}`; `last_seen_at` sunucu saati, `is_online: true` |
| HB-03 | Son heartbeat tam 30 sn önce (saat sabitlenerek) | `is_online: true` |
| HB-04 | Son heartbeat 31 sn önce | `is_online: false` |
| HB-05 | `reader_mode: "OTHER"` | 422 |
| HB-06 | `reader_mode: "REAL"` ile heartbeat | `GET /devices` içinde `reader_mode: "REAL"` |
| HB-07 | `GET /dashboard` | `online_devices` / `total_devices` DB'den hesaplanmış |

## 7. Güvenlik senaryoları

| ID | İşlem | Beklenen |
|---|---|---|
| SEC-01 | Cihaz ucuna `X-Device-Key` olmadan istek | 401 |
| SEC-02 | Yanlış `X-Device-Key` | 401 |
| SEC-03 | Doğru anahtar, gövdede farklı `device_id` (ör. `GATE_02`) | 401 |
| SEC-04 | Kayıtsız cihazdan heartbeat | 401; cihaz oluşturulmamış |
| SEC-05 | Görevli ucuna (ör. `GET /books`) LAN adresinden istek | 403 |
| SEC-06 | Görevli ucuna `127.0.0.1` ve `::1` adresinden istek | 200 |
| SEC-07 | `GET /health` LAN adresinden | 200 `{"status": "ok"}` |
| SEC-08 | LAN'dan `X-Forwarded-For: 127.0.0.1` başlığıyla görevli ucu | 403 (başlık güvenilmez) |
| SEC-09 | Cihaz uçlarına LAN adresinden geçerli anahtarla istek | 200 / 201 |
| SEC-10 | SQL enjeksiyonu denemesi (ör. barkod `BK0001' OR '1'='1`) | 404; veri değişmemiş (parametreli sorgu) |

## 8. Kitap, kopya ve üye senaryoları

| ID | İşlem | Beklenen |
|---|---|---|
| CR-01 | `POST /books` geçerli gövde | 201, `Book` |
| CR-02 | `POST /books` boş `title` | 422 |
| CR-03 | `PATCH /books/{id}` yalnız `isbn` | 200; diğer alanlar değişmemiş |
| CR-04 | `PATCH /books/999` | 404 |
| CR-05 | `POST /copies` var olan barkod (`BK0001`) | 409 |
| CR-06 | `POST /copies` olmayan `book_id` | 404 |
| CR-07 | `GET /copies/by-barcode/BK0002` | 200, `is_borrowed: false`, kitap alanları dolu |
| CR-08 | `GET /copies/by-barcode/YOK` | 404 |
| CR-09 | `PATCH /copies/1/rfid` (BK0001 ödünçte) | 409 |
| CR-10 | `PATCH /copies/2/rfid` başka kopyanın EPC'si | 409 |
| CR-11 | `PATCH /copies/999/rfid` | 404 |
| CR-12 | `PATCH /copies/2/rfid` küçük harfli geçerli EPC | 200, EPC büyük harfe normalize edilmiş |
| CR-13 | `POST /members` `card_uid: "  MEM0009 "` | 201, `card_uid: "MEM0009"` |
| CR-14 | `POST /members` `card_uid: " MEM0001"` (trim sonrası mevcut) | 409 |
| CR-15 | `PATCH /members/3` `{"is_active": true}` | 200, üye aktif |
| CR-16 | `GET /members/by-card/MEM0002` | 200 |
| CR-17 | `GET /members/by-card/YOK` | 404 |
| CR-18 | Herhangi bir `DELETE` isteği | 405 (silme ucu yok) |

## 9. Ödünç ve iade senaryoları

| ID | İşlem | Beklenen |
|---|---|---|
| LN-01 | borrow `member_id: 3` (pasif), `copy_id: 2` | 400 |
| LN-02 | borrow `copy_id: 1` (BK0001 zaten ödünçte) | 409 |
| LN-03 | borrow `member_id: 999` | 404 |
| LN-04 | borrow `copy_id: 999` | 404 |
| LN-05 | return `copy_id: 2` (aktif ödünç yok) | 409 |
| LN-06 | return `copy_id: 999` | 404 |
| LN-07 | borrow → return → borrow aynı kopya | 201, 200, 201 (iade sonrası yeniden ödünç alınabilir) |
| LN-08 | `GET /loans` | Aktif ve geçmiş kayıtlar; `member_name`, `book_title`, `barcode` dolu |
| LN-09 | borrow sonrası `GET /copies/by-barcode/...` | `is_borrowed: true`; iade sonrası `false` |
| LN-10 | Aynı kopya için eşzamanlı iki borrow | Biri 201, diğeri 409; tek aktif kayıt |

## 10. Kurulum ve kalıcılık senaryoları

| ID | İşlem | Beklenen |
|---|---|---|
| DB-01 | Boş klasörde `init_db` | Tablolar ve `one_active_loan` index'i oluşur |
| DB-02 | `init_db` ikinci kez | Hata yok, veri silinmez |
| DB-03 | `seed_db` ikinci kez | Mükerrer kayıt yok; ödünç durumları değişmez |
| DB-04 | Ödünç/iade yapıldıktan sonra `seed_db` | Kullanıcının yaptığı ödünç/iade durumu bozulmaz |
| DB-05 | Her bağlantıda `PRAGMA foreign_keys` | `1` |
| DB-06 | Sunucu yeniden başlatıldıktan sonra | Önceki kayıtlar korunur |
| DB-07 | Frontend kök adresten açılır, `/api/v1/*` yolları etkilenmez | Aynı origin, çakışma yok |

## 11. Teslim öncesi kontrol listesi (PDF sayfa 10)

- [ ] Boş DB kuruluyor, seed ikinci çalıştırmada çakışmıyor. (DB-01…04)
- [ ] Kitap/kopya/üye CRUD kapsamı ve benzersizlik kontrolleri çalışıyor. (CR-*)
- [ ] Pasif üye, ikinci ödünç ve olmayan kayıt doğru hatayı döndürüyor. (LN-01…06)
- [ ] Ödünç/iade sonrası ALLOW, DENY, REVIEW ve çoklu RFID doğru. (TS-*, GV-*)
- [ ] Aynı `event_id` tekrarında duplicate, farklı gövdede 409. (EV-02, EV-03)
- [ ] Hatalı cihaz anahtarı ve LAN'dan görevli API isteği reddediliyor. (SEC-*)
- [ ] Heartbeat ve 30 saniyelik offline hesabı doğru. (HB-*)
- [ ] Veri yeniden başlatmada korunuyor; frontend aynı origin'den açılıyor. (DB-06, DB-07)
- [ ] pytest başarılı; README ile başka kişi kurabiliyor.

Bu liste yalnızca ilgili testler gerçekten çalıştırılıp geçtiğinde işaretlenir.
