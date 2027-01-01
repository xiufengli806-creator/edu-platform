"""单词书进度查询的分批上限（SQLite 变量上限回归）

背景：线上库是 SQLite 默认配置（SQLITE_MAX_VARIABLE_NUMBER=999），
normalized.progress_map 早期一次性 `entry_id IN (?, ?, ...)` 全量绑定，
一个词书 1800 词就会抛 `sqlite3.OperationalError: too many SQL variables`，
书架接口 500。本地开发库的变量上限是 25 万，所以本地永远复现不出来，
这里改用「每条 SQL 的绑定参数个数」做判据，与本地库配置无关。
"""
import math

import pytest
from sqlalchemy import select
from sqlalchemy.dialects import sqlite as sqlite_dialect

from app.models.vocab_catalog import VocabEntry, VocabEntryRecord
from app.services.vocab_sources import get_adapter
from app.services.vocab_sources.normalized import IN_BATCH
from tests.integration.conftest import add_normalized_series

pytestmark = pytest.mark.anyio

# SQLite 未编译定制时的默认上限，也就是线上库的实际取值
SQLITE_MAX_VARIABLE_NUMBER = 999


class _CountingSession:
    """只做一件事：记录每条 SQL 携带多少个绑定参数，其余原样转给真实 session"""

    def __init__(self, inner):
        self._inner = inner
        self.batch_sizes = []

    async def execute(self, stmt, *args, **kwargs):
        self.batch_sizes.append(len(stmt.compile(dialect=sqlite_dialect.dialect()).params))
        return await self._inner.execute(stmt, *args, **kwargs)


async def test_progress_map_batches_entry_ids(sess, student):
    user, student_id = student
    ids = await add_normalized_series(sess, key="bigbook", chapters=1, entries_per_chapter=1200)
    entry_ids = ids["entry_ids"]
    assert len(entry_ids) > SQLITE_MAX_VARIABLE_NUMBER, "用例本身要造出超过上限的书"

    async with sess() as db:
        chapter_id = ids["chapter_ids"][0]
        # 造一条学习记录，确认分批后结果仍然完整（不是只查了第一批）
        db.add(VocabEntryRecord(id="rec-1", student_id=student_id, entry_id=entry_ids[-1],
                                word="w11200", mastery_level=2, learn_count=3, streak=1))
        await db.commit()

        rows = (await db.execute(
            select(VocabEntry).where(VocabEntry.chapter_id == chapter_id)
        )).scalars().all()
        chapters = [{"entries": [{"entry_id": r.id} for r in rows]}]

        counting = _CountingSession(db)
        adapter = get_adapter("normalized")
        pmap = await adapter.progress_map(counting, student_id, chapters)

    assert max(counting.batch_sizes) <= SQLITE_MAX_VARIABLE_NUMBER, (
        f"单条 SQL 绑定了 {max(counting.batch_sizes)} 个参数，超过 SQLite 上限 {SQLITE_MAX_VARIABLE_NUMBER}")
    assert len(counting.batch_sizes) == math.ceil(len(rows) / IN_BATCH), "应按 IN_BATCH 均匀分批"
    assert entry_ids[-1] in pmap, "跨批结果要合并，不能只返回最后一批"
    assert pmap[entry_ids[-1]].mastery_level == "2"
    assert len(pmap) == 1
