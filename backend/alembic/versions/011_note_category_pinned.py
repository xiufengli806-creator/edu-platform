"""notes: add category & pinned columns

Revision ID: 011
Revises: 010
Create Date: 2026-10-10

记事本移动端改版第二轮：
- category  分类（空 = 未分类），详情页元信息行可切换
- pinned    置顶标记，列表页「置顶」分组优先展示

对列存在性做检查，保证在新旧库上都能安全执行（与 010 同风格）。
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision = '011'
down_revision = '010'
branch_labels = None
depends_on = None


def _note_columns():
    return {c['name'] for c in inspect(op.get_bind()).get_columns('notes')}


def upgrade():
    cols = _note_columns()
    if 'category' not in cols:
        op.add_column('notes', sa.Column('category', sa.String(50), nullable=True))
    if 'pinned' not in cols:
        op.add_column('notes', sa.Column('pinned', sa.Boolean(), nullable=False, server_default='0'))


def downgrade():
    cols = _note_columns()
    # SQLite 不支持 DROP COLUMN 的旧版本会直接报错，交由调用方决策
    if 'pinned' in cols:
        op.drop_column('notes', 'pinned')
    if 'category' in cols:
        op.drop_column('notes', 'category')
