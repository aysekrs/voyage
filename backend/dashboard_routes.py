"""6. Hafta: panel (dashboard) ve seyahat durumu endpoint'leri.

    GET   /dashboard               -> sıradaki seyahat, yaklaşan ve geçmiş seyahatler, sayılar
    PATCH /trips/{trip_id}/status  -> durumu elle değiştir (sadece seyahat sahibi)

Hesaplar trip_durumu.py'de (testli); burada sadece veritabanı ve yetki var.
main.py'deki conn() ve current_user() register() ile içeri verilir.
"""
from datetime import date

from fastapi import Cookie, HTTPException, Path
from pydantic import BaseModel

import trip_durumu


class DurumDegistir(BaseModel):
    status: str


def register(app, conn, current_user):

    @app.get("/dashboard", tags=["Dashboard"])
    def dashboard(voyage_session: str | None = Cookie(default=None)):
        payload, _ = current_user(voyage_session)
        with conn() as db:
            seyahatler = db.execute(
                """
                SELECT t.id, t.title, t.destination, t.selected_destination_id,
                       s.ulke AS country,
                       t.start_date, t.end_date, t.status,
                       t.budget_try, t.people_count, t.origin_city,
                       tm.role
                FROM trips t
                JOIN trip_members tm ON tm.trip_id = t.id
                LEFT JOIN sehirler s ON s.sehir_id = t.selected_destination_id
                WHERE tm.user_id = %s
                """,
                (int(payload["sub"]),),
            ).fetchall()
        return trip_durumu.panoyu_olustur(seyahatler, date.today())

    @app.patch("/trips/{trip_id}/status", tags=["Dashboard"])
    def durum_degistir(
        data: DurumDegistir,
        trip_id: int = Path(gt=0),
        voyage_session: str | None = Cookie(default=None),
    ):
        payload, _ = current_user(voyage_session)
        with conn() as db:
            with db.transaction():
                trip = db.execute(
                    """
                    SELECT t.id, t.selected_destination_id
                    FROM trips t
                    JOIN trip_members tm ON tm.trip_id = t.id
                    WHERE t.id = %s AND tm.user_id = %s AND tm.role = 'owner'
                    FOR UPDATE OF t
                    """,
                    (trip_id, int(payload["sub"])),
                ).fetchone()
                if not trip:
                    raise HTTPException(404, "Seyahat bulunamadı veya yetkiniz yok.")

                hata = trip_durumu.elle_degistirilebilir_mi(
                    data.status, trip["selected_destination_id"] is not None
                )
                if hata:
                    raise HTTPException(422, hata)

                guncel = db.execute(
                    """
                    UPDATE trips SET status = %s, updated_at = NOW()
                    WHERE id = %s
                    RETURNING id, status
                    """,
                    (data.status, trip_id),
                ).fetchone()
        return guncel
