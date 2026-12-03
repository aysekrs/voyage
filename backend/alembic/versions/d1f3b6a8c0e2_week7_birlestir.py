"""7. hafta: Ayşe'nin api_cache ve Nazlı'nın masraf migration'larını birleştir

İkisi de b7f4c2d8e3a6'dan dallandı. Bu boş birleştirme sayesinde
`alembic upgrade head` hangisi önce uygulanmış olursa olsun eksik olanı uygular.

Revision ID: d1f3b6a8c0e2
Revises: c8a1d5e7f2b9, c9e2a7d4f1b8
"""
revision = "d1f3b6a8c0e2"
down_revision = ("c8a1d5e7f2b9", "c9e2a7d4f1b8")
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
