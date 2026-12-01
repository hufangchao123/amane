"""merge: 上游 v0.31.0 评分十分制与 _LTX 重投影

Revision ID: 11438e23837d
Revises: 8e4c1a6b2d70, e23ae9ca4a36
Create Date: 2026-12-02 00:00:28.254905
"""

from collections.abc import Sequence

# revision identifiers, used by Alembic
revision: str = "11438e23837d"
down_revision: str | None = ("8e4c1a6b2d70", "e23ae9ca4a36")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
