"""practice sessions for Phase 3A English quick practice

Revision ID: 007
Revises: 006
Create Date: 2026-07-30

英语随手练（Phase 3A）数据层：
新增 practice_sessions 表（练习会话：谁、何时、练了哪些题、复盘是否完成）

注：与 006 相同，对表存在性做检查，保证在新旧库上都能安全执行。
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision = '007'
down_revision = '006'
branch_labels = None
depends_on = None


def _table_exists(table_name):
    return table_name in inspect(op.get_bind()).get_table_names()


def upgrade():
    if not _table_exists('practice_sessions'):
        op.create_table(
            'practice_sessions',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('student_id', sa.String(36), sa.ForeignKey('students.id', ondelete='CASCADE'), nullable=False),
            sa.Column('subject', sa.String(20), nullable=True, server_default='EN'),
            sa.Column('knowledge_point_ids', sa.JSON(), nullable=False),
            sa.Column('question_ids', sa.JSON(), nullable=False),
            sa.Column('status', sa.String(20), nullable=True, server_default='in_progress'),
            sa.Column('total_count', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('correct_count', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('details', sa.JSON(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('submitted_at', sa.DateTime(), nullable=True),
            sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_practice_sessions_student_id', 'practice_sessions', ['student_id'])


def downgrade():
    if _table_exists('practice_sessions'):
        op.drop_index('ix_practice_sessions_student_id', table_name='practice_sessions')
        op.drop_table('practice_sessions')
