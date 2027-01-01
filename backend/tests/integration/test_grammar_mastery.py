"""
语法闯关掌握度回归（审计 F04）

要区分的老 bug：一场 5 题全对，把选题范围里 116 个知识点全标成 mastered，
而 correct_count 恒为 0、accuracy 恒为 0%。
现在要求：
- 只更新本题真正考到的 topic，没考到的连记录都不该出现
- practice_count 是累计答题量、correct_count 是累计答对量，正确率随答对增长
- 掌握需要足够证据（累计答够 MASTERY_MIN_ANSWERS 题且正确率达标）
- 缺标准答案/缺选项的题不下发，也不计入掌握度证据
"""
import uuid
from typing import Dict, List

import pytest
from sqlalchemy import select

from app.api.routers.grammar import MASTERY_MIN_ANSWERS
from app.models.grammar import GrammarProgress, GrammarTopic
from app.models.question import Question

pytestmark = pytest.mark.anyio

BASE = "/api/v1/grammar"
TOPIC_CODES = ["t01", "t02", "t03", "t04", "t05", "t06"]


def choice_question(code: str, index: int, answer: str = "A", with_options: bool = True) -> Question:
    content: Dict = {
        "text": f"Choose the best answer.\nSample {code} #{index} ______",
        "answer": answer,
        "explanation": "解析文本",
        "domain": "grammar",
        "grammar_topic_codes": [code],
        "images": [],
    }
    if with_options:
        content["options"] = {"A": "is", "B": "are", "C": "was", "D": "were"}
    return Question(
        id=str(uuid.uuid4()),
        subject="EN",
        grade=3,
        question_type="choice",
        difficulty=2,
        content=content,
        answer={"correct": answer, "explanation": "解析文本"},
        status="active",
        created_by="system",
    )


@pytest.fixture
async def grammar_seed(sess, student):
    """6 个 L3 知识点：t01 有 3 题、t02 有 2 题、t03 只有 1 道缺选项的坏题，t04~t06 无题"""
    _user, _sid = student
    async with sess() as db:
        for i, code in enumerate(TOPIC_CODES):
            db.add(GrammarTopic(
                id=str(uuid.uuid4()), code=code, parent_code="noun", board="part_of_speech",
                name=f"知识点{code}", level=3, sort_order=i, enabled=True,
            ))
        for i in range(3):
            db.add(choice_question("t01", i))
        for i in range(2):
            db.add(choice_question("t02", i))
        db.add(choice_question("t03", 0, with_options=False))
        await db.commit()
    return True


async def play(client, topic_codes: List[str], count: int, correct: bool) -> Dict:
    """开一场闯关并按标准答案/错误答案作答"""
    start = await client.post(f"{BASE}/challenge/start", json={
        "topic_codes": topic_codes, "question_count": count})
    assert start.status_code == 200, start.text
    body = start.json()
    answers = []
    for q in body["questions"]:
        key = q["content"]["answer"] if correct else "D"
        if not correct and key == "D":  # 保证确实答错
            key = "C"
        answers.append({"question_id": q["id"], "answer": key})
    submit = await client.post(f"{BASE}/challenge/submit", json={
        "session_id": body["session_id"], "answers": answers})
    assert submit.status_code == 200, submit.text
    return {"start": body, "result": submit.json()}


async def test_only_practiced_topics_are_updated(client, grammar_seed, sess):
    """全场范围抽题，只给考到的 t01/t02 记账，t03 的坏题被隔离"""
    played = await play(client, TOPIC_CODES, 5, correct=True)
    questions = played["start"]["questions"]
    assert {q["topic_code"] for q in questions} == {"t01", "t02"}
    result = played["result"]
    assert result["total_count"] == len(questions)
    assert result["correct_count"] == len(questions)
    assert result["accuracy"] == 1.0

    async with sess() as db:
        rows = (await db.execute(select(GrammarProgress))).scalars().all()
        assert sorted(r.topic_code for r in rows) == ["t01", "t02"]
        for r in rows:
            assert r.status == "learning", "单场题量不足，不能直接判 mastered"

    progress = (await client.get(f"{BASE}/progress")).json()
    assert progress["total_topics"] == 6
    assert progress["mastered"] == 0
    assert progress["topics_practiced"] == 2
    assert progress["total_practice"] == len(questions)
    assert progress["total_correct"] == len(questions)
    assert progress["accuracy"] == 100.0


async def test_mastery_needs_enough_evidence(client, grammar_seed, sess):
    """同一知识点累计答够 MASTERY_MIN_ANSWERS 题且全对，才转为 mastered"""
    await play(client, ["t01"], MASTERY_MIN_ANSWERS, correct=True)  # 3 题，证据不足
    async with sess() as db:
        rec = (await db.execute(select(GrammarProgress).where(GrammarProgress.topic_code == "t01"))).scalar_one()
        assert rec.practice_count == 3
        assert rec.correct_count == 3
        assert rec.status == "learning"

    await play(client, ["t01"], MASTERY_MIN_ANSWERS, correct=True)  # 再 3 题 → 累计 6
    async with sess() as db:
        rec = (await db.execute(select(GrammarProgress).where(GrammarProgress.topic_code == "t01"))).scalar_one()
        assert rec.practice_count == 6
        assert rec.correct_count == 6
        assert rec.status == "mastered"

    progress = (await client.get(f"{BASE}/progress")).json()
    assert progress["mastered"] == 1
    assert progress["topics_practiced"] == 1  # 只考过 t01，t02~t06 连记录都没有
    assert progress["not_started"] == 5
    assert progress["total_practice"] == 6


async def test_wrong_answers_do_not_inflate_mastery(client, grammar_seed, sess):
    """全答错：答题量增加但答对数为 0，绝不能标掌握"""
    await play(client, ["t01"], 5, correct=False)
    async with sess() as db:
        rec = (await db.execute(select(GrammarProgress).where(GrammarProgress.topic_code == "t01"))).scalar_one()
        assert rec.practice_count == 3
        assert rec.correct_count == 0
        assert rec.status == "learning"

    progress = (await client.get(f"{BASE}/progress")).json()
    assert progress["mastered"] == 0
    assert progress["total_correct"] == 0
    assert progress["accuracy"] == 0.0


async def test_only_bad_questions_reports_isolation(client, grammar_seed):
    """只剩坏题时报错并说明隔离数量"""
    resp = await client.post(f"{BASE}/challenge/start", json={"topic_codes": ["t03"], "question_count": 5})
    assert resp.status_code == 400
    assert "被隔离" in resp.text


async def test_sparse_scope_refills_after_filtering(client, grammar_seed):
    start = await client.post(f"{BASE}/challenge/start", json={"topic_codes": TOPIC_CODES, "question_count": 5})
    assert start.status_code == 200, start.text
    body = start.json()
    assert body["total_count"] == 5  # t03 坏题/t04~t06 空题库不能占掉名额
    assert len({q["id"] for q in body["questions"]}) == 5


async def test_recent_sessions_avoid_repeats_until_bank_exhausted(client, grammar_seed, sess):
    async with sess() as db:
        for i in range(3, 6):
            db.add(choice_question("t01", i))
        await db.commit()
    async def start():
        response = await client.post(f"{BASE}/challenge/start", json={"topic_codes": ["t01"], "question_count": 3})
        assert response.status_code == 200, response.text
        return {q["id"] for q in response.json()["questions"]}
    first, second = await start(), await start()
    assert len(first) == len(second) == 3
    assert first.isdisjoint(second)
    assert len(await start()) == 3  # 新题用完依然可以继续练


async def test_pending_and_duplicate_options_never_reach_student(client, grammar_seed, sess):
    async with sess() as db:
        pending = choice_question("t01", 8)
        pending.status = "pending"
        duplicate = choice_question("t01", 9)
        duplicate.content = {**duplicate.content, "options": {"A": "is", "B": "is"}}
        db.add_all([pending, duplicate])
        await db.commit()
        excluded = {pending.id, duplicate.id}
    response = await client.post(f"{BASE}/challenge/start", json={"topic_codes": ["t01"], "question_count": 15})
    assert response.status_code == 200, response.text
    assert response.json()["total_count"] == 3
    assert not excluded.intersection(q["id"] for q in response.json()["questions"])


async def test_display_and_submit_share_answer_column_and_explanation(client, grammar_seed, sess):
    async with sess() as db:
        questions = (await db.execute(select(Question))).scalars().all()
        for q in questions:
            if q.content["grammar_topic_codes"] == ["t01"]:
                q.content = {**q.content, "answer": "B", "explanation": "过期解析"}
                q.answer = {"correct": "A", "explanation": "以答案列解析为准，第三人称单数用 is。"}
        await db.commit()
    played = await play(client, ["t01"], 3, correct=True)
    assert all(q["content"]["answer"] == "A" for q in played["start"]["questions"])
    assert played["result"]["correct_count"] == 3
    assert all("以答案列解析为准" in d["explanation"] for d in played["result"]["details"])
