"""Kimlik doğrulama API'si (Kişi A): kayıt + e-posta kodu, giriş, çıkış,
şifre sıfırlama, hesap silme, /auth/me ve /health.

Şifreler Argon2 ile hash'lenir (pwdlib). Oturum, HttpOnly çerezde taşınan bir
JWT'dir; çıkışta jti revoked_sessions tablosuna yazılır, şifre değişince
users.session_version artar ve eski bütün oturumlar geçersiz olur.
"""
import secrets, hmac
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import APIRouter, HTTPException, Response, Request, Cookie
from pydantic import BaseModel, EmailStr, Field
from cekirdek import (
    JWT_SECRET, COOKIE_SECURE,
    JWT_ISSUER, JWT_AUDIENCE, passwords, DUMMY_HASH,
    conn, enforce_rate_limit,
    digest, send_otp, decode_session, current_user,
)

router = APIRouter(tags=["auth"])


class Register(BaseModel):
    email: EmailStr
    sifre: str = Field(min_length=8, max_length=128)
    kvkk_onay: bool

class Verify(BaseModel):
    email: EmailStr
    kod: str = Field(pattern=r"^\d{6}$")

class Login(BaseModel):
    email: EmailStr
    sifre: str
    beniHatirla: bool = False
    
class HesapSil(BaseModel):
    sifre: str


@router.get("/health")
def health():
    with conn() as db:
        db.execute("SELECT 1").fetchone()
    return {"ok": True}

class PasswordResetRequest(BaseModel):
    email: EmailStr


@router.post("/auth/password-reset/request")
def password_reset_request(data: PasswordResetRequest, request: Request):
    email = str(data.email).strip().lower()
    enforce_rate_limit(request, "reset_request", email, ip_limit=12, account_limit=5)

    # Kullanıcı varlığını dışarıya açıklamıyoruz.
    success_message = {
        "message": "E-posta kayıtlıysa şifre sıfırlama kodu gönderilecektir."
    }

    with conn() as db:
        user = db.execute(
            "SELECT email FROM users WHERE email = %s",
            (email,)
        ).fetchone()

        if not user:
            return success_message

        # Enforce cooldown in the database, not just in the browser timer.
        existing = db.execute(
            "SELECT created_at FROM password_resets WHERE email=%s FOR UPDATE", (email,)
        ).fetchone()
        if existing and existing["created_at"] > datetime.now(timezone.utc) - timedelta(seconds=60):
            return success_message

        # Önceki kodu geçersiz kılacak yeni bir kod oluştur.
        otp = f"{secrets.randbelow(1000000):06d}"
        otp_hash = digest(email, otp)
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

        db.execute(
            """
            INSERT INTO password_resets
                (email, otp_hash, expires_at, attempts)
            VALUES (%s, %s, %s, 0)
            ON CONFLICT (email)
            DO UPDATE SET
                otp_hash = EXCLUDED.otp_hash,
                expires_at = EXCLUDED.expires_at,
                attempts = 0,
                created_at = NOW()
            """,
            (email, otp_hash, expires_at)
        )
        db.commit()

        
    try:
        send_otp(email, otp)
    except Exception as e:
        print(f"OTP gönderim hatası: {type(e).__name__}: {e}", flush=True)

        # Gönderilemeyen kodu kullanılabilir bırakma.
        with conn() as db:
            db.execute(
                "DELETE FROM password_resets WHERE email = %s AND otp_hash = %s",
                (email, otp_hash)
            )
            db.commit()

        raise HTTPException(
            status_code=503,
            detail="Şifre sıfırlama e-postası gönderilemedi."
        )

    return success_message



class PasswordResetConfirm(BaseModel):
    email: EmailStr
    kod: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    yeniSifre: str = Field(min_length=8, max_length=128)


@router.post("/auth/password-reset/confirm")
def password_reset_confirm(data: PasswordResetConfirm, request: Request):
    email = str(data.email).strip().lower()
    enforce_rate_limit(request, "reset_confirm", email, ip_limit=30, account_limit=12)

    # Kayıt ekranındaki şifre kurallarıyla uyumlu.
    if not any(c.isupper() for c in data.yeniSifre) or not any(
        c.islower() for c in data.yeniSifre
    ):
        raise HTTPException(422, "Şifre büyük ve küçük harf içermeli.")

    with conn() as db:
        row = db.execute(
            """
            SELECT otp_hash, expires_at, attempts
            FROM password_resets
            WHERE email = %s
            FOR UPDATE
            """,
            (email,),
        ).fetchone()

        if (
            not row
            or row["expires_at"] <= datetime.now(timezone.utc)
            or row["attempts"] >= 5
        ):
            raise HTTPException(400, "Kod geçersiz veya süresi dolmuş.")

        if not hmac.compare_digest(row["otp_hash"], digest(email, data.kod)):
            db.execute(
                """
                UPDATE password_resets
                SET attempts = attempts + 1
                WHERE email = %s
                """,
                (email,),
            )
            db.commit()
            raise HTTPException(400, "Doğrulama kodu hatalı.")

        yeni_hash = passwords.hash(data.yeniSifre)

        db.execute(
            """
            UPDATE users
            SET password_hash = %s,
                failed_logins = 0,
                locked_until = NULL,
                session_version = session_version + 1
            WHERE email = %s
            """,
            (yeni_hash, email),
        )

        db.execute(
            "DELETE FROM password_resets WHERE email = %s",
            (email,),
        )

    return {"message": "Şifreniz başarıyla güncellendi. Yeniden giriş yapabilirsiniz."}



@router.post("/auth/register")
def register(data: Register, request: Request):
    enforce_rate_limit(request, "register", str(data.email).lower(), ip_limit=12, account_limit=5)
    if not data.kvkk_onay:
        raise HTTPException(422, "KVKK onayı gerekli.")
    if not any(c.isupper() for c in data.sifre) or not any(c.islower() for c in data.sifre):
        raise HTTPException(422, "Şifre büyük ve küçük harf içermeli.")
    email = data.email.lower()
    with conn() as db:
        if db.execute("SELECT 1 FROM users WHERE email=%s", (email,)).fetchone():
            raise HTTPException(409, "Bu e-posta zaten kayıtlı.")

    otp = f"{secrets.randbelow(1000000):06d}"
    hashed = passwords.hash(data.sifre)
    # Send before inserting; if SMTP fails, do not leave a misleading pending record.
    send_otp(email, otp)

    with conn() as db:
        db.execute(
            """
            INSERT INTO pending_signups
                (email, password_hash, otp_hash, expires_at, kvkk_onay)
            VALUES
                (%s, %s, %s, NOW() + INTERVAL '10 minutes', %s)
            ON CONFLICT (email) DO UPDATE SET
                password_hash = EXCLUDED.password_hash,
                otp_hash = EXCLUDED.otp_hash,
                expires_at = EXCLUDED.expires_at,
                kvkk_onay = EXCLUDED.kvkk_onay,
                attempts = 0
            """,
            (email, hashed, digest(email, otp), data.kvkk_onay),
        )

    return {"message": "Doğrulama kodu gönderildi."}

@router.post("/auth/verify")
def verify(data: Verify, request: Request):
    email = data.email.lower()
    enforce_rate_limit(request, "verify", email, ip_limit=30, account_limit=12)
    with conn() as db:
        row = db.execute("SELECT * FROM pending_signups WHERE email=%s FOR UPDATE", (email,)).fetchone()
        if not row or row["expires_at"] < datetime.now(timezone.utc) or row["attempts"] >= 5:
            raise HTTPException(400, "Kod geçersiz veya süresi dolmuş.")
        if not hmac.compare_digest(row["otp_hash"], digest(email, data.kod)):
            db.execute("UPDATE pending_signups SET attempts=attempts+1 WHERE email=%s", (email,))
            db.commit()
            raise HTTPException(400, "Doğrulama kodu hatalı.")
        if db.execute("SELECT 1 FROM users WHERE email=%s", (email,)).fetchone():
            raise HTTPException(409, "Hesap zaten mevcut.")

        db.execute(
            """
            INSERT INTO users
                (email, password_hash, kvkk_onay, kvkk_onay_tarihi)
            VALUES
                (%s, %s, %s, NOW())
            """,
            (email, row["password_hash"], row["kvkk_onay"]),
        )
        db.execute("DELETE FROM pending_signups WHERE email=%s", (email,))

    return {"message": "E-posta doğrulandı. Giriş yapabilirsiniz."}

@router.post("/auth/login")
def login(data: Login, response: Response, request: Request):
    email = data.email.lower()
    enforce_rate_limit(request, "login", email, ip_limit=30, account_limit=12)
    with conn() as db:
        row = db.execute("SELECT * FROM users WHERE email=%s FOR UPDATE", (email,)).fetchone()
        if row and row["locked_until"] and row["locked_until"] > datetime.now(timezone.utc):
            raise HTTPException(423, "Çok fazla hatalı giriş. Daha sonra tekrar deneyin.")
        valid = passwords.verify(data.sifre, row["password_hash"] if row else DUMMY_HASH)
        if not row or not valid:
            if row:
                db.execute("""UPDATE users SET failed_logins=failed_logins+1,
                              locked_until=CASE WHEN failed_logins+1>=5 THEN NOW()+INTERVAL '15 minutes'
                              ELSE NULL END WHERE id=%s""", (row["id"],))
            db.commit()
            raise HTTPException(401, "E-posta veya şifre hatalı.")
        db.execute("UPDATE users SET failed_logins=0, locked_until=NULL WHERE id=%s", (row["id"],))
    lifetime = 86400

    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(row["id"]),
            "jti": secrets.token_urlsafe(24),
            "sv": row["session_version"],
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "iat": now,
            "nbf": now,
            "exp": now + timedelta(seconds=lifetime),
        },
        JWT_SECRET,
        algorithm="HS256",
    )

    response.set_cookie(
        "voyage_session",
        token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=lifetime,
        path="/",
    )

    return {"kullanici": email}





@router.delete("/auth/account")
def delete_account(
    data: HesapSil,
    response: Response,
    voyage_session: str | None = Cookie(default=None)
):
    payload, email = current_user(voyage_session)
    user_id = int(payload["sub"])

    with conn() as db:
        row = db.execute(
            "SELECT password_hash FROM users WHERE id=%s FOR UPDATE",
            (user_id,)
        ).fetchone()

        if not row:
            raise HTTPException(401, "Kullanıcı bulunamadı.")

        if not passwords.verify(data.sifre, row["password_hash"]):
            raise HTTPException(400, "Mevcut şifreniz hatalı.")

        db.execute(
            "DELETE FROM users WHERE id=%s",
            (user_id,)
        )

    response.delete_cookie("voyage_session", path="/")

    return {
        "success": True,
        "message": "Hesabınız silindi."
    }


@router.get("/auth/me")
def me(voyage_session: str | None = Cookie(default=None)):
    payload, email = current_user(voyage_session)

    with conn() as db:
        row = db.execute(
            """
            SELECT email, created_at, kvkk_onay, kvkk_onay_tarihi
            FROM users
            WHERE id = %s
            """,
            (int(payload["sub"]),)
        ).fetchone()

    if not row:
        raise HTTPException(404, "Kullanıcı bulunamadı.")

    return {
        "kullanici": row["email"],
        "email": row["email"],
        "olusturulma": row["created_at"].isoformat(),
        "kvkkOnay": row["kvkk_onay"],
        "kvkkOnayTarihi": (
            row["kvkk_onay_tarihi"].isoformat()
            if row["kvkk_onay_tarihi"]
            else None
        )
    }



@router.post("/auth/logout")
def logout(response: Response, voyage_session: str | None = Cookie(default=None)):
    if voyage_session:
        try:
            payload = decode_session(voyage_session)
            with conn() as db:
                db.execute("INSERT INTO revoked_sessions(jti,expires_at) VALUES(%s,to_timestamp(%s)) ON CONFLICT DO NOTHING",
                           (payload["jti"], payload["exp"]))
        except HTTPException:
            pass
    response.delete_cookie("voyage_session", path="/")
    return {"message": "Çıkış yapıldı."}

class Resend(BaseModel):
    email: EmailStr

@router.post("/auth/resend")
def resend(data: Resend, request: Request):
    email = data.email.lower()
    enforce_rate_limit(request, "resend", email, ip_limit=12, account_limit=5)
    with conn() as db:
        row = db.execute("SELECT created_at, expires_at FROM pending_signups WHERE email=%s", (email,)).fetchone()
        if not row:
            raise HTTPException(400, "Önce kayıt formunu doldurun.")
        # A simple rate limit; production requires a dedicated resend timestamp.
        if row["expires_at"] > datetime.now(timezone.utc) + timedelta(minutes=9):
            raise HTTPException(429, "Yeni kod istemeden önce biraz bekleyin.")
    otp = f"{secrets.randbelow(1000000):06d}"
    send_otp(email, otp)
    with conn() as db:
        db.execute("""UPDATE pending_signups SET otp_hash=%s, expires_at=NOW()+INTERVAL '10 minutes',
                      attempts=0 WHERE email=%s""", (digest(email, otp), email))
    return {"message": "Yeni doğrulama kodu gönderildi."}
