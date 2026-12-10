"""Mark legacy findings unverified so they are not reported as detections.

Revision ID: 20261210_0009
Revises: 20261210_0008
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_0009"
down_revision: str | Sequence[str] | None = "20261210_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "detection_events",
        sa.Column(
            "evidence_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.alter_column("detection_events", "evidence_verified", server_default=None)


def downgrade() -> None:
    op.drop_column("detection_events", "evidence_verified")
