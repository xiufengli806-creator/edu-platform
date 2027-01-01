"""
记事本模型（通用记事本，移植自 editbook，去掉共享协作）

Note            笔记主体：富文本 html + Quill Delta(JSON字符串) + 纯文本(搜索/字数)
NoteAttachment  笔记附件：图片/音频/文档
"""
import uuid
from datetime import datetime

from sqlalchemy import Column, String, Integer, Text, Boolean, DateTime, ForeignKey, Index

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class Note(Base):
    """一条笔记（仅个人使用，owner_id 绑定登录用户）"""
    __tablename__ = "notes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    owner_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    # 内容（三份：渲染 / 可编辑源 / 纯文本）
    title = Column(String(200), nullable=False, default="无标题")
    content_html = Column(Text, nullable=False, default="")
    content_delta = Column(Text, nullable=True)   # Quill Delta 的 JSON 字符串（SQLite 无 JSONB）
    content_text = Column(Text, nullable=False, default="")  # 纯文本，供搜索与字数

    # 元数据
    word_count = Column(Integer, nullable=False, default=0)
    version = Column(Integer, nullable=False, default=1)  # 乐观锁
    category = Column(String(50), nullable=True)  # 分类，空 = 未分类
    pinned = Column(Boolean, nullable=False, default=False)  # 置顶

    # 软删除（回收站）
    is_deleted = Column(Boolean, nullable=False, default=False)
    deleted_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("ix_notes_owner_updated", "owner_id", "updated_at"),
        Index("ix_notes_is_deleted", "is_deleted"),
    )

    def __repr__(self):
        return f"<Note {self.id} ({self.title})>"


class NoteAttachment(Base):
    """笔记附件；note_id 可空，支持先上传后关联"""
    __tablename__ = "note_attachments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    note_id = Column(String(36), ForeignKey("notes.id", ondelete="CASCADE"), nullable=True, index=True)
    owner_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    kind = Column(String(10), nullable=False, default="image")  # image / audio / document
    stored_path = Column(String(512), nullable=False)   # 相对 uploads 根的路径，如 notes/xxxx.png
    original_name = Column(String(255), nullable=False, default="")
    mime = Column(String(128), nullable=True)
    size = Column(Integer, nullable=False, default=0)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<NoteAttachment {self.id} ({self.kind})>"
