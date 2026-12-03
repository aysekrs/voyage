"""7. hafta (Ayşe Kıraş): dış API sonuçları için önbellek tablosu

Plan şemasındaki api_cache (key, content, expires_at). Redis yerine bu tablo
kullanılır; şimdilik kur servisi (Frankfurter) yazar.

Revision ID: c8a1d5e7f2b9
Revises: b7f4c2d8e3a6
"""
from alembic import op
import sqlalchemy as sa

revision = "c8a1d5e7f2b9"
down_revision = "b7f4c2d8e3a6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "api_cache",
        sa.Column("key", sa.Text(), primary_key=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    # Süresi dolmuş kayıtları silmek için
    op.create_index("ix_api_cache_expires_at", "api_cache", ["expires_at"])


def downgrade():
    op.drop_index("ix_api_cache_expires_at", table_name="api_cache")
    op.drop_table("api_cache")
