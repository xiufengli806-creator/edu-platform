"""
主题词库 API

流程：选主题词书 → 设置每日计划 → 逐词答题（选择题）→ 即时判定 → 间隔重复复习
"""
import json
import random
from datetime import datetime, timedelta
from typing import Optional, List, Dict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.vocab_book import VocabBook, VocabBookPlan, VocabBookRecord
from app.api.routers.practice import _get_student

router = APIRouter(prefix="/vocab-book", tags=["vocab-book"])

# 间隔排期（与 vocab.py 保持一致）
CORRECT_REVIEW_INTERVAL = 3
WRONG_REVIEW_INTERVAL = 1
MASTER_STREAK = 2


def _parse_items(raw) -> List[Dict]:
    """解析 content_items JSON"""
    if not raw:
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return []
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict) and item.get("text")]


# ============ Schemas ============

class CreatePlanRequest(BaseModel):
    daily_words: int = 10


class SubmitAnswerRequest(BaseModel):
    word: str
    meaning: str
    direction: str  # "en2zh" 或 "zh2en"
    correct: bool
    word_index: int


# ============ Endpoints ============

@router.get("/list")
async def list_vocab_books(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取所有主题词书列表（含学生进度）"""
    student = await _get_student(current_user, db)

    result = await db.execute(
        select(VocabBook).order_by(VocabBook.category, VocabBook.name)
    )
    books = result.scalars().all()

    if not books:
        return {"books": []}

    book_ids = [b.id for b in books]

    # 查询学生进度
    mastery_result = await db.execute(
        select(
            VocabBookRecord.book_id,
            func.count(VocabBookRecord.id),
            func.count(case((VocabBookRecord.mastery_level == "instant", 1))),
        ).where(
            VocabBookRecord.student_id == student.id,
            VocabBookRecord.book_id.in_(book_ids),
        ).group_by(VocabBookRecord.book_id)
    )
    progress_map = {}
    for book_id, total, mastered in mastery_result.all():
        progress_map[book_id] = {"practiced": total, "mastered": mastered}

    # 查询计划
    plan_result = await db.execute(
        select(VocabBookPlan).where(
            VocabBookPlan.student_id == student.id,
            VocabBookPlan.book_id.in_(book_ids),
        )
    )
    plan_map = {p.book_id: p for p in plan_result.scalars().all()}

    # 构造返回
    items = []
    for book in books:
        prog = progress_map.get(book.id, {"practiced": 0, "mastered": 0})
        plan = plan_map.get(book.id)
        items.append({
            "id": book.id,
            "name": book.name,
            "topic": book.topic,
            "category": book.category,
            "emoji": book.emoji,
            "difficulty": book.difficulty,
            "description": book.description,
            "word_count": book.word_count,
            "practiced": prog["practiced"],
            "mastered": prog["mastered"],
            "has_plan": plan is not None,
            "daily_words": plan.daily_words if plan else None,
            "completed_words": plan.completed_words if plan else 0,
            "total_words": plan.total_words if plan else 0,
        })

    return {"books": items}


@router.get("/{book_id}/words")
async def get_book_words(
    book_id: str,
    mode: str = Query("all", description="all / review / new"),
    batch_size: int = Query(10, ge=5, le=30),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取词书的单词列表（含掌握状态）"""
    student = await _get_student(current_user, db)

    # 获取词书
    book = await db.get(VocabBook, book_id)
    if not book:
        raise HTTPException(404, "词书不存在")

    items = _parse_items(book.content_items)
    if not items:
        raise HTTPException(404, "词书暂无数据")

    # 获取掌握记录
    record_result = await db.execute(
        select(VocabBookRecord).where(
            VocabBookRecord.student_id == student.id,
            VocabBookRecord.book_id == book_id,
        )
    )
    records = {r.word_index: r for r in record_result.scalars().all()}

    # 展开单词
    words = []
    now = datetime.utcnow()
    for idx, item in enumerate(items):
        record = records.get(idx)
        status = "new"
        streak = 0
        next_review = None
        if record:
            streak = record.streak or 0
            next_review = record.next_review_at.isoformat() if record.next_review_at else None
            if record.mastery_level == "instant" and streak >= MASTER_STREAK:
                status = "mastered"
            elif record.learn_count > 0:
                status = "learning"

        # 模式过滤
        if mode == "review" and (not record or not record.next_review_at or record.next_review_at > now):
            continue
        if mode == "new" and status != "new":
            continue

        words.append({
            "word": item["text"],
            "type": item.get("type", "word"),
            "phonetic": item.get("phonetic"),
            "meaning": item["meaning"],
            "example": item.get("example"),
            "word_index": idx,
            "status": status,
            "streak": streak,
            "next_review": next_review,
        })

    # 统计
    total = len(items)
    new_count = sum(1 for w in words if w["status"] == "new")
    learning_count = sum(1 for w in words if w["status"] == "learning")
    mastered_count = sum(1 for w in words if w["status"] == "mastered")

    return {
        "book_id": book_id,
        "book_name": book.name,
        "words": words[:batch_size],
        "total": total,
        "new_count": new_count,
        "learning_count": learning_count,
        "mastered_count": mastered_count,
    }


@router.post("/{book_id}/submit")
async def submit_answer(
    book_id: str,
    req: SubmitAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交答题结果，更新掌握记录"""
    student = await _get_student(current_user, db)

    book = await db.get(VocabBook, book_id)
    if not book:
        raise HTTPException(404, "词书不存在")

    now = datetime.utcnow()

    # 查找或创建记录
    result = await db.execute(
        select(VocabBookRecord).where(
            VocabBookRecord.student_id == student.id,
            VocabBookRecord.book_id == book_id,
            VocabBookRecord.word_index == req.word_index,
        )
    )
    record = result.scalar_one_or_none()

    if not record:
        record = VocabBookRecord(
            student_id=student.id,
            book_id=book_id,
            word_index=req.word_index,
            word=req.word,
        )
        db.add(record)

    record.learn_count += 1
    record.last_learned_at = now

    if req.correct:
        record.streak = (record.streak or 0) + 1
        if record.streak >= MASTER_STREAK:
            record.mastery_level = "instant"
        else:
            record.mastery_level = "hint1" if record.streak == 1 else "hint2plus"
        record.next_review_at = now + timedelta(days=CORRECT_REVIEW_INTERVAL)
    else:
        record.streak = 0
        record.mastery_level = "unknown"
        record.next_review_at = now + timedelta(days=WRONG_REVIEW_INTERVAL)

    await db.commit()

    return {
        "correct": req.correct,
        "mastery_level": record.mastery_level,
        "streak": record.streak,
        "next_review": record.next_review_at.isoformat() if record.next_review_at else None,
    }


@router.get("/{book_id}/options")
async def get_options(
    book_id: str,
    word: str = Query(..., description="目标单词"),
    count: int = Query(3, ge=1, le=5),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """生成选择题选项（1正确 + N干扰）"""
    book = await db.get(VocabBook, book_id)
    if not book:
        raise HTTPException(404, "词书不存在")

    items = _parse_items(book.content_items)

    # 找目标单词的释义
    target_meaning = None
    all_meanings = []
    for item in items:
        meaning = item.get("meaning", "")
        all_meanings.append(meaning)
        if item["text"] == word:
            target_meaning = meaning

    if target_meaning is None:
        raise HTTPException(404, f"未找到单词: {word}")

    # 生成干扰项
    distractors = [m for m in all_meanings if m != target_meaning]
    distractors = list(dict.fromkeys(distractors))  # 去重
    if len(distractors) > count:
        distractors = random.sample(distractors, count)

    options = [target_meaning] + distractors
    random.shuffle(options)
    answer_index = options.index(target_meaning)

    return {
        "word": word,
        "options": options,
        "answer_index": answer_index,
    }


@router.get("/{book_id}/plan")
async def get_plan(
    book_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取词书学习计划"""
    student = await _get_student(current_user, db)

    result = await db.execute(
        select(VocabBookPlan).where(
            VocabBookPlan.student_id == student.id,
            VocabBookPlan.book_id == book_id,
        )
    )
    plan = result.scalar_one_or_none()

    if not plan:
        return {"has_plan": False, "book_id": book_id}

    book = await db.get(VocabBook, book_id)
    total_words = book.word_count if book else plan.total_words
    total_days = max(1, (total_words + plan.daily_words - 1) // plan.daily_words)

    return {
        "has_plan": True,
        "book_id": book_id,
        "daily_words": plan.daily_words,
        "total_words": total_words,
        "completed_words": plan.completed_words,
        "total_days": total_days,
        "completed_days": plan.completed_words // plan.daily_words,
        "current_day": plan.completed_words // plan.daily_words + 1,
    }


@router.post("/{book_id}/plan")
async def create_plan(
    book_id: str,
    req: CreatePlanRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建或更新学习计划"""
    student = await _get_student(current_user, db)

    book = await db.get(VocabBook, book_id)
    if not book:
        raise HTTPException(404, "词书不存在")

    total_words = book.word_count

    result = await db.execute(
        select(VocabBookPlan).where(
            VocabBookPlan.student_id == student.id,
            VocabBookPlan.book_id == book_id,
        )
    )
    plan = result.scalar_one_or_none()

    now = datetime.utcnow()
    if plan:
        plan.daily_words = req.daily_words
        plan.total_words = total_words
        plan.updated_at = now
    else:
        import uuid
        plan = VocabBookPlan(
            id=uuid.uuid4().hex[:36],
            student_id=student.id,
            book_id=book_id,
            daily_words=req.daily_words,
            total_words=total_words,
            completed_words=0,
            started_at=now,
            updated_at=now,
        )
        db.add(plan)

    await db.commit()

    total_days = max(1, (total_words + req.daily_words - 1) // req.daily_words)

    return {
        "has_plan": True,
        "book_id": book_id,
        "daily_words": req.daily_words,
        "total_words": total_words,
        "completed_words": plan.completed_words,
        "total_days": total_days,
        "completed_days": plan.completed_words // req.daily_words,
        "current_day": plan.completed_words // req.daily_words + 1,
    }


@router.get("/{book_id}/today")
async def get_today_words(
    book_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取今日任务单词（按计划偏移量取下一批）"""
    student = await _get_student(current_user, db)

    # 获取计划
    result = await db.execute(
        select(VocabBookPlan).where(
            VocabBookPlan.student_id == student.id,
            VocabBookPlan.book_id == book_id,
        )
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(404, "尚未设置计划，请先创建计划")

    # 获取词书
    book = await db.get(VocabBook, book_id)
    if not book:
        raise HTTPException(404, "词书不存在")

    items = _parse_items(book.content_items)

    # 按计划偏移量取今天的一批
    offset = plan.completed_words
    limit = plan.daily_words
    today_items = items[offset:offset + limit]

    # 获取掌握记录
    record_result = await db.execute(
        select(VocabBookRecord).where(
            VocabBookRecord.student_id == student.id,
            VocabBookRecord.book_id == book_id,
        )
    )
    records = {r.word_index: r for r in record_result.scalars().all()}

    today_words = []
    for i, item in enumerate(today_items):
        idx = offset + i
        record = records.get(idx)
        status = "new"
        if record and record.learn_count > 0:
            status = "learning" if record.mastery_level != "instant" else "mastered"
        today_words.append({
            "word": item["text"],
            "type": item.get("type", "word"),
            "phonetic": item.get("phonetic"),
            "meaning": item["meaning"],
            "example": item.get("example"),
            "word_index": idx,
            "status": status,
        })

    remaining = max(0, len(items) - offset - len(today_words))

    return {
        "book_id": book_id,
        "book_name": book.name,
        "daily_words": plan.daily_words,
        "words": today_words,
        "offset": offset,
        "today_count": len(today_words),
        "remaining": remaining,
        "total_words": len(items),
        "completed_words": plan.completed_words,
        "is_finished": len(today_words) == 0,
    }


@router.post("/{book_id}/today/complete")
async def complete_today_word(
    book_id: str,
    word: str = Query(..., description="完成的单词"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """标记今日任务中的一个单词完成（推进偏移量）"""
    student = await _get_student(current_user, db)

    result = await db.execute(
        select(VocabBookPlan).where(
            VocabBookPlan.student_id == student.id,
            VocabBookPlan.book_id == book_id,
        )
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(404, "尚未设置计划")

    plan.completed_words = min(plan.completed_words + 1, plan.total_words)
    plan.updated_at = datetime.utcnow()
    await db.commit()

    return {
        "completed_words": plan.completed_words,
        "total_words": plan.total_words,
        "remaining": max(0, plan.total_words - plan.completed_words),
    }
