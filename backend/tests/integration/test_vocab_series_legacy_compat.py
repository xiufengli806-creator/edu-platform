"""
存量两本书的零回归快照（方案 §7 回归项）

改造前（HEAD 版本）的响应字段集在这里写成固定常量：
  - 旧字段一个都不能少、不能改名、不能变类型
  - 只允许 additive（新词书能力带来的新键）
断言"键集 == 旧键集 ∪ 声明过的新键"，任何意外丢失都会红。
"""
import pytest
from sqlalchemy import select

from app.models.vocab_catalog import VocabEntryRecord, VocabSeriesCatalog
from app.models.wordcard import WordCardRecord
from app.models.vocab_book import VocabBookRecord
from tests.integration.conftest import add_powerup_content, add_scene_book

pytestmark = pytest.mark.anyio

BASE = "/api/v1/vocab/series"

# ---------- 改造前的键集（取自 git HEAD 的 vocab_series.py） ----------
OLD_CARD_KEYS = {
    "key", "name", "emoji", "description", "chapter_count", "word_count",
    "mastered", "learning", "new", "has_plan", "daily_words", "completed_words",
    "total_days", "current_day", "is_finished", "last_chapter_id", "last_chapter_name",
}
OLD_CHAPTER_KEYS = {
    "id", "name", "emoji", "category", "difficulty", "source_type", "word_count",
    "unit_count", "global_offset", "mastered", "learning", "new",
}
OLD_CHAPTER_SERIES_KEYS = {"key", "name", "emoji"}
OLD_ENTRY_KEYS = {
    "word", "type", "phonetic", "meaning", "example", "phrase", "unit",
    "source_type", "source_id", "chapter_id", "knowledge_point_id", "item_index",
    "word_index", "global_index", "status", "streak", "next_review",
}
OLD_WORDS_KEYS = {"series", "chapter_id", "chapter_name", "source_type", "source_id",
                  "words", "total", "mastered", "learning", "new"}
OLD_TODAY_KEYS = {"series", "series_name", "daily_words", "offset", "words", "today_count",
                  "total_words", "completed_words", "remaining", "chapters", "is_finished"}

# ---------- 本次改造声明的 additive 键 ----------
CARD_ADDITIONS = {"cover_theme", "content_version", "source_type", "has_content"}
CHAPTER_SERIES_ADDITIONS = {"cover_theme", "content_version", "source_type", "source_name"}
TODAY_ADDITIONS = {"content_version", "learned_count"}  # learned_count：F05 逐词完成度打卡用


async def test_shelf_key_set_is_old_plus_declared_additions(client, seeded, sess):
    await add_powerup_content(sess)
    await add_scene_book(sess)
    items = (await client.get(f"{BASE}")).json()["series"]
    assert [s["key"] for s in items] == ["powerup", "scene"]
    for card in items:
        assert set(card) == OLD_CARD_KEYS | CARD_ADDITIONS, "书架卡片只允许增加声明过的新键"
    pu, sc = items
    assert (pu["name"], pu["emoji"], pu["description"]) == (
        "PowerUP", "📘", "剑桥 PowerUP 教材同步词汇，从 PU0 到 PU4 逐级推进")
    assert (sc["name"], sc["emoji"]) == ("场景词书", "🌍")
    assert pu["cover_theme"] == "green" and sc["cover_theme"] == "blue", "两本书配色口径不变"
    assert pu["source_type"] == "powerup_legacy" and sc["source_type"] == "scene_legacy"
    assert pu["has_content"] is True and pu["content_version"] == "legacy"


async def test_legacy_progress_map_and_card_counts(client, seeded, sess):
    """进度口径沿用旧记录表：PU 看 word_card_records，场景看 vocab_book_records"""
    kp_id = await add_powerup_content(sess)
    book_id = await add_scene_book(sess)
    await client.post(f"{BASE}/powerup/submit", json={
        "chapter_id": "PU0", "word": "apple", "correct": True,
        "knowledge_point_id": kp_id, "item_index": 0})
    await client.post(f"{BASE}/scene/submit", json={
        "chapter_id": book_id, "word": "cat", "correct": True, "word_index": 0})

    async with sess() as db:
        assert len((await db.execute(select(WordCardRecord))).scalars().all()) == 1
        assert len((await db.execute(select(VocabBookRecord))).scalars().all()) == 1
        assert not (await db.execute(select(VocabEntryRecord))).scalars().all(), \
            "legacy 提交不写新的 vocab_entry_records"

    cards = {s["key"]: s for s in (await client.get(f"{BASE}")).json()["series"]}
    assert cards["powerup"]["learning"] == 1 and cards["powerup"]["mastered"] == 0
    assert cards["scene"]["learning"] == 1


async def test_powerup_chapters_and_words_shape(client, seeded, sess):
    await add_powerup_content(sess)
    data = (await client.get(f"{BASE}/powerup/chapters")).json()
    assert set(data["series"]) == OLD_CHAPTER_SERIES_KEYS | CHAPTER_SERIES_ADDITIONS
    assert set(data["chapters"][0]) == OLD_CHAPTER_KEYS
    ch = data["chapters"][0]
    assert (ch["id"], ch["name"], ch["category"], ch["difficulty"], ch["source_type"]) == (
        "PU0", "PU0", "textbook", None, "pu")
    assert ch["word_count"] == 3 and ch["unit_count"] == 1 and ch["global_offset"] == 0
    assert ch["mastered"] == 0 and ch["new"] == 3

    words = (await client.get(f"{BASE}/powerup/words?chapter=PU0")).json()
    assert set(words) == OLD_WORDS_KEYS
    for w in words["words"]:
        assert set(w) == OLD_ENTRY_KEYS, "legacy 词条不得混进 entry_id"
        assert "entry_id" not in w
    assert [w["word"] for w in words["words"]] == ["apple", "run", "I like apples"]
    assert [w["global_index"] for w in words["words"]] == [0, 1, 2]
    assert words["words"][0]["phrase"] == "an apple｜一个苹果"
    assert words["words"][0]["knowledge_point_id"] and words["words"][0]["item_index"] == 0
    assert words["words"][0]["word_index"] is None and words["words"][0]["source_id"] == "PU0"
    assert words["words"][2]["type"] == "sentence", "句子仍按原规则推断类型"


async def test_scene_words_shape_and_order(client, seeded, sess):
    """场景词书仍按 content_items 下标给 word_index（学习记录靠它定位，顺序不能变）"""
    book_id = await add_scene_book(sess)
    words = (await client.get(f"{BASE}/scene/words?chapter={book_id}")).json()
    assert set(words) == OLD_WORDS_KEYS
    assert words["source_type"] == "book" and words["source_id"] == book_id
    assert [(w["word"], w["word_index"], w["item_index"], w["source_type"]) for w in words["words"]] == [
        ("cat", 0, None, "book"), ("dog", 1, None, "book")]
    assert words["words"][0]["knowledge_point_id"] is None


async def test_legacy_today_and_plan_shape(client, seeded, sess):
    await add_powerup_content(sess)
    await client.post(f"{BASE}/powerup/plan", json={"daily_words": 2})
    today = (await client.get(f"{BASE}/powerup/today")).json()
    assert set(today) == OLD_TODAY_KEYS | TODAY_ADDITIONS
    assert today["learned_count"] == 0, "新账号一个词都没学，不得记为已完成"
    assert [w["chapter_id"] for w in today["words"]] == ["PU0", "PU0"]
    assert today["series_name"] == "PowerUP"

    plan = (await client.get(f"{BASE}/powerup/plan")).json()
    assert set(plan) == {"has_plan", "series", "daily_words", "total_words", "completed_words",
                         "total_days", "completed_days", "current_day", "last_chapter_id", "started_at"}

    moved = (await client.post(f"{BASE}/powerup/advance", json={"count": 2})).json()
    assert set(moved) == {"completed_words", "total_words", "remaining", "current_day",
                          "total_days", "is_finished", "last_chapter_id"}
    assert moved["completed_words"] == 2 and moved["last_chapter_id"] == "PU0"


async def test_legacy_words_pagination_is_optional_and_additive(client, seeded, sess):
    """不传分页 → 响应与改造前逐键一致；传了才多 page/page_size/total"""
    await add_powerup_content(sess)
    full = (await client.get(f"{BASE}/powerup/words?chapter=PU0")).json()
    assert set(full) == OLD_WORDS_KEYS
    paged = (await client.get(f"{BASE}/powerup/words?chapter=PU0&page=1&page_size=2")).json()
    assert set(paged) == OLD_WORDS_KEYS | {"page", "page_size"}
    assert len(paged["words"]) == 2 and paged["total"] == 3


async def test_unseeded_database_still_lists_legacy_books(client, sess):
    """老库刚上新表、目录还没播种：书架接口自己补，不至于把存量两本书变没了"""
    async with sess() as db:
        for row in (await db.execute(select(VocabSeriesCatalog))).scalars().all():
            await db.delete(row)
        await db.commit()
    items = (await client.get(f"{BASE}")).json()["series"]
    assert [s["key"] for s in items] == ["powerup", "scene"]
    assert (await client.get(f"{BASE}/powerup/chapters")).status_code == 200
