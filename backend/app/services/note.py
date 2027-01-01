"""
记事本业务逻辑服务（移植自 editbook，去掉共享协作与权限体系）

职责：笔记 CRUD、自动保存、乐观锁冲突检测、软删除/恢复、列表搜索分页、序列化。
数据落在 SQLite，owner_id 绑定登录用户；content_delta 以 JSON 字符串存储。
"""
import json
from datetime import datetime
from typing import List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.note import Note, NoteAttachment
from app.models.user import User


def _word_count(text: str) -> int:
    """按非空白字符计数（忽略换行/空格），与前端记事本字数口径一致"""
    return len("".join((text or "").split()))


def _dump_delta(delta) -> Optional[str]:
    """把前端传来的 Delta（dict/None）序列化为 JSON 字符串存库"""
    if delta is None:
        return None
    if isinstance(delta, str):
        return delta
    try:
        return json.dumps(delta, ensure_ascii=False)
    except (TypeError, ValueError):
        return None


def _load_delta(raw: Optional[str]):
    """把库里的 JSON 字符串反序列化为 Delta 返回给前端"""
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def serialize_list_item(note: Note, owner_name: str, attachment_count: int) -> dict:
    """列表项（不含正文，仅摘要）"""
    text = note.content_text or ""
    return {
        "id": note.id,
        "title": note.title,
        "summary": text[:80],
        "word_count": note.word_count,
        "version": note.version,
        "category": note.category or "",
        "pinned": bool(note.pinned),
        "owner_name": owner_name,
        "attachment_count": attachment_count,
        "created_at": _iso(note.created_at),
        "updated_at": _iso(note.updated_at),
    }


def serialize_detail(note: Note, owner_name: str, attachment_count: int) -> dict:
    """笔记全文"""
    return {
        "id": note.id,
        "title": note.title,
        "content_html": note.content_html,
        "content_delta": _load_delta(note.content_delta),
        "content_text": note.content_text,
        "word_count": note.word_count,
        "version": note.version,
        "owner_id": note.owner_id,
        "owner_name": owner_name,
        "is_deleted": note.is_deleted,
        "category": note.category or "",
        "pinned": bool(note.pinned),
        "attachment_count": attachment_count,
        "created_at": _iso(note.created_at),
        "updated_at": _iso(note.updated_at),
    }


def _raise_conflict(note: Note):
    """乐观锁冲突：返回 409 + 当前服务端内容，供前端提示并刷新"""
    raise HTTPException(
        status_code=409,
        detail={
            "code": "note_conflict",
            "message": "数据冲突，请刷新后重试",
            "version": note.version,
            "updated_at": _iso(note.updated_at),
            "content_html": note.content_html,
            "content_delta": _load_delta(note.content_delta),
        },
    )


async def get_owned_note(
    db: AsyncSession,
    note_id: str,
    user: User,
    include_deleted: bool = False,
) -> Note:
    """按 id 取笔记并校验归属。默认排除已软删除。"""
    result = await db.execute(select(Note).where(Note.id == note_id))
    note = result.scalar_one_or_none()
    if not note or (note.is_deleted and not include_deleted):
        raise HTTPException(status_code=404, detail="笔记不存在")
    if note.owner_id != user.id:
        raise HTTPException(status_code=403, detail="无权访问此笔记")
    return note


async def _owner_name(db: AsyncSession, owner_id: str) -> str:
    result = await db.execute(select(User).where(User.id == owner_id))
    u = result.scalar_one_or_none()
    if not u:
        return ""
    return u.real_name or u.username or ""


async def _attachment_counts(db: AsyncSession, note_ids: List[str]) -> dict:
    """批量统计各笔记附件数，避免 N+1"""
    if not note_ids:
        return {}
    result = await db.execute(
        select(NoteAttachment.note_id, func.count())
        .where(NoteAttachment.note_id.in_(note_ids))
        .group_by(NoteAttachment.note_id)
    )
    return {row[0]: row[1] for row in result.all()}


async def list_notes(
    db: AsyncSession,
    user: User,
    keyword: Optional[str] = None,
    sort: str = "updated_at",
    page: int = 1,
    page_size: int = 20,
    include_deleted: bool = False,
    category: Optional[str] = None,
) -> Tuple[List[dict], int]:
    """本人笔记列表（含可选回收站），支持关键词搜索与排序；置顶恒排最前"""
    query = select(Note).where(Note.owner_id == user.id)
    query = query.where(Note.is_deleted == True) if include_deleted else query.where(Note.is_deleted == False)

    if keyword:
        query = query.where(
            or_(Note.title.ilike(f"%{keyword}%"), Note.content_text.ilike(f"%{keyword}%"))
        )
    if category:
        if category == "未分类":
            query = query.where(or_(Note.category.is_(None), Note.category == ""))
        else:
            query = query.where(Note.category == category)

    total = (await db.execute(
        select(func.count()).select_from(query.subquery())
    )).scalar() or 0

    # 置顶优先，再按选定的时间/标题排序
    if sort == "created_at":
        time_order = Note.created_at.desc()
    elif sort == "title":
        time_order = Note.title.asc()
    else:
        time_order = Note.updated_at.desc()
    query = query.order_by(Note.pinned.desc(), time_order)

    query = query.offset((page - 1) * page_size).limit(page_size)
    notes = (await db.execute(query)).scalars().all()

    note_ids = [n.id for n in notes]
    counts = await _attachment_counts(db, note_ids)
    name = await _owner_name(db, user.id)

    items = [serialize_list_item(n, name, counts.get(n.id, 0)) for n in notes]
    return items, total


async def get_note_detail(db: AsyncSession, note: Note) -> dict:
    name = await _owner_name(db, note.owner_id)
    counts = await _attachment_counts(db, [note.id])
    return serialize_detail(note, name, counts.get(note.id, 0))


async def create_note(
    db: AsyncSession,
    user: User,
    title: Optional[str],
    content_html: Optional[str],
    content_delta,
    content_text: Optional[str],
    category: Optional[str] = None,
) -> Note:
    note = Note(
        title=title or "无标题",
        content_html=content_html or "",
        content_delta=_dump_delta(content_delta),
        content_text=content_text or "",
        word_count=_word_count(content_text),
        version=1,
        owner_id=user.id,
        category=category or None,
    )
    db.add(note)
    await db.flush()
    await db.refresh(note)
    return note


async def update_note(
    db: AsyncSession,
    note: Note,
    user: User,
    data: dict,
) -> Note:
    """更新/自动保存：先校验 base_version，再写字段并自增版本"""
    if note.version != data.get("base_version"):
        _raise_conflict(note)

    if data.get("title") is not None:
        note.title = data["title"]
    if data.get("content_html") is not None:
        note.content_html = data["content_html"]
    if "content_delta" in data:
        note.content_delta = _dump_delta(data["content_delta"])
    if data.get("content_text") is not None:
        note.content_text = data["content_text"]
        note.word_count = _word_count(data["content_text"])

    note.version += 1
    await db.flush()
    await db.refresh(note)
    return note


async def update_meta(
    db: AsyncSession,
    note: Note,
    category: Optional[str] = None,
    pinned: Optional[bool] = None,
) -> Note:
    """轻量元信息更新（分类/置顶），不走乐观锁、不自增版本"""
    if category is not None:
        note.category = category.strip() or None
    if pinned is not None:
        note.pinned = pinned
    await db.flush()
    await db.refresh(note)
    return note


async def delete_note(db: AsyncSession, note: Note, permanent: bool = False) -> None:
    if permanent:
        await db.delete(note)
        await db.flush()
    else:
        note.is_deleted = True
        note.deleted_at = datetime.utcnow()
        await db.flush()


async def restore_note(db: AsyncSession, note: Note) -> None:
    if not note.is_deleted:
        return
    note.is_deleted = False
    note.deleted_at = None
    await db.flush()
