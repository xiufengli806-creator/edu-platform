"""
学习进度与排期推进（方案 §7 test_vocab_progress）

normalized 词书按稳定 entry_id 记进度；三态统计、连对连错与到期复习规则、
跨册推进与最后一册完成、内容减少后偏移量不越界。
"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.models.vocab_catalog import VocabEntry, VocabEntryRecord
from app.models.wordcard import WordCardRecord
from app.models.vocab_book import VocabBookRecord
from tests.integration.conftest import add_normalized_series, add_plan

pytestmark = pytest.mark.anyio

BASE = "/api/v1/vocab/series"


async def submit(client, key, entry, chapter_id, correct):
    return await client.post(f"{BASE}/{key}/submit", json={
        "chapter_id": chapter_id, "word": entry["word"], "meaning": entry["meaning"],
        "correct": correct, "entry_id": entry["entry_id"]})


def approx_days(iso: str, days: int) -> bool:
    target = datetime.fromisoformat(iso)
    return abs((target - datetime.utcnow() - timedelta(days=days)).total_seconds()) < 120


async def test_progress_is_isolated_per_series_key(client, seeded, sess):
    """normalized 的记录只写 vocab_entry_records，不污染 legacy 两张记录表"""
    info = await add_normalized_series(sess, key="primary", status="published")
    ch1, eid = info["chapter_ids"][0], info["entry_ids"][0]
    w = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()["words"][0]
    await submit(client, "primary", w, ch1, True)

    async with sess() as db:
        records = (await db.execute(select(VocabEntryRecord))).scalars().all()
        assert len(records) == 1 and records[0].entry_id == eid
        assert records[0].word == "w11" and records[0].learn_count == 1
        assert not (await db.execute(select(WordCardRecord))).scalars().all()
        assert not (await db.execute(select(VocabBookRecord))).scalars().all()


async def test_streak_and_review_rules(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published")
    ch1 = info["chapter_ids"][0]
    w = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()["words"][0]

    first = await submit(client, "primary", w, ch1, True)
    assert first.status_code == 200
    body = first.json()
    assert set(body) == {"correct", "streak", "mastery_level", "status", "next_review"}
    assert body["streak"] == 1 and body["mastery_level"] == "hint1" and body["status"] == "learning"
    assert approx_days(body["next_review"], 3), "答对推 3 天"

    second = (await submit(client, "primary", w, ch1, True)).json()
    assert second["streak"] == 2 and second["mastery_level"] == "instant" and second["status"] == "mastered"

    wrong = (await submit(client, "primary", w, ch1, False)).json()
    assert wrong["streak"] == 0 and wrong["mastery_level"] == "unknown" and wrong["status"] == "learning"
    assert approx_days(wrong["next_review"], 1), "答错推 1 天"

    res = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()
    assert res["mastered"] == 0 and res["learning"] == 1 and res["new"] == 2, "三态：学过的算学习中"


async def test_three_state_counts_follow_records(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published")
    ch1 = info["chapter_ids"][0]
    words = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()["words"]

    await submit(client, "primary", words[0], ch1, True)
    await submit(client, "primary", words[0], ch1, True)      # mastered
    await submit(client, "primary", words[1], ch1, True)      # learning

    stats = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()
    assert (stats["mastered"], stats["learning"], stats["new"]) == (1, 1, 1)

    marked = await client.post(f"{BASE}/primary/mark-mastered", json={
        "chapter_id": ch1, "word": words[2]["word"], "mastered": True, "entry_id": words[2]["entry_id"]})
    assert marked.json()["status"] == "mastered" and marked.json()["mastery_level"] == "instant"
    stats = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()
    assert (stats["mastered"], stats["learning"], stats["new"]) == (2, 1, 0)

    # 取消掌握：学过 → 回到学习中，没学过 → 未学
    await client.post(f"{BASE}/primary/mark-mastered", json={
        "chapter_id": ch1, "word": words[2]["word"], "mastered": False, "entry_id": words[2]["entry_id"]})
    status = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()["words"][2]["status"]
    assert status == "new", "只手动标记过、没答过题的词取消后回到未学"


async def test_review_mode_only_returns_due_words(client, seeded, sess):
    info = await add_normalized_series(sess, key="primary", status="published")
    ch1 = info["chapter_ids"][0]
    words = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()["words"]
    await submit(client, "primary", words[0], ch1, False)     # 到期时间在 1 天后

    assert (await client.get(f"{BASE}/primary/words?chapter=c1&mode=review")).json()["words"] == []
    async with sess() as db:
        rec = (await db.execute(select(VocabEntryRecord))).scalars().first()
        rec.next_review_at = datetime.utcnow() - timedelta(minutes=5)
        await db.commit()

    due = (await client.get(f"{BASE}/primary/words?chapter=c1&mode=review")).json()
    assert [w["word"] for w in due["words"]] == ["w11"]
    assert [w["word"] for w in (await client.get(
        f"{BASE}/primary/words?chapter=c1&mode=new")).json()["words"]] == ["w12", "w13"]


async def test_mark_by_word_index_still_works_for_normalized(client, seeded, sess):
    """normalized 也兼容旧的 word_index 定位（老客户端不改调用方式仍可用）"""
    info = await add_normalized_series(sess, key="primary", status="published")
    res = await client.post(f"{BASE}/primary/submit", json={
        "chapter_id": info["chapter_ids"][0], "word": "w12", "correct": True, "word_index": 1})
    assert res.status_code == 200
    async with sess() as db:
        rec = (await db.execute(select(VocabEntryRecord))).scalars().first()
        assert rec.entry_id == info["entry_ids"][1]


async def test_today_batch_crosses_chapters(client, seeded, sess, student):
    _user, _sid = student
    info = await add_normalized_series(sess, key="primary", status="published",
                                       chapters=2, entries_per_chapter=3)
    await add_plan(sess, _sid, "primary", daily_words=2, total_words=6)

    day1 = (await client.get(f"{BASE}/primary/today")).json()
    assert [w["word"] for w in day1["words"]] == ["w11", "w12"]
    assert day1["offset"] == 0 and day1["total_words"] == 6 and day1["remaining"] == 4
    assert day1["content_version"] == "v0.1", "前端靠它识别内容变更"
    assert [c["id"] for c in day1["chapters"]] == [info["chapter_ids"][0]]

    moved = (await client.post(f"{BASE}/primary/advance", json={"count": 3})).json()
    assert moved["completed_words"] == 3 and moved["last_chapter_id"] == info["chapter_ids"][1], "偏移量落到第 2 册"

    day2 = (await client.get(f"{BASE}/primary/today")).json()
    assert [w["word"] for w in day2["words"]] == ["w21", "w22"], "跨册自动接力，不用手动切册"
    assert [c["id"] for c in day2["chapters"]] == [info["chapter_ids"][1]]

    tail = await client.post(f"{BASE}/primary/advance", json={"count": 99})
    done = tail.json()
    assert done["completed_words"] == 6 and done["is_finished"] is True, "最后一册不越界"
    finished = (await client.get(f"{BASE}/primary/today")).json()
    assert finished["words"] == [] and finished["is_finished"] is True and finished["remaining"] == 0

    shelf = next(s for s in (await client.get(f"{BASE}")).json()["series"] if s["key"] == "primary")
    assert shelf["is_finished"] is True and shelf["last_chapter_id"] == info["chapter_ids"][1]


async def test_offset_clamped_when_content_shrinks(client, seeded, sess, student):
    """内容变更后词变少了，旧的偏移量只能夹到当前总数，不能溢出或报错"""
    _user, _sid = student
    info = await add_normalized_series(sess, key="primary", status="published",
                                       chapters=2, entries_per_chapter=3)
    await add_plan(sess, _sid, "primary", daily_words=2, completed_words=6, total_words=6)

    async with sess() as db:
        for eid in info["entry_ids"][:2]:
            (await db.get(VocabEntry, eid)).status = "archived"
        await db.commit()

    today = (await client.get(f"{BASE}/primary/today")).json()
    assert today["total_words"] == 4 and today["offset"] == 4
    assert today["words"] == [] and today["is_finished"] is True and today["remaining"] == 0

    # 推进量仍落在新的总数上，不会把偏移量顶到越界位置
    moved = (await client.post(f"{BASE}/primary/advance", json={"count": 5})).json()
    assert moved["completed_words"] == 4 and moved["total_words"] == 4


async def test_progress_survives_chapter_reorder(client, seeded, sess, student):
    """entry_id 是稳定键：册内顺序变了，已有进度不会张冠李戴"""
    _user, _sid = student
    info = await add_normalized_series(sess, key="primary", status="published",
                                       chapters=1, entries_per_chapter=3)
    words = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()["words"]
    await submit(client, "primary", words[1], info["chapter_ids"][0], True)

    async with sess() as db:
        rows = (await db.execute(select(VocabEntry).order_by(VocabEntry.sort_order))).scalars().all()
        rows[0].sort_order, rows[2].sort_order = 3, 1   # 头尾互换
        await db.commit()

    after = (await client.get(f"{BASE}/primary/words?chapter=c1")).json()["words"]
    learned = [w for w in after if w["status"] != "new"]
    assert [w["word"] for w in learned] == ["w12"], "进度跟着 entry_id 走，不跟着下标走"


async def test_word_detail_supports_normalized_entry(client, seeded, sess):
    """word-detail 对 normalized 返回与 PU 同构的富字段，前端组件无需分支"""
    info = await add_normalized_series(sess, key="primary", status="published",
                                       chapters=1, entries_per_chapter=1)
    async with sess() as db:
        entry = await db.get(VocabEntry, info["entry_ids"][0])
        entry.phonics = {"syllable_type": "closed", "decode_steps": [{"letters": "p", "sound": "/p/"}]}
        entry.pos_info = [{"pos": "n.", "meaning": "笔", "example": "Buy a pen."}]
        entry.phrases = [{"phrase": "a pen", "meaning": "一支钢笔"}]
        entry.word_family = {"members": [{"word": "pencil", "relationship": "同源"}]}
        entry.confusion_pairs = [{"word": "pin", "difference": "短元音不同"}]
        entry.word_parts = None
        entry.memory_tip = "p 的尖音像一支笔竖着放"
        entry.tags = ["文具"]
        await db.commit()

    by_id = (await client.get(f"/api/v1/vocab/word-detail?word=whatever&source=normalized"
                             f"&entry_id={info['entry_ids'][0]}")).json()
    assert by_id["text"] == "w11" and by_id["phonetic"] == "/x/"
    assert by_id["example"] == "This is w11. 这是测试词。"
    assert by_id["phonics"]["decode_steps"][0]["letters"] == "p"
    assert by_id["pos_info"][0]["example"] == "Buy a pen."
    # 出口按前端口径返回（契约 {core, members} → {pattern, family_words}，
    # {word, difference} → {confuse_with, compare}），不再原样透传库存形态
    assert by_id["word_family"]["family_words"][0]["word"] == "pencil"
    assert by_id["confusion_pairs"][0]["confuse_with"] == "pin"
    assert by_id["word_parts"] is None and by_id["memory_tip"]
    assert {"text", "phonetic", "meaning", "example", "phonics", "pos_info", "phrases",
            "sentences", "word_family", "confusion_pairs", "word_parts", "memory_tip"} == set(by_id)

    # 没带 entry_id 时按 word + 分册 code 定位
    by_word = (await client.get("/api/v1/vocab/word-detail?word=w11&source=normalized&source_id=c1")).json()
    assert by_word["text"] == "w11"
    missing = await client.get("/api/v1/vocab/word-detail?word=nothing&source=normalized")
    assert missing.status_code == 404
