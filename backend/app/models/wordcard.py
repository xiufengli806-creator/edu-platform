"""
交互词卡（Phase 3B）数据模型
学生 × 词汇知识点 × 内容项序号 的学习记录：掌握等级、复习排期
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, UniqueConstraint

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class WordCardRecord(Base):
    """词卡学习记录

    mastery_level 四档（比"认识/不认识"两档精细）:
      instant   = 秒答（直接点按钮且判对）
      hint1     = 提示后会（用了一层提示答对）
      hint2plus = 多次提示（用了两层以上提示）
      unknown   = 不会（完全答不出）
    """
    __tablename__ = "word_card_records"
    __table_args__ = (
        UniqueConstraint("student_id", "knowledge_point_id", "item_index", name="uq_wordcard_student_item"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    knowledge_point_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False, index=True)
    item_index = Column(Integer, nullable=False)  # content_items 数组下标
    word = Column(String(100), nullable=False)  # 单词/短语（冗余，便于查询展示）

    mastery_level = Column(String(20), default="unknown")  # instant/hint1/hint2plus/unknown
    learn_count = Column(Integer, default=0)  # 累计学习次数
    streak = Column(Integer, default=0)  # 连续答对次数（驱动间隔递增）

    last_learned_at = Column(DateTime, nullable=True)
    next_review_at = Column(DateTime, nullable=True, index=True)  # 下次复习时间

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<WordCardRecord {self.word} student={self.student_id} level={self.mastery_level}>"


class VocabPlan(Base):
    """背单词每日计划

    学生选定 PU 级别后，设置每天背几个单词，系统按顺序分批推送。
    """
    __tablename__ = "vocab_plans"
    __table_args__ = (
        UniqueConstraint("student_id", "pu_level", name="uq_vocab_plan_student_level"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    pu_level = Column(String(10), nullable=False)  # PU0 / PU1
    daily_words = Column(Integer, nullable=False, default=10)  # 每天背几个
    total_words = Column(Integer, nullable=False, default=0)  # 该级别总词数（创建时快照）
    completed_words = Column(Integer, nullable=False, default=0)  # 已完成单词数（偏移量）
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<VocabPlan {self.pu_level} student={self.student_id} daily={self.daily_words}>"
