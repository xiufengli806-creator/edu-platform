"""pinyin curriculum, reading dimensions and spaced review

Revision ID: 014
Revises: 013
Create Date: 2026-10-15
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "014"
down_revision = "013"
branch_labels = None
depends_on = None


def _table_exists(name: str) -> bool:
    return name in inspect(op.get_bind()).get_table_names()


def _column_names(table: str) -> set[str]:
    return {item["name"] for item in inspect(op.get_bind()).get_columns(table)}


def upgrade():
    if _table_exists("pinyin_mistakes"):
        columns = _column_names("pinyin_mistakes")
        with op.batch_alter_table("pinyin_mistakes") as batch:
            if "next_review_at" not in columns:
                batch.add_column(sa.Column("next_review_at", sa.DateTime(), nullable=True))
            if "review_level" not in columns:
                batch.add_column(sa.Column("review_level", sa.Integer(), server_default="0"))

    if _table_exists("pinyin_reading_attempts"):
        columns = _column_names("pinyin_reading_attempts")
        with op.batch_alter_table("pinyin_reading_attempts") as batch:
            for name in ("initial_score", "final_score", "tone_score"):
                if name not in columns:
                    batch.add_column(sa.Column(name, sa.Integer(), server_default="0"))

    if not _table_exists("pinyin_lesson_contents"):
        op.create_table(
            "pinyin_lesson_contents",
            sa.Column("id", sa.String(50), primary_key=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
        )

    if not _table_exists("pinyin_daily_activities"):
        op.create_table(
            "pinyin_daily_activities",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("student_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("activity_date", sa.Date(), nullable=False),
            sa.Column("lesson_steps", sa.Integer(), server_default="0"),
            sa.Column("quiz_questions", sa.Integer(), server_default="0"),
            sa.Column("reading_attempts", sa.Integer(), server_default="0"),
            sa.Column("points", sa.Integer(), server_default="0"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("student_id", "activity_date", name="uq_pinyin_daily_student_date"),
        )
        op.create_index("ix_pinyin_daily_activities_student_id", "pinyin_daily_activities", ["student_id"])
        op.create_index("ix_pinyin_daily_activities_activity_date", "pinyin_daily_activities", ["activity_date"])


def downgrade():
    if _table_exists("pinyin_daily_activities"):
        op.drop_table("pinyin_daily_activities")
    if _table_exists("pinyin_lesson_contents"):
        op.drop_table("pinyin_lesson_contents")
    if _table_exists("pinyin_reading_attempts"):
        columns = _column_names("pinyin_reading_attempts")
        with op.batch_alter_table("pinyin_reading_attempts") as batch:
            for name in ("initial_score", "final_score", "tone_score"):
                if name in columns:
                    batch.drop_column(name)
    if _table_exists("pinyin_mistakes"):
        columns = _column_names("pinyin_mistakes")
        with op.batch_alter_table("pinyin_mistakes") as batch:
            if "review_level" in columns:
                batch.drop_column("review_level")
            if "next_review_at" in columns:
                batch.drop_column("next_review_at")
