"""Add per-session analysis idempotency keys.

Revision ID: 20261210_0007
Revises: 20260930_0006
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_0007"
down_revision: str | Sequence[str] | None = "20260930_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "analysis_runs",
        sa.Column("idempotency_key", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "uq_analysis_runs_session_idempotency_key",
        "analysis_runs",
        ["session_id", "idempotency_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_analysis_runs_session_idempotency_key", table_name="analysis_runs"
    )
    op.drop_column("analysis_runs", "idempotency_key")
