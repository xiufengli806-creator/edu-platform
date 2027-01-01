"""
主题词库数据模型

独立于 PU 级别的词书系统：
- VocabBook: 词书（主题 + 单词列表）
- VocabBookPlan: 学生每日学习计划
- VocabBookRecord: 逐词掌握记录（间隔重复）
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, UniqueConstraint, Text

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class VocabBook(Base):
    """主题词书"""
    __tablename__ = "vocab_books"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(100), nullable=False)           # 词书名称，如 "动物王国"
    topic = Column(String(50), nullable=False, unique=True)  # 主题标识，如 "animals"
    category = Column(String(30), nullable=False)        # 分类：life/nature/culture/daily/basic/fun
    emoji = Column(String(10))                           # 展示图标
    difficulty = Column(Integer, default=1)              # 难度 1-3
    description = Column(Text)                           # 简介
    content_items = Column(Text, nullable=False)         # JSON: 单词/短语/句子列表
    word_count = Column(Integer, default=0)              # 条目总数
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<VocabBook {self.topic}: {self.name} ({self.word_count}词)>"


class VocabBookPlan(Base):
    """词书每日学习计划"""
    __tablename__ = "vocab_book_plans"
    __table_args__ = (
        UniqueConstraint("student_id", "book_id", name="uq_vocab_book_plan"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    book_id = Column(String(36), ForeignKey("vocab_books.id", ondelete="CASCADE"), nullable=False, index=True)
    daily_words = Column(Integer, nullable=False, default=10)
    total_words = Column(Integer, nullable=False, default=0)
    completed_words = Column(Integer, nullable=False, default=0)  # 偏移量
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<VocabBookPlan book={self.book_id} student={self.student_id} daily={self.daily_words}>"


class VocabBookRecord(Base):
    """词书逐词掌握记录

    mastery_level 四档:
      instant   = 秒答
      hint1     = 提示后会
      hint2plus = 多次提示
      unknown   = 不会
    """
    __tablename__ = "vocab_book_records"
    __table_args__ = (
        UniqueConstraint("student_id", "book_id", "word_index", name="uq_vocab_book_record"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    book_id = Column(String(36), ForeignKey("vocab_books.id", ondelete="CASCADE"), nullable=False, index=True)
    word_index = Column(Integer, nullable=False)         # content_items 数组下标
    word = Column(String(100), nullable=False)           # 冗余存储，便于查询

    mastery_level = Column(String(20), default="unknown")
    learn_count = Column(Integer, default=0)
    streak = Column(Integer, default=0)

    last_learned_at = Column(DateTime, nullable=True)
    next_review_at = Column(DateTime, nullable=True, index=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<VocabBookRecord {self.word} book={self.book_id} level={self.mastery_level}>"
