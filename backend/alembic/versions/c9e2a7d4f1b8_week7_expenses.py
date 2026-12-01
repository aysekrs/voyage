"""7. hafta (Kişi B): ortak masraf (expenses, expense_shares, settlements)

* trip_members.display_name: hesabı olmayan arkadaş ("misafir") sadece
  görünen adla eklenir; onun user_id'si boştur.
  Not: trip_members tablosu Alembic dışında (A'nın veritabanında elle /
  yerel_veritabani_hazirla.py ile) açıldığı için her adım "yoksa yap"
  mantığıyla yazıldı: id sütunu, id'nin tekilliği ve user_id'nin boş
  olabilmesi ayrı ayrı kontrol edilir.
* expenses: kim ödedi (paid_by_member_id), tutar + para birimi, TL karşılığı
  (amount_try, A'nın kur servisiyle) ve kullanılan kur (exchange_rate).
* expense_shares: masrafın kime ne kadar düştüğü (TL).
* settlements: "ödendi" işaretlenen borç ödemeleri (planda "zaman kalırsa").

Masraf ya da ödemede adı geçen bir kişi tek başına silinemez: önce o
masraflar silinmeli. Seyahat silinince hepsi birlikte silinir (CASCADE).
Kişi bağlantıları bilerek "DEFERRABLE INITIALLY DEFERRED": kontrol işlemin
sonunda (commit'te) yapılır. RESTRICT ya da NO ACTION seyahat silinirken,
masraflar henüz silinmeden kişiyi kontrol edip seyahat silmeyi de
engelliyordu (geçici PostgreSQL'de denendi).

Revision ID: c9e2a7d4f1b8
Revises: b7f4c2d8e3a6
Create Date: 2026-12-01
"""
from typing import Sequence, Union

from alembic import op


revision: str = "c9e2a7d4f1b8"
down_revision: Union[str, Sequence[str], None] = "b7f4c2d8e3a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

KATEGORILER = ("ulasim", "konaklama", "yemek", "aktivite", "alisveris", "diger")


def upgrade() -> None:
    # --- trip_members: misafir üye desteği ---------------------------------
    op.execute("ALTER TABLE trip_members ADD COLUMN IF NOT EXISTS display_name VARCHAR(60)")
    op.execute("""
        DO $$
        DECLARE pk_adi text; pk_sutunlari text[];
        BEGIN
            -- id sütunu yoksa ekle (BIGSERIAL var olan satırları da numaralar)
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                           WHERE table_name = 'trip_members' AND column_name = 'id') THEN
                ALTER TABLE trip_members ADD COLUMN id BIGSERIAL;
            END IF;

            -- Birincil anahtar user_id'yi içeriyorsa (trip_id, user_id) misafir
            -- (user_id boş) eklenemez: anahtarı id'ye taşı, (trip_id, user_id)
            -- tekilliğini ayrı bir kuralla koru.
            SELECT c.conname, array_agg(a.attname::text)
              INTO pk_adi, pk_sutunlari
              FROM pg_constraint c
              JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey)
             WHERE c.conrelid = 'trip_members'::regclass AND c.contype = 'p'
             GROUP BY c.conname;
            IF pk_adi IS NOT NULL AND 'user_id' = ANY (pk_sutunlari) THEN
                EXECUTE format('ALTER TABLE trip_members DROP CONSTRAINT %I', pk_adi);
                pk_adi := NULL;
                CREATE UNIQUE INDEX IF NOT EXISTS ux_trip_members_trip_user
                    ON trip_members (trip_id, user_id);
            END IF;
            IF pk_adi IS NULL THEN
                ALTER TABLE trip_members ADD PRIMARY KEY (id);
            END IF;

            -- id başka bir tablodan referans alınabilsin (PK değilse de tekil olsun)
            IF NOT EXISTS (
                SELECT 1 FROM pg_index i
                JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY (i.indkey)
                WHERE i.indrelid = 'trip_members'::regclass AND i.indisunique
                  AND i.indnatts = 1 AND a.attname = 'id'
            ) THEN
                CREATE UNIQUE INDEX ux_trip_members_id ON trip_members (id);
            END IF;
        END $$;
    """)
    op.execute("ALTER TABLE trip_members ALTER COLUMN user_id DROP NOT NULL")

    kategori_listesi = ", ".join(f"'{k}'" for k in KATEGORILER)
    op.execute(f"""
        CREATE TABLE IF NOT EXISTS expenses (
            id                 BIGSERIAL PRIMARY KEY,
            trip_id            BIGINT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
            paid_by_member_id  BIGINT NOT NULL REFERENCES trip_members(id) DEFERRABLE INITIALLY DEFERRED,
            description        VARCHAR(200) NOT NULL,
            category           VARCHAR(20) NOT NULL DEFAULT 'diger'
                               CHECK (category IN ({kategori_listesi})),
            amount             NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
            currency           CHAR(3) NOT NULL DEFAULT 'TRY',
            exchange_rate      NUMERIC(14, 6) NOT NULL DEFAULT 1,
            amount_try         NUMERIC(12, 2) NOT NULL CHECK (amount_try > 0),
            expense_date       DATE,
            created_by         BIGINT,
            created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_expenses_trip ON expenses(trip_id)")

    op.execute("""
        CREATE TABLE IF NOT EXISTS expense_shares (
            id          BIGSERIAL PRIMARY KEY,
            expense_id  BIGINT NOT NULL REFERENCES expenses(id) ON DELETE CASCADE,
            member_id   BIGINT NOT NULL REFERENCES trip_members(id) DEFERRABLE INITIALLY DEFERRED,
            share_try   NUMERIC(12, 2) NOT NULL CHECK (share_try >= 0),
            UNIQUE (expense_id, member_id)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_expense_shares_member ON expense_shares(member_id)")

    op.execute("""
        CREATE TABLE IF NOT EXISTS settlements (
            id                  BIGSERIAL PRIMARY KEY,
            trip_id             BIGINT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
            debtor_member_id    BIGINT NOT NULL REFERENCES trip_members(id) DEFERRABLE INITIALLY DEFERRED,
            creditor_member_id  BIGINT NOT NULL REFERENCES trip_members(id) DEFERRABLE INITIALLY DEFERRED,
            amount_try          NUMERIC(12, 2) NOT NULL CHECK (amount_try > 0),
            paid_at             DATE NOT NULL DEFAULT CURRENT_DATE,
            created_by          BIGINT,
            created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CHECK (debtor_member_id <> creditor_member_id)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_settlements_trip ON settlements(trip_id)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS settlements")
    op.execute("DROP TABLE IF EXISTS expense_shares")
    op.execute("DROP TABLE IF EXISTS expenses")
    # Misafir üyeler (user_id boş) silinir; display_name sütunu kalkar
    op.execute("DELETE FROM trip_members WHERE user_id IS NULL")
    op.execute("ALTER TABLE trip_members DROP COLUMN IF EXISTS display_name")
