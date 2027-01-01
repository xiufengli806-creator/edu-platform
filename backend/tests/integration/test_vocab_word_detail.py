"""按词查详情的比对键口径（2026-10-23 词汇收口）

入库用 normalize_word() 写 normalized_word（小写、去空白与连字符），
查询侧曾各自写 word.lower().strip()（保留空格），于是 pencil case / yo-yo 这类
条目按词查详情必然 404。另一侧风险：checkout(word) 与 check out(phrase) 归一后
同为 checkout，按词查询会命中两条并随机返回其一，故查询要优先面形式一致的那条。
"""
import uuid

import pytest
from sqlalchemy import select

from app.core.word_text import normalize_word
from app.models.vocab_catalog import VocabEntry
from tests.integration.conftest import add_normalized_series

pytestmark = pytest.mark.anyio

WORD_DETAIL = "/api/v1/vocab/word-detail"


async def add_entry(sess, chapter_id: str, *, word: str, meaning: str,
                    etype: str = "word", order: int = 1,
                    word_family=None, confusion_pairs=None, word_parts=None) -> str:
    """按导入器的同一口径落库：normalized_word = normalize_word(word)"""
    en = VocabEntry(
        id=uuid.uuid4().hex[:36],
        chapter_id=chapter_id,
        word=word,
        normalized_word=normalize_word(word),
        type=etype,
        phonetic="/x/",
        meaning=meaning,
        sentences=[{"en": f"This is {word}.", "zh": "例句中文。"}],
        sort_order=order,
        source_ref=f"TST:c1:{order:03d}",
        word_family=word_family, confusion_pairs=confusion_pairs, word_parts=word_parts,
        content_version="v0.1",
        batch_id="tst-c1-b01",
        status="published",
    )
    async with sess() as db:
        db.add(en)
        await db.commit()
    return en.id


async def detail(client, word: str, source_id: str | None = None):
    params = {"word": word, "source": "normalized"}
    if source_id:
        params["source_id"] = source_id
    return await client.get(WORD_DETAIL, params=params)


async def test_entry_fields_and_query_share_one_normalization(sess):
    """写入口径 = 查询口径：库里存的键必须能被同一个函数算出来"""
    info = await add_normalized_series(sess, key="junior", chapters=1, entries_per_chapter=1)
    ch = info["chapter_ids"][0]
    entry_id = await add_entry(sess, ch, word="pencil case", meaning="铅笔盒", etype="phrase", order=2)

    async with sess() as db:
        row = (await db.execute(select(VocabEntry).where(VocabEntry.id == entry_id))).scalar_one()
    assert row.normalized_word == normalize_word("pencil case") == "pencilcase"
    assert row.normalized_word != "pencil case", "旧查询口径（保留空格）本就命中不了"


async def test_phrase_and_hyphen_entries_are_found(client, sess):
    """含空格/连字符的词条按词查详情不再 404（旧实现会 404）"""
    info = await add_normalized_series(sess, key="primary", chapters=1, entries_per_chapter=1)
    ch = info["chapter_ids"][0]
    await add_entry(sess, ch, word="pencil case", meaning="铅笔盒", etype="phrase", order=2)
    await add_entry(sess, ch, word="yo-yo", meaning="溜溜球", order=3)
    await add_entry(sess, ch, word="get up", meaning="起床", order=4)

    for word, want in (("pencil case", "铅笔盒"), ("yo-yo", "溜溜球"), ("get up", "起床")):
        res = await detail(client, word, source_id="c1")
        assert res.status_code == 200, f"{word} 查详情失败：{res.status_code} {res.text[:120]}"
        body = res.json()
        assert body["text"] == word and body["meaning"] == want


async def test_surface_form_wins_over_other_type(client, sess):
    """同归一键的 word 与 phrase 并存时，按查询词的面形式返回对应那条"""
    info = await add_normalized_series(sess, key="pet", chapters=1, entries_per_chapter=1)
    ch = info["chapter_ids"][0]
    await add_entry(sess, ch, word="checkout", meaning="结账台", etype="word", order=5)
    await add_entry(sess, ch, word="check out", meaning="退房；结账离开", etype="phrase", order=6)

    res = await detail(client, "check out")
    assert res.status_code == 200
    assert res.json()["text"] == "check out", "查短语却返回了单词条目 → word/phrase 串条"

    res = await detail(client, "checkout")
    assert res.status_code == 200
    assert res.json()["text"] == "checkout", "查单词却返回了短语条目"


async def test_unknown_word_still_404(client, sess):
    await add_normalized_series(sess, key="ket", chapters=1, entries_per_chapter=1)
    res = await detail(client, "definitely-not-a-word")
    assert res.status_code == 404


async def test_detail_returns_display_shape(client, sess):
    """库里存内容契约形态，接口必须转成前端读的口径（否则三个模块整块空白）"""
    info = await add_normalized_series(sess, key="junior", chapters=1, entries_per_chapter=1)
    ch = info["chapter_ids"][0]
    await add_entry(
        sess, ch, word="follow", meaning="跟随", order=2,
        word_family={"core": "follow", "members": ["follow", "follower"], "note": "the following day 次日"},
        confusion_pairs=[{"word": "hollow", "difference": "同韵，只差首辅音"}],
        word_parts={"parts": ["fol", "low"], "explain": "合成词"},
    )
    res = await detail(client, "follow")
    assert res.status_code == 200
    body = res.json()
    fam = body["word_family"]
    assert fam["pattern"] == "follow" and fam["rhyme_sentence"] == "the following day 次日"
    assert [f["word"] for f in fam["family_words"]] == ["follow", "follower"]
    assert body["confusion_pairs"][0]["confuse_with"] == "hollow"
    assert body["confusion_pairs"][0]["compare"] == "同韵，只差首辅音"
    assert body["word_parts"]["root"] == "fol + low"
