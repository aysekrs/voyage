"""9. hafta (Ayşe Kıraş): grup uzlaştırıcı için üye başına ilgi ağırlıkları.

Her seyahat üyesi (misafirler dahil) kendi doğa / yemek / tarih / gece hayatı
ağırlıklarını girer; persona, kişilik testinden gelen ad ("Kültür Kâşifi").
Üye seyahatten çıkarılınca tercihi de silinir.

Revision ID: f3b8d2a6c1e9
Revises: e2a4c6b8d0f1
"""
from alembic import op

revision = "f3b8d2a6c1e9"
down_revision = "e2a4c6b8d0f1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS trip_member_preferences (
            member_id        BIGINT PRIMARY KEY REFERENCES trip_members(id) ON DELETE CASCADE,
            nature_weight    SMALLINT NOT NULL CHECK (nature_weight BETWEEN 0 AND 100),
            food_weight      SMALLINT NOT NULL CHECK (food_weight BETWEEN 0 AND 100),
            history_weight   SMALLINT NOT NULL CHECK (history_weight BETWEEN 0 AND 100),
            nightlife_weight SMALLINT NOT NULL CHECK (nightlife_weight BETWEEN 0 AND 100),
            persona          VARCHAR(60),
            updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT trip_member_preferences_toplam_100
                CHECK (nature_weight + food_weight + history_weight + nightlife_weight = 100)
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS trip_member_preferences")
