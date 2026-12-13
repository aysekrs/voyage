"""Seyahat API'si (Kişi A): seyahat CRUD, tercih ağırlıkları ve seyahate
uçuş/otel kaydetme.

Seyahati açan kişi trip_members'a otomatik eklenir; her istekte seyahatin
sahibi ya da üyesi olunup olunmadığı kontrol edilir (bkz. tests/test_erisim.py).
"""
from datetime import datetime
from decimal import Decimal
from typing import Literal
from fastapi import APIRouter, HTTPException, Request, Cookie
from pydantic import BaseModel, Field
from cekirdek import (
    conn, enforce_rate_limit,
    current_user,
)

router = APIRouter(tags=["trips"])


from datetime import date
from pydantic import model_validator


class TripCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    # Boş bırakılabilir: AI asistanı seyahati şehir seçmeden oluşturur,
    # şehir 5. haftadaki öneri ekranından seçilir.
    destination: str | None = Field(default=None, max_length=150)
    # Kullanıcının AI'a yazdığı cümle (varsa)
    user_text: str | None = Field(default=None, max_length=2000)
    start_date: date
    end_date: date

    origin_city: str = Field(min_length=1, max_length=150)
    origin_airport_code: str = Field(min_length=1, max_length=10)
    budget_try: float = Field(gt=0)
    people_count: int = Field(gt=0)

    nature_weight: int = Field(ge=0, le=100)
    food_weight: int = Field(ge=0, le=100)
    history_weight: int = Field(ge=0, le=100)
    nightlife_weight: int = Field(ge=0, le=100)

    @model_validator(mode="after")
    def check_trip(self):
        if self.end_date <= self.start_date:
            raise ValueError(
                "Bitiş tarihi başlangıç tarihinden sonra olmalıdır."
            )

        if not self.origin_city.strip():
            raise ValueError("Çıkış şehri boş olamaz.")

        if not self.origin_airport_code.strip():
            raise ValueError("Havalimanı kodu boş olamaz.")

        total = (
            self.nature_weight
            + self.food_weight
            + self.history_weight
            + self.nightlife_weight
        )

        if total != 100:
            raise ValueError(
                "Dört ilgi ağırlığının toplamı 100 olmalıdır."
            )

        return self


def check_origin_airport(db, code: str) -> None:
    """Kalkış havalimanı kodu airports tablosunda olmalı (var olmayan kod girilemesin)."""
    from airport_routes import havalimani_getir
    if not havalimani_getir(db, code):
        raise HTTPException(
            422,
            f"'{code.strip().upper()}' geçerli bir havalimanı kodu değil. Listeden bir havalimanı seçin.",
        )


def find_destination_id(db, destination_name: str) -> int:
    """Seçilen şehri veritabanından bul; şehir ID'sini sabit kodlama."""
    name = destination_name.strip()
    row = db.execute(
        "SELECT sehir_id FROM sehirler WHERE LOWER(TRIM(ad)) = LOWER(%s) ORDER BY sehir_id LIMIT 1",
        (name,),
    ).fetchone()
    if not row:
        raise HTTPException(422, f"'{name}' şehri şehirler veritabanında bulunamadı.")
    return row["sehir_id"]


@router.post("/trips", status_code=201)
def create_trip(
    data: TripCreate,
    request: Request,
    voyage_session: str | None = Cookie(default=None)
):
    payload, email = current_user(voyage_session)
    user_id = int(payload["sub"])
    # 7. hafta: dakikada en fazla 20 seyahat (hesap başına)
    enforce_rate_limit(request, "seyahat_olustur", email, ip_limit=40, account_limit=20)

    with conn() as db:
        with db.transaction():
            check_origin_airport(db, data.origin_airport_code)
            destination = (data.destination or "").strip() or None
            destination_id = (
                find_destination_id(db, destination) if destination else None
            )
            trip = db.execute(
                """
                INSERT INTO trips (
                    user_id, title, destination,
                    start_date, end_date,
                    origin_city, origin_airport_code,
                    budget_try, people_count, selected_destination_id,
                    user_text, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    user_id,
                    data.title.strip(),
                    destination,
                    data.start_date,
                    data.end_date,
                    data.origin_city.strip(),
                    data.origin_airport_code.strip().upper(),
                    data.budget_try,
                    data.people_count,
                    destination_id,
                    data.user_text,
                    trip_durumu.baslangic_durumu(destination_id is not None),
                ),
            ).fetchone()

            db.execute(
                """
                INSERT INTO trip_members (trip_id, user_id, role)
                VALUES (%s, %s, 'owner')
                """,
                (trip["id"], user_id),
            )

            db.execute(
                """
                INSERT INTO trip_preferences (
                    trip_id,
                    nature_weight,
                    food_weight,
                    history_weight,
                    nightlife_weight
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    trip["id"],
                    data.nature_weight,
                    data.food_weight,
                    data.history_weight,
                    data.nightlife_weight,
                ),
            )

    return trip


@router.get("/trips")
def list_trips(
    voyage_session: str | None = Cookie(default=None)
):
    payload, _ = current_user(voyage_session)
    user_id = int(payload["sub"])

    with conn() as db:
        trips = db.execute(
            """
            SELECT
                t.id,
                t.title,
                t.destination,
                t.start_date,
                t.end_date,
                t.created_at,
                t.status,
                t.selected_destination_id,
                tm.role
            FROM trips t
            JOIN trip_members tm ON tm.trip_id = t.id
            WHERE tm.user_id = %s
            ORDER BY t.created_at DESC, t.id DESC
            """,
            (user_id,)
        ).fetchall()

    bugun = date.today()
    for trip in trips:
        trip["status"] = trip_durumu.gorunen_durum(trip["status"], trip["end_date"], bugun)
    return {"trips": trips}

from fastapi import Path
import trip_durumu

@router.get("/trips/{trip_id}")
def get_trip(
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None)
):
    payload, _ = current_user(voyage_session)

    with conn() as db:
        trip = db.execute("""
            
SELECT
    t.*,
    tm.role,
    tp.nature_weight,
    tp.food_weight,
    tp.history_weight,
    tp.nightlife_weight
FROM trips t
JOIN trip_members tm ON tm.trip_id = t.id
LEFT JOIN trip_preferences tp ON tp.trip_id = t.id
WHERE t.id = %s AND tm.user_id = %s

        """, (trip_id, int(payload["sub"]))).fetchone()

    if not trip:
        raise HTTPException(404, "Seyahat bulunamadı.")

    trip["status"] = trip_durumu.gorunen_durum(trip["status"], trip["end_date"], date.today())
    return trip



@router.put("/trips/{trip_id}")
def update_trip(
    trip_id: int,
    data: TripCreate,
    voyage_session: str | None = Cookie(default=None)
):
    payload, _ = current_user(voyage_session)
    user_id = int(payload["sub"])

    with conn() as db:
        with db.transaction():
            check_origin_airport(db, data.origin_airport_code)
            destination = (data.destination or "").strip() or None
            destination_id = (
                find_destination_id(db, destination) if destination else None
            )
            trip = db.execute(
                """
                UPDATE trips
                SET title = %s,
                    destination = %s,
                    start_date = %s,
                    end_date = %s,
                    origin_city = %s,
                    origin_airport_code = %s,
                    budget_try = %s,
                    people_count = %s,
                    selected_destination_id = %s,
                    status = CASE
                        WHEN %s::bigint IS NULL THEN 'taslak'
                        WHEN status = 'taslak' THEN 'planlandı'
                        ELSE status
                    END,
                    -- Tarih/bütçe/kişi değişti: kayıtlı öneriler artık eski
                    options_stale = true,
                    updated_at = NOW()
                WHERE id = %s
                  AND EXISTS (
                      SELECT 1 FROM trip_members
                      WHERE trip_id = trips.id
                        AND user_id = %s
                        AND role = 'owner'
                  )
                RETURNING *
                """,
                (
                    data.title.strip(),
                    destination,
                    data.start_date,
                    data.end_date,
                    data.origin_city.strip(),
                    data.origin_airport_code.strip().upper(),
                    data.budget_try,
                    data.people_count,
                    destination_id,
                    destination_id,  # durum için (CASE)
                    trip_id,
                    user_id,
                ),
            ).fetchone()

            if not trip:
                raise HTTPException(
                    status_code=404,
                    detail="Seyahat bulunamadı veya yetkiniz yok."
                )

            db.execute(
                """
                INSERT INTO trip_preferences (
                    trip_id,
                    nature_weight,
                    food_weight,
                    history_weight,
                    nightlife_weight
                )
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (trip_id)
                DO UPDATE SET
                    nature_weight = EXCLUDED.nature_weight,
                    food_weight = EXCLUDED.food_weight,
                    history_weight = EXCLUDED.history_weight,
                    nightlife_weight = EXCLUDED.nightlife_weight,
                    updated_at = NOW()
                """,
                (
                    trip_id,
                    data.nature_weight,
                    data.food_weight,
                    data.history_weight,
                    data.nightlife_weight,
                ),
            )

    return trip



@router.delete("/trips/{trip_id}")
def delete_trip(
    trip_id: int,
    voyage_session: str | None = Cookie(default=None)
):
    payload, _ = current_user(voyage_session)
    user_id = int(payload["sub"])

    with conn() as db:
        deleted = db.execute("""
            DELETE FROM trips
            WHERE id = %s
              AND EXISTS (
                  SELECT 1 FROM trip_members
                  WHERE trip_id = trips.id
                    AND user_id = %s
                    AND role = 'owner'
              )
            RETURNING id
        """, (trip_id, user_id)).fetchone()

        if not deleted:
            raise HTTPException(404, "Seyahat bulunamadı veya yetkiniz yok.")

        db.commit()

    return {"ok": True, "deleted_trip_id": deleted["id"]}
from pydantic import BaseModel, Field


class PreferencesUpdate(BaseModel):
    nature_score: int = Field(ge=0, le=100)
    food_score: int = Field(ge=0, le=100)
    history_score: int = Field(ge=0, le=100)
    nightlife_score: int = Field(ge=0, le=100)


@router.get("/preferences")
def get_preferences(
    voyage_session: str | None = Cookie(default=None)
):
    payload, _ = current_user(voyage_session)
    user_id = int(payload["sub"])

    with conn() as db:
        row = db.execute(
            """
            SELECT nature_score, food_score,
                   history_score, nightlife_score, updated_at
            FROM preferences
            WHERE user_id = %s
            """,
            (user_id,)
        ).fetchone()

    if not row:
        return {
            "nature_score": 0,
            "food_score": 0,
            "history_score": 0,
            "nightlife_score": 0,
            "updated_at": None
        }

    return row


@router.put("/preferences")
def update_preferences(
    data: PreferencesUpdate,
    voyage_session: str | None = Cookie(default=None)
):
    payload, _ = current_user(voyage_session)
    user_id = int(payload["sub"])

    with conn() as db:
        row = db.execute(
            """
            INSERT INTO preferences (
                user_id, nature_score, food_score,
                history_score, nightlife_score
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (user_id)
            DO UPDATE SET
                nature_score = EXCLUDED.nature_score,
                food_score = EXCLUDED.food_score,
                history_score = EXCLUDED.history_score,
                nightlife_score = EXCLUDED.nightlife_score,
                updated_at = NOW()
            RETURNING nature_score, food_score,
                      history_score, nightlife_score, updated_at
            """,
            (
                user_id,
                data.nature_score,
                data.food_score,
                data.history_score,
                data.nightlife_score
            )
        ).fetchone()

        # Tercih puanları değişti: kullanıcının seyahatlerindeki öneri puanları eski
        db.execute(
            """
            UPDATE trips SET options_stale = true
            WHERE id IN (SELECT trip_id FROM trip_members
                         WHERE user_id = %s AND role = 'owner')
            """,
            (user_id,),
        )

        db.commit()

    return row

# 4. Hafta - Seyahate ucus secenegi kaydetme
class FlightSave(BaseModel):
    destination_id: int = Field(gt=0)
    direction: Literal["outbound", "return"]
    airline: str | None = Field(default=None, max_length=150)
    from_airport: str | None = Field(default=None, max_length=10)
    to_airport: str | None = Field(default=None, max_length=10)
    departure_time: datetime | None = None
    arrival_time: datetime | None = None
    price_per_person: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    data_source: Literal["real", "mock"]


@router.post("/trips/{trip_id}/flights", status_code=201)
def save_trip_flight(
    data: FlightSave,
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None)
):
    payload, _ = current_user(voyage_session)
    user_id = int(payload["sub"])

    with conn() as db:
        with db.transaction():
            authorized = db.execute(
                """
                SELECT 1 FROM trip_members
                WHERE trip_id = %s AND user_id = %s AND role = 'owner'
                """,
                (trip_id, user_id)
            ).fetchone()

            if not authorized:
                raise HTTPException(404, "Seyahat bulunamadı veya kayıt yetkiniz yok.")

            destination = db.execute(
                "SELECT 1 FROM sehirler WHERE sehir_id = %s",
                (data.destination_id,)
            ).fetchone()
            if not destination:
                raise HTTPException(422, "Seçilen şehir bulunamadı.")

            flight = db.execute(
                """
                INSERT INTO flights (
                    trip_id, destination_id, direction, airline,
                    from_airport, to_airport, departure_time, arrival_time,
                    price_per_person, currency, data_source
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    trip_id, data.destination_id, data.direction,
                    data.airline,
                    data.from_airport.upper() if data.from_airport else None,
                    data.to_airport.upper() if data.to_airport else None,
                    data.departure_time, data.arrival_time,
                    data.price_per_person,
                    data.currency.upper() if data.currency else None,
                    data.data_source
                )
            ).fetchone()
            # Yeni uçuş önerilerdeki fiyatları değiştirir
            db.execute("UPDATE trips SET options_stale = true WHERE id = %s", (trip_id,))

    return flight


# 4. Hafta - Seyahate otel secenegi kaydetme
class AccommodationSave(BaseModel):
    destination_id: int = Field(gt=0)
    hotel_name: str = Field(min_length=1, max_length=200)
    stars: int | None = Field(default=None, ge=0, le=5)
    nightly_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    data_source: Literal["real", "mock"]


@router.post("/trips/{trip_id}/accommodations", status_code=201)
def save_trip_accommodation(
    data: AccommodationSave,
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None)
):
    payload, _ = current_user(voyage_session)
    user_id = int(payload["sub"])
    hotel_name = data.hotel_name.strip()
    if not hotel_name:
        raise HTTPException(422, "Otel adı boş olamaz.")

    with conn() as db:
        with db.transaction():
            authorized = db.execute(
                """
                SELECT 1 FROM trip_members
                WHERE trip_id = %s AND user_id = %s AND role = 'owner'
                """,
                (trip_id, user_id)
            ).fetchone()

            if not authorized:
                raise HTTPException(404, "Seyahat bulunamadı veya kayıt yetkiniz yok.")

            destination = db.execute(
                "SELECT 1 FROM sehirler WHERE sehir_id = %s",
                (data.destination_id,)
            ).fetchone()
            if not destination:
                raise HTTPException(422, "Seçilen şehir bulunamadı.")

            accommodation = db.execute(
                """
                INSERT INTO accommodations (
                    trip_id, destination_id, hotel_name, stars,
                    nightly_price, currency, data_source
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    trip_id, data.destination_id, hotel_name, data.stars,
                    data.nightly_price,
                    data.currency.upper() if data.currency else None,
                    data.data_source
                )
            ).fetchone()
            # Yeni otel önerilerdeki fiyatları değiştirir
            db.execute("UPDATE trips SET options_stale = true WHERE id = %s", (trip_id,))

    return accommodation
