"""VoyageAI backend giriş noktası: uygulamayı kurar ve router'ları bağlar.

Kod dosyalara bölünmüştür (bkz. cekirdek.py'nin başındaki açıklama):
  auth_routes.py, trip_routes.py (Kişi A), city_routes.py, trip_options.py,
  explore_routes.py, dashboard_routes.py, ek_routes.py, airport_routes.py,
  external_api.py (Kişi A); ai_routes.py, itinerary_routes.py,
  aciklama_routes.py, expense_routes.py (Kişi B).

Tablolar Alembic migration'larıyla oluşturulur:  python -m alembic upgrade head
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Diğer dosyalar, betikler ve testler main.conn, main.current_user, main.passwords
# gibi adları kullanır; bu adlar cekirdek.py'den gelip buradan dışa verilir.
from cekirdek import (
    DATABASE_URL, JWT_SECRET, DEV_MODE, COOKIE_SECURE,
    JWT_ISSUER, JWT_AUDIENCE, passwords, DUMMY_HASH,
    conn, _ic_ag_mi, istemci_ip, enforce_rate_limit,
    digest, send_otp, decode_session, current_user,
)
from external_api import router as external_router
from auth_routes import router as auth_router
from city_routes import router as city_router
from trip_routes import router as trip_router
from trip_routes import TripCreate, create_trip  # ai_routes.py main.create_trip'i kullanır


__all__ = ["app", "TripCreate", "create_trip",
           "DATABASE_URL",
           "JWT_SECRET",
           "DEV_MODE",
           "COOKIE_SECURE",
           "JWT_ISSUER",
           "JWT_AUDIENCE",
           "passwords",
           "DUMMY_HASH",
           "conn",
           "_ic_ag_mi",
           "istemci_ip",
           "enforce_rate_limit",
           "digest",
           "send_otp",
           "decode_session",
           "current_user",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    if len(JWT_SECRET) < 32:
        raise RuntimeError("JWT_SECRET must have at least 32 characters")
    # 7. hafta: .env.example'daki örnek metin herkesçe bilinir; onunla
    # imzalanan oturum çerezini herkes üretebilir.
    if JWT_SECRET == "en-az-32-karakterlik-rastgele-bir-metin":
        if not DEV_MODE:
            raise RuntimeError("JWT_SECRET is the public example value; generate a random one")
        print("UYARI: JWT_SECRET .env.example'daki örnek metin. Yenisini üretin: "
              'py -c "import secrets; print(secrets.token_urlsafe(48))"')
    with conn() as db:
        # 9. hafta: tablolar artık burada CREATE TABLE ile açılmıyor; tek kaynak
        # Alembic (e9d415f21c20_baseline_existing_auth_schema). Migration
        # çalıştırılmamışsa anlaşılır bir hata ver.
        if db.execute("SELECT to_regclass('public.users') AS t").fetchone()["t"] is None:
            raise RuntimeError("Veritabanı tabloları yok. Önce çalıştırın: python -m alembic upgrade head")
        # Clean up expired denylist and stale rate-limit counters at startup.
        db.execute("DELETE FROM revoked_sessions WHERE expires_at <= NOW()")
        db.execute("DELETE FROM auth_rate_limits WHERE window_started < NOW() - INTERVAL '1 day'")
    yield

app = FastAPI(title="VoyageAI", lifespan=lifespan)
app.include_router(external_router)
app.include_router(auth_router)
app.include_router(city_router)
app.include_router(trip_router)

# Frontend CORS izni
app.add_middleware(
    CORSMiddleware,
    # Nuxt varsayılan olarak 3000'de açılır; 3005 eski ayar
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000",
                   "http://localhost:3005", "http://127.0.0.1:3005"]
    # 8. hafta: canlı site adresi (virgülle birden fazla) docker-compose / .env'den
    + [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 5. Hafta - Şehir önerileri (maliyet + puan), bkz. trip_options.py
import trip_options  # noqa: E402

trip_options.register(app, conn, current_user)

# Keşfet sayfası (şehir kartları), bkz. explore_routes.py
from explore_routes import router as explore_router  # noqa: E402

app.include_router(explore_router)

# 5. hafta (Kişi B): AI asistan
from ai_routes import router as ai_router
app.include_router(ai_router)

# Havalimanı arama (kalkış şehri seçimi)
from airport_routes import router as airport_router
app.include_router(airport_router)

# 6. hafta (Kişi B): seyahate bağlı rota ve AI ile rota değiştirme
from itinerary_routes import router as itinerary_router  # noqa: E402
app.include_router(itinerary_router)
from aciklama_routes import router as aciklama_router  # noqa: E402
app.include_router(aciklama_router)

# 6. Hafta - Panel (dashboard) ve seyahat durumu, bkz. dashboard_routes.py
import dashboard_routes  # noqa: E402

dashboard_routes.register(app, conn, current_user)

# İyileştirmeler - Favori şehirler, seyahat katılımcıları, şehir merkezi, bkz. ek_routes.py
import ek_routes  # noqa: E402

ek_routes.register(app, conn, current_user)

# 7. hafta (Kişi B): ortak masraf
from expense_routes import router as expense_router  # noqa: E402
app.include_router(expense_router)

# 9. hafta (Ayşe): bütçe koçu, grup uzlaştırıcı, fişten masraf okuma
from butce_kocu import router as butce_kocu_router  # noqa: E402
from grup_uzlasma import router as grup_uzlasma_router  # noqa: E402
from fis_okuma import router as fis_okuma_router  # noqa: E402

app.include_router(butce_kocu_router)
app.include_router(grup_uzlasma_router)
app.include_router(fis_okuma_router)
