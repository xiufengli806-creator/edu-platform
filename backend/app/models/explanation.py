"""
Knowledge Explanation model - 知识讲解模块
支持层次化讲解内容、AI辅助生成、学习追踪
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, ForeignKey, Text, Boolean, JSON
from sqlalchemy.orm import relationship

from app.models.base import Base


class KnowledgeExplanation(Base):
    """知识讲解表
    
    一个知识点对应一个讲解（一对一关系）
    支持AI辅助生成、层次化内容展示
    """
    
    __tablename__ = "knowledge_explanations"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # 关联知识点（一对一）
    knowledge_point_id = Column(
        String(36), 
        ForeignKey("knowledge_points.id", ondelete="CASCADE"), 
        nullable=False, 
        unique=True,  # 确保一对一关系
        index=True
    )
    
    # 内容字段
    title = Column(String(200), nullable=True)  # 讲解标题（默认用知识点名称）
    summary = Column(Text, nullable=True)  # 概要说明（100字内，用于卡片展示）
    content = Column(Text, nullable=True)  # 详细讲解内容（富文本/Markdown）
    
    # 结构化内容
    examples = Column(JSON, nullable=True)  # 例句/示例 [{text, image, note, type}]
    key_points = Column(JSON, nullable=True)  # 要点总结 [{title, content, importance}]
    sections = Column(JSON, nullable=True)  # 分段内容 [{title, content, type}]
    # type: text/image/formula/table/tips
    
    # 扩展内容字段
    common_mistakes = Column(JSON, nullable=True)  # 常见错误 [{mistake, correction, explanation}]
    exam_analysis = Column(JSON, nullable=True)  # 考点分析 [{name, description, frequency, question_types, tips}]
    teaching_tips = Column(JSON, nullable=True)  # 教学建议 [{scenario, suggestion}]
    prerequisites = Column(JSON, nullable=True)  # 前置知识 [{name, description, level}]
    extensions = Column(JSON, nullable=True)  # 拓展内容 [{title, content, type}]
    
    # 难度与学习
    difficulty_level = Column(String(20), default="基础")  # 难度级别：基础/进阶/拓展
    learning_objectives = Column(JSON, nullable=True)  # 学习目标 [{objective, bloom_level}]
    
    # 统计字段
    estimated_time = Column(Integer, default=5)  # 预计学习时长（分钟）
    view_count = Column(Integer, default=0)  # 浏览次数
    question_count = Column(Integer, default=0)  # 关联试题数（统计字段）
    
    # 元数据
    ai_generated = Column(Boolean, default=False)  # 是否AI生成
    created_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    updated_at = Column(String(30), default=lambda: datetime.utcnow().isoformat(), onupdate=lambda: datetime.utcnow().isoformat())
    
    # Relationships
    knowledge_point = relationship("KnowledgePoint", back_populates="explanation")
    creator = relationship("User", backref="created_explanations")
    learning_records = relationship("ExplanationLearningRecord", back_populates="explanation", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<KnowledgeExplanation kp_id={self.knowledge_point_id}>"
    
    @property
    def display_title(self):
        """显示标题：优先使用自定义标题，否则使用知识点名称"""
        if self.title:
            return self.title
        if self.knowledge_point:
            return self.knowledge_point.name
        return "未知知识点"


class ExplanationLearningRecord(Base):
    """讲解学习记录表
    
    记录用户的学习进度和时长
    进度按滚动位置百分比计算，>=90%自动标记完成
    """
    
    __tablename__ = "explanation_learning_records"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # 关联
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    explanation_id = Column(String(36), ForeignKey("knowledge_explanations.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # 学习进度
    progress = Column(Integer, default=0)  # 完成度 0-100（按滚动位置计算）
    time_spent = Column(Integer, default=0)  # 累计学习时长（秒）
    last_position = Column(Integer, default=0)  # 最后阅读位置（字符偏移）
    
    # 学习状态
    status = Column(String(20), default="not_started")  # not_started/learning/completed
    completed_at = Column(String(30), nullable=True)  # 完成时间
    
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    updated_at = Column(String(30), default=lambda: datetime.utcnow().isoformat(), onupdate=lambda: datetime.utcnow().isoformat())
    
    # Relationships
    user = relationship("User", back_populates="explanation_learning_records")
    explanation = relationship("KnowledgeExplanation", back_populates="learning_records")
    
    def __repr__(self):
        return f"<ExplanationLearningRecord user={self.user_id} explanation={self.explanation_id} progress={self.progress}%>"
    
    def update_progress(self, new_progress: int, time_increment: int = 0):
        """更新学习进度
        
        Args:
            new_progress: 新的进度值 (0-100)
            time_increment: 学习时长增量（秒）
        
        进度只升不降：作答提交等事件会把进度顶到已完成，
        随后到达的滚动位置上报不应把它再拽回去（否则状态与进度自相矛盾）。
        """
        self.progress = max(self.progress or 0, min(100, max(0, new_progress)))
        self.time_spent += time_increment
        
        # 更新状态
        if self.progress >= 90 and self.status != "completed":
            self.status = "completed"
            self.completed_at = datetime.utcnow().isoformat()
        elif self.progress > 0 and self.status == "not_started":
            self.status = "learning"
