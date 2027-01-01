"""
教材体系相关模型
包含：教材版本、章节、考点、提示词模板
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, ForeignKey, Text, Boolean, JSON
from sqlalchemy.orm import relationship

from app.models.base import Base


class Textbook(Base):
    """教材版本"""
    __tablename__ = "textbooks"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # 基础信息
    name = Column(String(100))              # 教材名称
    publisher = Column(String(50))          # 出版社
    subject = Column(String(20))            # 学科：MA/ZH/EN
    grade = Column(Integer)                 # 年级
    semester = Column(String(10))           # 学期：上/下
    
    # 版本信息
    version = Column(String(20))            # 版本号
    isbn = Column(String(20))               # ISBN
    
    # 统计
    chapter_count = Column(Integer, default=0)
    knowledge_point_count = Column(Integer, default=0)
    
    status = Column(String(20), default='active')
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    updated_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    
    # 关联
    chapters = relationship("Chapter", back_populates="textbook", cascade="all, delete-orphan")


class Chapter(Base):
    """教材章节"""
    __tablename__ = "chapters"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    textbook_id = Column(String(36), ForeignKey("textbooks.id", ondelete="CASCADE"))
    
    # 章节结构
    chapter_code = Column(String(20))       # U1/U1.1/U1.1.1
    title = Column(String(100))             # 章节名称
    parent_id = Column(String(36), ForeignKey("chapters.id", ondelete="CASCADE"), nullable=True)
    level = Column(Integer, default=1)      # 层级
    order_index = Column(Integer)           # 排序
    
    # 内容
    description = Column(Text)
    teaching_hours = Column(Integer)        # 建议课时
    
    # 统计
    knowledge_point_count = Column(Integer, default=0)
    
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    
    # 关联
    textbook = relationship("Textbook", back_populates="chapters")
    children = relationship("Chapter", backref="parent", remote_side=[id])
    knowledge_points = relationship("ChapterKnowledgePoint", back_populates="chapter", cascade="all, delete-orphan")


class ExamPoint(Base):
    """考点"""
    __tablename__ = "exam_points"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    knowledge_point_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="CASCADE"))
    
    # 基本信息
    code = Column(String(50), unique=True)  # 考点编码
    name = Column(String(100))              # 考点名称
    description = Column(Text)              # 考点描述
    
    # 考查特征
    exam_types = Column(JSON)               # ["期中", "期末", "小升初"]
    question_types = Column(JSON)           # ["选择题", "填空题"]
    
    # 统计
    frequency = Column(Integer, default=3)  # 考查频率 1-5
    difficulty = Column(Integer, default=3) # 考查难度 1-5
    appear_count = Column(Integer, default=0)
    
    # 典型例题
    example_question_ids = Column(JSON)
    
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    
    # 关联
    knowledge_point = relationship("KnowledgePoint", back_populates="exam_points")


class ChapterKnowledgePoint(Base):
    """章节-知识点关联"""
    __tablename__ = "chapter_knowledge_points"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    chapter_id = Column(String(36), ForeignKey("chapters.id", ondelete="CASCADE"))
    knowledge_point_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="CASCADE"))
    
    # 关联属性
    order_index = Column(Integer)
    is_core = Column(Boolean, default=False)
    teaching_hours = Column(Integer)
    
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    
    # 关联
    chapter = relationship("Chapter", back_populates="knowledge_points")
    knowledge_point = relationship("KnowledgePoint", back_populates="chapters")


class PromptTemplate(Base):
    """提示词模板"""
    __tablename__ = "prompt_templates"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # 基本信息
    name = Column(String(100))              # 模板名称
    category = Column(String(50))           # 分类：textbook/knowledge_point/exam_point
    description = Column(Text)              # 描述
    
    # 提示词内容
    prompt_content = Column(Text)           # 完整提示词
    output_format = Column(Text)            # 期望的输出格式说明
    
    # 使用统计
    use_count = Column(Integer, default=0)
    last_used_at = Column(String(30))
    
    # 状态
    is_default = Column(Boolean, default=False)
    status = Column(String(20), default='active')
    
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    updated_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    created_by = Column(String(36), ForeignKey("users.id"))
