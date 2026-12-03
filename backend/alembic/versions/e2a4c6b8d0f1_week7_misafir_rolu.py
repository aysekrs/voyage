"""7. hafta: trip_members.role kuralına misafir ('guest') eklendi

Bazı veritabanlarında (eski 3. hafta şeması) trip_members_role_check kuralı
yalnızca 'owner' ve 'member'a izin veriyor; Kişi B'nin misafir üyeleri
(role = 'guest', user_id boş) bu yüzden eklenemiyordu (CheckViolation).
Kural varsa kaldırılır ve tabloda zaten bulunan roller + owner/member/guest
ile yeniden kurulur. Kural hiç yoksa da aynı kural eklenir.

Revision ID: e2a4c6b8d0f1
Revises: d1f3b6a8c0e2
"""
from alembic import op

revision = "e2a4c6b8d0f1"
down_revision = "d1f3b6a8c0e2"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        DO $$
        DECLARE izinli text;
        BEGIN
            ALTER TABLE trip_members DROP CONSTRAINT IF EXISTS trip_members_role_check;
            SELECT string_agg(quote_literal(r), ', ')
              INTO izinli
              FROM (SELECT unnest(ARRAY['owner', 'member', 'guest']) AS r
                    UNION
                    SELECT DISTINCT role FROM trip_members WHERE role IS NOT NULL) roller;
            EXECUTE format(
                'ALTER TABLE trip_members ADD CONSTRAINT trip_members_role_check CHECK (role IN (%s))',
                izinli);
        END $$;
    """)


def downgrade():
    # Misafir satırları varken eski kurala dönülemez; kural sadece genişletilmiş
    # halinden 'guest' çıkarılmadan bırakılır (veri kaybı olmasın).
    pass
