"""
Question, QuestionTag, and QuestionKnowledgePoint models
v1.1.0 升级: 新增 QuestionKnowledgePoint 支持主辅知识点和权重
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship

from app.models.base import Base


class Question(Base):
    """Question model for question bank"""
    
    __tablename__ = "questions"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    subject = Column(String(50), nullable=False, index=True)  # 学科
    grade = Column(Integer, nullable=True, index=True)  # 年级
    question_type = Column(String(20), nullable=False)  # 题型: choice/fill_blank/short_answer/essay
    difficulty = Column(Integer, default=3)  # 难度 1-5
    content = Column(JSON, nullable=False)  # 题干、选项等结构化内容
    answer = Column(JSON, nullable=False)  # 标准答案
    analysis = Column(Text, nullable=True)  # 解析
    source = Column(String(50), default="manual")  # 来源: manual/ocr/import
    status = Column(String(20), default="active", index=True)  # 状态: pending/active/disabled（C1 清洗下架标记，2026-09-18）
    disabled_reason = Column(String(50), nullable=True)  # 下架原因: no_answer/crawl_import_dirty/no_auto_grading/audio_dependent/image_missing
    created_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    updated_at = Column(String(30), default=lambda: datetime.utcnow().isoformat(), onupdate=lambda: datetime.utcnow().isoformat())
    
    # Relationships
    creator = relationship("User", backref="questions")
    tags = relationship("QuestionTag", back_populates="question", cascade="all, delete-orphan")
    knowledge_points = relationship("QuestionKnowledgePoint", back_populates="question", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Question {self.id}: {self.question_type}>"


class QuestionTag(Base):
    """Question-Tag association for knowledge points (兼容旧数据)"""
    
    __tablename__ = "question_tags"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    knowledge_point_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    
    # Relationships
    question = relationship("Question", back_populates="tags")
    knowledge_point = relationship("KnowledgePoint", back_populates="question_tags")
    
    def __repr__(self):
        return f"<QuestionTag question={self.question_id} kp={self.knowledge_point_id}>"


class QuestionKnowledgePoint(Base):
    """题目-知识点关联表 (v1.1.0 新增)
    
    支持主辅知识点、考察权重、认知层次
    替代 QuestionTag，提供更细粒度的关联
    """
    
    __tablename__ = "question_knowledge_points"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    knowledge_point_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # v1.1.0 新增字段
    is_primary = Column(Boolean, default=True)  # 是否主知识点
    weight = Column(Integer, default=5)  # 考察权重 1-10
    cognitive_level = Column(String(20), nullable=True)  # 认知层次: remember/understand/apply/analyze/evaluate/create
    
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    
    # Relationships
    question = relationship("Question", back_populates="knowledge_points")
    knowledge_point = relationship("KnowledgePoint", back_populates="question_knowledge_points")
    
    def __repr__(self):
        return f"<QuestionKP question={self.question_id} kp={self.knowledge_point_id} primary={self.is_primary}>"
