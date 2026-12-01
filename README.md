# KutuphaneProje — Akıllı Kütüphane Sistemi

RFID etiketli kitaplar için ödünç takibi ve kapı (geçiş) kontrolü yapan sistem.

| Bileşen | Teknoloji | Dal |
|---|---|---|
| Merkezi sunucu (backend) | FastAPI + SQLite | `feature/backend` |
| Kapı servisi | Raspberry Pi 4 + Python | `feature/gate-controller` |
| Yönetim paneli (frontend) | HTML / CSS / JavaScript | `feature/frontend` |

Ana bilgisayar karar verir, Raspberry Pi kararı uygular. Uygulamalar yerel ağda REST API ve JSON ile haberleşir.

## Dallar

- `main`: yalnızca kararlı sürüm
- `develop`: entegrasyon dalı; her ekip kendi `feature/*` dalından buraya Pull Request açar

## Belgeler

API sözleşmesi, mimari ve test senaryoları `docs/` klasöründe yer alır.
Kurulum ve çalıştırma adımları backend tamamlandıkça `backend/README.md` dosyasına eklenecektir.
