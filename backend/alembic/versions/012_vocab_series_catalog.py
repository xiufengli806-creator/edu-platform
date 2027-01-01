"""vocab series catalog: generic word-book directory, chapters, entries, records

Revision ID: 012
Revises: 011
Create Date: 2026-10-13

词书从"两本硬编码"扩为"目录驱动的 N 本"，新增四张表：
- vocab_series_catalog   词书目录（替代 API 里的 SERIES 常量）
- vocab_series_chapters  分册（册数不固定）
- vocab_entries          词条（富字段 JSON，按稳定 id 定位）
- vocab_entry_records    学生 × 词条 掌握记录

同时把存量两本书 powerup / scene 播进目录表（legacy 源，已发布）。
对表存在性做检查，保证在新旧库上都能安全执行（与 008/011 同风格）。
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision = '012'
down_revision = '011'
branch_labels = None
depends_on = None


CATALOG_IDS = {
    'powerup': '00000000000000000000000000000001',
    'scene': '00000000000000000000000000000002',
}

LEGACY_ROWS = [
    # (id, key, name, description, icon, cover_theme, source_type, sort_order)
    (CATALOG_IDS['powerup'], 'powerup', 'PowerUP',
     '剑桥 PowerUP 教材同步词汇，从 PU0 到 PU4 逐级推进', '📘', 'green', 'powerup_legacy', 1),
    (CATALOG_IDS['scene'], 'scene', '场景词书',
     '按生活场景拓展的词汇，一册一个场景', '🌍', 'blue', 'scene_legacy', 2),
]


def _table_exists(table_name):
    return table_name in inspect(op.get_bind()).get_table_names()


def upgrade():
    if not _table_exists('vocab_series_catalog'):
        op.create_table(
            'vocab_series_catalog',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('key', sa.String(50), nullable=False, unique=True),
            sa.Column('name', sa.String(100), nullable=False),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('icon', sa.String(10), nullable=True),
            sa.Column('cover_theme', sa.String(20), nullable=False, server_default='slate'),
            sa.Column('source_type', sa.String(20), nullable=False, server_default='normalized'),
            sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('status', sa.String(20), nullable=False, server_default='draft'),
            sa.Column('content_version', sa.String(20), nullable=True),
            sa.Column('source_name', sa.String(100), nullable=True),
            sa.Column('source_version', sa.String(50), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
        )

    if not _table_exists('vocab_series_chapters'):
        op.create_table(
            'vocab_series_chapters',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('series_id', sa.String(36), sa.ForeignKey('vocab_series_catalog.id', ondelete='CASCADE'), nullable=False),
            sa.Column('code', sa.String(50), nullable=False),
            sa.Column('name', sa.String(100), nullable=False),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('difficulty', sa.Integer(), nullable=True),
            sa.Column('status', sa.String(20), nullable=False, server_default='draft'),
            sa.Column('source_ref', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.UniqueConstraint('series_id', 'code', name='uq_vocab_series_chapter_code'),
        )
        op.create_index('ix_vocab_series_chapters_series_id', 'vocab_series_chapters', ['series_id'])
        op.create_index('ix_vocab_series_chapter_series_sort', 'vocab_series_chapters', ['series_id', 'sort_order'])

    if not _table_exists('vocab_entries'):
        op.create_table(
            'vocab_entries',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('chapter_id', sa.String(36), sa.ForeignKey('vocab_series_chapters.id', ondelete='CASCADE'), nullable=False),
            sa.Column('word', sa.String(120), nullable=False),
            sa.Column('normalized_word', sa.String(120), nullable=False),
            sa.Column('type', sa.String(20), nullable=False, server_default='word'),
            sa.Column('phonetic', sa.String(120), nullable=True),
            sa.Column('meaning', sa.Text(), nullable=True),
            sa.Column('phonics', sa.JSON(), nullable=True),
            sa.Column('pos_info', sa.JSON(), nullable=True),
            sa.Column('phrases', sa.JSON(), nullable=True),
            sa.Column('sentences', sa.JSON(), nullable=True),
            sa.Column('word_family', sa.JSON(), nullable=True),
            sa.Column('confusion_pairs', sa.JSON(), nullable=True),
            sa.Column('word_parts', sa.JSON(), nullable=True),
            sa.Column('tags', sa.JSON(), nullable=True),
            sa.Column('memory_tip', sa.Text(), nullable=True),
            sa.Column('difficulty', sa.Integer(), nullable=True),
            sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('content_hash', sa.String(64), nullable=True),
            sa.Column('source_ref', sa.String(100), nullable=True),
            sa.Column('content_version', sa.String(20), nullable=True),
            sa.Column('batch_id', sa.String(60), nullable=True),
            sa.Column('status', sa.String(20), nullable=False, server_default='draft'),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.UniqueConstraint('chapter_id', 'source_ref', name='uq_vocab_entry_source_ref'),
        )
        op.create_index('ix_vocab_entries_chapter_id', 'vocab_entries', ['chapter_id'])
        op.create_index('ix_vocab_entry_chapter_sort', 'vocab_entries', ['chapter_id', 'sort_order'])
        op.create_index('ix_vocab_entry_normalized_word', 'vocab_entries', ['normalized_word'])

    if not _table_exists('vocab_entry_records'):
        op.create_table(
            'vocab_entry_records',
            sa.Column('id', sa.String(36), primary_key=True),
            sa.Column('student_id', sa.String(36), sa.ForeignKey('students.id', ondelete='CASCADE'), nullable=False),
            sa.Column('entry_id', sa.String(36), sa.ForeignKey('vocab_entries.id', ondelete='CASCADE'), nullable=False),
            sa.Column('word', sa.String(120), nullable=True),
            sa.Column('mastery_level', sa.String(20), nullable=True, server_default='unknown'),
            sa.Column('learn_count', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('streak', sa.Integer(), nullable=True, server_default='0'),
            sa.Column('last_learned_at', sa.DateTime(), nullable=True),
            sa.Column('next_review_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.UniqueConstraint('student_id', 'entry_id', name='uq_vocab_entry_record'),
        )
        op.create_index('ix_vocab_entry_records_student_id', 'vocab_entry_records', ['student_id'])
        op.create_index('ix_vocab_entry_records_entry_id', 'vocab_entry_records', ['entry_id'])
        op.create_index('ix_vocab_entry_record_next_review', 'vocab_entry_records', ['next_review_at'])

    # 计划表的 series_key 由 20 放宽到 50（SQLite 不强制长度，仅在支持 ALTER 的库上生效）
    try:
        op.alter_column('vocab_series_plans', 'series_key', existing_type=sa.String(20), type_=sa.String(50), existing_nullable=False)
    except Exception:
        pass

    _seed_legacy_catalog()


def _seed_legacy_catalog():
    """幂等播种：只补不存在的 key，不动已有行（内容侧改过的元数据要保留）"""
    bind = op.get_bind()
    existing = {r[0] for r in bind.execute(sa.text('SELECT key FROM vocab_series_catalog')).fetchall()}
    for cid, key, name, desc, icon, theme, source_type, sort_order in LEGACY_ROWS:
        if key in existing:
            continue
        bind.execute(
            sa.text(
                'INSERT INTO vocab_series_catalog '
                '(id, key, name, description, icon, cover_theme, source_type, sort_order, status, '
                ' content_version, source_name, source_version, created_at, updated_at) '
                'VALUES (:id, :key, :name, :desc, :icon, :theme, :source_type, :sort_order, :status, '
                ' :content_version, :source_name, :source_version, '
                " datetime('now'), datetime('now'))"
            ),
            {
                'id': cid, 'key': key, 'name': name, 'desc': desc, 'icon': icon,
                'theme': theme, 'source_type': source_type, 'sort_order': sort_order,
                'status': 'published', 'content_version': 'legacy',
                'source_name': '存量数据（教材同步 / 主题词库）', 'source_version': 'legacy',
            },
        )


def downgrade():
    for table, indexes in [
        ('vocab_entry_records', ['ix_vocab_entry_record_next_review', 'ix_vocab_entry_records_entry_id', 'ix_vocab_entry_records_student_id']),
        ('vocab_entries', ['ix_vocab_entry_normalized_word', 'ix_vocab_entry_chapter_sort', 'ix_vocab_entries_chapter_id']),
        ('vocab_series_chapters', ['ix_vocab_series_chapter_series_sort', 'ix_vocab_series_chapters_series_id']),
        ('vocab_series_catalog', []),
    ]:
        if not _table_exists(table):
            continue
        for idx in indexes:
            op.drop_index(idx, table_name=table)
        op.drop_table(table)
