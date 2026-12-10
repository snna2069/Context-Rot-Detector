"""Persist explicit detector outcome states.

Revision ID: 20261210_0008
Revises: 20261210_0007
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_0008"
down_revision: str | Sequence[str] | None = "20261210_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_LEGACY_OUTCOME = (
    '[{"detector":"legacy_analysis_run","state":"UNMEASURED",'
    '"error":"Detector outcomes were not recorded by this version."}]'
)


def upgrade() -> None:
    op.add_column(
        "analysis_runs",
        sa.Column(
            "detector_outcomes",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )
    op.execute(
        sa.text(f"UPDATE analysis_runs SET detector_outcomes = '{_LEGACY_OUTCOME}'")
    )
    op.alter_column("analysis_runs", "detector_outcomes", server_default=None)


def downgrade() -> None:
    op.drop_column("analysis_runs", "detector_outcomes")
