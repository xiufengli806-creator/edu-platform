"""今日任务打卡按真实完成度推进（审计 F05）

老 bug：停在第 1 个词、一个都没学，点"完成今日任务"就把整批 10 个词打卡，
偏移量推进 10、排期从第 4 天变第 5 天，掌握/学习中数量却毫无变化。

现在要求：
- 打卡只按逐词实际学习记录推进，没学就推进 0
- 排期是线性偏移量，只能推进"从开头连续学过"的词，中间没学的保留原位
- 人工放弃必须是明确的"跳过本批"，不写学习记录、不计为已学
"""
from typing import Dict, List

import pytest

from tests.integration.conftest import add_normalized_series

pytestmark = pytest.mark.anyio

BASE = "/api/v1/vocab/series"


async def setup_plan(client, daily_words: int = 4) -> None:
    resp = await client.post(f"{BASE}/primary/plan", json={"daily_words": daily_words})
    assert resp.status_code == 200, resp.text


async def today(client) -> Dict:
    resp = await client.get(f"{BASE}/primary/today")
    assert resp.status_code == 200, resp.text
    return resp.json()


async def learn(client, word: Dict, correct: bool = True) -> None:
    """做一个词的测试环节（选/拼/写任一），留下逐词学习记录"""
    resp = await client.post(f"{BASE}/primary/submit", json={
        "chapter_id": word["chapter_id"], "word": word["word"],
        "meaning": word["meaning"], "correct": correct, "entry_id": word["entry_id"]})
    assert resp.status_code == 200, resp.text


async def check_in(client, skip_unlearned: bool = False) -> Dict:
    resp = await client.post(f"{BASE}/primary/advance-today",
                             json={"skip_unlearned": skip_unlearned})
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.fixture
async def series(sess):
    """一本 2 册 × 3 词的测试词书（共 6 词）"""
    return await add_normalized_series(sess, key="primary", status="published",
                                       chapters=2, entries_per_chapter=3)


async def test_empty_batch_checkin_advances_nothing(client, series):
    """一个都没学：打卡推进 0，偏移量与天数都不动"""
    await setup_plan(client)
    batch = (await today(client))["words"]
    assert len(batch) == 4

    out = await check_in(client)
    assert out["advanced"] == 0
    assert out["batch_size"] == 4
    assert out["learned_count"] == 0
    assert out["unlearned_count"] == 4
    assert out["first_unlearned_index"] == 0
    assert out["completed_words"] == 0
    assert out["current_day"] == 1


async def test_checkin_advances_only_contiguous_learned(client, series):
    """学过第 1、3 个：只推进连续的第 1 个，没学的第 2 个明天仍排在最前"""
    await setup_plan(client)
    batch = (await today(client))["words"]
    await learn(client, batch[0])
    await learn(client, batch[2])

    out = await check_in(client)
    assert out["learned_count"] == 2
    assert out["advanced"] == 1
    assert out["first_unlearned_index"] == 1
    assert out["completed_words"] == 1

    nxt: List[str] = [w["word"] for w in (await today(client))["words"]]
    assert nxt[0] == batch[1]["word"], "未学的词不能被排期跨过"
    assert batch[2]["word"] in nxt, "学过但没被连续推进的词保留在原位，明天重学一次"


async def test_full_batch_checkin_moves_a_day(client, series):
    """整批都留下学习记录：正常打卡一天"""
    await setup_plan(client)
    batch = (await today(client))["words"]
    assert (await today(client))["learned_count"] == 0
    for w in batch:
        await learn(client, w)
    assert (await today(client))["learned_count"] == 4

    out = await check_in(client)
    assert out["advanced"] == 4
    assert out["skipped"] == 0
    assert out["first_unlearned_index"] == -1
    assert out["completed_words"] == 4
    assert out["current_day"] == 2


async def test_explicit_skip_is_not_recorded_as_learned(client, series):
    """明确"跳过本批"：偏移量跨过，但一个词的学习记录都不写"""
    await setup_plan(client)
    batch = (await today(client))["words"]
    await learn(client, batch[0])  # 只学 1 个

    out = await check_in(client, skip_unlearned=True)
    assert out["mode"] == "skip_batch"
    assert out["advanced"] == 4
    assert out["learned_count"] == 1
    assert out["skipped"] == 3
    assert out["completed_words"] == 4

    ch1 = (await client.get(f"{BASE}/primary/words?chapter=c1&mode=all")).json()
    statuses = {w["word"]: w["status"] for w in ch1["words"]}
    assert statuses[batch[1]["word"]] == "new", "跳过的词不能算已学"
    assert statuses[batch[2]["word"]] == "new"
    assert statuses[batch[0]["word"]] != "new", "真学过的词仍保留记录"
    assert ch1["new"] == 2
