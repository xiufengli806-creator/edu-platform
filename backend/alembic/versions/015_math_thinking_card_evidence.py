"""math thinking card-course evidence

Revision ID: 015
Revises: 014
Create Date: 2026-10-19
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "015"
down_revision = "014"
branch_labels = None
depends_on = None


def _column_names(table: str) -> set[str]:
    return {item["name"] for item in inspect(op.get_bind()).get_columns(table)}


def upgrade():
    if "math_thinking_progress" not in inspect(op.get_bind()).get_table_names():
        return
    if "card_course_records" not in _column_names("math_thinking_progress"):
        with op.batch_alter_table("math_thinking_progress") as batch:
            batch.add_column(sa.Column("card_course_records", sa.JSON(), nullable=False, server_default="{}"))


def downgrade():
    if "math_thinking_progress" not in inspect(op.get_bind()).get_table_names():
        return
    if "card_course_records" in _column_names("math_thinking_progress"):
        with op.batch_alter_table("math_thinking_progress") as batch:
            batch.drop_column("card_course_records")
