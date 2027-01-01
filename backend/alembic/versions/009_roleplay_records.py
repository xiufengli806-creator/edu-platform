"""roleplay records for Phase 3D text role-play

Revision ID: 009
Revises: 008
Create Date: 2026-08-01

课文角色扮演（Phase 3D）数据层：
新增 roleplay_records 表（学生×课文×角色的逐句评测记录与录音引用）

注：与 006/007/008 相同，对表存在性做检查，保证在新旧库上都能安全执行。
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision = '009'
down_revision = '008'
branch_labels = None
depends_on = None


def _table_exists(table_name):
    return table_name in inspect(op.get_bind()).get_table_names()


def upgrade():
    if not _table_exists('roleplay_records'):
        op.create_table(
            'roleplay_records',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('student_id', sa.String(36), sa.ForeignKey('students.id', ondelete='CASCADE'), nullable=False),
            sa.Column('knowledge_point_id', sa.String(36), sa.ForeignKey('knowledge_points.id', ondelete='CASCADE'), nullable=False),
            sa.Column('role_id', sa.String(50), nullable=False),
            sa.Column('difficulty', sa.String(20), nullable=True, server_default='read'),
            sa.Column('sentence_results', sa.JSON(), nullable=True),
            sa.Column('recordings_dir', sa.String(200), nullable=True),
            sa.Column('total_score', sa.Float(), nullable=True),
            sa.Column('wrong_words', sa.JSON(), nullable=True),
            sa.Column('completed_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
        )
        op.create_index('ix_roleplay_records_student_id', 'roleplay_records', ['student_id'])
        op.create_index('ix_roleplay_records_knowledge_point_id', 'roleplay_records', ['knowledge_point_id'])


def downgrade():
    if _table_exists('roleplay_records'):
        op.drop_index('ix_roleplay_records_knowledge_point_id', table_name='roleplay_records')
        op.drop_index('ix_roleplay_records_student_id', table_name='roleplay_records')
        op.drop_table('roleplay_records')
