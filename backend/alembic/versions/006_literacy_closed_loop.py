"""literacy closed loop: character meaning/sentence, story reading progress, quiz records

Revision ID: 006
Revises: 005
Create Date: 2026-07-29

识字闭环所需的数据层变更：
1. grade_characters 增加 meaning / example_sentence（点字查详情用）
2. character_stories 增加阅读进度字段与教师下架标记
3. 新增 story_quiz_records 表（读后小测成绩）

注：识字相关表历史上由 Base.metadata.create_all 创建，未纳入早期迁移，
因此这里对列/表存在性做检查，保证在新旧库上都能安全执行。
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision = '006'
down_revision = '005'
branch_labels = None
depends_on = None


def _existing_columns(table_name):
    bind = op.get_bind()
    inspector = inspect(bind)
    if table_name not in inspector.get_table_names():
        return None
    return {col['name'] for col in inspector.get_columns(table_name)}


def _table_exists(table_name):
    return table_name in inspect(op.get_bind()).get_table_names()


def upgrade():
    # 1. 生字表：释义与造句
    cols = _existing_columns('grade_characters')
    if cols is not None:
        with op.batch_alter_table('grade_characters', schema=None) as batch_op:
            if 'meaning' not in cols:
                batch_op.add_column(sa.Column('meaning', sa.String(200), nullable=True))
            if 'example_sentence' not in cols:
                batch_op.add_column(sa.Column('example_sentence', sa.Text(), nullable=True))

    # 2. 故事表：阅读进度 + 教师下架标记
    cols = _existing_columns('character_stories')
    if cols is not None:
        new_columns = [
            ('reading_progress', sa.Column('reading_progress', sa.Integer(), nullable=True, server_default='0')),
            ('current_page', sa.Column('current_page', sa.Integer(), nullable=True, server_default='0')),
            ('total_pages', sa.Column('total_pages', sa.Integer(), nullable=True, server_default='0')),
            ('time_spent', sa.Column('time_spent', sa.Integer(), nullable=True, server_default='0')),
            ('completed_at', sa.Column('completed_at', sa.String(30), nullable=True)),
            ('is_hidden', sa.Column('is_hidden', sa.Boolean(), nullable=True, server_default='0')),
        ]
        with op.batch_alter_table('character_stories', schema=None) as batch_op:
            for name, column in new_columns:
                if name not in cols:
                    batch_op.add_column(column)

    # 3. 小测记录表
    if not _table_exists('story_quiz_records'):
        op.create_table(
            'story_quiz_records',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('student_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('story_id', sa.String(36), sa.ForeignKey('character_stories.id', ondelete='CASCADE'), nullable=False),
            sa.Column('total_count', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('correct_count', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('details', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
        )
        op.create_index('ix_story_quiz_records_student_id', 'story_quiz_records', ['student_id'])
        op.create_index('ix_story_quiz_records_story_id', 'story_quiz_records', ['story_id'])


def downgrade():
    if _table_exists('story_quiz_records'):
        op.drop_index('ix_story_quiz_records_story_id', table_name='story_quiz_records')
        op.drop_index('ix_story_quiz_records_student_id', table_name='story_quiz_records')
        op.drop_table('story_quiz_records')

    if _existing_columns('character_stories') is not None:
        with op.batch_alter_table('character_stories', schema=None) as batch_op:
            for name in ('is_hidden', 'completed_at', 'time_spent', 'total_pages', 'current_page', 'reading_progress'):
                batch_op.drop_column(name)

    if _existing_columns('grade_characters') is not None:
        with op.batch_alter_table('grade_characters', schema=None) as batch_op:
            batch_op.drop_column('example_sentence')
            batch_op.drop_column('meaning')
