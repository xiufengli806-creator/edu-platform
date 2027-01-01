"""
词书统一 API —— 背单词"选词书"交互的数据源（目录驱动）

书架上有哪些词书，由 vocab_series_catalog 表决定（按 sort_order 只出 published）：
  《PowerUP》   册 = PU0~PU4      source_type = powerup_legacy（knowledge_points）
  《场景词书》  册 = 36 个场景    source_type = scene_legacy  （vocab_books）
  《小学/初中/…》册 = 内容侧分册  source_type = normalized    （vocab_series_chapters + vocab_entries）

这一层只做三件事：
  1) 分派：按目录行的 source_type 取适配器，把各数据源拼成同构的"本 → 册 → 词条"视图
  2) 编号：按册顺序串成一条全局词序，统一写 global_offset / global_index（计划偏移量按它推进）
  3) 排期与记录：计划挂在"本"上（vocab_series_plans），逐词掌握记录交给各适配器写自己的表

存量两本书的响应字段与改造前保持一致，新词书按稳定 entry_id 记录进度。
"""
import json
import random
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.vocab_catalog import VocabSeriesCatalog, VocabSeriesChapter, VocabEntry
from app.models.vocab_series import VocabSeriesPlan, VocabDictationState
from app.services.vocab_catalog import LEGACY_SERIES, ensure_legacy_rows
from app.services.vocab_sources import entry_with_progress, get_adapter, progress_of
from app.api.routers.practice import _get_student

router = APIRouter(prefix="/vocab/series", tags=["vocab-series"])

KET_CORE_BOOKS = {'ket-core-1', 'ket-core-2', 'ket-core-3'}
LOCATOR_HINT = "缺少词条定位信息：entry_id，或 knowledge_point_id+item_index，或 word_index"


# ============ 目录 ============

async def _ensure_series(db: AsyncSession, key: str) -> Dict[str, Any]:
    """取词书元数据；只有 published 可访问（draft/archived/未知 key 一律 404）"""
    res = await db.execute(select(VocabSeriesCatalog).where(VocabSeriesCatalog.key == key))
    row = res.scalar_one_or_none()
    if row is None and key in LEGACY_SERIES:
        # 存量库尚未播种时，把 legacy 两本补进目录（幂等）
        await ensure_legacy_rows(db)
        res = await db.execute(select(VocabSeriesCatalog).where(VocabSeriesCatalog.key == key))
        row = res.scalar_one_or_none()
    if row is None or row.status != "published":
        raise HTTPException(status_code=404, detail=f"未找到词书: {key}")
    return _series_meta(row)


def _series_meta(row: VocabSeriesCatalog) -> Dict[str, Any]:
    meta = {
        "id": row.id,
        "key": row.key,
        "name": row.name,
        "emoji": row.icon or "📘",
        "description": row.description,
        "cover_theme": row.cover_theme,
        "source_type": row.source_type,
        "sort_order": row.sort_order,
        "status": row.status,
        "content_version": row.content_version,
        "source_name": row.source_name,
        "source_version": row.source_version,
    }
    legacy = LEGACY_SERIES.get(row.key)
    if legacy and legacy.get("levels"):
        meta["levels"] = legacy["levels"]
    return meta


async def _published_series(db: AsyncSession) -> List[Dict[str, Any]]:
    def _query():
        return select(VocabSeriesCatalog).where(VocabSeriesCatalog.status == "published") \
            .order_by(VocabSeriesCatalog.sort_order, VocabSeriesCatalog.key)

    rows = (await db.execute(_query())).scalars().all()
    if not rows:
        # 目录表还没播种（老库首次上新表）：先补上存量两本，书架不至于空台
        if await ensure_legacy_rows(db):
            rows = (await db.execute(_query())).scalars().all()
    return [_series_meta(row) for row in rows]


# ============ 本 → 册 → 词条（委派适配器 + 全局编号） ============

async def _chapter_list(db: AsyncSession, series: Dict[str, Any]) -> List[Dict]:
    """册清单 + 全局编号（不展开词条正文）

    只用到「哪几册、每册多少词、偏移多少」的地方（书内页/计划/今日批次定位）走这里：
    KET/初中这类千词级词书把整本词条正文读进内存要几十毫秒到上百毫秒，没必要。
    """
    adapter = get_adapter(series["source_type"])
    chapters = await adapter.chapter_list(db, series)
    gi = 0
    for ch in chapters:
        ch["global_offset"] = gi
        gi += ch["word_count"]
    return chapters


async def _chapter_with_entries(db: AsyncSession, series: Dict[str, Any], ch: Dict,
                                adapter=None) -> Dict:
    """给单册补上 entries 与册内全局序号（只查这一册，不连坐整本）"""
    adapter = adapter or get_adapter(series["source_type"])
    entries = await adapter.list_entries(db, series, ch["id"])
    base = ch.get("global_offset", 0)
    for i, entry in enumerate(entries):
        entry["global_index"] = base + i
    return {**ch, "entries": entries}


def _find_chapter(chapters: List[Dict], chapter_id: str) -> Dict:
    for ch in chapters:
        if ch["id"] == chapter_id or ch.get("code") == chapter_id:
            return ch
    raise HTTPException(status_code=404, detail=f"未找到该词书的册: {chapter_id}")


async def _progress_map(db: AsyncSession, series: Dict[str, Any], student_id: str,
                        chapters: List[Dict]) -> Dict[Any, Any]:
    adapter = get_adapter(series["source_type"])
    return await adapter.progress_map(db, student_id, chapters)


def _entry_status(entry: Dict, series: Dict[str, Any], pmap: Dict[Any, Any]) -> Dict:
    adapter = get_adapter(series["source_type"])
    return entry_with_progress(entry, progress_of(pmap, adapter.progress_key(entry)))


async def _get_plan(db: AsyncSession, student_id: str, key: str) -> VocabSeriesPlan:
    """取学生的整本排期（没有就先让人设每日计划）"""
    result = await db.execute(
        select(VocabSeriesPlan).where(
            VocabSeriesPlan.student_id == student_id,
            VocabSeriesPlan.series_key == key,
        )
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=404, detail="尚未设置计划，请先设置每日计划")
    return plan


async def _today_batch(db: AsyncSession, series: Dict[str, Any], plan: VocabSeriesPlan,
                       student_id: str) -> Dict[str, Any]:
    """今日批次：从偏移量往下取一批，并把逐词学习记录贴到词条上

    只展开本批跨过的那几册（千词级词书不必整本进内存）。
    """
    adapter = get_adapter(series["source_type"])
    chapters = await _chapter_list(db, series)
    total = sum(ch["word_count"] for ch in chapters)

    # 内容变更（词条减少）后偏移量可能越界，先夹到当前词条总数
    offset = min(plan.completed_words, total)
    end = min(offset + plan.daily_words, total)
    if series["key"] in KET_CORE_BOOKS:
        # A partial check-in resumes the same scheduled group.
        end = min(end, (offset // plan.daily_words + 1) * plan.daily_words)

    spanned = [ch for ch in chapters
               if ch["global_offset"] < end and ch["global_offset"] + ch["word_count"] > offset]
    loaded = [await _chapter_with_entries(db, series, ch, adapter) for ch in spanned]
    batch = [e for ch in loaded for e in ch["entries"] if offset <= e["global_index"] < end]

    pmap = await _progress_map(db, series, student_id, loaded)
    words = [_entry_status(e, series, pmap) for e in batch]

    # 这批词落在哪些册上（前端展示"第 3 册 PU1"这类信息）
    touched = [{"id": ch["id"], "name": ch["name"], "emoji": ch["emoji"]}
               for ch in loaded if any(w["chapter_id"] == ch["id"] for w in words)]
    return {"chapters": chapters, "total_words": total, "offset": offset,
            "words": words, "touched": touched}


def _move_plan_forward(plan: VocabSeriesPlan, chapters: List[Dict], count: int) -> int:
    """偏移量前移 count 个词并同步推进到的册，返回整本词数"""
    total = sum(ch["word_count"] for ch in chapters)
    plan.completed_words = max(0, min(plan.completed_words + max(0, count), total))
    plan.total_words = total
    plan.updated_at = datetime.utcnow()
    # 记录推进到的册：偏移量落在那一册上
    for ch in chapters:
        if ch["global_offset"] + ch["word_count"] > plan.completed_words:
            plan.last_chapter_id = ch["id"]
            break
    return total


def _plan_progress_view(plan: VocabSeriesPlan, total: int) -> Dict[str, Any]:
    """排期推进后的统一输出（分母都是整本词数）"""
    return {
        "completed_words": plan.completed_words,
        "total_words": total,
        "remaining": max(0, total - plan.completed_words),
        "current_day": plan.completed_words // plan.daily_words + 1,
        "total_days": max(1, (total + plan.daily_words - 1) // plan.daily_words),
        "is_finished": plan.completed_words >= total,
        "last_chapter_id": plan.last_chapter_id,
    }


def _counts(words: List[Dict]) -> Dict:
    return {
        "total": len(words),
        "mastered": sum(1 for w in words if w["status"] == "mastered"),
        "learning": sum(1 for w in words if w["status"] == "learning"),
        "new": sum(1 for w in words if w["status"] == "new"),
    }


async def _resolve_entry(db: AsyncSession, series: Dict[str, Any], *,
                         chapter_id: str, entry_id: Optional[str],
                         knowledge_point_id: Optional[str], item_index: Optional[int],
                         word_index: Optional[int]) -> Dict:
    """定位词条并做归属校验：词条必须落在该词书的该册下，杜绝跨书提交"""
    if not entry_id and not (knowledge_point_id and item_index is not None) and word_index is None:
        raise HTTPException(status_code=400, detail=LOCATOR_HINT)

    adapter = get_adapter(series["source_type"])
    chapters = await _chapter_list(db, series)
    ch = _find_chapter(chapters, chapter_id)
    entry = adapter.locate_entry(
        await _chapter_with_entries(db, series, ch, adapter),
        entry_id=entry_id, knowledge_point_id=knowledge_point_id,
        item_index=item_index, word_index=word_index,
    )
    if entry is None:
        raise HTTPException(status_code=404, detail=f"词条不属于该词书的这一册: {chapter_id}")
    return entry


# ============ Schemas ============

class CreatePlanRequest(BaseModel):
    daily_words: int = 10


class SubmitRequest(BaseModel):
    chapter_id: str
    word: str
    meaning: str = ""
    correct: bool
    entry_id: Optional[str] = None
    knowledge_point_id: Optional[str] = None
    item_index: Optional[int] = None
    word_index: Optional[int] = None


class MarkMasteredRequest(BaseModel):
    chapter_id: str
    word: str
    mastered: bool = True
    entry_id: Optional[str] = None
    knowledge_point_id: Optional[str] = None
    item_index: Optional[int] = None
    word_index: Optional[int] = None


class AdvanceRequest(BaseModel):
    count: int = 1


class AdvanceTodayRequest(BaseModel):
    """今日打卡：skip_unlearned 是明确的“跳过本批”语义，不是“已学完成”"""
    skip_unlearned: bool = False


# ============ Endpoints ============

@router.get("")
async def list_series(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """书架：目录表里已发布的词书，卡上给出整本进度与计划状态"""
    student = await _get_student(current_user, db)

    plan_result = await db.execute(
        select(VocabSeriesPlan).where(VocabSeriesPlan.student_id == student.id)
    )
    plan_map = {p.series_key: p for p in plan_result.scalars().all()}

    items = []
    for series in await _published_series(db):
        key = series["key"]
        # 书架只取摘要，避免每本词书全量拉词条（KET/初中等千词级会拖慢刷新）
        adapter = get_adapter(series["source_type"])
        stats = await adapter.shelf_stats(db, series, student.id)
        chapters_meta = stats.get("chapters_meta") or []

        plan = plan_map.get(key)
        current_day = (plan.completed_words // plan.daily_words + 1) if plan and plan.daily_words else 0
        total_days = (
            max(1, (stats["word_count"] + plan.daily_words - 1) // plan.daily_words)
            if plan and plan.daily_words else 0
        )
        last_chapter_name = ""
        if plan and plan.last_chapter_id:
            ch = next((c for c in chapters_meta if c["id"] == plan.last_chapter_id), None)
            last_chapter_name = ch["name"] if ch else ""

        items.append({
            "key": key,
            "name": series["name"],
            "emoji": series["emoji"],
            "description": series["description"],
            "cover_theme": series["cover_theme"],
            "content_version": series["content_version"],
            "source_type": series["source_type"],
            "has_content": stats["word_count"] > 0,
            "chapter_count": stats["chapter_count"],
            "word_count": stats["word_count"],
            "mastered": stats["mastered"],
            "learning": stats["learning"],
            "new": stats["new"],
            "has_plan": plan is not None,
            "daily_words": plan.daily_words if plan else None,
            "completed_words": plan.completed_words if plan else 0,
            "total_days": total_days,
            "current_day": current_day,
            "is_finished": bool(plan) and plan.completed_words >= stats["word_count"],
            "last_chapter_id": plan.last_chapter_id if plan else None,
            "last_chapter_name": last_chapter_name,
        })

    return {"series": items}


async def _plan_snapshot(db: AsyncSession, student_id: str, key: str,
                         chapters: List[Dict]) -> Dict[str, Any]:
    """计划视图：没定计划也要给整本词量，否则书内页进度会显示成 0/0"""
    total = sum(ch["word_count"] for ch in chapters)
    result = await db.execute(
        select(VocabSeriesPlan).where(
            VocabSeriesPlan.student_id == student_id,
            VocabSeriesPlan.series_key == key,
        )
    )
    plan = result.scalar_one_or_none()
    if not plan:
        return {"has_plan": False, "series": key, "total_words": total, "completed_words": 0}

    return {
        "has_plan": True,
        "series": key,
        "daily_words": plan.daily_words,
        "total_words": total,
        "completed_words": plan.completed_words,
        "total_days": max(1, (total + plan.daily_words - 1) // plan.daily_words),
        "completed_days": plan.completed_words // plan.daily_words,
        "current_day": plan.completed_words // plan.daily_words + 1,
        "last_chapter_id": plan.last_chapter_id,
        "started_at": plan.started_at.isoformat() if plan.started_at else None,
    }


@router.get("/{key}/chapters")
async def list_chapters(
    key: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """书内的册列表（册数由数据源决定），带各册进度与全局偏移

    顺便带回整本计划：书内页打开时只需要这一次往返就能同时拿到「册」和「计划」，
    省掉一个串行请求（移动端一次往返就是几百毫秒）。
    """
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)

    adapter = get_adapter(series["source_type"])
    chapters = await _chapter_list(db, series)
    stats_by_chapter = await adapter.chapter_stats(db, series, student.id)

    out = []
    for ch in chapters:
        stats = stats_by_chapter.get(ch["id"]) or {
            "mastered": 0, "learning": 0, "new": ch["word_count"],
        }
        out.append({
            "id": ch["id"],
            "name": ch["name"],
            "emoji": ch["emoji"],
            "category": ch["category"],
            "difficulty": ch.get("difficulty"),
            "source_type": ch["source_type"],
            "word_count": ch["word_count"],
            "unit_count": ch.get("unit_count", 0),
            "global_offset": ch["global_offset"],
            "mastered": stats["mastered"],
            "learning": stats["learning"],
            "new": stats["new"],
        })

    return {
        "series": {
            "key": key,
            "name": series["name"],
            "emoji": series["emoji"],
            "cover_theme": series["cover_theme"],
            "content_version": series["content_version"],
            "source_type": series["source_type"],
            "source_name": series["source_name"],
        },
        "chapters": out,
        "plan": await _plan_snapshot(db, student.id, key, chapters),
    }


@router.get("/{key}/words")
async def list_chapter_words(
    key: str,
    chapter: str = Query(..., description="册标识：PU 级别、场景词书 ID 或分册 ID/Code"),
    mode: str = Query("all", description="all=全部 / review=到期复习 / new=未学"),
    page: Optional[int] = Query(None, ge=1, description="页码（不传 = 全量返回）"),
    page_size: Optional[int] = Query(None, ge=1, le=500, description="每页条数（不传 = 全量返回）"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """某一册的词表（统一结构，含三态遮罩展示所需的 phrase/example）

    大词书（初中/高中上千词）可传 page/page_size 分页；不传时保持全量返回以兼容旧客户端。
    """
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)

    adapter = get_adapter(series["source_type"])
    chapters = await _chapter_list(db, series)
    ch = _find_chapter(chapters, chapter)
    # 只取这一册的词条：以前为了拿一册会把整本书的正文都读进内存
    full = await _chapter_with_entries(db, series, ch, adapter)
    pmap = await _progress_map(db, series, student.id, [full])
    words = [_entry_status(e, series, pmap) for e in full["entries"]]
    stats = _counts(words)

    now = datetime.utcnow()
    if mode == "review":
        words = [w for w in words if w["next_review"] and datetime.fromisoformat(w["next_review"]) <= now]
    elif mode == "new":
        words = [w for w in words if w["status"] == "new"]

    payload = {
        "series": key,
        "chapter_id": ch["id"],
        "chapter_name": ch["name"],
        "source_type": ch["source_type"],
        "source_id": ch["source_id"],
        "words": words,
        **stats,
    }
    if page_size is not None:
        start = (page or 1) - 1
        size = page_size
        payload["words"] = words[start * size:(start + 1) * size]
        payload["page"] = page or 1
        payload["page_size"] = size
        payload["total"] = len(words)
    return payload


@router.get("/{key}/plan")
async def get_plan(
    key: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取挂在这本词书上的每日计划"""
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)
    chapters = await _chapter_list(db, series)
    return await _plan_snapshot(db, student.id, key, chapters)


@router.post("/{key}/plan")
async def create_plan(
    key: str,
    req: CreatePlanRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建或更新计划（每天推进几个词，偏移量保持不变）"""
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)
    if key == 'ket-frequency' or key in KET_CORE_BOOKS:
        req.daily_words = 6
    if not 1 <= req.daily_words <= 100:
        raise HTTPException(status_code=400, detail="每日词数需在 1~100 之间")

    chapters = await _chapter_list(db, series)
    total = sum(ch["word_count"] for ch in chapters)
    if total == 0:
        raise HTTPException(status_code=400, detail="该词书暂无内容")

    result = await db.execute(
        select(VocabSeriesPlan).where(
            VocabSeriesPlan.student_id == student.id,
            VocabSeriesPlan.series_key == key,
        )
    )
    plan = result.scalar_one_or_none()
    now = datetime.utcnow()
    if plan:
        plan.daily_words = req.daily_words
        plan.total_words = total
        plan.updated_at = now
    else:
        plan = VocabSeriesPlan(
            id=uuid.uuid4().hex[:36],
            student_id=student.id,
            series_key=key,
            daily_words=req.daily_words,
            total_words=total,
            completed_words=0,
            started_at=now,
            updated_at=now,
        )
        db.add(plan)
    await db.commit()

    completed = plan.completed_words
    total_days = max(1, (total + req.daily_words - 1) // req.daily_words)
    return {
        "has_plan": True,
        "series": key,
        "daily_words": req.daily_words,
        "total_words": total,
        "completed_words": completed,
        "total_days": total_days,
        "completed_days": completed // req.daily_words,
        "current_day": completed // req.daily_words + 1,
    }


@router.get("/{key}/today")
async def get_today(
    key: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """今日任务：按整本词序从当前偏移量往下取一批（自动跨册）"""
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)
    plan = await _get_plan(db, student.id, key)
    view = await _today_batch(db, series, plan, student.id)
    words = view["words"]

    return {
        "series": key,
        "series_name": series["name"],
        "content_version": series["content_version"],
        "daily_words": plan.daily_words,
        "offset": view["offset"],
        "words": words,
        "today_count": len(words),
        "total_words": view["total_words"],
        "completed_words": plan.completed_words,
        "remaining": max(0, view["total_words"] - view["offset"] - len(words)),
        "chapters": view["touched"],
        "is_finished": len(words) == 0,
        # 逐词完成度：status != new 即有学习记录（做过选/拼/写或手动标记掌握）
        "learned_count": sum(1 for w in words if w["status"] != "new"),
    }


@router.post("/{key}/advance")
async def advance_plan(
    key: str,
    req: AdvanceRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """推进整本排期（低层接口：直接把偏移量前移 count 个词）

    今日任务打卡请用 `/advance-today`：它会先校验逐词实际学习记录，不会把没学的词算成已学。
    """
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)
    plan = await _get_plan(db, student.id, key)

    chapters = await _chapter_list(db, series)
    total = _move_plan_forward(plan, chapters, req.count)
    await db.commit()

    return _plan_progress_view(plan, total)


@router.post("/{key}/advance-today")
async def advance_today(
    key: str,
    req: AdvanceTodayRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """今日任务打卡：只按实际学过的词推进排期（审计 F05）

    排期是一条线性偏移量，只能前移本批“从开头连续学过”的词：
    - 直接跨过中间没学的词会把它们永久跳过，所以未学的词保留在原位，明天仍排在前面
    - “学过”以逐词学习记录为准（做过选/拼/写任一环节或手动标记掌握），看卡片不计数
    - 确实要放弃本批时传 `skip_unlearned=true`，语义是“跳过”，不写任何学习记录、不计为已学
    """
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)
    plan = await _get_plan(db, student.id, key)

    view = await _today_batch(db, series, plan, student.id)
    learned_flags = [w["status"] != "new" for w in view["words"]]
    batch_size = len(learned_flags)
    learned_count = sum(learned_flags)
    prefix = 0
    while prefix < batch_size and learned_flags[prefix]:
        prefix += 1

    advance_by = batch_size if req.skip_unlearned else prefix
    total = _move_plan_forward(plan, view["chapters"], advance_by)
    await db.commit()

    return {
        **_plan_progress_view(plan, total),
        "advanced": advance_by,
        "batch_size": batch_size,
        "learned_count": learned_count,
        "unlearned_count": batch_size - learned_count,
        # 本批第一个没学的词下标（供前端定位提醒），全部学过为 -1
        "first_unlearned_index": next((i for i, f in enumerate(learned_flags) if not f), -1),
        "skipped": max(0, advance_by - learned_count) if req.skip_unlearned else 0,
        "mode": "skip_batch" if req.skip_unlearned else "learned_only",
    }


@router.post("/{key}/mark-mastered")
async def mark_mastered(
    key: str,
    req: MarkMasteredRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """词表页的"掌握✓"：按定位键找到词条，交给对应适配器写记录表"""
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)

    entry = await _resolve_entry(
        db, series,
        chapter_id=req.chapter_id, entry_id=req.entry_id,
        knowledge_point_id=req.knowledge_point_id, item_index=req.item_index,
        word_index=req.word_index,
    )
    adapter = get_adapter(series["source_type"])
    progress = await adapter.upsert_record(
        db, student.id, entry, mastered=req.mastered, word=req.word,
    )
    return {"word": req.word, "status": progress.to_entry_patch()["status"],
            "mastery_level": progress.mastery_level}


@router.post("/{key}/submit")
async def submit_answer(
    key: str,
    req: SubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """答题结果入库（选/拼/写），分派规则同 mark-mastered"""
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)

    entry = await _resolve_entry(
        db, series,
        chapter_id=req.chapter_id, entry_id=req.entry_id,
        knowledge_point_id=req.knowledge_point_id, item_index=req.item_index,
        word_index=req.word_index,
    )
    adapter = get_adapter(series["source_type"])
    progress = await adapter.upsert_record(
        db, student.id, entry, correct=req.correct, word=req.word,
    )
    return {
        "correct": req.correct,
        "streak": progress.streak,
        "mastery_level": progress.mastery_level,
        "status": "mastered" if progress.mastery_level == "instant" else "learning",
        "next_review": progress.next_review_at.isoformat() if progress.next_review_at else None,
    }


@router.get("/{key}/mc-options")
async def mc_options(
    key: str,
    chapter: str = Query(..., description="册标识"),
    word: str = Query(..., description="目标词条"),
    count: int = Query(3, ge=1, le=5, description="干扰项数量"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """生成选择题选项（1 正确 + N 干扰）

    干扰项优先取同册、同 type、释义不重复的池子，不足再回落到同册全池
    （新词书单册词数少，全部同池会让选项千篇一律）。
    """
    series = await _ensure_series(db, key)
    await _get_student(current_user, db)

    chapters = await _chapter_list(db, series)
    ch = await _chapter_with_entries(db, series, _find_chapter(chapters, chapter))

    target = None
    target_type = None
    for e in ch["entries"]:
        if e["word"] == word:
            target = (e.get("meaning") or "").strip()
            target_type = e.get("type")
            break

    if not target:
        raise HTTPException(status_code=404, detail=f"未找到词条: {word}")

    same_type: List[str] = []
    same_chapter: List[str] = []
    for e in ch["entries"]:
        meaning = (e.get("meaning") or "").strip()
        if not meaning or meaning == target:
            continue
        same_chapter.append(meaning)
        if e.get("type") == target_type:
            same_type.append(meaning)

    distractors = list(dict.fromkeys(same_type or same_chapter))
    if len(distractors) > count:
        distractors = random.sample(distractors, count)
    options = [target] + distractors
    random.shuffle(options)

    return {
        "word": word,
        "correct": target,
        "options": options,
        "answer_index": options.index(target),
    }


class DictationSaveRequest(BaseModel):
    revision: int
    state: Dict[str, Any]


async def _enrich_mistake_words(db: AsyncSession, series_id: str, state: dict) -> dict:
    words = list(state.get("pending", {}).values())
    words.extend(record["word"] for record in state.get("mistakes", {}).values())
    ids = list(dict.fromkeys(word["id"] for word in words))
    entries = {}
    for start in range(0, len(ids), 400):
        result = await db.execute(
            select(VocabEntry).join(VocabSeriesChapter, VocabEntry.chapter_id == VocabSeriesChapter.id)
            .where(VocabSeriesChapter.series_id == series_id, VocabEntry.id.in_(ids[start:start + 400]))
        )
        entries.update({entry.id: entry for entry in result.scalars()})
    for word in words:
        entry = entries.get(word["id"])
        if entry is not None:
            word.update(phonetic=entry.phonetic, prompt=entry.meaning or word.get("prompt", ""),
                        senses=entry.pos_info or [], phrases=(entry.phrases or [])[:2],
                        examples=(entry.sentences or [])[:2])
    return state


@router.get("/{key}/dictation-state")
async def get_dictation_state(key: str, current_user: User = Depends(get_current_user),
                               db: AsyncSession = Depends(get_db)):
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)
    row = await db.get(VocabDictationState, (student.id, key))
    state = await _enrich_mistake_words(db, series["id"], json.loads(row.payload)) if row else None
    return {"revision": row.revision if row else 0, "state": state}


async def save_dictation_state(key: str, req: DictationSaveRequest,
                                current_user: User = Depends(get_current_user),
                                db: AsyncSession = Depends(get_db)):
    await _ensure_series(db, key)
    student = await _get_student(current_user, db)
    payload = json.dumps(req.state, ensure_ascii=False)
    if len(payload.encode()) > 2_000_000 or req.revision < 0:
        raise HTTPException(400, "默写记录格式或大小不正确")
    if req.revision == 0:
        db.add(VocabDictationState(student_id=student.id, series_key=key, revision=1, payload=payload))
    else:
        result = await db.execute(update(VocabDictationState).where(
            VocabDictationState.student_id == student.id, VocabDictationState.series_key == key,
            VocabDictationState.revision == req.revision
        ).values(payload=payload, revision=req.revision + 1))
        if not result.rowcount:
            raise HTTPException(409, "默写记录已在另一处更新，请重新打开后再操作")
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "默写记录已在另一处更新，请重新打开后再操作")
    return {"revision": req.revision + 1}


class MistakeAction(BaseModel):
    word_id: str
    action: Literal["add", "correct", "incorrect"]


@router.post("/{key}/mistakes")
async def update_mistake(key: str, req: MistakeAction,
                         current_user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    series = await _ensure_series(db, key)
    student = await _get_student(current_user, db)
    row = await db.get(VocabDictationState, (student.id, key))
    revision = row.revision if row else 0
    state = json.loads(row.payload) if row else {}
    pending = state.setdefault("pending", {})
    records = state.setdefault("mistakes", {})
    events = state.setdefault("mistake_events", [])
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
    word_id = req.word_id
    if req.action == "add":
        if word_id in pending:
            return await _enrich_mistake_words(db, series["id"], state)
        entry = (await db.execute(
            select(VocabEntry).join(VocabSeriesChapter, VocabEntry.chapter_id == VocabSeriesChapter.id)
            .where(VocabEntry.id == word_id, VocabSeriesChapter.series_id == series["id"],
                   VocabEntry.status != "archived", VocabSeriesChapter.status != "archived")
        )).scalar_one_or_none()
        if entry is None:
            raise HTTPException(404, "找不到这个词条")
        word = {"id": word_id, "en": entry.word, "prompt": entry.meaning, "phonetic": entry.phonetic}
        pending[word_id] = word
        records[word_id] = {"word": word, "added_on": today, "correct_days": []}
        events.append({"day": today, "word_id": word_id, "kind": "add"})
    else:
        if word_id not in pending:
            raise HTTPException(409, "这个词已移出待复习，请刷新错词本")
        record = records.setdefault(word_id, {
            "word": pending[word_id], "added_on": None, "correct_days": []
        })
        days = record["correct_days"]
        if req.action == "incorrect":
            days.clear()
        elif today not in days:
            days.append(today)
        events.append({"day": today, "word_id": word_id, "kind": req.action})
        if len(days) >= 2:
            pending.pop(word_id)
            record["mastered_on"] = today
            events.append({"day": today, "word_id": word_id, "kind": "mastered"})
    # Reuse the optimistic write check so another device cannot overwrite this result.
    await save_dictation_state(key, DictationSaveRequest(revision=revision, state=state), current_user, db)
    return await _enrich_mistake_words(db, series["id"], state)
