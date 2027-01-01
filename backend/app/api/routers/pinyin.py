"""拼音小课堂：课程、评测、间隔复习与成长激励 API。"""
import json
import random
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.character import GradeCharacter
from app.models.pinyin import (
    PinyinDailyActivity,
    PinyinLessonContent,
    PinyinLessonProgress,
    PinyinMistake,
    PinyinReadingAttempt,
)
from app.models.user import User, UserRole
from app.services.pinyin_catalog import CATALOG_VERSION, CONFUSION_GROUPS, DEFAULT_LESSONS

router = APIRouter(prefix="/pinyin", tags=["pinyin"])

LESSON_IDS = {lesson["id"] for lesson in DEFAULT_LESSONS}
FALLBACK_PINYIN = ["mā", "má", "mǎ", "mà", "ā", "á", "ǎ", "à", "yī", "wū", "yú", "zhī"]
REVIEW_INTERVAL_DAYS = (1, 3, 7)


class ProgressUpdate(BaseModel):
    current_item: int = Field(0, ge=0, le=100)
    completed: bool = False
    best_score: Optional[int] = Field(None, ge=0, le=100)


class QuizAnswerIn(BaseModel):
    character: str = Field(..., min_length=1, max_length=20)
    correct_pinyin: str = Field(..., min_length=1, max_length=30)
    selected_pinyin: Optional[str] = Field(None, max_length=30)
    correct: bool


class QuizAttemptIn(BaseModel):
    lesson_id: Optional[str] = None
    mode: str = Field("lesson", pattern="^(lesson|practice|mistakes|confusion|daily)$")
    answers: List[QuizAnswerIn] = Field(default_factory=list, max_length=30)


class ReadingAttemptIn(BaseModel):
    lesson_id: str
    item_symbol: str = Field(..., min_length=1, max_length=30)
    target_text: str = Field(..., min_length=1, max_length=50)
    recognized_text: str = Field("", max_length=300)


class LessonContentIn(BaseModel):
    content: Dict[str, Any]
    enabled: bool = True


async def _seed_catalog(db: AsyncSession) -> None:
    existing = (await db.execute(select(func.count(PinyinLessonContent.id)))).scalar() or 0
    if existing:
        return
    for lesson in DEFAULT_LESSONS:
        db.add(PinyinLessonContent(
            id=lesson["id"], sort_order=lesson["order"],
            content=json.dumps(lesson, ensure_ascii=False), version=CATALOG_VERSION,
        ))
    await db.commit()


async def _touch_activity(
    db: AsyncSession,
    student_id: str,
    *,
    lesson_steps: int = 0,
    quiz_questions: int = 0,
    reading_attempts: int = 0,
    points: int = 0,
) -> None:
    today = date.today()
    row = (await db.execute(select(PinyinDailyActivity).where(
        PinyinDailyActivity.student_id == student_id,
        PinyinDailyActivity.activity_date == today,
    ))).scalar_one_or_none()
    if not row:
        row = PinyinDailyActivity(student_id=student_id, activity_date=today)
        db.add(row)
    row.lesson_steps = (row.lesson_steps or 0) + lesson_steps
    row.quiz_questions = (row.quiz_questions or 0) + quiz_questions
    row.reading_attempts = (row.reading_attempts or 0) + reading_attempts
    row.points = (row.points or 0) + points


def _daily_summary(rows: list[PinyinDailyActivity], due_reviews: int) -> dict:
    today = date.today()
    dates = {row.activity_date for row in rows}
    streak = 0
    cursor = today if today in dates else today - timedelta(days=1)
    while cursor in dates:
        streak += 1
        cursor -= timedelta(days=1)
    today_row = next((row for row in rows if row.activity_date == today), None)
    learned = (today_row.lesson_steps or 0) if today_row else 0
    quizzed = (today_row.quiz_questions or 0) if today_row else 0
    read = (today_row.reading_attempts or 0) if today_row else 0
    tasks = [
        {"id": "learn", "label": "学习 3 个拼音", "current": min(learned, 3), "target": 3},
        {"id": "review", "label": "完成今日复习", "current": max(0, due_reviews - 0) if due_reviews == 0 else 0, "target": due_reviews},
        {"id": "read", "label": "完成 2 次跟读", "current": min(read, 2), "target": 2},
        {"id": "quiz", "label": "答对 5 道题", "current": min(quizzed, 5), "target": 5},
    ]
    # 没有到期错题时，“今日复习”直接完成。
    if due_reviews == 0:
        tasks[1]["current"] = 1
        tasks[1]["target"] = 1
    total_points = sum(row.points or 0 for row in rows)
    badges = []
    if streak >= 3:
        badges.append({"id": "streak-3", "name": "三日小火苗", "icon": "🔥"})
    if streak >= 7:
        badges.append({"id": "streak-7", "name": "一周坚持星", "icon": "⭐"})
    if total_points >= 100:
        badges.append({"id": "points-100", "name": "拼音百炼章", "icon": "🏅"})
    return {"streak_days": streak, "today_points": today_row.points if today_row else 0, "total_points": total_points, "tasks": tasks, "badges": badges}


def _validate_lesson(lesson_id: Optional[str]) -> None:
    if lesson_id and lesson_id not in LESSON_IDS:
        raise HTTPException(status_code=400, detail="未知拼音课程")


def evaluate_reading(target: str, recognized: str) -> tuple[int, bool, str]:
    """目标内容识别匹配度：比较 ASR 识别文本与目标文本的命中程度。

    只反映“听清的内容是否等于目标内容”，不反映声母/韵母/声调的实际发音水平。
    """
    punctuation = "，。！？、,.!?；;：: \n\t"
    target_clean = "".join(ch for ch in target.strip() if ch not in punctuation)
    actual_clean = "".join(ch for ch in recognized.strip() if ch not in punctuation)
    if not actual_clean:
        return 0, False, "没有听清，再靠近一点大声读一次。"
    if actual_clean == target_clean:
        return 100, True, "识别到的内容和目标完全一致！"
    if target_clean in actual_clean:
        return 88, True, "内容识别对了，再试着读得更干脆一些。"
    ratio = SequenceMatcher(None, target_clean, actual_clean).ratio()
    score = max(20, round(ratio * 100))
    if score >= 70:
        return score, True, "识别结果已经很接近目标，注意把每个音读完整。"
    if score >= 40:
        return score, False, "离目标还有一点距离，先听示范再试一次。"
    return score, False, "识别结果和目标差别较大，听完示范慢慢读。"


# 带调韵母 → 基础字母，用于判断音节里是否存在声母、是否有声调标记
_TONE_VOWELS = {
    "ā": "a", "á": "a", "ǎ": "a", "à": "a",
    "ē": "e", "é": "e", "ě": "e", "è": "e",
    "ī": "i", "í": "i", "ǐ": "i", "ì": "i",
    "ō": "o", "ó": "o", "ǒ": "o", "ò": "o",
    "ū": "u", "ú": "u", "ǔ": "u", "ù": "u",
    "ǖ": "ü", "ǘ": "ü", "ǚ": "ü", "ǜ": "ü",
}
_VOWEL_LETTERS = set("aeiouüê")

READING_SCORING_NOTE = (
    "分数是“目标内容识别匹配度”：识别到的文字与目标一致就得分高，"
    "不代表声母、韵母、声调的实际发音水平，也不作为掌握判断依据。"
)

_CHECK_TIPS = {
    "initial": "起音读得轻而短，先听示范里最开头那一下，再照着来一遍。",
    "final": "韵母要读饱满，留意舌头位置和尾音收到哪里，跟示范对比一下。",
    "tone": "听示范的音高走向，用手指在空中画一画，再读一遍看看是不是一样。",
}


def build_reading_feedback(item: dict) -> dict:
    """按音节结构给“听示范 + 自查提示”，不输出分项分数（F16）。

    ASR 只提供识别文本，没有声学与音高证据，据此算出的声母/韵母/声调分数
    无法说明实际哪个维度薄弱，因此改为可操作的自查提示，并把课程聚焦的维度排在前。
    """
    syllable = (item.get("examplePinyin") or "").strip().lower()
    kind = item.get("kind") or ""
    plain = "".join(_TONE_VOWELS.get(ch, ch) for ch in syllable)
    candidates = []
    if plain and plain[0] not in _VOWEL_LETTERS:
        candidates.append({"key": "initial", "label": "声母", "tip": _CHECK_TIPS["initial"]})
    if any(ch in _VOWEL_LETTERS for ch in plain):
        candidates.append({"key": "final", "label": "韵母", "tip": _CHECK_TIPS["final"]})
    if any(ch in _TONE_VOWELS for ch in syllable):
        candidates.append({"key": "tone", "label": "声调", "tip": _CHECK_TIPS["tone"]})
    if kind in ("initial", "final", "tone"):
        candidates.sort(key=lambda entry: entry["key"] != kind)
    return {"check_items": candidates}


async def _resolve_reading_item(db: AsyncSession, lesson_id: str, item_symbol: str) -> dict:
    """从课程目录定位跟读条目，拿音节本身的结构信息，而不是从识别结果猜。"""
    await _seed_catalog(db)
    row = (await db.execute(select(PinyinLessonContent).where(
        PinyinLessonContent.id == lesson_id
    ))).scalar_one_or_none()
    lesson = None
    if row:
        try:
            lesson = json.loads(row.content)
        except json.JSONDecodeError:
            lesson = None
    if lesson is None:
        lesson = next((item for item in DEFAULT_LESSONS if item["id"] == lesson_id), {})
    for item in lesson.get("items", []):
        if item.get("symbol") == item_symbol:
            return item
    return {}


@router.get("/catalog")
async def get_catalog(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _seed_catalog(db)
    rows = (await db.execute(select(PinyinLessonContent).where(
        PinyinLessonContent.enabled.is_(True)
    ).order_by(PinyinLessonContent.sort_order))).scalars().all()
    return {
        "version": max((row.version for row in rows), default=CATALOG_VERSION),
        "lessons": [json.loads(row.content) for row in rows],
        "confusion_groups": CONFUSION_GROUPS,
    }


@router.put("/catalog/{lesson_id}")
async def update_catalog_lesson(
    lesson_id: str,
    data: LessonContentIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.role not in (UserRole.ADMIN.value, UserRole.SUPERADMIN.value):
        raise HTTPException(status_code=403, detail="仅管理员可编辑拼音课程")
    if data.content.get("id") != lesson_id or not data.content.get("items"):
        raise HTTPException(status_code=400, detail="课程 ID 或知识点不能为空")
    row = await db.get(PinyinLessonContent, lesson_id)
    if not row:
        row = PinyinLessonContent(id=lesson_id, sort_order=int(data.content.get("order", 99)), content="{}")
        db.add(row)
    row.sort_order = int(data.content.get("order", row.sort_order or 99))
    row.content = json.dumps(data.content, ensure_ascii=False)
    row.enabled = data.enabled
    row.version = (row.version or 0) + 1
    row.updated_at = datetime.utcnow()
    await db.commit()
    return {"success": True, "lesson_id": lesson_id, "version": row.version}


@router.get("/overview")
async def get_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    progress_rows = (await db.execute(
        select(PinyinLessonProgress).where(PinyinLessonProgress.student_id == current_user.id)
    )).scalars().all()
    pending_mistakes = (await db.execute(
        select(func.count(PinyinMistake.id)).where(
            PinyinMistake.student_id == current_user.id,
            PinyinMistake.mastered.is_(False),
        )
    )).scalar() or 0
    due_reviews = (await db.execute(
        select(func.count(PinyinMistake.id)).where(
            PinyinMistake.student_id == current_user.id,
            PinyinMistake.mastered.is_(False),
            (PinyinMistake.next_review_at.is_(None) | (PinyinMistake.next_review_at <= datetime.utcnow())),
        )
    )).scalar() or 0
    reading_stats = (await db.execute(
        select(func.count(PinyinReadingAttempt.id), func.max(PinyinReadingAttempt.score)).where(
            PinyinReadingAttempt.student_id == current_user.id
        )
    )).one()
    activity_rows = (await db.execute(
        select(PinyinDailyActivity).where(
            PinyinDailyActivity.student_id == current_user.id,
            PinyinDailyActivity.activity_date >= date.today() - timedelta(days=60),
        ).order_by(PinyinDailyActivity.activity_date.desc())
    )).scalars().all()
    weak_rows = (await db.execute(
        select(PinyinMistake.lesson_id, func.sum(PinyinMistake.mistake_count)).where(
            PinyinMistake.student_id == current_user.id,
            PinyinMistake.mastered.is_(False),
        ).group_by(PinyinMistake.lesson_id).order_by(func.sum(PinyinMistake.mistake_count).desc()).limit(3)
    )).all()
    return {
        "lessons": {
            row.lesson_id: {
                "current_item": row.current_item or 0,
                "completed": bool(row.completed),
                "best_score": row.best_score or 0,
                "attempt_count": row.attempt_count or 0,
            }
            for row in progress_rows
        },
        "completed_lesson_ids": [row.lesson_id for row in progress_rows if row.completed],
        "best_score": max((row.best_score or 0 for row in progress_rows), default=0),
        "pending_mistakes": pending_mistakes,
        "due_reviews": due_reviews,
        "reading_attempt_count": reading_stats[0] or 0,
        "reading_best_score": reading_stats[1] or 0,
        "weak_areas": [{"lesson_id": row[0], "mistakes": row[1] or 0} for row in weak_rows if row[0]],
        "growth": _daily_summary(activity_rows, due_reviews),
    }


@router.put("/progress/{lesson_id}")
async def update_progress(
    lesson_id: str,
    data: ProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _validate_lesson(lesson_id)
    row = (await db.execute(select(PinyinLessonProgress).where(
        PinyinLessonProgress.student_id == current_user.id,
        PinyinLessonProgress.lesson_id == lesson_id,
    ))).scalar_one_or_none()
    if not row:
        row = PinyinLessonProgress(student_id=current_user.id, lesson_id=lesson_id)
        db.add(row)
    row.current_item = max(row.current_item or 0, data.current_item)
    if data.completed:
        row.completed = True
        row.completed_at = row.completed_at or datetime.utcnow()
    if data.best_score is not None:
        row.best_score = max(row.best_score or 0, data.best_score)
        row.attempt_count = (row.attempt_count or 0) + 1
    row.updated_at = datetime.utcnow()
    await _touch_activity(db, current_user.id, lesson_steps=1, points=2)
    await db.commit()
    return {"success": True, "lesson_id": lesson_id, "completed": bool(row.completed), "best_score": row.best_score or 0}


@router.post("/quiz-attempts")
async def submit_quiz_attempt(
    data: QuizAttemptIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _validate_lesson(data.lesson_id)
    now = datetime.utcnow()
    correct_count = 0
    for answer in data.answers:
        existing = (await db.execute(select(PinyinMistake).where(
            PinyinMistake.student_id == current_user.id,
            PinyinMistake.character == answer.character,
            PinyinMistake.correct_pinyin == answer.correct_pinyin,
        ))).scalar_one_or_none()
        if answer.correct:
            correct_count += 1
            if existing:
                existing.review_count = (existing.review_count or 0) + 1
                existing.correct_streak = (existing.correct_streak or 0) + 1
                existing.last_review_at = now
                next_level = min((existing.review_level or 0) + 1, len(REVIEW_INTERVAL_DAYS))
                existing.review_level = next_level
                if next_level >= len(REVIEW_INTERVAL_DAYS):
                    existing.mastered = True
                    existing.next_review_at = None
                else:
                    existing.next_review_at = now + timedelta(days=REVIEW_INTERVAL_DAYS[next_level])
            continue
        if not existing:
            existing = PinyinMistake(
                student_id=current_user.id,
                character=answer.character,
                correct_pinyin=answer.correct_pinyin,
                lesson_id=data.lesson_id,
                first_wrong_at=now,
            )
            db.add(existing)
        else:
            existing.mistake_count = (existing.mistake_count or 0) + 1
        existing.last_wrong_pinyin = answer.selected_pinyin
        existing.last_wrong_at = now
        existing.correct_streak = 0
        existing.review_level = 0
        existing.next_review_at = now + timedelta(days=REVIEW_INTERVAL_DAYS[0])
        existing.mastered = False
    await _touch_activity(
        db, current_user.id,
        quiz_questions=correct_count,
        points=correct_count * 3 + (len(data.answers) - correct_count),
    )
    await db.commit()
    total = len(data.answers)
    return {
        "success": True,
        "correct_count": correct_count,
        "total_count": total,
        "accuracy": round(correct_count / total, 2) if total else 0,
    }


@router.get("/mistakes")
async def get_mistake_practice(
    limit: int = Query(10, ge=1, le=30),
    due_only: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(PinyinMistake).where(
        PinyinMistake.student_id == current_user.id,
        PinyinMistake.mastered.is_(False),
    )
    if due_only:
        query = query.where(PinyinMistake.next_review_at.is_(None) | (PinyinMistake.next_review_at <= datetime.utcnow()))
    mistakes = (await db.execute(
        query.order_by(PinyinMistake.last_wrong_at.desc()).limit(limit)
    )).scalars().all()
    if not mistakes:
        return {"questions": [], "total": 0}

    db_pinyin = (await db.execute(
        select(GradeCharacter.pinyin).where(GradeCharacter.pinyin.isnot(None)).distinct().limit(120)
    )).scalars().all()
    pool = list(dict.fromkeys([
        *(item.correct_pinyin for item in mistakes),
        *(item.last_wrong_pinyin for item in mistakes if item.last_wrong_pinyin),
        *db_pinyin,
        *FALLBACK_PINYIN,
    ]))
    questions = []
    for item in mistakes:
        distractors = [pinyin for pinyin in pool if pinyin != item.correct_pinyin]
        chosen = random.sample(distractors, min(3, len(distractors)))
        while len(chosen) < 3:
            candidate = FALLBACK_PINYIN[len(chosen) % len(FALLBACK_PINYIN)]
            if candidate != item.correct_pinyin and candidate not in chosen:
                chosen.append(candidate)
        options = [item.correct_pinyin, *chosen]
        random.shuffle(options)
        questions.append({
            "mistake_id": item.id,
            "character": item.character,
            "correct_pinyin": item.correct_pinyin,
            "options": options,
            "answer_index": options.index(item.correct_pinyin),
            "mistake_count": item.mistake_count or 1,
            "review_level": item.review_level or 0,
        })
    return {"questions": questions, "total": len(questions)}


@router.get("/confusion-practice")
async def get_confusion_practice(
    group_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
):
    groups = [group for group in CONFUSION_GROUPS if not group_id or group["id"] == group_id]
    if not groups:
        raise HTTPException(status_code=404, detail="未找到易混音专项")
    all_pinyin = list(dict.fromkeys([pair[1] for group in CONFUSION_GROUPS for pair in group["examples"]] + FALLBACK_PINYIN))
    questions = []
    for group in groups:
        group_pinyin = [pair[1] for pair in group["examples"]]
        for character, correct in group["examples"]:
            paired = [item for item in group_pinyin if item != correct]
            fillers = random.sample([item for item in all_pinyin if item != correct and item not in paired], 3 - len(paired))
            options = [correct, *paired, *fillers]
            random.shuffle(options)
            questions.append({
                "character": character, "correct_pinyin": correct, "options": options,
                "answer_index": options.index(correct),
            })
    random.shuffle(questions)
    return {"questions": questions[:10], "total": min(10, len(questions)), "groups": groups}


@router.post("/reading-attempts")
async def submit_reading_attempt(
    data: ReadingAttemptIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _validate_lesson(data.lesson_id)
    score, passed, feedback = evaluate_reading(data.target_text, data.recognized_text)
    item = await _resolve_reading_item(db, data.lesson_id, data.item_symbol)
    feedback_payload = build_reading_feedback(item)
    row = PinyinReadingAttempt(
        student_id=current_user.id,
        lesson_id=data.lesson_id,
        item_symbol=data.item_symbol,
        target_text=data.target_text,
        recognized_text=data.recognized_text,
        score=score,
        passed=passed,
        feedback=feedback,
    )
    db.add(row)
    await _touch_activity(db, current_user.id, reading_attempts=1, points=5 if passed else 2)
    await db.commit()
    best_score = (await db.execute(select(func.max(PinyinReadingAttempt.score)).where(
        PinyinReadingAttempt.student_id == current_user.id,
        PinyinReadingAttempt.item_symbol == data.item_symbol,
    ))).scalar() or score
    return {
        "id": row.id, "score": score, "passed": passed,
        "feedback": row.feedback, "recognized_text": data.recognized_text,
        "best_score": best_score, "score_label": "目标内容识别匹配度",
        "scoring_note": READING_SCORING_NOTE, **feedback_payload,
    }


@router.get("/reading-history")
async def get_reading_history(
    item_symbol: Optional[str] = None,
    limit: int = Query(10, ge=1, le=30),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(PinyinReadingAttempt).where(PinyinReadingAttempt.student_id == current_user.id)
    if item_symbol:
        query = query.where(PinyinReadingAttempt.item_symbol == item_symbol)
    rows = (await db.execute(query.order_by(PinyinReadingAttempt.created_at.desc()).limit(limit))).scalars().all()
    return {"attempts": [{
        "id": row.id, "item_symbol": row.item_symbol, "score": row.score,
        "passed": row.passed, "feedback": row.feedback,
        "scoring_note": READING_SCORING_NOTE,
        "created_at": row.created_at.isoformat(),
    } for row in rows]}
