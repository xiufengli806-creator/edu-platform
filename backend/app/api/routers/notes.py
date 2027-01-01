"""
记事本 API 路由（通用记事本，移植自 editbook，去掉共享协作）

- 仅个人使用：所有接口以登录用户为 owner
- 富文本：content_html / content_delta(Quill Delta) / content_text
- 自动保存 + 乐观锁（version 冲突返回 409）
- 软删除回收站 + 恢复
- 附件上传（image/audio/document）
- 语音录入复用现成 POST /api/v1/speech/asr（本路由不重复实现）
"""
import os
import uuid
from typing import Optional, Any

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.note import NoteAttachment
from app.services import note as note_service

router = APIRouter(prefix="/notes", tags=["notes"])

# 附件存储：backend/uploads/notes/ —— 通过 main.py 的 /uploads 静态挂载对外访问
# 本文件位于 backend/app/api/routers/notes.py，上溯 4 层到 backend/
UPLOADS_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "uploads"
)
NOTES_ATTACHMENT_DIR = os.path.join(UPLOADS_ROOT, "notes")

# 各类附件大小上限（字节）
MAX_SIZE = {
    "image": 10 * 1024 * 1024,
    "audio": 20 * 1024 * 1024,
    "document": 30 * 1024 * 1024,
}
ALLOWED_KINDS = {"image", "audio", "document"}


# ============ Schemas ============

class NoteCreate(BaseModel):
    title: Optional[str] = Field("无标题", max_length=200)
    content_html: Optional[str] = ""
    content_delta: Optional[Any] = None
    content_text: Optional[str] = ""
    category: Optional[str] = Field(None, max_length=50)


class NoteUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    content_html: Optional[str] = None
    content_delta: Optional[Any] = None
    content_text: Optional[str] = None
    base_version: int = Field(..., description="客户端持有的版本号，用于乐观锁")


class NoteAutosave(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    content_html: str
    content_delta: Optional[Any] = None
    content_text: str
    base_version: int = Field(..., description="客户端持有的版本号，用于乐观锁")


class NoteTitleUpdate(BaseModel):
    title: str = Field(..., max_length=200)
    base_version: int = Field(..., description="客户端持有的版本号，用于乐观锁")


class NoteMetaUpdate(BaseModel):
    """元信息轻量更新：字段缺省则不动（category 传空串 = 清空回未分类）"""
    category: Optional[str] = Field(None, max_length=50)
    pinned: Optional[bool] = None


# ============ 列表 & 回收站 ============

@router.get("")
async def list_notes(
    keyword: Optional[str] = Query(None, max_length=100),
    sort: str = Query("updated_at", pattern="^(updated_at|created_at|title)$"),
    category: Optional[str] = Query(None, max_length=50),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """本人笔记列表：搜索(标题+正文)、排序、按分类筛选、分页；置顶恒排最前"""
    items, total = await note_service.list_notes(
        db, current_user, keyword=keyword, sort=sort, page=page, page_size=page_size,
        category=category,
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size if page_size else 0,
    }


@router.get("/trash")
async def list_trash(
    keyword: Optional[str] = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """回收站列表（已软删除的笔记）"""
    items, total = await note_service.list_notes(
        db, current_user, keyword=keyword, page=page, page_size=page_size, include_deleted=True
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size if page_size else 0,
    }


# ============ 详情 ============

@router.get("/{note_id}")
async def get_note(
    note_id: str,
    include_deleted: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    note = await note_service.get_owned_note(db, note_id, current_user, include_deleted=include_deleted)
    return await note_service.get_note_detail(db, note)


# ============ 新建 ============

@router.post("")
async def create_note(
    data: NoteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    note = await note_service.create_note(
        db, current_user,
        title=data.title, content_html=data.content_html,
        content_delta=data.content_delta, content_text=data.content_text,
        category=data.category,
    )
    return await note_service.get_note_detail(db, note)


# ============ 更新 & 自动保存 ============

@router.put("/{note_id}")
async def update_note(
    note_id: str,
    data: NoteUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """手动保存：校验乐观锁，版本不符返回 409"""
    note = await note_service.get_owned_note(db, note_id, current_user)
    note = await note_service.update_note(db, note, current_user, data.model_dump())
    return await note_service.get_note_detail(db, note)


@router.post("/{note_id}/autosave")
async def autosave_note(
    note_id: str,
    data: NoteAutosave,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """自动保存：仅回版本与更新时间，冲突返回 409"""
    note = await note_service.get_owned_note(db, note_id, current_user)
    note = await note_service.update_note(db, note, current_user, data.model_dump())
    return {"version": note.version, "updated_at": note.updated_at.isoformat()}


@router.patch("/{note_id}/title")
async def update_title(
    note_id: str,
    data: NoteTitleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """仅改标题（轻量）"""
    note = await note_service.get_owned_note(db, note_id, current_user)
    note = await note_service.update_note(db, note, current_user, data.model_dump())
    return {"version": note.version, "updated_at": note.updated_at.isoformat()}


@router.patch("/{note_id}/meta")
async def update_meta(
    note_id: str,
    data: NoteMetaUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """改分类/置顶（轻量，不碰正文与版本）"""
    note = await note_service.get_owned_note(db, note_id, current_user, include_deleted=True)
    note = await note_service.update_meta(db, note, category=data.category, pinned=data.pinned)
    return {"category": note.category or "", "pinned": bool(note.pinned)}


# ============ 删除 & 恢复 ============

@router.delete("/{note_id}")
async def delete_note(
    note_id: str,
    permanent: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """默认软删除进回收站；permanent=true 彻底删除"""
    note = await note_service.get_owned_note(db, note_id, current_user, include_deleted=True)
    await note_service.delete_note(db, note, permanent=permanent)
    return {"success": True, "message": "已删除" if not permanent else "已彻底删除"}


@router.post("/{note_id}/restore")
async def restore_note(
    note_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """从回收站恢复"""
    note = await note_service.get_owned_note(db, note_id, current_user, include_deleted=True)
    await note_service.restore_note(db, note)
    return {"success": True, "message": "恢复成功"}


# ============ 附件上传 ============

@router.post("/attachments/upload")
async def upload_attachment(
    file: UploadFile = File(...),
    kind: str = Form("image"),
    note_id: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """上传图片/音频/文档，返回可访问 URL（/uploads/notes/xxx）。note_id 可空，先传后关联。"""
    if kind not in ALLOWED_KINDS:
        raise HTTPException(status_code=400, detail=f"kind 非法，仅支持 {', '.join(ALLOWED_KINDS)}")

    if not file.filename:
        raise HTTPException(status_code=400, detail="缺少文件名")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(content) > MAX_SIZE[kind]:
        raise HTTPException(status_code=400, detail=f"文件过大，{kind} 上限 {MAX_SIZE[kind] // 1024 // 1024}MB")

    # 若关联笔记，校验归属
    if note_id:
        await note_service.get_owned_note(db, note_id, current_user)

    ext = os.path.splitext(file.filename)[1].lower() or ""
    save_name = f"{uuid.uuid4().hex}{ext}"
    os.makedirs(NOTES_ATTACHMENT_DIR, exist_ok=True)
    save_path = os.path.join(NOTES_ATTACHMENT_DIR, save_name)
    with open(save_path, "wb") as out:
        out.write(content)

    stored_path = f"notes/{save_name}"
    record = NoteAttachment(
        id=str(uuid.uuid4()),
        note_id=note_id,
        owner_id=current_user.id,
        kind=kind,
        stored_path=stored_path,
        original_name=file.filename,
        mime=file.content_type,
        size=len(content),
    )
    db.add(record)
    await db.flush()

    return {
        "id": record.id,
        "kind": kind,
        "url": f"/uploads/{stored_path}",
        "original_name": file.filename,
        "size": len(content),
    }
