"""baseline: empty schema

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-16

The starting point of the migration chain. Business tables are added by later Issues.
"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "0001_baseline"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema (nothing to create yet)."""


def downgrade() -> None:
    """Downgrade schema (nothing to drop)."""
