"""word card records for Phase 3B interactive word cards

Revision ID: 008
Revises: 007
Create Date: 2026-07-30

交互词卡（Phase 3B）数据层：
新增 word_card_records 表（学生×词汇内容项的掌握等级与复习排期）

注：与 006/007 相同，对表存在性做检查，保证在新旧库上都能安全执行。
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision = '008'
down_revision = '007'
branch_labels = None
depends_on = None


def _table_exists(table_name):
    return table_name in inspect(op.get_bind()).get_table_names()


def upgrade():
    if not _table_exists('word_card_records'):
        op.create_table(
            'word_card_records',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('student_id', sa.String(36), sa.ForeignKey('students.id', ondelete='CASCADE'), nullable=False),
            sa.Column('knowledge_point_id', sa.String(36), sa.ForeignKey('knowledge_points.id', ondelete='CASCADE'), nullable=False),
            sa.Column('item_index', sa.Integer(), nullable=False),
            sa.Column('word', sa.String(100), nullable=False),
            sa.Column('mastery_level', sa.String(20), nullable=True, server_default='unknown'),
            sa.Column('learn_count', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('streak', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('last_learned_at', sa.DateTime(), nullable=True),
            sa.Column('next_review_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.UniqueConstraint('student_id', 'knowledge_point_id', 'item_index', name='uq_wordcard_student_item'),
        )
        op.create_index('ix_word_card_records_student_id', 'word_card_records', ['student_id'])
        op.create_index('ix_word_card_records_knowledge_point_id', 'word_card_records', ['knowledge_point_id'])
        op.create_index('ix_word_card_records_next_review_at', 'word_card_records', ['next_review_at'])


def downgrade():
    if _table_exists('word_card_records'):
        op.drop_index('ix_word_card_records_next_review_at', table_name='word_card_records')
        op.drop_index('ix_word_card_records_knowledge_point_id', table_name='word_card_records')
        op.drop_index('ix_word_card_records_student_id', table_name='word_card_records')
        op.drop_table('word_card_records')
