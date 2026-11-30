"""6. hafta (Kişi B): kaydedilen rotalar seyahate bağlanır (itineraries, itinerary_stops)

Kişi B'nin veritabanında bu tablolar 4. haftada sql/hafta4_itineraries.sql ile
açılmıştı; A'nın veritabanında yoktu. Bu yüzden her şey "IF NOT EXISTS" ile
yazıldı: tablo varsa eksik sütunlar eklenir, mevcut kayıtlar silinmez.

Yeni:
* itineraries.trip_id -> trips(id), seyahat silinince rotaları da silinir
* (trip_id, version) tekil: bir seyahatin her rota değişikliği yeni sürüm
* user_request: kullanıcının cümlesi ("müze yerine kafe"),
  user_request_filter: o cümleden çıkan filtre (JSON metni)
* trip_options.ai_explanation_source: açıklama kurallarla mı ("kural")
  LLM ile mi ("llm") yazıldı

Revision ID: f6c2b8e4a1d7
Revises: e5b1c7a9d2f4
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op


revision: str = "f6c2b8e4a1d7"
down_revision: Union[str, Sequence[str], None] = "e5b1c7a9d2f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS itineraries (
            itinerary_id        SERIAL PRIMARY KEY,
            sehir_id            INTEGER NOT NULL REFERENCES sehirler(sehir_id),
            gun_sayisi          INTEGER NOT NULL CHECK (gun_sayisi BETWEEN 1 AND 7),
            gunluk_saat         INTEGER NOT NULL CHECK (gunluk_saat BETWEEN 1 AND 12),
            toplam_mesafe_km    DOUBLE PRECISION NOT NULL DEFAULT 0,
            olusturulma_tarihi  TIMESTAMP NOT NULL DEFAULT NOW()
        )
    """)
    for sutun in (
        "trip_id BIGINT",
        "version INTEGER NOT NULL DEFAULT 1",
        "algorithm VARCHAR(80)",
        "user_request_filter TEXT",
        "user_request TEXT",
        "toplam_yol_dk INTEGER",
        "created_by BIGINT",
    ):
        op.execute(f"ALTER TABLE itineraries ADD COLUMN IF NOT EXISTS {sutun}")

    # Seyahat silinince rotaları da silinsin (kısıt yoksa ekle)
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'itineraries_trip_id_fkey'
            ) THEN
                -- Silinmiş seyahatlere ait eski kayıtlar kısıtı bozmasın
                DELETE FROM itineraries i
                WHERE i.trip_id IS NOT NULL
                  AND NOT EXISTS (SELECT 1 FROM trips t WHERE t.id = i.trip_id);
                ALTER TABLE itineraries
                    ADD CONSTRAINT itineraries_trip_id_fkey
                    FOREIGN KEY (trip_id) REFERENCES trips(id) ON DELETE CASCADE;
            END IF;
        END $$;
    """)
    op.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS ux_itineraries_trip_version
        ON itineraries (trip_id, version) WHERE trip_id IS NOT NULL
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_itineraries_sehir ON itineraries(sehir_id)")

    op.execute("""
        CREATE TABLE IF NOT EXISTS itinerary_stops (
            id                  SERIAL PRIMARY KEY,
            itinerary_id        INTEGER NOT NULL REFERENCES itineraries(itinerary_id) ON DELETE CASCADE,
            yer_id              INTEGER NOT NULL REFERENCES yerler(yer_id),
            gun_no              INTEGER NOT NULL CHECK (gun_no >= 1),
            sira                INTEGER NOT NULL CHECK (sira >= 1),
            ziyaret_suresi      INTEGER NOT NULL,
            onceki_duraktan_km  DOUBLE PRECISION NOT NULL DEFAULT 0,
            UNIQUE (itinerary_id, gun_no, sira)
        )
    """)
    op.execute("ALTER TABLE itinerary_stops ADD COLUMN IF NOT EXISTS yol_suresi_dk INTEGER")
    op.execute("CREATE INDEX IF NOT EXISTS ix_itinerary_stops_itinerary ON itinerary_stops(itinerary_id)")

    op.execute("ALTER TABLE trip_options ADD COLUMN IF NOT EXISTS ai_explanation_source TEXT")


def downgrade() -> None:
    # Tabloların kendisi B'nin 4. hafta verisi; geri alırken sadece 6. hafta eklentileri kalkar.
    op.execute("ALTER TABLE trip_options DROP COLUMN IF EXISTS ai_explanation_source")
    op.execute("DROP INDEX IF EXISTS ux_itineraries_trip_version")
    op.execute("ALTER TABLE itineraries DROP CONSTRAINT IF EXISTS itineraries_trip_id_fkey")
    op.execute("ALTER TABLE itineraries DROP COLUMN IF EXISTS user_request")
    op.execute("ALTER TABLE itineraries DROP COLUMN IF EXISTS created_by")
