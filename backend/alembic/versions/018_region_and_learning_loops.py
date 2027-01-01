"""student region_id + learning checkpoints/loops

Revision ID: 018
Revises: 017
Create Date: 2026-11-30
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "018"
down_revision = "017"
branch_labels = None
depends_on = None


def _cols(bind, table):
    if table not in inspect(bind).get_table_names():
        return set()
    return {c["name"] for c in inspect(bind).get_columns(table)}


def upgrade():
    bind = op.get_bind()
    cols = _cols(bind, "students")
    if "region_id" not in cols:
        op.add_column("students", sa.Column("region_id", sa.String(50), nullable=True))
    if "region_year_id" not in cols:
        op.add_column("students", sa.Column("region_year_id", sa.String(20), nullable=True))

    tables = set(inspect(bind).get_table_names())
    if "learning_checkpoints" not in tables:
        op.create_table(
            "learning_checkpoints",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("student_id", sa.String(36), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("knowledge_point_id", sa.String(36), sa.ForeignKey("knowledge_points.id", ondelete="SET NULL"), nullable=True),
            sa.Column("subject", sa.String(20), nullable=True),
            sa.Column("checkpoint_type", sa.String(20), nullable=False, server_default="concept"),
            sa.Column("statement", sa.Text(), nullable=False),
            sa.Column("scope_tag", sa.String(40), nullable=True),
            sa.Column("in_exam_scope", sa.Integer(), nullable=True, server_default="1"),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            sa.Column("source", sa.String(40), nullable=True),
            sa.Column("source_ref", sa.String(64), nullable=True),
            sa.Column("region_id", sa.String(50), nullable=True),
            sa.Column("profile_id", sa.String(80), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("closed_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_learning_checkpoints_student_id", "learning_checkpoints", ["student_id"])
        op.create_index("ix_learning_checkpoints_status", "learning_checkpoints", ["status"])

    if "learning_loops" not in tables:
        op.create_table(
            "learning_loops",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("checkpoint_id", sa.String(36), sa.ForeignKey("learning_checkpoints.id", ondelete="CASCADE"), nullable=False),
            sa.Column("student_id", sa.String(36), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.Column("method_id", sa.String(80), nullable=True),
            sa.Column("method_label", sa.String(200), nullable=True),
            sa.Column("practice_session_id", sa.String(36), nullable=True),
            sa.Column("retest_session_id", sa.String(36), nullable=True),
            sa.Column("next_action", sa.String(40), nullable=True),
            sa.Column("outcome_note", sa.Text(), nullable=True),
            sa.Column("evidence", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("finished_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_learning_loops_checkpoint_id", "learning_loops", ["checkpoint_id"])
        op.create_index("ix_learning_loops_student_id", "learning_loops", ["student_id"])


def downgrade():
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "learning_loops" in tables:
        op.drop_table("learning_loops")
    if "learning_checkpoints" in tables:
        op.drop_table("learning_checkpoints")
    cols = _cols(bind, "students")
    if "region_year_id" in cols:
        op.drop_column("students", "region_year_id")
    if "region_id" in cols:
        op.drop_column("students", "region_id")
