"""Add JD models

Revision ID: 4098672a4859
Revises: 9175f4c9113c
Create Date: 2026-10-08 17:26:28.035544

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '4098672a4859'
down_revision: Union[str, Sequence[str], None] = '9175f4c9113c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema.

    Guarded: the dev/startup path creates the same tables through
    ``Base.metadata.create_all`` (``app.main`` lifespan / ``scripts.seed``),
    so only the tables that are actually missing get created here.
    """
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table('job_description'):
        op.create_table(
            'job_description',
            sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column('title', sa.String(255), nullable=False),
            sa.Column('description', sa.Text(), nullable=False),
            sa.Column('parsed_requirements', postgresql.JSONB()),
            sa.Column('created_by', postgresql.UUID(as_uuid=True), sa.ForeignKey('user.id')),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    if not inspector.has_table('jd_shortlist'):
        op.create_table(
            'jd_shortlist',
            sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column('jd_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('job_description.id'), nullable=False),
            sa.Column('candidate_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('candidate.id'), nullable=False),
            sa.Column('score', sa.Integer()),
            sa.Column('recommendation', sa.String(30)),
            sa.Column('reasoning', sa.Text()),
            sa.Column('matched_hard', postgresql.JSONB()),
            sa.Column('matched_soft', postgresql.JSONB()),
            sa.Column('missing', postgresql.JSONB()),
            sa.Column('strengths', postgresql.JSONB()),
            sa.Column('weaknesses', postgresql.JSONB()),
            sa.Column('status', sa.String(20), nullable=False, server_default='pending'),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint('jd_id', 'candidate_id', name='uq_jd_shortlist_candidate'),
        )
        op.create_index('ix_jd_shortlist_jd_id', 'jd_shortlist', ['jd_id'])
        op.create_index('ix_jd_shortlist_candidate_id', 'jd_shortlist', ['candidate_id'])


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table('jd_shortlist'):
        op.drop_index('ix_jd_shortlist_candidate_id', table_name='jd_shortlist')
        op.drop_index('ix_jd_shortlist_jd_id', table_name='jd_shortlist')
        op.drop_table('jd_shortlist')
    if inspector.has_table('job_description'):
        op.drop_table('job_description')
