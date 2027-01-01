"""pinyin learning loop

Revision ID: 013
Revises: 012
Create Date: 2026-10-15
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "013"
down_revision = "012"
branch_labels = None
depends_on = None


def _table_exists(name: str) -> bool:
    return name in inspect(op.get_bind()).get_table_names()


def upgrade():
    if not _table_exists("pinyin_lesson_progress"):
        op.create_table(
            "pinyin_lesson_progress",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("student_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("lesson_id", sa.String(50), nullable=False),
            sa.Column("current_item", sa.Integer(), server_default="0"),
            sa.Column("completed", sa.Boolean(), server_default="0"),
            sa.Column("best_score", sa.Integer(), server_default="0"),
            sa.Column("attempt_count", sa.Integer(), server_default="0"),
            sa.Column("completed_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("student_id", "lesson_id", name="uq_pinyin_progress_student_lesson"),
        )
        op.create_index("ix_pinyin_lesson_progress_student_id", "pinyin_lesson_progress", ["student_id"])

    if not _table_exists("pinyin_mistakes"):
        op.create_table(
            "pinyin_mistakes",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("student_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("character", sa.String(20), nullable=False),
            sa.Column("correct_pinyin", sa.String(30), nullable=False),
            sa.Column("last_wrong_pinyin", sa.String(30), nullable=True),
            sa.Column("mistake_count", sa.Integer(), server_default="1"),
            sa.Column("review_count", sa.Integer(), server_default="0"),
            sa.Column("correct_streak", sa.Integer(), server_default="0"),
            sa.Column("mastered", sa.Boolean(), server_default="0"),
            sa.Column("lesson_id", sa.String(50), nullable=True),
            sa.Column("first_wrong_at", sa.DateTime(), nullable=False),
            sa.Column("last_wrong_at", sa.DateTime(), nullable=False),
            sa.Column("last_review_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("student_id", "character", "correct_pinyin", name="uq_pinyin_mistake_target"),
        )
        op.create_index("ix_pinyin_mistakes_student_id", "pinyin_mistakes", ["student_id"])

    if not _table_exists("pinyin_reading_attempts"):
        op.create_table(
            "pinyin_reading_attempts",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("student_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("lesson_id", sa.String(50), nullable=False),
            sa.Column("item_symbol", sa.String(30), nullable=False),
            sa.Column("target_text", sa.String(50), nullable=False),
            sa.Column("recognized_text", sa.Text(), nullable=True),
            sa.Column("score", sa.Integer(), server_default="0"),
            sa.Column("passed", sa.Boolean(), server_default="0"),
            sa.Column("feedback", sa.String(200), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_pinyin_reading_attempts_student_id", "pinyin_reading_attempts", ["student_id"])


def downgrade():
    for name in ("pinyin_reading_attempts", "pinyin_mistakes", "pinyin_lesson_progress"):
        if _table_exists(name):
            op.drop_table(name)
