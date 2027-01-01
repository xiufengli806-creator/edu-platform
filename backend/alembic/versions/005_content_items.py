"""add knowledge_point content_items field

Revision ID: 005_content_items
Revises: 004
Create Date: 2026-03-31

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import JSON

# revision identifiers, used by Alembic.
revision = '005'
down_revision = '004'
branch_labels = None
depends_on = None


def upgrade():
    # 添加知识点内容项字段
    with op.batch_alter_table('knowledge_points', schema=None) as batch_op:
        batch_op.add_column(sa.Column('content_items', JSON, nullable=True))


def downgrade():
    with op.batch_alter_table('knowledge_points', schema=None) as batch_op:
        batch_op.drop_column('content_items')
