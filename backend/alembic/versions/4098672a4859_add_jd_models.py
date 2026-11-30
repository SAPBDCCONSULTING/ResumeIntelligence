"""Add JD models

Revision ID: 4098672a4859
Revises: 
Create Date: 2026-10-08 17:26:28.035544

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "4098672a4859"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create job_description and jd_shortlist tables if not already created."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "job_description" not in existing_tables:
        op.create_table(
            "job_description",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("parsed_requirements", postgresql.JSONB()),
            sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("user.id")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if "jd_shortlist" not in existing_tables:
        op.create_table(
            "jd_shortlist",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("jd_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("job_description.id"), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("candidate.id"), nullable=False),
            sa.Column("score", sa.Integer()),
            sa.Column("recommendation", sa.String(30)),
            sa.Column("reasoning", sa.Text()),
            sa.Column("matched_hard", postgresql.JSONB()),
            sa.Column("matched_soft", postgresql.JSONB()),
            sa.Column("missing", postgresql.JSONB()),
            sa.Column("strengths", postgresql.JSONB()),
            sa.Column("weaknesses", postgresql.JSONB()),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("jd_id", "candidate_id", name="uq_jd_shortlist_candidate"),
        )
        op.create_index("ix_jd_shortlist_jd_id", "jd_shortlist", ["jd_id"])
        op.create_index("ix_jd_shortlist_candidate_id", "jd_shortlist", ["candidate_id"])


def downgrade() -> None:
    """Drop JD tables."""
    op.drop_index("ix_jd_shortlist_candidate_id", table_name="jd_shortlist")
    op.drop_index("ix_jd_shortlist_jd_id", table_name="jd_shortlist")
    op.drop_table("jd_shortlist")
    op.drop_table("job_description")
