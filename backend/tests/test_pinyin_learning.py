import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.routers.pinyin import (
    ProgressUpdate,
    QuizAnswerIn,
    QuizAttemptIn,
    ReadingAttemptIn,
    READING_SCORING_NOTE,
    build_reading_feedback,
    evaluate_reading,
    get_catalog,
    get_confusion_practice,
    get_mistake_practice,
    get_overview,
    submit_quiz_attempt,
    submit_reading_attempt,
    update_progress,
)
from app.models.base import Base
from app.models.character import GradeCharacter
from app.models.pinyin import (
    PinyinDailyActivity,
    PinyinLessonContent,
    PinyinLessonProgress,
    PinyinMistake,
    PinyinReadingAttempt,
)
from app.models.user import User


def test_reading_exact_match():
    score, passed, feedback = evaluate_reading("妈", "妈")
    assert score == 100
    assert passed is True
    assert feedback


def test_reading_accepts_target_in_phrase():
    score, passed, _ = evaluate_reading("妈", "妈妈")
    assert score == 88
    assert passed is True


def test_reading_empty_result_prompts_retry():
    score, passed, feedback = evaluate_reading("妈", "")
    assert score == 0
    assert passed is False
    assert "没有听清" in feedback


def test_reading_feedback_gives_demo_and_self_check():
    """F16：分项不再给分数，只给听示范与自查提示。"""
    payload = build_reading_feedback({"symbol": "m", "examplePinyin": "mā", "kind": "initial"})
    assert [item["label"] for item in payload["check_items"]] == ["声母", "韵母", "声调"]
    assert all(item["tip"] for item in payload["check_items"])
    assert "initial_score" not in payload
    assert "weakest_dimension" not in payload


def test_reading_feedback_follows_syllable_structure_not_recognition():
    """自查项根据音节本身的结构，识别文本影响不到它。"""
    finals = build_reading_feedback({"examplePinyin": "ài", "kind": "final"})["check_items"]
    assert [item["label"] for item in finals] == ["韵母", "声调"]
    tones = build_reading_feedback({"examplePinyin": "mǎ", "kind": "tone"})["check_items"]
    assert tones[0]["label"] == "声调"
    bare_initial = build_reading_feedback({"examplePinyin": "b", "kind": "initial"})["check_items"]
    assert [item["label"] for item in bare_initial] == ["声母"]


def test_scoring_note_denies_pronunciation_diagnosis():
    assert "匹配度" in READING_SCORING_NOTE
    assert "不代表" in READING_SCORING_NOTE and "掌握" in READING_SCORING_NOTE


def test_pinyin_learning_loop_persists_progress_mistakes_and_reading():
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all, tables=[
                User.__table__, GradeCharacter.__table__, PinyinLessonProgress.__table__,
                PinyinMistake.__table__, PinyinReadingAttempt.__table__,
                PinyinLessonContent.__table__, PinyinDailyActivity.__table__,
            ])
        user = User(id="student-pinyin", username="pinyin-student", hashed_password="test", role="student")
        async with factory() as db:
            db.add(user)
            await db.commit()
            await update_progress("simple-finals", ProgressUpdate(current_item=5, completed=True, best_score=80), user, db)
            overview = await get_overview(user, db)
            assert overview["completed_lesson_ids"] == ["simple-finals"]
            assert overview["best_score"] == 80

            wrong = QuizAttemptIn(
                lesson_id="simple-finals",
                mode="lesson",
                answers=[QuizAnswerIn(character="妈", correct_pinyin="mā", selected_pinyin="má", correct=False)],
            )
            await submit_quiz_attempt(wrong, user, db)
            practice = await get_mistake_practice(10, False, user, db)
            assert practice["total"] == 1
            assert practice["questions"][0]["correct_pinyin"] == "mā"

            correct = QuizAttemptIn(
                mode="mistakes",
                answers=[QuizAnswerIn(character="妈", correct_pinyin="mā", selected_pinyin="mā", correct=True)],
            )
            await submit_quiz_attempt(correct, user, db)
            await submit_quiz_attempt(correct, user, db)
            assert (await get_mistake_practice(10, False, user, db))["total"] == 1
            await submit_quiz_attempt(correct, user, db)
            assert (await get_mistake_practice(10, False, user, db))["total"] == 0

            reading = await submit_reading_attempt(
                ReadingAttemptIn(lesson_id="simple-finals", item_symbol="a", target_text="啊", recognized_text="啊"),
                user,
                db,
            )
            assert reading["score"] == 100
            assert reading["passed"] is True
            assert reading["score_label"] == "目标内容识别匹配度"
            assert [item["label"] for item in reading["check_items"]] == ["韵母", "声调"]
            assert "initial_score" not in reading
            assert reading["best_score"] == 100
            stored = (await db.execute(
                select(PinyinReadingAttempt).where(PinyinReadingAttempt.id == reading["id"])
            )).scalar_one()
            assert stored.initial_score == 0 and stored.tone_score == 0

            catalog = await get_catalog(user, db)
            assert len(catalog["lessons"]) >= 8
            assert any(lesson["id"] == "spelling-rules" for lesson in catalog["lessons"])
            assert catalog["confusion_groups"]

            confusion = await get_confusion_practice("nl", user)
            assert confusion["questions"]
            assert confusion["groups"][0]["id"] == "nl"
            assert all({"nǐ", "lǐ"}.issubset(set(question["options"])) for question in confusion["questions"])

            overview = await get_overview(user, db)
            assert overview["growth"]["today_points"] > 0
            assert overview["growth"]["streak_days"] == 1
        await engine.dispose()

    asyncio.run(scenario())
