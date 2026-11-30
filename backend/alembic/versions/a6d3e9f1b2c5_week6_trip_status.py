"""week6 trip status: taslak / planlandı / tamamlandı

Eski varsayılan 'planning' değeri, şehri seçilmiş seyahatlerde 'planlandı',
seçilmemişlerde 'taslak' olur. Bundan sonra sadece üç değer kabul edilir.

Revision ID: a6d3e9f1b2c5
Revises: f6c2b8e4a1d7
Create Date: 2026-11-30

"""
from typing import Sequence, Union

from alembic import op


revision: str = "a6d3e9f1b2c5"
down_revision: Union[str, Sequence[str], None] = "f6c2b8e4a1d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE trips
        SET status = CASE
            WHEN selected_destination_id IS NULL THEN 'taslak'
            ELSE 'planlandı'
        END
        WHERE status IS NULL OR status NOT IN ('taslak', 'planlandı', 'tamamlandı')
        """
    )
    op.alter_column("trips", "status", server_default="taslak")
    op.create_check_constraint(
        "trips_status_check",
        "trips",
        "status IN ('taslak', 'planlandı', 'tamamlandı')",
    )


def downgrade() -> None:
    op.drop_constraint("trips_status_check", "trips", type_="check")
    op.alter_column("trips", "status", server_default="planning")
