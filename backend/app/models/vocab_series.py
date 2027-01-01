"""
词书（系列）级学习计划

词书目录改为表驱动（vocab_series_catalog）后，本表继续只做"学生 × 词书"的一条每日计划：
- powerup：PowerUP 教材同步，册 = PU0~PU4
- scene  ：场景词书，册 = 动物王国 / 逛商场 …（vocab_books）
- 新词书（primary/junior/senior/ket/pet …）：册 = vocab_series_chapters

计划挂在"本"上：整本一条排期，按册顺序串成一条词序（PU0→PU4 / 场景1→36），
completed_words 是这条全局词序上的偏移量，跨册自动接力。
逐词掌握记录按词书来源分派（word_card_records / vocab_book_records / vocab_entry_records），
本表只负责"每天推进几个、推进到哪"。
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, UniqueConstraint, Text

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class VocabSeriesPlan(Base):
    """词书每日学习计划（一本词书一条排期）"""
    __tablename__ = "vocab_series_plans"
    __table_args__ = (
        UniqueConstraint("student_id", "series_key", name="uq_vocab_series_plan"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    series_key = Column(String(50), nullable=False, index=True)   # vocab_series_catalog.key
    daily_words = Column(Integer, nullable=False, default=10)
    total_words = Column(Integer, nullable=False, default=0)       # 整本词数（创建时快照）
    completed_words = Column(Integer, nullable=False, default=0)   # 全局词序偏移量
    last_chapter_id = Column(String(50), nullable=True)            # 最近推进到的册，书架"续学"用
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<VocabSeriesPlan {self.series_key} student={self.student_id} daily={self.daily_words}>"


class VocabDictationState(Base):
    """学生在一本词书里的周卷与纸笔学习记录。"""
    __tablename__ = "vocab_dictation_states"

    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    series_key = Column(String(50), primary_key=True)
    revision = Column(Integer, nullable=False, default=1)
    payload = Column(Text, nullable=False)
