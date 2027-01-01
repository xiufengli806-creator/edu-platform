"""
阅读闯关模块数据模型
- ReadingBook: md 文档书库
- ReadingBookQuestion: 书籍-题目关联（含章节归属）
- ReadingQuizSession: 闯关测试会话
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class ReadingBook(Base):
    """阅读书库（一本书一条记录，支持 md/epub/txt/pdf）

    toc 结构: [{"title": "一、朝代名片", "level": 2, "anchor": "yi-chao-dai-ming-pian"}, ...]
    category: curriculum(课内) / extra(课外)
    book_format: md / epub / txt / pdf
    file_path: epub/pdf 等二进制文件的服务器存储路径
    """
    __tablename__ = "reading_books"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(200), nullable=False, index=True)
    category = Column(String(20), default="extra", index=True)  # curriculum/extra
    subject = Column(String(20), default="ZH")  # 学科标记
    book_format = Column(String(10), default="md")  # md/epub/txt/pdf
    source_path = Column(String(500), nullable=True, unique=True)  # 来源文件路径（用于 upsert）
    file_path = Column(String(500), nullable=True)  # 二进制文件存储路径（epub/pdf）
    content_md = Column(Text, nullable=True)  # md/txt 原文（epub/pdf 为空）
    toc = Column(JSON, nullable=True)  # 章节目录
    word_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<ReadingBook {self.id} title={self.title}>"


class ReadingBookQuestion(Base):
    """书籍-题目关联表（题目归属到书与章节）"""
    __tablename__ = "reading_book_questions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    book_id = Column(String(36), ForeignKey("reading_books.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    section_title = Column(String(200), nullable=True)  # 题目所属章节标题
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<ReadingBookQuestion book={self.book_id} question={self.question_id}>"


class ReadingQuizSession(Base):
    """阅读闯关会话

    status: in_progress -> submitted
    details 逐题结构: [{question_id, section_title, student_answer, correct_answer, is_correct(0/1)}]
    section_stats: {"章节标题": {"total": n, "correct": n, "rate": 0.0~1.0}}
    """
    __tablename__ = "reading_quiz_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    book_id = Column(String(36), ForeignKey("reading_books.id", ondelete="CASCADE"), nullable=False, index=True)
    question_ids = Column(JSON, nullable=False)  # 本次闯关题目ID列表（有序）
    status = Column(String(20), default="in_progress")
    total_count = Column(Integer, default=0)
    correct_count = Column(Integer, default=0)
    details = Column(JSON, nullable=True)
    section_stats = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    submitted_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<ReadingQuizSession {self.id} book={self.book_id} status={self.status}>"


class ReadingProgress(Base):
    """阅读进度（记录滚动位置和当前章节）"""
    __tablename__ = "reading_progress"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    book_id = Column(String(36), ForeignKey("reading_books.id", ondelete="CASCADE"), nullable=False, index=True)
    scroll_percent = Column(Integer, default=0)   # 滚动百分比 0-100
    current_section = Column(String(200), nullable=True)  # 当前阅读章节标题
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<ReadingProgress student={self.student_id} book={self.book_id} {self.scroll_percent}%>"
