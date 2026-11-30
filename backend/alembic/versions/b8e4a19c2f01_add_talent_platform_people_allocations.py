"""Add talent platform people fields and allocations table

Revision ID: b8e4a19c2f01
Revises: 4098672a4859
Create Date: 2026-11-27 11:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "b8e4a19c2f01"
down_revision: Union[str, Sequence[str], None] = "4098672a4859"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add person_type, employee fields on candidate, and allocation table."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {col["name"] for col in inspector.get_columns("candidate")}

    columns_to_add = [
        sa.Column("person_type", sa.String(20), nullable=False, server_default="candidate"),
        sa.Column("pipeline_stage", sa.String(30), server_default="sourced"),
        sa.Column("is_silver_medalist", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("available_from", sa.Date()),
        sa.Column("employee_code", sa.String(50)),
        sa.Column("designation", sa.String(255)),
        sa.Column("department", sa.String(100)),
        sa.Column("manager_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("candidate.id")),
        sa.Column("joining_date", sa.Date()),
        sa.Column("capacity_fte", sa.Numeric(3, 2), nullable=False, server_default="1.00"),
        sa.Column("base_location", sa.String(255)),
        sa.Column("current_project", sa.String(255)),
    ]
    for col in columns_to_add:
        if col.name not in existing_cols:
            op.add_column("candidate", col)

    existing_indexes = {idx["name"] for idx in inspector.get_indexes("candidate")}
    if "ix_candidate_person_type" not in existing_indexes:
        op.create_index("ix_candidate_person_type", "candidate", ["person_type"])
    if "ix_candidate_department" not in existing_indexes:
        op.create_index("ix_candidate_department", "candidate", ["department"])
    if "ix_candidate_employee_code" not in existing_indexes:
        op.create_index("ix_candidate_employee_code", "candidate", ["employee_code"], unique=True)

    if "allocation" not in set(inspector.get_table_names()):
        op.create_table(
            "allocation",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "person_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("candidate.id"),
                nullable=False,
            ),
            sa.Column("project_name", sa.String(255), nullable=False),
            sa.Column("role_name", sa.String(255)),
            sa.Column("percent", sa.Integer(), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column("end_date", sa.Date()),
            sa.Column("notes", sa.Text()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_allocation_person_id", "allocation", ["person_id"])


def downgrade() -> None:
    """Revert allocation table and candidate talent platform columns."""
    op.drop_index("ix_allocation_person_id", table_name="allocation")
    op.drop_table("allocation")

    op.drop_index("ix_candidate_employee_code", table_name="candidate")
    op.drop_index("ix_candidate_department", table_name="candidate")
    op.drop_index("ix_candidate_person_type", table_name="candidate")

    for col_name in (
        "current_project",
        "base_location",
        "capacity_fte",
        "joining_date",
        "manager_id",
        "department",
        "designation",
        "employee_code",
        "available_from",
        "is_silver_medalist",
        "pipeline_stage",
        "person_type",
    ):
        op.drop_column("candidate", col_name)
