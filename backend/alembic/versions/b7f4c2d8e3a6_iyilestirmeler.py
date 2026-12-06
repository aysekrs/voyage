"""iyileştirmeler: öneri kaynakları, eskime bayrağı, favori şehirler

- trips.options_stale: seyahat bilgileri (bütçe, tarih, kişi, kalkış, ilgi
  alanları) ya da kaydedilen uçuş/otel değişince şehir önerileri eskir;
  arayüz "yeniden hesapla" uyarısı gösterir.
- trip_options.flight_source / accommodation_source / food_source:
  fiyatın kaydedilmiş gerçek veriden mi ('kayitli', 'sehir') yoksa
  tahminden mi ('tahmini') geldiği.
- favorite_destinations: kullanıcının favori şehirleri.

Revision ID: b7f4c2d8e3a6
Revises: a6d3e9f1b2c5
Create Date: 2026-11-30

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "b7f4c2d8e3a6"
down_revision: Union[str, Sequence[str], None] = "a6d3e9f1b2c5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "trips",
        sa.Column("options_stale", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    for sutun in ("flight_source", "accommodation_source", "food_source"):
        op.add_column("trip_options", sa.Column(sutun, sa.String(20), nullable=True))

    op.create_table(
        "favorite_destinations",
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "destination_id",
            sa.Integer(),
            sa.ForeignKey("sehirler.sehir_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("favorite_destinations")
    for sutun in ("flight_source", "accommodation_source", "food_source"):
        op.drop_column("trip_options", sutun)
    op.drop_column("trips", "options_stale")
