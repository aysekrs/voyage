"""İyileştirmeler: favori şehirler, seyahat katılımcıları, şehir merkezi.

    GET    /favorites                          -> favori şehirlerim
    POST   /favorites/{destination_id}         -> favorilere ekle
    DELETE /favorites/{destination_id}         -> favorilerden çıkar

    GET    /trips/{trip_id}/members            -> seyahatteki kişiler
    POST   /trips/{trip_id}/members            -> e-posta ile kişi ekle (sadece sahip)
    DELETE /trips/{trip_id}/members/{user_id}  -> kişiyi çıkar (sadece sahip)

    GET    /explore/cities/{destination_id}/center -> şehrin orta noktası
           (yerlerin enlem/boylam ortalaması; hava durumu için)

    GET    /trips/{trip_id}/summary            -> yazdırılabilir seyahat özeti için
           seyahat + seçilen şehrin maliyeti + kaydedilen uçuş/otel + kişiler

main.py'deki conn() ve current_user() register() ile içeri verilir.
"""
from datetime import date

from fastapi import Cookie, HTTPException, Path, Request
from pydantic import BaseModel, Field

import trip_durumu
from trip_options import TAHMINI_HAVAYOLU, TAHMINI_OTEL_EKI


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
                SELECT tm.id AS member_id, tm.user_id, u.email, tm.role,
                       tm.display_name, (tm.user_id IS NULL) AS is_guest
                FROM trip_members tm
                -- 7. hafta: hesabı olmayan misafirlerin user_id'si boş (Kişi B)
                LEFT JOIN users u ON u.id = tm.user_id
                WHERE tm.trip_id = %s
                ORDER BY (tm.role = 'owner') DESC, (tm.user_id IS NULL), u.email, tm.display_name
                """,
                (trip_id,),
            ).fetchall()
        return {"my_role": rolum, "my_user_id": ben, "members": kisiler}

    @app.post("/trips/{trip_id}/members", status_code=201, tags=["Trip members"])
    def uye_ekle(
        data: UyeEkle,
        request: Request,
        trip_id: int = Path(gt=0),
        voyage_session: str | None = Cookie(default=None),
    ):
        payload, benim_email = current_user(voyage_session)
        ben = int(payload["sub"])
        # 7. hafta: e-posta deneyerek kimlerin üye olduğunu bulmayı zorlaştır
        import main
        main.enforce_rate_limit(request, "uye_ekle", benim_email, ip_limit=20, account_limit=10)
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
                # 7. hafta (Kişi B): masrafı ya da ödemesi olan kişi çıkarılırsa
                # borç hesabı bozulur; veritabanı da buna izin vermez (RESTRICT).
                from expense_routes import uye_kullaniliyor
                uye = db.execute(
                    "SELECT id FROM trip_members WHERE trip_id = %s AND user_id = %s",
                    (trip_id, user_id),
                ).fetchone()
                if uye and uye_kullaniliyor(db, uye["id"]):
                    raise HTTPException(
                        409, "Bu kişinin masrafı ya da ödemesi var; önce Masraflar'dan onları sil."
                    )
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
                     AND y.fiyat_turu IS DISTINCT FROM 'kapali'
                WHERE s.sehir_id = %s
                GROUP BY s.sehir_id, s.ad, s.ulke
                """,
                (destination_id,),
            ).fetchone()
        if not satir:
            raise HTTPException(404, "Şehir bulunamadı.")
        return satir

    # ---------------- Seyahat özeti (yazdırma) ----------------

    @app.get("/trips/{trip_id}/summary", tags=["Trips"])
    def ozet(
        trip_id: int = Path(gt=0),
        voyage_session: str | None = Cookie(default=None),
    ):
        payload, _ = current_user(voyage_session)
        ben = int(payload["sub"])
        with conn() as db:
            trip = db.execute(
                """
                SELECT t.id, t.title, t.destination, t.selected_destination_id,
                       t.start_date, t.end_date, t.origin_city, t.origin_airport_code,
                       t.budget_try, t.people_count, t.status, tm.role,
                       s.ulke AS country
                FROM trips t
                JOIN trip_members tm ON tm.trip_id = t.id AND tm.user_id = %s
                LEFT JOIN sehirler s ON s.sehir_id = t.selected_destination_id
                WHERE t.id = %s
                """,
                (ben, trip_id),
            ).fetchone()
            if not trip:
                raise HTTPException(404, "Seyahat bulunamadı.")
            trip["status"] = trip_durumu.gorunen_durum(trip["status"], trip["end_date"], date.today())

            secenek = ucuslar = otel = None
            if trip["selected_destination_id"]:
                secenek = db.execute(
                    """
                    SELECT flight_cost, accommodation_cost, food_cost, activity_cost,
                           local_transport_cost, total_cost, remaining_budget,
                           preference_score, budget_fit_score, overall_score,
                           flight_source, accommodation_source, food_source
                    FROM trip_options
                    WHERE trip_id = %s AND destination_id = %s
                    ORDER BY id DESC LIMIT 1
                    """,
                    (trip_id, trip["selected_destination_id"]),
                ).fetchone()
                # Kullanıcının kaydettiği son uçuşlar (tahmini satırlar hariç)
                ucuslar = db.execute(
                    """
                    SELECT DISTINCT ON (direction)
                           direction, airline, from_airport, to_airport,
                           departure_time, arrival_time, price_per_person, currency
                    FROM flights
                    WHERE trip_id = %s AND destination_id = %s
                      AND airline IS DISTINCT FROM %s
                    ORDER BY direction, id DESC
                    """,
                    (trip_id, trip["selected_destination_id"], TAHMINI_HAVAYOLU),
                ).fetchall()
                otel = db.execute(
                    """
                    SELECT hotel_name, stars, nightly_price, currency
                    FROM accommodations
                    WHERE trip_id = %s AND destination_id = %s
                      AND hotel_name NOT LIKE %s
                    ORDER BY id DESC LIMIT 1
                    """,
                    (trip_id, trip["selected_destination_id"], f"%{TAHMINI_OTEL_EKI}"),
                ).fetchone()
            kisiler = db.execute(
                """
                SELECT u.email, tm.role, tm.display_name, (tm.user_id IS NULL) AS is_guest
                FROM trip_members tm
                LEFT JOIN users u ON u.id = tm.user_id
                WHERE tm.trip_id = %s
                ORDER BY (tm.role = 'owner') DESC, (tm.user_id IS NULL), u.email, tm.display_name
                """,
                (trip_id,),
            ).fetchall()
        return {
            "trip": trip,
            "option": secenek,
            "flights": ucuslar or [],
            "accommodation": otel,
            "members": kisiler,
        }

