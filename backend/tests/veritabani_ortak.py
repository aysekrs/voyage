"""Veritabanı kullanan testler (test_erisim, test_uctan_uca) için ortak yardımcılar.

Testler backend/.env'deki DATABASE_URL'i kullanır; veritabanına ulaşılamazsa
atlanır. Geçici kullanıcıların e-postası ONEK ile başlar, test sonunda silinir.
"""
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ONEK = "voyage-test-"


def env_yukle():
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def veritabani_var_mi() -> bool:
    try:
        import psycopg
        env_yukle()
    except ImportError:
        return False
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        return False
    try:
        with psycopg.connect(url, connect_timeout=3) as db:
            db.execute("SELECT 1 FROM trips LIMIT 1")
        return True
    except Exception:
        return False


def oturum(main, kullanici_id: int, surum: int) -> str:
    """main.login'in ürettiği çerezin aynısı (şifre sormadan, test için)."""
    import jwt
    simdi = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(kullanici_id),
            "jti": secrets.token_urlsafe(24),
            "sv": surum,
            "iss": main.JWT_ISSUER,
            "aud": main.JWT_AUDIENCE,
            "iat": simdi,
            "nbf": simdi,
            "exp": simdi + timedelta(hours=1),
        },
        main.JWT_SECRET,
        algorithm="HS256",
    )


def kullanici_ac(main, db, ad: str) -> dict:
    email = f"{ONEK}{ad}-{secrets.token_hex(4)}@example.test"
    satir = db.execute(
        "INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id, email, session_version",
        (email, main.DUMMY_HASH),
    ).fetchone()
    return {**satir, "cerez": oturum(main, satir["id"], satir["session_version"])}


def gecici_kullanicilari_sil(main) -> None:
    with main.conn() as db:
        db.execute("DELETE FROM users WHERE email LIKE %s", (f"{ONEK}%@example.test",))
        db.commit()


def havalimani_kodu(db) -> str:
    satir = db.execute(
        "SELECT iata FROM airports ORDER BY (iata = 'IST') DESC, iata LIMIT 1"
    ).fetchone()
    return satir["iata"] if satir else "IST"
