"""baseline schema

Revision ID: 9175f4c9113c
Revises:
Create Date: 2026-10-08 19:29:45.923288

"""
from typing import Sequence, Union

from alembic import op

import app.models  # noqa: F401  (register every model on Base.metadata)
from app.db.base import Base

# revision identifiers, used by Alembic.
revision: str = '9175f4c9113c'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Owned by the dedicated JD revision (4098672a4859).
JD_TABLES = ("job_description", "jd_shortlist")


def _tables() -> list:
    return [
        table
        for name, table in Base.metadata.tables.items()
        if name not in JD_TABLES
    ]


def upgrade() -> None:
    """Create the application schema.

    ``checkfirst=True`` (SQLAlchemy's default) keeps this safe against databases
    that were already created by ``Base.metadata.create_all`` — the app does that
    on startup and ``scripts.seed`` does it before seeding.
    """
    tables = _tables()
    Base.metadata.create_all(bind=op.get_bind(), tables=tables)


def downgrade() -> None:
    """Drop the application schema (JD tables are owned by their own revision)."""
    Base.metadata.drop_all(bind=op.get_bind(), tables=_tables())
