"""FastAPI uygulamasının giriş noktası.

Çalıştırma (depo kökünden):
    python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
"""

from fastapi import Depends, FastAPI

from backend.app.errors import register_exception_handlers
from backend.app.routers import books, health, loans, members
from backend.app.security import require_loopback

API_PREFIX = "/api/v1"

app = FastAPI(
    title="Smart Library System API",
    version="0.1.0",
    description="Akıllı Kütüphane Sistemi merkezi sunucusu (FastAPI + SQLite).",
)
register_exception_handlers(app)

# Açık uç: Pi bağlantı kontrolü için LAN'dan da erişilebilir.
app.include_router(health.router, prefix=API_PREFIX)

# Görevli uçları: yalnız loopback (127.0.0.1 / ::1). Kontrol, gövde doğrulamasından önce çalışır.
staff_only = [Depends(require_loopback)]
app.include_router(books.books_router, prefix=API_PREFIX, dependencies=staff_only)
app.include_router(books.copies_router, prefix=API_PREFIX, dependencies=staff_only)
app.include_router(members.router, prefix=API_PREFIX, dependencies=staff_only)
app.include_router(loans.router, prefix=API_PREFIX, dependencies=staff_only)

# Frontend statik dosyaları ileride bu satırlardan SONRA bağlanacak,
# böylece /api/v1 yollarıyla çakışmayacak.
