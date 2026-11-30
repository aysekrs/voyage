"""İyileştirmeler: favori şehirler, seyahat katılımcıları, şehir merkezi.

    GET    /favorites                          -> favori şehirlerim
    POST   /favorites/{destination_id}         -> favorilere ekle
    DELETE /favorites/{destination_id}         -> favorilerden çıkar

    GET    /trips/{trip_id}/members            -> seyahatteki kişiler
    POST   /trips/{trip_id}/members            -> e-posta ile kişi ekle (sadece sahip)
    DELETE /trips/{trip_id}/members/{user_id}  -> kişiyi çıkar (sadece sahip)

    GET    /explore/cities/{destination_id}/center -> şehrin orta noktası
           (yerlerin enlem/boylam ortalaması; hava durumu için)

main.py'deki conn() ve current_user() register() ile içeri verilir.
"""
from fastapi import Cookie, HTTPException, Path
from pydantic import BaseModel, Field


class UyeEkle(BaseModel):
    email: str = Field(min_length=3, max_length=320)


def _sehir_var_mi(db, destination_id: int) -> bool:
    return db.execute(
        "SELECT 1 FROM sehirler WHERE sehir_id = %s", (destination_id,)
    ).fetchone() is not None


def _rol(db, trip_id: int, user_id: int):
    """Kullanıcının bu seyahatteki rolü ('owner' / 'member') ya da None."""
    satir = db.execute(
        "SELECT role FROM trip_members WHERE trip_id = %s AND user_id = %s",
        (trip_id, user_id),
    ).fetchone()
    return satir["role"] if satir else None


def register(app, conn, current_user):

    # ---------------- Favori şehirler ----------------

    @app.get("/favorites", tags=["Favorites"])
    def favoriler(voyage_session: str | None = Cookie(default=None)):
        payload, _ = current_user(voyage_session)
        with conn() as db:
            return db.execute(
                """
                SELECT f.destination_id, s.ad AS city, s.ulke AS country,
                       f.created_at
                FROM favorite_destinations f
                JOIN sehirler s ON s.sehir_id = f.destination_id
                WHERE f.user_id = %s
                ORDER BY f.created_at DESC
                """,
                (int(payload["sub"]),),
            ).fetchall()

    @app.post("/favorites/{destination_id}", status_code=201, tags=["Favorites"])
    def favori_ekle(
        destination_id: int = Path(gt=0),
        voyage_session: str | None = Cookie(default=None),
    ):
        payload, _ = current_user(voyage_session)
        with conn() as db:
            with db.transaction():
                if not _sehir_var_mi(db, destination_id):
                    raise HTTPException(404, "Şehir bulunamadı.")
                db.execute(
                    """
                    INSERT INTO favorite_destinations (user_id, destination_id)
                    VALUES (%s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    (int(payload["sub"]), destination_id),
                )
        return {"destination_id": destination_id, "favorite": True}

    @app.delete("/favorites/{destination_id}", tags=["Favorites"])
    def favori_cikar(
        destination_id: int = Path(gt=0),
        voyage_session: str | None = Cookie(default=None),
    ):
        payload, _ = current_user(voyage_session)
        with conn() as db:
            with db.transaction():
                db.execute(
                    "DELETE FROM favorite_destinations WHERE user_id = %s AND destination_id = %s",
                    (int(payload["sub"]), destination_id),
                )
        return {"destination_id": destination_id, "favorite": False}

    # ---------------- Seyahat katılımcıları ----------------

    @app.get("/trips/{trip_id}/members", tags=["Trip members"])
    def uyeler(
        trip_id: int = Path(gt=0),
        voyage_session: str | None = Cookie(default=None),
    ):
        payload, _ = current_user(voyage_session)
        ben = int(payload["sub"])
        with conn() as db:
            rolum = _rol(db, trip_id, ben)
            if rolum is None:
                raise HTTPException(404, "Seyahat bulunamadı.")
            kisiler = db.execute(
                """
                SELECT tm.user_id, u.email, tm.role
                FROM trip_members tm
                JOIN users u ON u.id = tm.user_id
                WHERE tm.trip_id = %s
                ORDER BY (tm.role = 'owner') DESC, u.email
                """,
                (trip_id,),
            ).fetchall()
        return {"my_role": rolum, "my_user_id": ben, "members": kisiler}

    @app.post("/trips/{trip_id}/members", status_code=201, tags=["Trip members"])
    def uye_ekle(
        data: UyeEkle,
        trip_id: int = Path(gt=0),
        voyage_session: str | None = Cookie(default=None),
    ):
        payload, _ = current_user(voyage_session)
        ben = int(payload["sub"])
        email = data.email.strip().lower()
        with conn() as db:
            with db.transaction():
                rolum = _rol(db, trip_id, ben)
                if rolum is None:
                    raise HTTPException(404, "Seyahat bulunamadı.")
                if rolum != "owner":
                    raise HTTPException(403, "Kişi eklemeyi sadece seyahat sahibi yapabilir.")
                kisi = db.execute(
                    "SELECT id, email FROM users WHERE lower(email) = %s", (email,)
                ).fetchone()
                if not kisi:
                    raise HTTPException(
                        404, "Bu e-posta ile kayıtlı kullanıcı yok. Önce VoyageAI'a üye olmalı."
                    )
                if _rol(db, trip_id, kisi["id"]) is not None:
                    raise HTTPException(409, "Bu kişi zaten seyahatte.")
                yeni = db.execute(
                    """
                    INSERT INTO trip_members (trip_id, user_id, role)
                    VALUES (%s, %s, 'member')
                    RETURNING user_id, role
                    """,
                    (trip_id, kisi["id"]),
                ).fetchone()
        return {**yeni, "email": kisi["email"]}

    @app.delete("/trips/{trip_id}/members/{user_id}", tags=["Trip members"])
    def uye_cikar(
        trip_id: int = Path(gt=0),
        user_id: int = Path(gt=0),
        voyage_session: str | None = Cookie(default=None),
    ):
        payload, _ = current_user(voyage_session)
        ben = int(payload["sub"])
        with conn() as db:
            with db.transaction():
                rolum = _rol(db, trip_id, ben)
                if rolum is None:
                    raise HTTPException(404, "Seyahat bulunamadı.")
                # Sahip herkesi çıkarabilir; üye sadece kendini (seyahatten ayrılma)
                if rolum != "owner" and user_id != ben:
                    raise HTTPException(403, "Bu kişiyi çıkarma yetkin yok.")
                hedef = _rol(db, trip_id, user_id)
                if hedef is None:
                    raise HTTPException(404, "Bu kişi seyahatte değil.")
                if hedef == "owner":
                    raise HTTPException(422, "Seyahat sahibi çıkarılamaz.")
                db.execute(
                    "DELETE FROM trip_members WHERE trip_id = %s AND user_id = %s",
                    (trip_id, user_id),
                )
        return {"removed": user_id}

    # ---------------- Şehir merkezi (hava durumu için) ----------------

    @app.get("/explore/cities/{destination_id}/center", tags=["Explore"])
    def sehir_merkezi(destination_id: int = Path(gt=0)):
        with conn() as db:
            satir = db.execute(
                """
                SELECT s.sehir_id, s.ad AS city, s.ulke AS country,
                       AVG(y.enlem)::float AS lat, AVG(y.boylam)::float AS lon
                FROM sehirler s
                LEFT JOIN yerler y ON y.sehir_id = s.sehir_id
                     AND y.enlem IS NOT NULL AND y.boylam IS NOT NULL
                WHERE s.sehir_id = %s
                GROUP BY s.sehir_id, s.ad, s.ulke
                """,
                (destination_id,),
            ).fetchone()
        if not satir:
            raise HTTPException(404, "Şehir bulunamadı.")
        return satir
