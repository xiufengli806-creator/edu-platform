"""
KnowledgePoint model - v1.1.0 升级
支持多维度分类、细粒度关联、螺旋式上升
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship

from app.models.base import Base


class KnowledgePoint(Base):
    """Knowledge point for organizing questions
    
    v1.1.0 升级字段:
    - code: 知识点编码 (如: EN-PU0-G-BE-IS)
    - dimension: 维度
    - curriculum: 教材体系
    - level: 级别 (PU0/PU1/PU2...)
    - stage: 学习阶段 (1=初学, 2=巩固, 3=拓展)
    - unit: 单元
    - description: 描述
    - content_items: 具体内容项列表 (如会意字列表、古诗内容等)
    """
    
    __tablename__ = "knowledge_points"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # 基础字段
    subject = Column(String(50), nullable=False, index=True)  # 学科: EN/ZH/MA
    name = Column(String(100), nullable=False)  # 知识点名称
    parent_id = Column(String(36), ForeignKey("knowledge_points.id"), nullable=True)  # 父知识点(层级)
    
    # v1.1.0 新增字段
    code = Column(String(50), unique=True, nullable=True, index=True)  # 知识点编码
    dimension = Column(String(20), nullable=True, index=True)  # 维度: grammar/vocabulary/topic/phonics/pattern/skill
    curriculum = Column(String(50), nullable=True, index=True)  # 教材体系: Power Up
    level = Column(String(20), nullable=True, index=True)  # 级别: PU0/PU1/PU2...
    stage = Column(Integer, default=1)  # 学习阶段: 1=初学, 2=巩固, 3=拓展
    unit = Column(String(20), nullable=True)  # 单元: U1/U2/U3...
    description = Column(Text, nullable=True)  # 描述说明
    content_items = Column(JSON, nullable=True)  # 具体内容项列表
    # 示例数据结构:
    # 字词类: [{"text": "日", "meaning": "太阳", "type": "会意字"}, ...]
    # 古诗类: [{"title": "咏鹅", "author": "骆宾王", "content": "鹅鹅鹅...", "requirements": ["背诵", "默写"]}]
    # 语法类: [{"pattern": "This is...", "usage": "介绍物品", "examples": ["This is a book."]}]
    
    # 兼容旧字段
    grade = Column(Integer, nullable=True, index=True)  # 年级 (兼容)
    
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    updated_at = Column(String(30), default=lambda: datetime.utcnow().isoformat(), onupdate=lambda: datetime.utcnow().isoformat())
    
    # Relationships
    children = relationship("KnowledgePoint", backref="parent", remote_side=[id])
    question_tags = relationship("QuestionTag", back_populates="knowledge_point", cascade="all, delete-orphan")
    question_knowledge_points = relationship("QuestionKnowledgePoint", back_populates="knowledge_point", cascade="all, delete-orphan")
    prerequisites = relationship("KnowledgePointPrerequisite", 
                                  foreign_keys="KnowledgePointPrerequisite.kp_id",
                                  back_populates="knowledge_point", 
                                  cascade="all, delete-orphan")
    prerequisite_for = relationship("KnowledgePointPrerequisite",
                                     foreign_keys="KnowledgePointPrerequisite.prerequisite_kp_id",
                                     back_populates="prerequisite",
                                     cascade="all, delete-orphan")
    # 知识讲解（一对一）
    explanation = relationship("KnowledgeExplanation", back_populates="knowledge_point", uselist=False, cascade="all, delete-orphan")
    
    # 考点（一对多）
    exam_points = relationship("ExamPoint", back_populates="knowledge_point", cascade="all, delete-orphan")
    
    # 章节关联（多对多）
    chapters = relationship("ChapterKnowledgePoint", back_populates="knowledge_point", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<KnowledgePoint {self.code or self.name}>"


class KnowledgePointPrerequisite(Base):
    """知识点前置关系表
    
    用于记录知识点之间的依赖关系，支持学习路径规划
    """
    
    __tablename__ = "kp_prerequisites"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    kp_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False, index=True)
    prerequisite_kp_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False, index=True)
    source = Column(String(10), default="manual")  # 'ai' or 'manual'
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    
    # Relationships
    knowledge_point = relationship("KnowledgePoint", foreign_keys=[kp_id], back_populates="prerequisites")
    prerequisite = relationship("KnowledgePoint", foreign_keys=[prerequisite_kp_id], back_populates="prerequisite_for")
    
    def __repr__(self):
        return f"<KPPrequisite {self.kp_id} requires {self.prerequisite_kp_id}>"
