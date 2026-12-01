"""FastAPI uygulamasının giriş noktası.

Çalıştırma (depo kökünden):
    python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
"""

from fastapi import FastAPI

from backend.app.routers import health

API_PREFIX = "/api/v1"

app = FastAPI(
    title="Smart Library System API",
    version="0.1.0",
    description="Akıllı Kütüphane Sistemi merkezi sunucusu (FastAPI + SQLite).",
)

# API yolları. Frontend statik dosyaları ileride bu satırlardan SONRA bağlanacak,
# böylece /api/v1 yollarıyla çakışmayacak.
app.include_router(health.router, prefix=API_PREFIX)
