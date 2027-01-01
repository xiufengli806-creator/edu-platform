"""
英语听写 API 路由

功能流程：
1. 获取可选知识点列表（按级别分组）
2. 创建听写会话（从知识点提取单词/句子，打乱顺序）
3. 获取会话详情（含听写项内容，不含答案）
4. 提交答案（逐题判分）
5. 获取结果统计
"""
import json
import random
from datetime import datetime
from typing import Optional, List, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.models.student import Student
from app.models.knowledge_point import KnowledgePoint
from app.models.dictation import DictationSession

router = APIRouter(prefix="/dictation", tags=["dictation"])

DIMENSION_LABELS = {"vocabulary": "词汇", "pattern": "句型", "topic": "话题"}


# ============ Schemas ============

class DictationStartRequest(BaseModel):
    knowledge_point_ids: List[str] = Field(..., min_length=1, max_length=5)
    mode: str = Field("word", pattern="^(word|sentence)$")  # word / sentence
    item_count: int = Field(10, ge=3, le=30)


class DictationWordAnswer(BaseModel):
    item_index: int
    student_answer: str
    hint_used: bool = False


class DictationSubmitRequest(BaseModel):
    answers: List[DictationWordAnswer]
    duration_seconds: int = Field(0, ge=0)


# ============ 内部工具 ============

async def _get_student(current_user: User, db: AsyncSession) -> Student:
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅学生可使用")
    result = await db.execute(select(Student).where(Student.user_id == current_user.id))
    student = result.scalar_one_or_none()
    if not student:
        import uuid
        from app.services import policy_service as _pol
        student = Student(
            id=uuid.uuid4().hex[:36],
            user_id=current_user.id,
            grade=current_user.grade if hasattr(current_user, 'grade') else None,
            region_id=_pol.default_region_id(),
            region_year_id=_pol.default_year_id(),
        )
        db.add(student)
        await db.commit()
        await db.refresh(student)
    return student


def _parse_items(kp: KnowledgePoint) -> List[dict]:
    """解析知识点的 content_items"""
    items = kp.content_items
    if isinstance(items, str):
        try:
            items = json.loads(items)
        except:
            return []
    if not isinstance(items, list):
        return []
    return items


def _judge_word(correct: str, student: str) -> bool:
    """单词判分：忽略大小写和首尾空格"""
    return correct.strip().lower() == student.strip().lower()


def _judge_sentence(correct: str, student: str) -> dict:
    """句子判分：逐词比较，返回整体结果和逐词结果"""
    correct_words = correct.strip().split()
    student_words = student.strip().split()

    word_results = []
    correct_count = 0
    max_len = max(len(correct_words), len(student_words))

    for i in range(max_len):
        cw = correct_words[i].lower().strip(".,!?;:\"'") if i < len(correct_words) else ""
        sw = student_words[i].lower().strip(".,!?;:\"'") if i < len(student_words) else ""
        is_correct = cw == sw and cw != ""
        if is_correct:
            correct_count += 1
        word_results.append({
            "word": correct_words[i] if i < len(correct_words) else "",
            "student_answer": student_words[i] if i < len(student_words) else "",
            "is_correct": 1 if is_correct else 0,
        })

    # 整体判分：所有词都对才算对
    overall_correct = 1 if correct_count == len(correct_words) and len(student_words) == len(correct_words) else 0

    return {
        "is_correct": overall_correct,
        "word_correct_count": correct_count,
        "word_total_count": len(correct_words),
        "word_results": word_results,
    }


# ============ 端点 ============

@router.get("/knowledge-points")
async def get_knowledge_points(
    level: Optional[str] = None,
    dimension: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取可选知识点列表（按级别分组）"""
    query = select(KnowledgePoint).where(
        KnowledgePoint.subject == "EN",
        KnowledgePoint.content_items.isnot(None),
    )
    if level:
        query = query.where(KnowledgePoint.level == level)
    if dimension:
        query = query.where(KnowledgePoint.dimension == dimension)
    query = query.order_by(KnowledgePoint.level, KnowledgePoint.unit, KnowledgePoint.name)

    result = await db.execute(query)
    kps = result.scalars().all()

    # 按级别分组
    levels: Dict[str, List[dict]] = {}
    for kp in kps:
        items = _parse_items(kp)
        # 只返回有有效内容的知识点
        valid_items = [it for it in items if it.get("text") or it.get("word")]
        if not valid_items:
            continue

        level_key = kp.level or "other"
        if level_key not in levels:
            levels[level_key] = []
        levels[level_key].append({
            "id": kp.id,
            "name": kp.name,
            "unit": kp.unit,
            "level": kp.level,
            "dimension": kp.dimension,
            "dimension_label": DIMENSION_LABELS.get(kp.dimension, kp.dimension or ""),
            "item_count": len(valid_items),
        })

    return {
        "levels": [
            {
                "level": level,
                "level_label": level.replace("PU", "年级 ") if level.startswith("PU") else level,
                "points": points,
            }
            for level, points in sorted(levels.items()) if points
        ]
    }


@router.get("/knowledge-points/{kp_id}/preview")
async def preview_knowledge_point(
    kp_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """预览知识点内容（选择听写范围前查看）"""
    kp = (await db.execute(select(KnowledgePoint).where(KnowledgePoint.id == kp_id))).scalar_one_or_none()
    if not kp:
        raise HTTPException(status_code=404, detail="知识点不存在")

    items = _parse_items(kp)
    valid_items = []
    for idx, item in enumerate(items):
        text = item.get("text") or item.get("word", "")
        if not text:
            continue
        valid_items.append({
            "index": idx,
            "text": text,
            "meaning": item.get("meaning", ""),
            "phonetic": item.get("phonetic", ""),
        })

    return {
        "id": kp.id,
        "name": kp.name,
        "unit": kp.unit,
        "level": kp.level,
        "dimension": kp.dimension,
        "items": valid_items,
    }


@router.post("/sessions")
async def create_session(
    request: DictationStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建听写会话

    从指定知识点中提取单词/句子，随机打乱，返回听写内容。
    单词模式：返回 word + meaning + phonetic
    句子模式：返回 text + meaning + words（逐词解析）
    """
    student = await _get_student(current_user, db)

    # 获取知识点
    kp_result = await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id.in_(request.knowledge_point_ids))
    )
    kps = list(kp_result.scalars().all())
    if not kps:
        raise HTTPException(status_code=400, detail="未找到所选知识点")

    # 收集所有听写项
    all_items = []
    for kp in kps:
        items = _parse_items(kp)
        for idx, item in enumerate(items):
            text = item.get("text") or item.get("word", "")
            meaning = item.get("meaning", "")
            if not text:
                continue

            if request.mode == "word":
                all_items.append({
                    "knowledge_point_id": kp.id,
                    "kp_name": kp.name,
                    "item_index": idx,
                    "word": text,
                    "phonetic": item.get("phonetic", ""),
                    "meaning": meaning,
                    "example": item.get("example", ""),
                })
            else:
                # 句子模式：解析逐词信息
                words = text.strip().split()
                word_details = []
                for w in words:
                    clean_w = w.strip(".,!?;:\"'")
                    word_details.append({
                        "word": clean_w,
                        "phonetic": "",  # 句子中逐词音标暂不解析
                        "pos": "",
                        "meaning_cn": "",
                        "role": "",
                    })
                all_items.append({
                    "knowledge_point_id": kp.id,
                    "kp_name": kp.name,
                    "item_index": idx,
                    "text": text,
                    "meaning": meaning,
                    "words": word_details,
                })

    if not all_items:
        raise HTTPException(status_code=400, detail="所选知识点没有可用的听写内容")

    # 随机打乱并截取
    random.shuffle(all_items)
    selected = all_items[:request.item_count]

    # 构建返回数据（不含答案标记）—— 必须在创建会话前构建，以便存入数据库
    items_payload = []
    for i, item in enumerate(selected):
        if request.mode == "word":
            items_payload.append({
                "index": i,
                "knowledge_point_id": item["knowledge_point_id"],
                "item_index": item["item_index"],
                "word": item["word"],
                "phonetic": item["phonetic"],
                "meaning": item["meaning"],
                "example": item["example"],
            })
        else:
            items_payload.append({
                "index": i,
                "knowledge_point_id": item["knowledge_point_id"],
                "item_index": item["item_index"],
                "text": item["text"],
                "meaning": item["meaning"],
                "words": item["words"],
            })

    # 创建会话（items 必须存入数据库，后续 GET 接口依赖）
    session = DictationSession(
        student_id=student.id,
        mode=request.mode,
        knowledge_point_ids=request.knowledge_point_ids,
        total_count=len(selected),
        status="in_progress",
        items=items_payload,
        created_at=datetime.utcnow(),
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return {
        "session_id": session.id,
        "mode": request.mode,
        "total_count": len(selected),
        "knowledge_points": [{"id": kp.id, "name": kp.name} for kp in kps],
        "items": items_payload,
    }


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取听写会话详情"""
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(DictationSession).where(
            DictationSession.id == session_id,
            DictationSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="听写会话不存在")

    return {
        "session_id": session.id,
        "mode": session.mode,
        "status": session.status,
        "total_count": session.total_count,
        "correct_count": session.correct_count,
        "accuracy": session.accuracy,
        "duration_seconds": session.duration_seconds,
        "items": session.items,
        "created_at": session.created_at.isoformat() if session.created_at else None,
    }


@router.post("/sessions/{session_id}/submit")
async def submit_session(
    session_id: str,
    request: DictationSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交听写答案"""
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(DictationSession).where(
            DictationSession.id == session_id,
            DictationSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="听写会话不存在")
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="该听写已提交")

    # 重新获取原始内容用于判分
    kp_result = await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id.in_(session.knowledge_point_ids or []))
    )
    kps = list(kp_result.scalars().all())
    kp_map = {kp.id: kp for kp in kps}

    # 构建答案索引
    answer_map = {a.item_index: a for a in request.answers}

    # 逐题判分
    details = []
    correct_count = 0

    for item in (session.items or []):
        idx = item.get("index", 0)
        answer = answer_map.get(idx)
        student_answer = (answer.student_answer if answer else "").strip()
        hint_used = answer.hint_used if answer else False

        if session.mode == "word":
            correct_word = item.get("word", "")
            is_correct = 1 if _judge_word(correct_word, student_answer) else 0
            if is_correct:
                correct_count += 1
            details.append({
                "index": idx,
                "knowledge_point_id": item.get("knowledge_point_id"),
                "item_index": item.get("item_index"),
                "word": correct_word,
                "phonetic": item.get("phonetic", ""),
                "meaning": item.get("meaning", ""),
                "student_answer": student_answer,
                "is_correct": is_correct,
                "hint_used": hint_used,
            })
        else:
            correct_text = item.get("text", "")
            result = _judge_sentence(correct_text, student_answer)
            if result["is_correct"]:
                correct_count += 1
            details.append({
                "index": idx,
                "knowledge_point_id": item.get("knowledge_point_id"),
                "item_index": item.get("item_index"),
                "text": correct_text,
                "meaning": item.get("meaning", ""),
                "words": item.get("words", []),
                "student_answer": student_answer,
                "is_correct": result["is_correct"],
                "word_correct_count": result["word_correct_count"],
                "word_total_count": result["word_total_count"],
                "word_results": result["word_results"],
                "hint_used": hint_used,
            })

    total = len(details)
    accuracy = round(correct_count / total * 100, 1) if total > 0 else 0

    session.items = details
    session.correct_count = correct_count
    session.total_count = total
    session.accuracy = accuracy
    session.duration_seconds = request.duration_seconds
    session.status = "submitted"
    session.submitted_at = datetime.utcnow()
    await db.commit()

    return {
        "session_id": session.id,
        "total_count": total,
        "correct_count": correct_count,
        "accuracy": accuracy,
        "duration_seconds": request.duration_seconds,
    }


@router.get("/sessions/{session_id}/result")
async def get_result(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取听写结果详情（提交后查看）"""
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(DictationSession).where(
            DictationSession.id == session_id,
            DictationSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="听写会话不存在")
    if session.status == "in_progress":
        raise HTTPException(status_code=400, detail="听写尚未提交")

    return {
        "session_id": session.id,
        "mode": session.mode,
        "total_count": session.total_count,
        "correct_count": session.correct_count,
        "accuracy": session.accuracy,
        "duration_seconds": session.duration_seconds,
        "items": session.items,
        "submitted_at": session.submitted_at.isoformat() if session.submitted_at else None,
    }


@router.get("/stats")
async def get_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """听写统计概览"""
    student = await _get_student(current_user, db)

    # 总会话统计
    all_result = await db.execute(
        select(DictationSession).where(
            DictationSession.student_id == student.id,
            DictationSession.status == "submitted",
        )
    )
    all_sessions = list(all_result.scalars().all())

    total_sessions = len(all_sessions)
    total_items = sum(s.total_count or 0 for s in all_sessions)
    total_correct = sum(s.correct_count or 0 for s in all_sessions)
    overall_accuracy = round(total_correct / total_items * 100, 1) if total_items > 0 else 0

    # 按模式分组
    word_sessions = [s for s in all_sessions if s.mode == "word"]
    sentence_sessions = [s for s in all_sessions if s.mode == "sentence"]

    def mode_stats(sessions):
        count = len(sessions)
        items = sum(s.total_count or 0 for s in sessions)
        correct = sum(s.correct_count or 0 for s in sessions)
        acc = round(correct / items * 100, 1) if items > 0 else 0
        return {"sessions": count, "items": items, "correct": correct, "accuracy": acc}

    # 最近 5 次
    recent = sorted(all_sessions, key=lambda s: s.created_at, reverse=True)[:5]
    recent_list = []
    for s in recent:
        recent_list.append({
            "session_id": s.id,
            "mode": s.mode,
            "total_count": s.total_count,
            "correct_count": s.correct_count,
            "accuracy": s.accuracy,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        })

    return {
        "total_sessions": total_sessions,
        "total_items": total_items,
        "total_correct": total_correct,
        "overall_accuracy": overall_accuracy,
        "word_stats": mode_stats(word_sessions),
        "sentence_stats": mode_stats(sentence_sessions),
        "recent_sessions": recent_list,
    }
