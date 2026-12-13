"""Ortak altyapı: ayarlar, veritabanı bağlantısı, oturum doğrulama ve istek sınırı.

9. hafta (Ayşe Kıraş): 1200 satırlık main.py üç parçaya ayrıldı:
  cekirdek.py     -> bu dosya; bütün router'ların kullandığı ortak fonksiyonlar
  auth_routes.py  -> kayıt, doğrulama, giriş, çıkış, şifre sıfırlama, hesap silme
  trip_routes.py  -> seyahat CRUD, tercihler, seyahate uçuş/otel kaydetme
main.py yalnızca uygulamayı kurar ve router'ları bağlar. Diğer dosyalar
main.conn / main.current_user gibi adları kullanmaya devam edebilir; main.py
bu adları buradan yeniden dışa verir.
"""
import os, hashlib, hmac, smtplib, ipaddress
from email.utils import formataddr
from email.message import EmailMessage
from jwt.exceptions import InvalidTokenError
import jwt, psycopg
from psycopg.rows import dict_row
from fastapi import HTTPException, Request
from pwdlib import PasswordHash

# .env burada, ayarlar okunmadan ÖNCE yüklenir. (Bölmeden önce main.py'de bu iş
# dolaylı olarak database.py'nin içe aktarılmasıyla yapılıyordu.) Ortamda zaten
# tanımlı değerler (docker compose, Render, CI) .env'dekilerin önüne geçer.
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

DATABASE_URL = os.environ.get("DATABASE_URL", "")
JWT_SECRET = os.environ.get("JWT_SECRET", "")
DEV_MODE = os.environ.get("DEV_MODE", "false").lower() == "true"
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "false").lower() == "true"
JWT_ISSUER = "voyageai-auth"
JWT_AUDIENCE = "voyageai-web"
passwords = PasswordHash.recommended()
DUMMY_HASH = passwords.hash("not-a-real-password")

def conn():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL must be configured")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def _ic_ag_mi(adres: str) -> bool:
    try:
        ip = ipaddress.ip_address(adres)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private


def istemci_ip(request: Request) -> str:
    """İsteği atan tarayıcının IP adresi (istek sınırı için).

    8. hafta: bütün istekler Nuxt üzerinden geldiği için request.client her zaman
    Nuxt'un adresiydi; bir kişi sınırı doldurunca herkes kilitleniyordu. Nuxt asıl
    adresi X-Voyage-Client-IP başlığıyla iletir. Başlığa sadece istek iç ağdan
    (aynı bilgisayar ya da Docker ağı, yani Nuxt) geldiyse güvenilir; dışarıdan
    gelen biri bu başlığı yazarak sınırı atlatamaz. X-Forwarded-For'a hiç güvenilmez."""
    dogrudan = request.client.host if request.client else "unknown"
    vekil = request.headers.get("x-voyage-client-ip", "").strip()
    if vekil and _ic_ag_mi(dogrudan):
        try:
            return str(ipaddress.ip_address(vekil))
        except ValueError:
            pass
    return dogrudan


def enforce_rate_limit(request: Request, action: str, email: str | None = None,
                       ip_limit: int = 30, account_limit: int = 10,
                       window_seconds: int = 60):
    """Database-backed fixed-window limits; do not trust X-Forwarded-For from clients."""
    ip = istemci_ip(request)
    identities = [(f"{action}:ip:{ip}", ip_limit)]
    if email:
        # Hash personal identifiers instead of storing raw email in the limiter table.
        email_key = hmac.new(JWT_SECRET.encode(), email.encode(), hashlib.sha256).hexdigest()
        identities.append((f"{action}:email:{email_key}", account_limit))
    blocked = False
    with conn() as db:
        for key, limit in identities:
            row = db.execute("""
                INSERT INTO auth_rate_limits (rate_key, hits, window_started)
                VALUES (%s, 1, NOW())
                ON CONFLICT (rate_key) DO UPDATE SET
                    hits = CASE WHEN auth_rate_limits.window_started <= NOW() - (%s * INTERVAL '1 second')
                                THEN 1 ELSE auth_rate_limits.hits + 1 END,
                    window_started = CASE WHEN auth_rate_limits.window_started <= NOW() - (%s * INTERVAL '1 second')
                                          THEN NOW() ELSE auth_rate_limits.window_started END
                RETURNING hits
            """, (key, window_seconds, window_seconds)).fetchone()
            if row["hits"] > limit:
                blocked = True
    # Raise after transaction commits; otherwise the limit counters roll back.
    if blocked:
        raise HTTPException(status_code=429, detail="Çok fazla istek. Biraz bekleyip tekrar deneyin.",
                            headers={"Retry-After": str(window_seconds)})


def digest(email, otp):
    return hmac.new(JWT_SECRET.encode(), f"{email}:{otp}".encode(), hashlib.sha256).hexdigest()


def send_otp(email, otp):
    if DEV_MODE:
        print(f"[DEV ONLY] OTP for {email}: {otp}", flush=True)
        return

    host, user, pw = (os.getenv(x, "") for x in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS"))
    if not (host and user and pw):
        raise HTTPException(503, "SMTP yapılandırılmamış.")

    msg = EmailMessage()
    msg["Subject"] = "VoyageAI doğrulama kodu"
    msg["From"] = formataddr(("VoyageAI", os.getenv("SMTP_FROM") or user))
    msg["To"] = email
    msg.set_content(f"Doğrulama kodunuz: {otp}\nKod 10 dakika geçerlidir.")

    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=10) as smtp:
        smtp.starttls()
        smtp.login(user, pw)
        smtp.send_message(msg)




def decode_session(token: str):
    try:
        payload = jwt.decode(
            token, JWT_SECRET, algorithms=["HS256"],
            issuer=JWT_ISSUER, audience=JWT_AUDIENCE,
            options={"require": ["sub", "jti", "sv", "iss", "aud", "iat", "nbf", "exp"]},
        )
        if (not isinstance(payload.get("sub"), str)
                or not payload["sub"].isdigit()
                or not isinstance(payload.get("jti"), str)
                or not payload["jti"]
                or type(payload.get("sv")) is not int):
            raise InvalidTokenError("Invalid session claims")
        return payload
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(401, "Oturum geçersiz.")


def current_user(token):
    if not token:
        raise HTTPException(401, "Oturum açılmamış.")
    payload = decode_session(token)
    with conn() as db:
        if db.execute("SELECT 1 FROM revoked_sessions WHERE jti=%s", (payload["jti"],)).fetchone():
            raise HTTPException(401, "Oturum sonlandırılmış.")
        
        row = db.execute(
            "SELECT email, session_version FROM users WHERE id=%s",
            (int(payload["sub"]),)
        ).fetchone()

        if not row:
            raise HTTPException(401, "Kullanıcı bulunamadı.")

        if payload.get("sv") != row["session_version"]:
            raise HTTPException(401, "Oturum geçersiz. Lütfen yeniden giriş yapın.")

    return payload, row["email"]


def seyahat_uyeligi(db, trip_id: int, user_id: int):
    """Kullanıcının bu seyahatteki üyeliği: {"member_id", "role"}.

    Üye değilse 404 döner (403 değil): başkasının seyahatinin varlığı bile
    belli olmasın. 9. haftada eklenen uç noktalar (bütçe koçu, grup
    uzlaştırıcı, fiş okuma) bunu kullanır."""
    satir = db.execute(
        "SELECT id AS member_id, role FROM trip_members WHERE trip_id = %s AND user_id = %s",
        (trip_id, user_id),
    ).fetchone()
    if not satir:
        raise HTTPException(404, "Seyahat bulunamadı.")
    return satir
