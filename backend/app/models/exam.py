"""
Exam models for test paper management
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, Numeric, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base
import enum


class ExamStatus(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class Exam(Base):
    """Exam/Test paper model"""
    __tablename__ = "exams"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(200), nullable=False)
    subject = Column(String(50), nullable=False, index=True)
    grade = Column(Integer, nullable=True, index=True)
    duration = Column(Integer, default=60)  # minutes
    total_score = Column(Numeric(5, 1), default=100.0)
    status = Column(String(20), default=ExamStatus.DRAFT.value)
    description = Column(Text, nullable=True)
    settings = Column(JSON, nullable=True)  # Additional settings like passing_score, etc.
    created_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    creator = relationship("User", backref="exams")
    questions = relationship("ExamQuestion", back_populates="exam", cascade="all, delete-orphan", order_by="ExamQuestion.order_num")

    def __repr__(self):
        return f"<Exam {self.title}>"


class ExamQuestion(Base):
    """Association table for Exam and Question with order and score"""
    __tablename__ = "exam_questions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    exam_id = Column(String(36), ForeignKey("exams.id", ondelete="CASCADE"), nullable=False)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    order_num = Column(Integer, default=1)  # Question order in exam
    score = Column(Numeric(5, 1), default=10.0)  # Score for this question
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    exam = relationship("Exam", back_populates="questions")
    question = relationship("Question", backref="exam_questions")

    def __repr__(self):
        return f"<ExamQuestion exam={self.exam_id} question={self.question_id}>"
