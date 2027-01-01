"""video shadowing module: courses, episodes, sentences, progress

Revision ID: 010
Revises: 009
Create Date: 2026-10-05

视频跟读模块数据层：
- video_courses   课程/系列
- video_episodes  剧集（转码后 mp4）
- video_sentences 逐句字幕（起止时间戳）
- video_progress  学生句级进度

注：与 006/009 相同，对表存在性做检查，保证在新旧库上都能安全执行。
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision = '010'
down_revision = '009'
branch_labels = None
depends_on = None


def _table_exists(table_name):
    return table_name in inspect(op.get_bind()).get_table_names()


def upgrade():
    if not _table_exists('video_courses'):
        op.create_table(
            'video_courses',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('title', sa.String(200), nullable=False),
            sa.Column('series', sa.String(50), nullable=False),
            sa.Column('cover_path', sa.String(500), nullable=True),
            sa.Column('description', sa.String(500), nullable=True),
            sa.Column('category', sa.String(50), nullable=True, server_default='hot'),
            sa.Column('status', sa.String(20), nullable=True, server_default='updating'),
            sa.Column('sort_order', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_video_courses_title', 'video_courses', ['title'])
        op.create_index('ix_video_courses_series', 'video_courses', ['series'])

    if not _table_exists('video_episodes'):
        op.create_table(
            'video_episodes',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('course_id', sa.String(36), sa.ForeignKey('video_courses.id', ondelete='CASCADE'), nullable=False),
            sa.Column('episode_no', sa.Integer(), nullable=True, server_default='1'),
            sa.Column('title', sa.String(200), nullable=False),
            sa.Column('video_path', sa.String(500), nullable=False),
            sa.Column('duration_ms', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('sentence_count', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('ready', sa.Boolean(), nullable=False, server_default='0'),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_video_episodes_course_id', 'video_episodes', ['course_id'])

    if not _table_exists('video_sentences'):
        op.create_table(
            'video_sentences',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('episode_id', sa.String(36), sa.ForeignKey('video_episodes.id', ondelete='CASCADE'), nullable=False),
            sa.Column('idx', sa.Integer(), nullable=False),
            sa.Column('start_ms', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('end_ms', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('en', sa.String(500), nullable=True, server_default=''),
            sa.Column('zh', sa.String(500), nullable=True, server_default=''),
        )
        op.create_index('ix_video_sentences_episode_id', 'video_sentences', ['episode_id'])

    if not _table_exists('video_progress'):
        op.create_table(
            'video_progress',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('student_id', sa.String(36), sa.ForeignKey('students.id', ondelete='CASCADE'), nullable=False),
            sa.Column('episode_id', sa.String(36), sa.ForeignKey('video_episodes.id', ondelete='CASCADE'), nullable=False),
            sa.Column('last_sentence_idx', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('sentence_states', sa.JSON(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_video_progress_student_id', 'video_progress', ['student_id'])
        op.create_index('ix_video_progress_episode_id', 'video_progress', ['episode_id'])


def downgrade():
    for table, indexes in (
        ('video_progress', ['ix_video_progress_episode_id', 'ix_video_progress_student_id']),
        ('video_sentences', ['ix_video_sentences_episode_id']),
        ('video_episodes', ['ix_video_episodes_course_id']),
        ('video_courses', ['ix_video_courses_series', 'ix_video_courses_title']),
    ):
        if _table_exists(table):
            for idx in indexes:
                op.drop_index(idx, table_name=table)
            op.drop_table(table)
