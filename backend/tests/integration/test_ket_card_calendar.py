"""KET 词表分页与词卡日组对齐：主题内按 6 词切页；学习计划仍走线性偏移。"""
import pytest

from tests.integration.conftest import add_normalized_series, add_plan

pytestmark = pytest.mark.anyio

BASE = "/api/v1/vocab/series"


async def test_ket_plan_stays_linear_offset(client, seeded, sess, student):
    """学习计划不改成词卡自然日：daily_words 可自选，today 仍按偏移切片。"""
    _user, sid = student
    await add_normalized_series(
        sess, key="ket", status="published", chapters=1, entries_per_chapter=12,
    )
    await add_plan(sess, sid, "ket", daily_words=10, total_words=12)

    plan = (await client.get(f"{BASE}/ket/plan")).json()
    assert plan["has_plan"] is True
    assert plan["daily_words"] == 10

    today = (await client.get(f"{BASE}/ket/today")).json()
    assert today["daily_words"] == 10
    assert len(today["words"]) == 10
    assert today.get("day") is None


async def test_other_series_unchanged(client, seeded, sess, student):
    _user, sid = student
    await add_normalized_series(sess, key="primary", status="published",
                                chapters=1, entries_per_chapter=6)
    await add_plan(sess, sid, "primary", daily_words=2, total_words=6)
    today = (await client.get(f"{BASE}/primary/today")).json()
    assert today["daily_words"] == 2
    assert len(today["words"]) == 2


async def test_shelf_still_fast_path_for_ket(client, seeded, sess):
    """书架摘要接口对 KET 仍可用（shelf_stats，不拉整本正文）。"""
    await add_normalized_series(
        sess, key="ket", status="published", chapters=1, entries_per_chapter=12,
    )
    shelf = (await client.get(f"{BASE}")).json()["series"]
    ket = next(s for s in shelf if s["key"] == "ket")
    assert ket["word_count"] == 12
    assert ket["chapter_count"] == 1
