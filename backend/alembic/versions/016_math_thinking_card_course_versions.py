"""math thinking card course versions

Revision ID: 016
Revises: 015
Create Date: 2026-10-19
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "016"
down_revision = "015"
branch_labels = None
depends_on = None


def upgrade():
    if "math_thinking_card_course_versions" in inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "math_thinking_card_course_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("course_id", sa.String(80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("course_id", "version", name="uq_math_thinking_card_course_version"),
    )
    op.create_index("ix_math_thinking_card_course_versions_course_id", "math_thinking_card_course_versions", ["course_id"])
    op.create_index("ix_math_thinking_card_course_versions_status", "math_thinking_card_course_versions", ["status"])


def downgrade():
    if "math_thinking_card_course_versions" in inspect(op.get_bind()).get_table_names():
        op.drop_table("math_thinking_card_course_versions")
