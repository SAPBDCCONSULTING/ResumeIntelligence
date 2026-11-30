"""Extend job_description for roles demand and cost hints

Revision ID: c9d2e5f1a3b4
Revises: b8e4a19c2f01
Create Date: 2026-11-30 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c9d2e5f1a3b4"
down_revision: Union[str, Sequence[str], None] = "b8e4a19c2f01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {col["name"] for col in inspector.get_columns("job_description")}

    columns = [
        sa.Column("department", sa.String(100)),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("target_start_date", sa.Date()),
        sa.Column("redeploy_cost_hint", sa.String(255)),
        sa.Column("hire_cost_hint", sa.String(255)),
    ]
    for col in columns:
        if col.name not in existing_cols:
            op.add_column("job_description", col)

    existing_indexes = {idx["name"] for idx in inspector.get_indexes("job_description")}
    if "ix_job_description_department" not in existing_indexes:
        op.create_index("ix_job_description_department", "job_description", ["department"])


def downgrade() -> None:
    op.drop_index("ix_job_description_department", table_name="job_description")
    for col_name in (
        "hire_cost_hint",
        "redeploy_cost_hint",
        "target_start_date",
        "status",
        "department",
    ):
        op.drop_column("job_description", col_name)
