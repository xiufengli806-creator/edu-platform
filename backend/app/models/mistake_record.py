"""
MistakeRecord model for tracking student mistakes
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, Numeric
from sqlalchemy.orm import relationship

from app.models.base import Base


class MistakeRecord(Base):
    """Student mistake record for wrong answers"""
    __tablename__ = "mistake_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # 来源信息
    source_type = Column(String(20), default="submission")  # 来源类型: submission/practice/manual
    source_id = Column(String(36), nullable=True)  # 来源ID（如submission_id）
    
    # 错误信息
    wrong_answer = Column(Text, nullable=True)  # 错误答案
    correct_answer = Column(Text, nullable=True)  # 正确答案
    
    # 认知诊断信息
    confidence = Column(String(10), nullable=True)  # 作答时自信度: sure/unsure/unknown; null=未标记
    entry_reason = Column(String(20), default="wrong")  # 入本原因: wrong=答错, lucky_guess=不会但蒙对
    
    # 掌握状态
    mastery_level = Column(Integer, default=0)  # 掌握程度 0-5, 0=未掌握, 5=完全掌握
    review_count = Column(Integer, default=0)  # 复习次数
    correct_count = Column(Integer, default=0)  # 复习正确次数
    
    # 时间记录
    first_wrong_at = Column(DateTime, default=datetime.utcnow)  # 首次错误时间
    last_wrong_at = Column(DateTime, nullable=True)  # 最近错误时间
    last_review_at = Column(DateTime, nullable=True)  # 最近复习时间
    mastered_at = Column(DateTime, nullable=True)  # 掌握时间
    
    # 笔记
    notes = Column(Text, nullable=True)  # 学生笔记
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    student = relationship("Student", backref="mistake_records")
    question = relationship("Question", backref="mistake_records")

    def __repr__(self):
        return f"<MistakeRecord student={self.student_id} question={self.question_id}>"

    @property
    def is_mastered(self) -> bool:
        return self.mastery_level >= 3

    def mark_correct(self):
        """Mark as correct during review"""
        self.review_count += 1
        self.correct_count += 1
        self.last_review_at = datetime.utcnow()
        
        # Update mastery level
        if self.review_count >= 3 and self.correct_count / self.review_count >= 0.8:
            self.mastery_level = min(5, self.mastery_level + 1)
            if self.mastery_level >= 3:
                self.mastered_at = datetime.utcnow()

    def mark_wrong(self):
        """Mark as wrong during review"""
        self.review_count += 1
        self.last_wrong_at = datetime.utcnow()
        self.last_review_at = datetime.utcnow()
        
        # Decrease mastery level
        self.mastery_level = max(0, self.mastery_level - 1)
