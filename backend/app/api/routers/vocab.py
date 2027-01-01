"""
背单词 API（PU 级别词汇记忆系统）

流程：选 PU 级别 → 逐词答题（英译中 + 中译英，录音作答）→ 即时判定 → 汇总 → 错题重考 → 间隔回流
"""
import json
from datetime import datetime, timedelta
from typing import Optional, List, Dict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.knowledge_point import KnowledgePoint
from app.models.wordcard import VocabPlan
from app.api.routers.practice import _get_student

router = APIRouter(prefix="/vocab", tags=["vocab"])

# 间隔排期：答对后间隔3天再考，答错后间隔1天再考
CORRECT_REVIEW_INTERVAL = 3   # 答对后间隔天数
WRONG_REVIEW_INTERVAL = 1     # 答错后间隔天数
MASTER_STREAK = 2             # 连续答对几次算掌握


# ============ Schemas ============

class SubmitAnswerRequest(BaseModel):
    word: str
    meaning: str
    direction: str  # "en2zh" 或 "zh2en"
    correct: bool
    pu_level: str
    unit: str


class MarkMasteredRequest(BaseModel):
    word: str
    pu_level: str
    mastered: bool = True  # True=标记已掌握 / False=取消掌握
    knowledge_point_id: Optional[str] = None  # 优先用它精确定位（同名跨单元词避免标错）
    item_index: Optional[int] = None


class VocabWordItem(BaseModel):
    word: str
    phonetic: Optional[str] = None
    meaning: str
    example: Optional[str] = None
    phrase: Optional[str] = None  # 首个短语「英文｜中文」，供词表揭示后扩展展示
    unit: str
    status: str = "new"  # new / learning / mastered
    streak: int = 0
    next_review: Optional[str] = None


# ============ 内部工具 ============

def _get_mastery_key(word: str, direction: str) -> str:
    """生成掌握记录的唯一键"""
    return f"{word}::{direction}"


def _phrase_brief(item: Dict) -> Optional[str]:
    """取词条的首个短语，拼成「英文｜中文」一行（词表揭示后的扩展内容用）"""
    phrases = item.get("phrases")
    if isinstance(phrases, list) and phrases:
        p = phrases[0]
        phrase = (p.get("phrase") or "").strip()
        meaning = (p.get("meaning") or "").strip()
        if phrase:
            return f"{phrase}｜{meaning}" if meaning else phrase
    return None


async def _get_vocab_mastery(db: AsyncSession, student_id: str):
    """获取学生的全部词汇掌握记录（从 word_card_records 中筛选 vocab 类型）"""
    # 使用 word_card_records 表，通过 knowledge_point_id 关联到 PU 级别
    # 但为了简化，我们创建一个内存中的掌握追踪
    # 实际数据存储在 word_card_records 中
    pass


# ============ Endpoints ============

@router.get("/levels")
async def get_vocab_levels(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取可用的 PU 级别列表（含单词数和进度）"""
    student = await _get_student(current_user, db)

    # 查询所有有 vocabulary 知识点的 PU 级别
    result = await db.execute(
        select(KnowledgePoint.level, KnowledgePoint.id, KnowledgePoint.content_items)
        .where(
            KnowledgePoint.subject == "EN",
            KnowledgePoint.dimension == "vocabulary",
            KnowledgePoint.level.in_(["PU0", "PU1"]),
            KnowledgePoint.content_items.isnot(None),
        )
    )
    rows = result.all()

    # 按 PU 级别聚合
    level_data: Dict[str, Dict] = {}
    for level, kp_id, content_json in rows:
        if level not in level_data:
            level_data[level] = {"word_count": 0, "units": set(), "kp_ids": []}
        items = content_json if isinstance(content_json, list) else (json.loads(content_json) if content_json else [])
        level_data[level]["word_count"] += len(items)
        # 从知识点名称提取单元（如 "U1·家庭成员词汇" -> "U01"）
        level_data[level]["kp_ids"].append(kp_id)

    # 查询学生的掌握进度
    from app.models.wordcard import WordCardRecord
    for level in level_data:
        kp_ids = level_data[level]["kp_ids"]
        progress_result = await db.execute(
            select(
                func.count(WordCardRecord.id),
                func.count(case((WordCardRecord.mastery_level == "instant", 1))),
            ).where(
                WordCardRecord.student_id == student.id,
                WordCardRecord.knowledge_point_id.in_(kp_ids),
            )
        )
        total, mastered = progress_result.one()
        level_data[level]["total"] = level_data[level]["word_count"]
        level_data[level]["practiced"] = total
        level_data[level]["mastered"] = mastered

    # 构造返回
    levels = []
    for level_name in sorted(level_data.keys()):
        data = level_data[level_name]
        levels.append({
            "level": level_name,
            "word_count": data["word_count"],
            "unit_count": len(set()),  # 后面补充
            "practiced": data.get("practiced", 0),
            "mastered": data.get("mastered", 0),
        })

    return {"levels": levels}


@router.get("/words/{pu_level}")
async def get_vocab_words(
    pu_level: str,
    mode: str = Query("all", description="all=全部 / review=到期复习 / new=未学"),
    batch_size: int = Query(10, ge=5, le=500, description="每批返回单词数"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取指定 PU 级别的单词列表（含掌握状态）"""
    student = await _get_student(current_user, db)

    # 获取该级别所有词汇知识点
    kp_result = await db.execute(
        select(KnowledgePoint)
        .where(
            KnowledgePoint.subject == "EN",
            KnowledgePoint.dimension == "vocabulary",
            KnowledgePoint.level == pu_level,
            KnowledgePoint.content_items.isnot(None),
        )
        .order_by(KnowledgePoint.unit, KnowledgePoint.name)
    )
    kps = kp_result.scalars().all()

    if not kps:
        raise HTTPException(status_code=404, detail=f"未找到 {pu_level} 的词汇数据")

    # 获取学生的掌握记录
    from app.models.wordcard import WordCardRecord
    kp_ids = [kp.id for kp in kps]
    record_result = await db.execute(
        select(WordCardRecord).where(
            WordCardRecord.student_id == student.id,
            WordCardRecord.knowledge_point_id.in_(kp_ids),
        )
    )
    records = {
        (r.knowledge_point_id, r.item_index): r
        for r in record_result.scalars().all()
    }

    # 展开所有单词
    words: List[Dict] = []
    for kp in kps:
        items = kp.content_items if isinstance(kp.content_items, list) else (json.loads(kp.content_items) if kp.content_items else [])
        for idx, item in enumerate(items):
            record = records.get((kp.id, idx))
            status = "new"
            streak = 0
            next_review = None
            if record:
                if record.mastery_level == "instant":
                    status = "mastered"
                    streak = record.streak or 0
                    next_review = record.next_review_at.isoformat() if record.next_review_at else None
                elif record.mastery_level == "learning":
                    status = "learning"
                    streak = record.streak or 0
                    next_review = record.next_review_at.isoformat() if record.next_review_at else None
                else:
                    status = "learning" if record.learn_count > 0 else "new"
                    streak = record.streak or 0
                    next_review = record.next_review_at.isoformat() if record.next_review_at else None

            words.append({
                "word": item.get("text") or item.get("word", ""),
                "phonetic": item.get("phonetic"),
                "meaning": item["meaning"],
                "example": item.get("example"),
                "phrase": _phrase_brief(item),
                "unit": kp.unit or "",
                "knowledge_point_id": kp.id,
                "item_index": idx,
                "status": status,
                "streak": streak,
                "next_review": next_review,
            })

    # 按模式筛选
    now = datetime.utcnow()
    if mode == "review":
        words = [w for w in words if w["next_review"] and datetime.fromisoformat(w["next_review"]) <= now]
    elif mode == "new":
        words = [w for w in words if w["status"] == "new"]

    # 排序：到期复习优先 > 学习中 > 新词
    def sort_key(w):
        if w["status"] == "learning" and w["next_review"]:
            return (0, w["next_review"])
        elif w["status"] == "new":
            return (1, w["unit"], w["item_index"])
        return (2, w["unit"], w["item_index"])

    words.sort(key=sort_key)

    # 统计
    total = len(words)
    new_count = sum(1 for w in words if w["status"] == "new")
    learning_count = sum(1 for w in words if w["status"] == "learning")
    mastered_count = sum(1 for w in words if w["status"] == "mastered")

    return {
        "words": words[:batch_size],
        "total": total,
        "new_count": new_count,
        "learning_count": learning_count,
        "mastered_count": mastered_count,
        "pu_level": pu_level,
    }


@router.post("/submit")
async def submit_vocab_answer(
    req: SubmitAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交单词答题结果，更新掌握状态和排期"""
    student = await _get_student(current_user, db)

    # 查找对应的知识点和索引
    kp_result = await db.execute(
        select(KnowledgePoint).where(
            KnowledgePoint.subject == "EN",
            KnowledgePoint.dimension == "vocabulary",
            KnowledgePoint.level == req.pu_level,
            KnowledgePoint.content_items.isnot(None),
        )
    )
    kps = kp_result.scalars().all()

    target_kp = None
    target_idx = None
    for kp in kps:
        items = kp.content_items if isinstance(kp.content_items, list) else (json.loads(kp.content_items) if kp.content_items else [])
        for idx, item in enumerate(items):
            if (item.get("text") or item.get("word", "")) == req.word:
                target_kp = kp
                target_idx = idx
                break
        if target_kp:
            break

    if not target_kp or target_idx is None:
        raise HTTPException(status_code=404, detail=f"未找到单词: {req.word}")

    # 查找或创建掌握记录
    from app.models.wordcard import WordCardRecord
    record_result = await db.execute(
        select(WordCardRecord).where(
            WordCardRecord.student_id == student.id,
            WordCardRecord.knowledge_point_id == target_kp.id,
            WordCardRecord.item_index == target_idx,
        )
    )
    record = record_result.scalar_one_or_none()

    now = datetime.utcnow()

    if not record:
        record = WordCardRecord(
            id=__import__("uuid").uuid4().hex[:36],
            student_id=student.id,
            knowledge_point_id=target_kp.id,
            item_index=target_idx,
            word=req.word,
            mastery_level="unknown",
            learn_count=0,
            streak=0,
            last_learned_at=None,
            next_review_at=None,
            created_at=now,
            updated_at=now,
        )
        db.add(record)

    # 更新掌握状态
    record.learn_count += 1
    record.last_learned_at = now
    record.updated_at = now

    if req.correct:
        record.streak = (record.streak or 0) + 1
        # 连续答对达到 MASTER_STREAK 次 → 已掌握
        if record.streak >= MASTER_STREAK:
            record.mastery_level = "instant"
        else:
            record.mastery_level = "learning"
        # 答对后间隔 CORRECT_REVIEW_INTERVAL 天再考
        record.next_review_at = now + timedelta(days=CORRECT_REVIEW_INTERVAL)
    else:
        record.streak = 0
        record.mastery_level = "unknown"
        # 答错后间隔 WRONG_REVIEW_INTERVAL 天再考
        record.next_review_at = now + timedelta(days=WRONG_REVIEW_INTERVAL)

    await db.commit()

    return {
        "word": req.word,
        "correct": req.correct,
        "streak": record.streak,
        "mastery_level": record.mastery_level,
        "next_review": record.next_review_at.isoformat() if record.next_review_at else None,
    }


@router.post("/mark-mastered")
async def mark_mastered(
    req: MarkMasteredRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """直接标记/取消标记单词已掌握（不走答题 streak 逻辑，供词表页“掌握✓”使用）"""
    student = await _get_student(current_user, db)

    from app.models.wordcard import WordCardRecord

    # 优先用 (knowledge_point_id, item_index) 精确定位，避免同名跨单元词标错记录
    target_kp_id = None
    target_idx = None
    if req.knowledge_point_id is not None and req.item_index is not None:
        target_kp_id = req.knowledge_point_id
        target_idx = req.item_index
    else:
        kp_result = await db.execute(
            select(KnowledgePoint).where(
                KnowledgePoint.subject == "EN",
                KnowledgePoint.dimension == "vocabulary",
                KnowledgePoint.level == req.pu_level,
                KnowledgePoint.content_items.isnot(None),
            )
        )
        kps = kp_result.scalars().all()
        for kp in kps:
            items = kp.content_items if isinstance(kp.content_items, list) else (json.loads(kp.content_items) if kp.content_items else [])
            for idx, item in enumerate(items):
                if (item.get("text") or item.get("word", "")) == req.word:
                    target_kp_id = kp.id
                    target_idx = idx
                    break
            if target_kp_id:
                break

    if target_kp_id is None or target_idx is None:
        raise HTTPException(status_code=404, detail=f"未找到单词: {req.word}")

    record_result = await db.execute(
        select(WordCardRecord).where(
            WordCardRecord.student_id == student.id,
            WordCardRecord.knowledge_point_id == target_kp_id,
            WordCardRecord.item_index == target_idx,
        )
    )
    record = record_result.scalar_one_or_none()
    now = datetime.utcnow()

    if not record:
        record = WordCardRecord(
            id=__import__("uuid").uuid4().hex[:36],
            student_id=student.id,
            knowledge_point_id=target_kp_id,
            item_index=target_idx,
            word=req.word,
            mastery_level="unknown",
            learn_count=0,
            streak=0,
            last_learned_at=None,
            next_review_at=None,
            created_at=now,
            updated_at=now,
        )
        db.add(record)

    if req.mastered:
        record.mastery_level = "instant"
        record.streak = max(record.streak or 0, MASTER_STREAK)
        record.next_review_at = now + timedelta(days=CORRECT_REVIEW_INTERVAL)
    else:
        # 取消掌握：未答过的词（learn_count=0）回到 new，否则回到 learning
        record.mastery_level = "unknown"
        record.streak = 0
        record.next_review_at = None
    record.last_learned_at = now
    record.updated_at = now

    await db.commit()
    return {
        "word": req.word,
        "mastery_level": record.mastery_level,
        "status": "mastered" if record.mastery_level == "instant" else (
            "new" if (record.mastery_level == "unknown" and (record.learn_count or 0) == 0) else "learning"
        ),
    }


@router.get("/progress/{pu_level}")
async def get_vocab_progress(
    pu_level: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取指定 PU 级别的学习进度汇总"""
    student = await _get_student(current_user, db)

    # 获取该级别所有词汇知识点
    kp_result = await db.execute(
        select(KnowledgePoint.id, KnowledgePoint.unit, KnowledgePoint.content_items)
        .where(
            KnowledgePoint.subject == "EN",
            KnowledgePoint.dimension == "vocabulary",
            KnowledgePoint.level == pu_level,
            KnowledgePoint.content_items.isnot(None),
        )
        .order_by(KnowledgePoint.unit)
    )
    kp_rows = kp_result.all()

    if not kp_rows:
        raise HTTPException(status_code=404, detail=f"未找到 {pu_level} 的词汇数据")

    # 统计总单词数
    total_words = 0
    unit_words: Dict[str, int] = {}
    for kp_id, unit, content_json in kp_rows:
        items = content_json if isinstance(content_json, list) else (json.loads(content_json) if content_json else [])
        count = len(items)
        total_words += count
        unit_name = unit or "未知"
        unit_words[unit_name] = unit_words.get(unit_name, 0) + count

    # 获取掌握记录
    from app.models.wordcard import WordCardRecord
    kp_ids = [row[0] for row in kp_rows]
    record_result = await db.execute(
        select(WordCardRecord).where(
            WordCardRecord.student_id == student.id,
            WordCardRecord.knowledge_point_id.in_(kp_ids),
        )
    )
    records = record_result.scalars().all()

    # 统计
    mastered = sum(1 for r in records if r.mastery_level == "instant")
    learning = sum(1 for r in records if r.mastery_level in ("learning", "unknown") and r.learn_count > 0)
    unknown = total_words - mastered - learning

    # 到期复习数
    now = datetime.utcnow()
    due_review = sum(
        1 for r in records
        if r.next_review_at and r.next_review_at <= now and r.mastery_level != "instant"
    )

    # 按单元统计
    unit_progress = []
    for unit_name, word_count in sorted(unit_words.items()):
        unit_progress.append({
            "unit": unit_name,
            "total": word_count,
            "mastered": 0,  # 简化：后面可以细化
            "learning": 0,
        })

    return {
        "pu_level": pu_level,
        "total_words": total_words,
        "mastered": mastered,
        "learning": learning,
        "unknown": max(0, unknown),
        "due_review": due_review,
        "units": unit_progress,
    }


# ============ 每日计划 ============

class CreatePlanRequest(BaseModel):
    pu_level: str
    daily_words: int = Field(ge=5, le=50, description="每天背几个单词")


@router.get("/plan/{pu_level}")
async def get_plan(
    pu_level: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取指定 PU 级别的每日计划"""
    student = await _get_student(current_user, db)

    result = await db.execute(
        select(VocabPlan).where(
            VocabPlan.student_id == student.id,
            VocabPlan.pu_level == pu_level,
        )
    )
    plan = result.scalar_one_or_none()

    if not plan:
        return {"has_plan": False, "pu_level": pu_level}

    # 计算进度
    total_days = (plan.total_words + plan.daily_words - 1) // plan.daily_words if plan.daily_words else 0
    completed_days = plan.completed_words // plan.daily_words if plan.daily_words else 0
    current_day = completed_days + 1

    return {
        "has_plan": True,
        "pu_level": plan.pu_level,
        "daily_words": plan.daily_words,
        "total_words": plan.total_words,
        "completed_words": plan.completed_words,
        "total_days": total_days,
        "completed_days": completed_days,
        "current_day": current_day,
        "started_at": plan.started_at.isoformat() if plan.started_at else None,
    }


@router.post("/plan")
async def create_or_update_plan(
    req: CreatePlanRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建或更新每日计划"""
    student = await _get_student(current_user, db)

    # 查询该级别总词数
    kp_result = await db.execute(
        select(KnowledgePoint.content_items)
        .where(
            KnowledgePoint.subject == "EN",
            KnowledgePoint.dimension == "vocabulary",
            KnowledgePoint.level == req.pu_level,
            KnowledgePoint.content_items.isnot(None),
        )
    )
    kp_rows = kp_result.all()
    total_words = 0
    for (content_items,) in kp_rows:
        items = content_items if isinstance(content_items, list) else []
        total_words += len(items)

    if total_words == 0:
        raise HTTPException(status_code=404, detail=f"未找到 {req.pu_level} 的词汇数据")

    # 查找已有计划
    result = await db.execute(
        select(VocabPlan).where(
            VocabPlan.student_id == student.id,
            VocabPlan.pu_level == req.pu_level,
        )
    )
    plan = result.scalar_one_or_none()

    now = datetime.utcnow()

    if plan:
        # 更新计划
        plan.daily_words = req.daily_words
        plan.total_words = total_words
        plan.updated_at = now
    else:
        # 创建新计划
        import uuid
        plan = VocabPlan(
            id=uuid.uuid4().hex[:36],
            student_id=student.id,
            pu_level=req.pu_level,
            daily_words=req.daily_words,
            total_words=total_words,
            completed_words=0,
            started_at=now,
            updated_at=now,
        )
        db.add(plan)

    await db.commit()

    total_days = (total_words + req.daily_words - 1) // req.daily_words

    return {
        "has_plan": True,
        "pu_level": req.pu_level,
        "daily_words": req.daily_words,
        "total_words": total_words,
        "completed_words": plan.completed_words,
        "total_days": total_days,
        "completed_days": plan.completed_words // req.daily_words,
        "current_day": plan.completed_words // req.daily_words + 1,
    }


@router.get("/today/{pu_level}")
async def get_today_words(
    pu_level: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取今天的单词任务（按计划偏移量取下一批）"""
    student = await _get_student(current_user, db)

    # 获取计划
    plan_result = await db.execute(
        select(VocabPlan).where(
            VocabPlan.student_id == student.id,
            VocabPlan.pu_level == pu_level,
        )
    )
    plan = plan_result.scalar_one_or_none()

    if not plan:
        raise HTTPException(status_code=404, detail="尚未设置计划，请先创建计划")

    # 获取该级别全部单词（按单元排序）
    kp_result = await db.execute(
        select(KnowledgePoint)
        .where(
            KnowledgePoint.subject == "EN",
            KnowledgePoint.dimension == "vocabulary",
            KnowledgePoint.level == pu_level,
            KnowledgePoint.content_items.isnot(None),
        )
        .order_by(KnowledgePoint.unit, KnowledgePoint.name)
    )
    kps = kp_result.scalars().all()

    # 展开所有单词
    all_words: List[Dict] = []
    for kp in kps:
        items = kp.content_items if isinstance(kp.content_items, list) else []
        for idx, item in enumerate(items):
            all_words.append({
                "word": item.get("text") or item.get("word", ""),
                "phonetic": item.get("phonetic"),
                "meaning": item["meaning"],
                "example": item.get("example"),
                "phrase": _phrase_brief(item),
                "unit": kp.unit or "",
                "knowledge_point_id": kp.id,
                "item_index": idx,
            })

    # 按计划偏移量取今天的一批
    offset = plan.completed_words
    limit = plan.daily_words
    today_words = all_words[offset:offset + limit]

    # 剩余单词数
    remaining = max(0, len(all_words) - offset - len(today_words))

    return {
        "pu_level": pu_level,
        "daily_words": plan.daily_words,
        "words": today_words,
        "offset": offset,
        "today_count": len(today_words),
        "remaining": remaining,
        "total_words": len(all_words),
        "completed_words": plan.completed_words,
        "is_finished": len(today_words) == 0,
    }


@router.post("/today/{pu_level}/complete")
async def complete_today_task(
    pu_level: str,
    learned_count: int = 0,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """标记今天任务完成，推进偏移量"""
    student = await _get_student(current_user, db)

    plan_result = await db.execute(
        select(VocabPlan).where(
            VocabPlan.student_id == student.id,
            VocabPlan.pu_level == pu_level,
        )
    )
    plan = plan_result.scalar_one_or_none()

    if not plan:
        raise HTTPException(status_code=404, detail="尚未设置计划")

    # 推进偏移量（按当天实际拿到的词数推进）
    plan.completed_words = min(plan.completed_words + plan.daily_words, plan.total_words)
    plan.updated_at = datetime.utcnow()

    await db.commit()

    is_all_done = plan.completed_words >= plan.total_words
    total_days = (plan.total_words + plan.daily_words - 1) // plan.daily_words
    completed_days = plan.completed_words // plan.daily_words

    return {
        "completed_words": plan.completed_words,
        "total_words": plan.total_words,
        "completed_days": completed_days,
        "total_days": total_days,
        "is_all_done": is_all_done,
    }


# ============ 选择题选项生成 ============

import random

@router.get("/mc-options/{pu_level}")
async def get_mc_options(
    pu_level: str,
    word: str = Query(..., description="目标单词"),
    count: int = Query(3, ge=1, le=5, description="干扰项数量"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """为指定单词生成选择题选项（1正确 + N干扰）"""
    # 获取该级别全部词汇
    kp_result = await db.execute(
        select(KnowledgePoint.unit, KnowledgePoint.content_items)
        .where(
            KnowledgePoint.subject == "EN",
            KnowledgePoint.dimension == "vocabulary",
            KnowledgePoint.level == pu_level,
            KnowledgePoint.content_items.isnot(None),
        )
    )
    kp_rows = kp_result.all()

    # 找到目标单词的释义和所属单元
    target_meaning = None
    target_unit = None
    all_meanings = []  # (unit, meaning) 列表，用于生成干扰项

    for unit, content_json in kp_rows:
        items = content_json if isinstance(content_json, list) else (json.loads(content_json) if content_json else [])
        for item in items:
            meaning = item["meaning"]
            all_meanings.append((unit or "", meaning))
            if (item.get("text") or item.get("word", "")) == word:
                target_meaning = meaning
                target_unit = unit or ""

    if target_meaning is None:
        raise HTTPException(status_code=404, detail=f"未找到单词: {word}")

    # 生成干扰项：优先同单元，不足则从其他单元补充
    same_unit = [m for u, m in all_meanings if u == target_unit and m != target_meaning]
    other_unit = [m for u, m in all_meanings if u != target_unit and m != target_meaning]

    distractors = []
    if len(same_unit) >= count:
        distractors = random.sample(same_unit, count)
    else:
        distractors = same_unit[:]
        remaining = count - len(distractors)
        if remaining > 0 and other_unit:
            distractors += random.sample(other_unit, min(remaining, len(other_unit)))

    # 去重
    distractors = list(dict.fromkeys(distractors))[:count]

    # 组合选项并打乱
    options = [target_meaning] + distractors
    random.shuffle(options)
    answer_index = options.index(target_meaning)

    return {
        "word": word,
        "correct": target_meaning,
        "options": options,
        "answer_index": answer_index,
    }


# ============ 学习统计 ============

@router.get("/stats/{pu_level}")
async def get_vocab_stats(
    pu_level: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取指定 PU 级别的详细学习统计"""
    student = await _get_student(current_user, db)

    # 获取该级别全部词汇
    kp_result = await db.execute(
        select(KnowledgePoint.id, KnowledgePoint.content_items)
        .where(
            KnowledgePoint.subject == "EN",
            KnowledgePoint.dimension == "vocabulary",
            KnowledgePoint.level == pu_level,
            KnowledgePoint.content_items.isnot(None),
        )
    )
    kp_rows = kp_result.all()

    if not kp_rows:
        raise HTTPException(status_code=404, detail=f"未找到 {pu_level} 的词汇数据")

    total_words = 0
    for kp_id, content_json in kp_rows:
        items = content_json if isinstance(content_json, list) else (json.loads(content_json) if content_json else [])
        total_words += len(items)

    # 获取掌握记录
    from app.models.wordcard import WordCardRecord
    kp_ids = [row[0] for row in kp_rows]
    record_result = await db.execute(
        select(WordCardRecord).where(
            WordCardRecord.student_id == student.id,
            WordCardRecord.knowledge_point_id.in_(kp_ids),
        )
    )
    records = record_result.scalars().all()

    mastered = sum(1 for r in records if r.mastery_level == "instant")
    learning = sum(1 for r in records if r.mastery_level in ("learning", "unknown") and r.learn_count > 0)
    unknown = max(0, total_words - mastered - learning)

    # 按日期统计（取最近30天）
    from collections import defaultdict
    daily = defaultdict(lambda: {"new_words": 0, "correct": 0, "wrong": 0})
    for r in records:
        if r.last_learned_at:
            date_str = r.last_learned_at.strftime("%Y-%m-%d")
            daily[date_str]["new_words"] += 1
            if r.mastery_level in ("instant", "learning"):
                daily[date_str]["correct"] += 1
            else:
                daily[date_str]["wrong"] += 1

    daily_stats = []
    for date_str in sorted(daily.keys(), reverse=True)[:30]:
        d = daily[date_str]
        total = d["correct"] + d["wrong"]
        daily_stats.append({
            "date": date_str,
            "new_words": d["new_words"],
            "correct": d["correct"],
            "wrong": d["wrong"],
            "accuracy": round(d["correct"] / total, 2) if total > 0 else 0,
        })

    # 最近答错的词
    wrong_words_map = defaultdict(int)
    for r in records:
        if r.mastery_level == "unknown" and r.streak == 0:
            wrong_words_map[r.word] += 1

    # 获取错词的释义
    recent_wrong = []
    all_words_flat = []
    for kp_id, content_json in kp_rows:
        items = content_json if isinstance(content_json, list) else (json.loads(content_json) if content_json else [])
        for item in items:
            all_words_flat.append((item.get("text") or item.get("word", ""), item["meaning"]))

    meaning_map = {text: meaning for text, meaning in all_words_flat}
    for word, wrong_count in sorted(wrong_words_map.items(), key=lambda x: -x[1])[:20]:
        recent_wrong.append({
            "word": word,
            "meaning": meaning_map.get(word, ""),
            "wrong_count": wrong_count,
        })

    return {
        "pu_level": pu_level,
        "total_words": total_words,
        "mastered": mastered,
        "learning": learning,
        "unknown": unknown,
        "daily_stats": daily_stats,
        "recent_wrong": recent_wrong,
    }


# ============ 单词学习详情 ============

def _extract_word_detail(item: dict) -> dict:
    """从 content_item 提取单词学习详情（8 大模块）

    出口统一转成前端口径：PU 存量的易混写作 {word, explain}，
    WordModules.vue 读的却是 confuse_with/compare/trick，不转就是空白。
    """
    from app.core.vocab_modules import to_display_modules

    return to_display_modules({
        "text": item.get("text") or item.get("word", ""),
        "phonetic": item.get("phonetic"),
        "meaning": item.get("meaning", ""),
        "example": item.get("example"),
        # 丰富学习模块
        "phonics": item.get("phonics"),
        "pos_info": item.get("pos_info"),
        "phrases": item.get("phrases"),
        "sentences": item.get("sentences"),
        "word_family": item.get("word_family"),
        "confusion_pairs": item.get("confusion_pairs"),
        "word_parts": item.get("word_parts"),
        "memory_tip": item.get("memory_tip"),
    })


@router.get("/word-detail")
async def get_word_detail(
    word: str = Query(..., description="单词"),
    source: str = Query("pu", description="来源: pu / book / normalized"),
    source_id: Optional[str] = Query(None, description="PU级别(如PU0)、词书ID 或分册 code"),
    entry_id: Optional[str] = Query(None, description="normalized 词书的词条 ID"),
    db: AsyncSession = Depends(get_db),
):
    """获取单词的完整学习详情（含自然拼读、词族、助记等 8 大模块）"""
    if source == "normalized":
        return await _normalized_word_detail(db, entry_id=entry_id, word=word, source_id=source_id)
    if not source_id:
        raise HTTPException(status_code=400, detail="缺少 source_id")
    if source == "book":
        # 从 vocab_books 查找
        from app.models.vocab_book import VocabBook
        result = await db.execute(
            select(VocabBook).where(VocabBook.id == source_id)
        )
        book = result.scalar_one_or_none()
        if not book or not book.content_items:
            raise HTTPException(status_code=404, detail="未找到词书")
        items = book.content_items if isinstance(book.content_items, list) else json.loads(book.content_items or "[]")
    else:
        # 从 knowledge_points 查找
        result = await db.execute(
            select(KnowledgePoint.content_items).where(
                KnowledgePoint.subject == "EN",
                KnowledgePoint.dimension == "vocabulary",
                KnowledgePoint.level == source_id,
                KnowledgePoint.content_items.isnot(None),
            )
        )
        kp_rows = result.all()
        items = []
        for (content_json,) in kp_rows:
            row_items = content_json if isinstance(content_json, list) else json.loads(content_json or "[]")
            items.extend(row_items)

    # 查找目标单词
    word_lower = word.lower().strip()
    for item in items:
        if not isinstance(item, dict):
            continue
        text = (item.get("text") or item.get("word", "")).lower().strip()
        if text == word_lower:
            return _extract_word_detail(item)

    raise HTTPException(status_code=404, detail=f"未找到单词: {word}")


async def _normalized_word_detail(db: AsyncSession, *, entry_id: Optional[str],
                                  word: str, source_id: Optional[str]) -> dict:
    """新词书（vocab_entries）的词详情，输出字段与 PU 完全一致"""
    from app.models.vocab_catalog import VocabEntry, VocabSeriesChapter
    from app.services.vocab_sources.normalized import entry_example
    from app.core.word_text import normalize_word, pick_entry

    entry = None
    if entry_id:
        res = await db.execute(select(VocabEntry).where(VocabEntry.id == entry_id))
        entry = res.scalar_one_or_none()
    if entry is None:
        stmt = (
            select(VocabEntry)
            .join(VocabSeriesChapter, VocabEntry.chapter_id == VocabSeriesChapter.id)
            .where(VocabEntry.normalized_word == normalize_word(word), VocabEntry.status != "archived")
        )
        if source_id:
            stmt = stmt.where((VocabSeriesChapter.code == source_id) | (VocabSeriesChapter.id == source_id))
        res = await db.execute(stmt.order_by(VocabEntry.sort_order))
        # 同 normalized_word 可能有多条（checkout/word ↔ check out/phrase、跨分册重词），
        # 用 pick_entry 优先返回面形式一致的那条。
        entry = pick_entry(res.scalars().all(), word)

    if entry is None:
        raise HTTPException(status_code=404, detail=f"未找到单词: {word}")

    # 出口转成前端口径：库里存的是内容契约形态 {core, members, note} 等
    from app.core.vocab_modules import to_display_modules

    return to_display_modules({
        "text": entry.word,
        "phonetic": entry.phonetic,
        "meaning": entry.meaning or "",
        "example": entry_example(entry),
        "phonics": entry.phonics,
        "pos_info": entry.pos_info,
        "phrases": entry.phrases,
        "sentences": entry.sentences,
        "word_family": entry.word_family,
        "confusion_pairs": entry.confusion_pairs,
        "word_parts": entry.word_parts,
        "memory_tip": entry.memory_tip,
    })


@router.post("/words-batch-detail")
async def get_words_batch_detail(
    req: dict,
    db: AsyncSession = Depends(get_db),
):
    """批量获取单词学习详情"""
    words: list = req.get("words", [])
    source: str = req.get("source", "pu")  # pu or book
    source_id: str = req.get("source_id", "")

    if not words or not source_id:
        raise HTTPException(status_code=400, detail="参数不完整")

    # 获取所有 content_items
    all_items = []
    if source == "book":
        from app.models.vocab_book import VocabBook
        result = await db.execute(select(VocabBook).where(VocabBook.id == source_id))
        book = result.scalar_one_or_none()
        if book and book.content_items:
            all_items = book.content_items if isinstance(book.content_items, list) else json.loads(book.content_items or "[]")
    else:
        result = await db.execute(
            select(KnowledgePoint.content_items).where(
                KnowledgePoint.subject == "EN",
                KnowledgePoint.dimension == "vocabulary",
                KnowledgePoint.level == source_id,
                KnowledgePoint.content_items.isnot(None),
            )
        )
        for (content_json,) in result.all():
            row_items = content_json if isinstance(content_json, list) else json.loads(content_json or "[]")
            all_items.extend(row_items)

    # 建立查找索引
    item_map = {}
    for item in all_items:
        if isinstance(item, dict):
            text = (item.get("text") or item.get("word", "")).lower().strip()
            if text:
                item_map[text] = item

    # 按请求顺序返回
    results = []
    for w in words:
        w_lower = w.lower().strip()
        if w_lower in item_map:
            results.append(_extract_word_detail(item_map[w_lower]))
        else:
            results.append({"text": w, "meaning": "", "phonetic": None})

    return {"words": results}
