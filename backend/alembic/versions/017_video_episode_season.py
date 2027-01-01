"""video episode season: 剧集增加季号与 (course, season, episode_no) 唯一约束

Revision ID: 017
Revises: 016
Create Date: 2026-10-25

背景：一条 video_course 承载一个系列的**全部季**（如小猪佩奇 10 季、道奇 4 季），
此后集序 episode_no 只在季内唯一。历史数据一律回填 season=1，行为与改造前一致。

SQLite 的 ALTER TABLE 能力有限，这里用「加列 + 建唯一索引」实现：
唯一性由索引保证，进程内由 SQLAlchemy 的 UniqueConstraint 声明（模型层）。

注：与 006/009/010 一致，对表/列/索引存在性做检查，保证在新旧库上都能安全执行。
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "017"
down_revision = "016"
branch_labels = None
depends_on = None

TABLE = "video_episodes"
COLUMN = "season"
UQ_INDEX = "uq_video_episodes_course_season_no"


def _columns(bind):
    return {c["name"] for c in inspect(bind).get_columns(TABLE)}


def _indexes(bind):
    return {i["name"] for i in inspect(bind).get_indexes(TABLE)}


def upgrade():
    bind = op.get_bind()
    if TABLE not in inspect(bind).get_table_names():
        return

    if COLUMN not in _columns(bind):
        op.add_column(TABLE, sa.Column(COLUMN, sa.Integer(), nullable=False, server_default="1"))
        # 历史数据默认即为第 1 季，无需逐行回填（server_default 已生效）
        op.create_index("ix_video_episodes_season", TABLE, [COLUMN])

    if UQ_INDEX not in _indexes(bind):
        # 建唯一索引前先确认没有重复三元组，避免迁移在脏数据上直接崩
        dup = bind.execute(sa.text(
            f"SELECT course_id, episode_no, COUNT(*) AS c FROM {TABLE} "
            f"GROUP BY course_id, episode_no HAVING c > 1"
        )).fetchall()
        if dup:
            print(f"[017] 跳过唯一索引：存在重复 (course_id, episode_no) {dup[:5]}")
        else:
            op.create_index(UQ_INDEX, TABLE, ["course_id", COLUMN, "episode_no"], unique=True)


def downgrade():
    bind = op.get_bind()
    if TABLE not in inspect(bind).get_table_names():
        return
    if UQ_INDEX in _indexes(bind):
        op.drop_index(UQ_INDEX, table_name=TABLE)
    if COLUMN in _columns(bind):
        op.drop_index("ix_video_episodes_season", table_name=TABLE)
        op.drop_column(TABLE, COLUMN)
