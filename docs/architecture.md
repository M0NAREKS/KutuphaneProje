# Mimari — Akıllı Kütüphane Sistemi v0.1.1

Kaynak: `docs/01_Backend_ve_Veritabani.pdf`. Uç ayrıntıları için `docs/api-contract.md`, testler için `docs/test-scenarios.md`.

## 1. Genel bakış

```
┌──────────────────┐   HTTP/JSON   ┌──────────────────────┐   HTTP/JSON   ┌──────────────────────┐
│  Yönetim paneli  │ ────────────▶ │    Merkezi sunucu    │ ◀──────────── │     Kapı servisi     │
│  HTML / CSS / JS │  (loopback)   │  FastAPI + SQLite    │  (yerel ağ,   │ Raspberry Pi 4/Python│
│   3. kişi        │               │   1. kişi (backend)  │  X-Device-Key)│   2. kişi            │
└──────────────────┘               └──────────────────────┘               └──────────────────────┘
        Görevli bilgisayarı (aynı makine, aynı origin)                         Kapıdaki cihaz
```

- Görevli bilgisayarında FastAPI sunucusu ve SQLite veritabanı çalışır; yönetim paneli aynı sunucudan, aynı origin
  üzerinden servis edilir.
- Kapıda Raspberry Pi 4 üzerinde Python denetleyicisi çalışır. v0.1.0, RFID ve GPIO arayüzlerini simüle eder.
- **Temel kural:** Ana bilgisayar karar verir, Raspberry Pi kararı uygular.
- RFID etiketi fiziksel kitabın (kopyanın) kimliğidir. Ödünç durumu etikete **yazılmaz**; tek doğruluk kaynağı
  merkezi veritabanıdır. Ayrı bir izin tablosu da yoktur: karar her seferinde `loans` tablosundan türetilir.
- Tek antenle fiziksel geçiş veya geçiş yönü kesin olarak tespit edilemez; sistem yalnızca okunan etiketleri değerlendirir.

### Sorumluluklar

| Bileşen | Dağıtım | Dizin |
|---|---|---|
| FastAPI + SQLite, ödünç ve geçiş kararı | Windows görevli bilgisayarı | `backend/` |
| Tarayıcı ekranları ve görevli EPC girişi | Windows görevli bilgisayarı | `frontend/` |
| Python, RFID ve çıktı arayüzleri, SQLite olay kuyruğu | Raspberry Pi | `gate_controller/` |

v0.1.1 donanımsız çalışır: gerçek okuyucu, GPIO, RF güç ayarı ve mekanik kapı bu sürümün şartı değildir
(cihaz `reader_mode = MOCK` ile çalışabilir).

## 2. Backend katmanları

```
HTTP isteği
   │
   ▼
routers/        HTTP katmanı: yol, durum kodu, erişim kontrolü (loopback / cihaz anahtarı)
   │
   ▼
schemas/        Pydantic modelleri: giriş doğrulaması ve yanıt biçimi
   │
   ▼
services/       İş kuralları: loan_service (ödünç/iade), gate_service (EPC normalleştirme, karar)
   │
   ▼
repositories/   SQL erişimi — yalnız parametreli sorgular
   │
   ▼
database.py     Bağlantı, transaction, PRAGMA foreign_keys=ON  ──▶  backend/data/*.db (SQLite)
```

- Router'lar SQL yazmaz; repository'ler HTTP bilmez. İş kuralı yalnız `services/` içinde yaşar.
- Hatalar servis katmanında anlamlı istisnalarla üretilir, router katmanında sözleşmedeki HTTP kodlarına çevrilir.

### Klasör yapısı

```
backend/
  app/
    main.py            Uygulama, router kaydı, frontend statik servisi
    migrations.py      Sürüm numarasıyla yönetilen SQLite şeması
    staff_auth.py      Argon2id ve SQLite oturumları
    config.py          .env yükleme (konumu açıkça belirlenmiş: backend/.env)
    database.py        Bağlantı ve transaction yönetimi
    security.py        Loopback kontrolü, cihaz anahtarı doğrulaması
    dependencies.py    İstek başına veritabanı bağlantısı (FastAPI bağımlılığı)
    errors.py          İş hataları (400/404/409) ve HTTP karşılıkları
    epc.py             EPC normalleştirme (trim + büyük harf + hex kontrolü)
    time_utils.py      UTC ISO 8601 zaman yardımcıları
    schemas/           books, members, loans, devices, gate
    routers/           books, members, loans, devices, gate
    services/          loan_service.py, gate_service.py
    repositories/      Tablo bazında SQL erişimi
  scripts/
    init_db.py         Tablo ve index oluşturma (tekrar çalıştırılabilir)
    seed_db.py         Ortak örnek veriler ve cihaz kaydı
    manage_db.py       Çevrimiçi yedek ve doğrulanmış geri yükleme
  data/                SQLite dosyası (Git dışında)
  tests/               Pytest testleri
  requirements.txt     Sabitlenmiş sürümler
  .env.example         DEVICE_ID=GATE_01, DEVICE_API_KEY=replace_with_local_key
  README.md            Kurulum ve çalıştırma (Türkçe)
docs/
  architecture.md, api-contract.md, test-scenarios.md
```

Tüm paket klasörlerinde `__init__.py` bulunur; modüller depo kökünden `python -m backend.…` ile çalıştırılır.

## 3. Veri modeli

```
books 1 ───< book_copies 1 ───< loans >─── 1 members

devices 1 ───< gate_events
```

| Tablo | Alanlar ve kurallar |
|---|---|
| `books` | `id` INTEGER PK; `title` TEXT NOT NULL; `author` TEXT NOT NULL; `isbn` TEXT NULL |
| `book_copies` | `id` INTEGER PK; `book_id` FK → `books.id`; `barcode` TEXT UNIQUE NOT NULL; `rfid_epc` TEXT UNIQUE NULL |
| `members` | `id` INTEGER PK; `full_name` TEXT NOT NULL; `card_uid` TEXT UNIQUE NOT NULL; `is_active` BOOLEAN NOT NULL |
| `loans` | `id` INTEGER PK; `copy_id` FK → `book_copies.id`; `member_id` FK → `members.id`; `borrowed_at`, `due_at` UTC TEXT; `returned_at` UTC TEXT NULL |
| `devices` | `id` TEXT PK; `name` TEXT; `last_seen_at` UTC TEXT NULL; `reader_mode` TEXT (`MOCK`/`REAL`) |
| `gate_events` | `event_id` TEXT PK; `device_id` FK → `devices.id`; `tags_json`, `results_json` TEXT; `decision` TEXT; `reason` TEXT NULL; `observed_at`, `received_at` UTC TEXT |

Veri bütünlüğü kuralları:

- **ISBN** bir yayın kimliğidir, benzersiz değildir; aynı kitabın birden fazla fiziksel kopyası olabilir.
- **Barkod** ve **EPC** kopya bazında benzersizdir ve metin olarak tutulur (baştaki sıfırlar korunur).
- **Tek aktif ödünç** veritabanı düzeyinde garanti edilir:

  ```sql
  CREATE UNIQUE INDEX IF NOT EXISTS one_active_loan
  ON loans(copy_id) WHERE returned_at IS NULL;
  ```

- Kopyanın ödünç durumu (`is_borrowed`) saklanmaz; aktif ödünç kaydından türetilir.
- Cihazın çevrimiçi durumu (`is_online`) saklanmaz; `last_seen_at` ve sunucu saatinden hesaplanır.
- Dashboard sayıları her istekte veritabanından hesaplanır.
- Her bağlantıda `PRAGMA foreign_keys=ON` çalıştırılır.
- Zaman damgaları UTC ISO 8601 metni olarak saklanır (`2026-12-01T15:00:00Z`).

## 4. Ana akışlar

### 4.1 Ödünç alma

1. Görevli panelden üye ve kopyayı seçer → `POST /api/v1/loans/borrow`.
2. `loan_service` bir transaction açar: üye ve kopya var mı (404), üye aktif mi (400), aktif ödünç var mı (409).
3. `borrowed_at` = şimdi (UTC), `due_at` = +14 gün ile kayıt eklenir. Eşzamanlı istekte UNIQUE index ihlali 409'a çevrilir.
4. Değişiklik bir sonraki kapı sorgusuna anında yansır.

İade aynı şekilde: aktif kaydın `returned_at` alanı doldurulur; kopya için kapı izni kalkar.

### 4.2 Kapı kontrolü

```
Pi                               Sunucu
 │  RFID okuma (EPC listesi)
 │── POST /gate/verify ─────────▶ gate_service: normalize + tekilleştir
 │                                 her EPC → kopya + aktif ödünç sorgusu
 │                                 öncelik DENY > REVIEW > ALLOW
 │◀──────── karar + sonuçlar ────  (veritabanına yazmaz)
 │  LED/buzzer ile kararı uygula
 │── POST /gate/events ─────────▶ olayı kaydet (event_id = request_id)
 │◀──── saved / duplicate ──────  aynı gövde: duplicate, farklı gövde: 409
```

- `verify` yalnız karar döndürür; kayıt `events` ucuyla ayrı yapılır. Böylece Pi, bağlantı koptuğunda yerel olarak
  biriktirdiği olayları sonradan değişmeden tekrar gönderebilir; tekrar gönderim yalnız kayıt işlemidir.
- Okuma döngüsü EPC'leri normalleştirir, varsayılan 500 ms pencere içinde gruplar ve kısa aralıklarla tekrarlanan okumaları filtreler.
- Bağlantı yokken Pi `ERROR` (`API_UNAVAILABLE`) üretir. Doğrulama yanıtı kullanılamıyorsa `INVALID_RESPONSE` kaydedilir.
- Olaylar yerel `storage/events.db` dosyasında saklanır. Teslim onaylandığında bekleyen kayıt kaldırılır. Yeniden deneme aynı kimlik ve zaman damgasıyla yapılır.

### 4.3 Heartbeat

Pi her 10 saniyede `POST /devices/heartbeat` gönderir. Sunucu `last_seen_at` değerini kendi UTC saatiyle günceller.
Son heartbeat 30 saniyeden eskiyse veya hiç gelmemişse cihaz çevrim dışıdır.

## 5. Güvenlik modeli

| Uç sınıfı | Kontrol |
|---|---|
| `GET /health` | Açık (LAN dahil). |
| Görevli uçları | Loopback ve yerel Host sınırı. Güvenli profilde doğrudan HTTPS, geçerli görevli oturumu ve değişiklik isteklerinde CSRF başlığı gerekir. |
| Cihaz uçları | Güvenli profilde doğrudan HTTPS, tam bir geçerli `X-Device-Key` başlığı ve eşleşen kayıtlı cihaz kimliği gerekir. Geliştirme profili cihaz uçlarını loopback ile sınırlar. |

- Anahtar `backend/.env` içinde tutulur, Git'e girmez; Pi geliştiricisine özel kanaldan iletilir.
- Tüm SQL parametreli sorgularla çalışır.
- LAN kurulumunda TLS doğrudan Uvicorn üzerinde sonlanır. Pi CA ve sunucu adını doğrular. Güvenlik duvarında erişim özel ağ ve Pi adresiyle sınırlanır.
- Görevli parolaları Argon2id ile saklanır. Güvenli, HttpOnly oturum çerezi 8 saatlik mutlak süreye tabidir. Sunucu SQLite içinde yalnız oturum belirtecinin özetini tutar.
- Geliştirme için kurulum yönergeleri iki uygulamayı da loopback üzerinden bağlar. [Windows kurulum kılavuzu](install-windows.md)

## 6. Yapılandırma ve çalıştırma

- Windows'ta `backend/.env` ile cihaz kimliği, anahtar ve merkezi veritabanı konumu ayarlanır. FastAPI, tarayıcı panelini ve REST API'yi aynı portta sunar. [Windows kurulum kılavuzu](install-windows.md)
- Raspberry Pi üzerinde `gate_controller/.env` ile sunucu adresi, aynı cihaz kimliği ve anahtar, zaman aralıkları ve yerel kuyruk konumu ayarlanır. Gate denetleyicisi ayrı bir Python ortamında çalışır. [Raspberry Pi kurulum kılavuzu](install-raspberry-pi.md)
- WSL2 üzerinde iki uygulama ayrı terminallerde başlatılabilir. [Geliştirme komutları](../README.md#wsl2-üzerinde-başlatma) ve [test komutları](testing.md) depo kökündeki yerleşimi kullanır.

## 7. Kapsam dışı (v0.1.1)

- Gerçek RFID okuyucu sürücüsü, GPIO, RF güç ayarı, mekanik kapı (Pi tarafı / sonraki sürüm).
- Silme uçları, sunucu tarafı arama ve sayfalama (`gate/events` filtreleri hariç).
- Çoklu cihaz anahtarı yönetimi, birden fazla görevli yetki seviyesi ve genel internet üzerinden erişim.
