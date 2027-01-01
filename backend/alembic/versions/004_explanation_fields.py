"""add explanation extended fields

Revision ID: 004_explanation_fields
Revises: 003_knowledge_explanation
Create Date: 2026-03-20

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import JSON

# revision identifiers, used by Alembic.
revision = '004'
down_revision = '003'
branch_labels = None
depends_on = None


def upgrade():
    # 添加讲解内容扩展字段
    with op.batch_alter_table('knowledge_explanations', schema=None) as batch_op:
        batch_op.add_column(sa.Column('common_mistakes', JSON, nullable=True))
        batch_op.add_column(sa.Column('exam_analysis', JSON, nullable=True))
        batch_op.add_column(sa.Column('teaching_tips', JSON, nullable=True))
        batch_op.add_column(sa.Column('prerequisites', JSON, nullable=True))
        batch_op.add_column(sa.Column('extensions', JSON, nullable=True))
        batch_op.add_column(sa.Column('difficulty_level', sa.String(20), default='基础'))
        batch_op.add_column(sa.Column('learning_objectives', JSON, nullable=True))


def downgrade():
    with op.batch_alter_table('knowledge_explanations', schema=None) as batch_op:
        batch_op.drop_column('learning_objectives')
        batch_op.drop_column('difficulty_level')
        batch_op.drop_column('extensions')
        batch_op.drop_column('prerequisites')
        batch_op.drop_column('teaching_tips')
        batch_op.drop_column('exam_analysis')
        batch_op.drop_column('common_mistakes')
