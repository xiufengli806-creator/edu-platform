"""
词书目录驱动的 API 验收（方案 §7 test_vocab_series_catalog）

覆盖：书架只出 published、按 sort_order 排、draft/未知 key/未知册/外来词条一律 404、
     normalized 卡片的 has_content 与新增字段、分页、干扰项优先同册同词性。
"""
import pytest
from sqlalchemy import select

from app.models.vocab_catalog import VocabSeriesChapter
from tests.integration.conftest import (
    add_entries, add_normalized_series, add_powerup_content, add_scene_book,
    error_message, set_entry_status,
)

pytestmark = pytest.mark.anyio

BASE = "/api/v1/vocab/series"


async def test_shelf_lists_only_published_in_sort_order(client, seeded, sess):
    await add_normalized_series(sess, key="junior", status="published")
    await add_normalized_series(sess, key="senior", status="draft")

    res = await client.get(f"{BASE}")
    assert res.status_code == 200
    keys = [s["key"] for s in res.json()["series"]]
    assert keys == ["powerup", "scene", "junior"], "draft 词书不上书架，顺序按 sort_order"


async def test_shelf_card_carries_catalog_metadata(client, seeded, sess):
    await add_normalized_series(sess, key="primary", status="published")
    card = next(s for s in (await client.get(f"{BASE}")).json()["series"] if s["key"] == "primary")
    assert card["cover_theme"] == "amber"
    assert card["content_version"] == "v0.1"
    assert card["source_type"] == "normalized"
    assert card["has_content"] is True
    assert card["word_count"] == 6 and card["chapter_count"] == 2


async def test_empty_series_shows_has_content_false(client, seeded, sess):
    await add_normalized_series(sess, key="ket", status="published", chapters=1, entries_per_chapter=0)
    card = next(s for s in (await client.get(f"{BASE}")).json()["series"] if s["key"] == "ket")
    assert card["has_content"] is False and card["word_count"] == 0
    # 空词书不许定计划（前端"内容筹备中"依赖这条后端约束）
    assert (await client.post(f"{BASE}/ket/plan", json={"daily_words": 5})).status_code == 400


async def test_draft_or_unknown_series_is_404(client, seeded, sess):
    await add_normalized_series(sess, key="pet", status="draft")
    for path in (f"{BASE}/pet/chapters", f"{BASE}/pet/words?chapter=c1", f"{BASE}/pet/plan", f"{BASE}/pet/today"):
        assert (await client.get(path)).status_code == 404, path
    for key in ("pet", "not-a-series"):
        assert (await client.get(f"{BASE}/{key}/chapters")).status_code == 404


async def test_unknown_chapter_is_404(client, seeded, sess):
    await add_normalized_series(sess, key="primary", status="published")
    res = await client.get(f"{BASE}/primary/words?chapter=nope")
    assert res.status_code == 404
    assert "册" in error_message(res)


async def test_chapter_by_code_or_id(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published")
    by_id = await client.get(f"{BASE}/primary/words?chapter={info['chapter_ids'][0]}")
    by_code = await client.get(f"{BASE}/primary/words?chapter=c1")
    assert by_id.status_code == by_code.status_code == 200
    assert [w["word"] for w in by_id.json()["words"]] == [w["word"] for w in by_code.json()["words"]]
    assert by_code.json()["chapter_id"] == info["chapter_ids"][0]


async def test_normalized_words_carry_entry_contract(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published")
    data = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()
    w = data["words"][0]
    assert w["entry_id"] == info["entry_ids"][0]
    assert w["source_type"] == "normalized" and w["source_id"] == "c1"
    assert w["knowledge_point_id"] is None and w["item_index"] is None
    assert w["word_index"] == 0 and w["global_index"] == 0
    assert w["example"] == "This is w11. 这是测试词。"
    assert {"status", "streak", "next_review"} <= set(w) and w["status"] == "new"


async def test_words_pagination_keeps_totals(client, seeded, sess):
    await add_normalized_series(sess, key="primary", status="published", chapters=1, entries_per_chapter=5)
    p1 = (await client.get(f"{BASE}/primary/words?chapter=c1&page=1&page_size=2")).json()
    p2 = (await client.get(f"{BASE}/primary/words?chapter=c1&page=2&page_size=2")).json()
    p3 = (await client.get(f"{BASE}/primary/words?chapter=c1&page=3&page_size=2")).json()
    p4 = (await client.get(f"{BASE}/primary/words?chapter=c1&page=4&page_size=2")).json()
    full = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()
    assert [w["word"] for w in p1["words"]] == ["w11", "w12"]
    assert p1["page"] == 1 and p1["page_size"] == 2 and p1["total"] == 5
    assert [w["word"] for w in p1["words"] + p2["words"] + p3["words"]] == [w["word"] for w in full["words"]], \
        "分页拼接 = 全量顺序，不重不漏"
    assert p4["words"] == [] and p4["total"] == 5
    assert len(full["words"]) == 5 and full["total"] == 5
    assert "page" not in full and "page_size" not in full, "不传分页时保持旧的全量响应（兼容旧客户端）"
    assert full["mastered"] + full["learning"] + full["new"] == 5


async def test_mc_options_prefer_same_type_in_same_chapter(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published",
                                       chapters=1, entries_per_chapter=1)
    await add_entries(sess, info["chapter_ids"][0], [
        ("run", "跑", "word"), ("jump", "跳", "word"), ("swim", "游泳", "word"),
        ("good morning", "早上好", "phrase"), ("hello there", "你好呀", "phrase"),
    ], start_order=10)
    res = await client.get(f"{BASE}/primary/mc-options?chapter=c1&word=w11&count=3")
    data = res.json()
    assert data["correct"] == "第 1 册第 1 个"
    assert len(data["options"]) == 4
    assert data["options"][data["answer_index"]] == data["correct"]
    # 同册同 type 的池子够大（run/jump/swim），干扰项不该来自 phrase
    assert set(data["options"]) <= {"第 1 册第 1 个", "跑", "跳", "游泳"}


async def test_mc_options_fallback_when_type_pool_small(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published",
                                       chapters=1, entries_per_chapter=1)
    await add_entries(sess, info["chapter_ids"][0], [("good morning", "早上好", "phrase")], start_order=10)
    data = (await client.get(f"{BASE}/primary/mc-options?chapter=c1&word=w11&count=3")).json()
    assert set(data["options"]) == {"第 1 册第 1 个", "早上好"}, "同 type 不足时回落同册全池"


async def test_mc_options_unknown_word_is_404(client, seeded, sess):
    await add_normalized_series(sess, key="primary", status="published")
    assert (await client.get(f"{BASE}/primary/mc-options?chapter=c1&word=zzz")).status_code == 404


async def test_plan_created_for_normalized_series(client, seeded, sess):
    await add_normalized_series(sess, key="primary", status="published")
    res = await client.post(f"{BASE}/primary/plan", json={"daily_words": 4})
    assert res.status_code == 200
    body = res.json()
    assert body["total_words"] == 6 and body["total_days"] == 2 and body["current_day"] == 1
    got = (await client.get(f"{BASE}/primary/plan")).json()
    assert got["has_plan"] is True and got["daily_words"] == 4
    assert {"has_plan", "series", "daily_words", "total_words", "completed_words",
            "total_days", "completed_days", "current_day", "last_chapter_id", "started_at"} == set(got), \
        "计划响应字段集与改造前一致"


async def test_plan_rejects_out_of_range_daily_words(client, seeded, sess):
    await add_normalized_series(sess, key="primary", status="published")
    assert (await client.post(f"{BASE}/primary/plan", json={"daily_words": 0})).status_code == 400
    assert (await client.post(f"{BASE}/primary/plan", json={"daily_words": 101})).status_code == 400


async def test_today_requires_a_plan(client, seeded, sess):
    await add_normalized_series(sess, key="primary", status="published")
    assert (await client.get(f"{BASE}/primary/today")).status_code == 404


async def test_submit_without_locator_is_400(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published")
    res = await client.post(f"{BASE}/primary/submit", json={
        "chapter_id": info["chapter_ids"][0], "word": "w11", "correct": True})
    assert res.status_code == 400
    assert "entry_id" in error_message(res)


async def test_cross_series_and_cross_chapter_submission_rejected(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published")
    await add_powerup_content(sess)
    book_id = await add_scene_book(sess)
    other_chapter = info["chapter_ids"][1]
    entry_in_ch1 = info["entry_ids"][0]

    # 拿 primary 的 entry_id 往 legacy 词书上提交
    for key, chapter in (("powerup", "PU0"), ("scene", book_id)):
        res = await client.post(f"{BASE}/{key}/submit", json={
            "chapter_id": chapter, "word": "w11", "correct": True, "entry_id": entry_in_ch1})
        assert res.status_code == 404, f"{key} 不该接受 normalized 的 entry_id"
        assert "不属于" in error_message(res)

    # 同书跨册提交
    res = await client.post(f"{BASE}/primary/submit", json={
        "chapter_id": other_chapter, "word": "w11", "correct": True, "entry_id": entry_in_ch1})
    assert res.status_code == 404

    # 伪造一个不存在的 entry_id
    res = await client.post(f"{BASE}/primary/submit", json={
        "chapter_id": info["chapter_ids"][0], "word": "w11", "correct": True, "entry_id": "no-such-id"})
    assert res.status_code == 404

    async with sess() as db:
        from app.models.vocab_catalog import VocabEntryRecord
        assert not (await db.execute(select(VocabEntryRecord))).scalars().all(), \
            "被拒的提交不得落库"


async def test_archived_entries_and_chapters_are_invisible(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published")
    await set_entry_status(sess, info["entry_ids"][:2], "archived")
    data = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()
    assert data["total"] == 1, "archived 词条不计入词表"

    async with sess() as db:
        ch = await db.get(VocabSeriesChapter, info["chapter_ids"][1])
        ch.status = "archived"
        await db.commit()
    chapters = (await client.get(f"{BASE}/primary/chapters")).json()["chapters"]
    assert [c["id"] for c in chapters] == [info["chapter_ids"][0]]
    shelf = (await client.get(f"{BASE}")).json()["series"]
    assert next(s for s in shelf if s["key"] == "primary")["word_count"] == 1
