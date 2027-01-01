"""
Assignment models for homework management
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, Numeric, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base
import enum


class AssignmentStatus(str, enum.Enum):
    DRAFT = "draft"          # 草稿
    PUBLISHED = "published"  # 已发布
    CLOSED = "closed"        # 已结束


class Assignment(Base):
    """Assignment/Homework model"""
    __tablename__ = "assignments"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    exam_id = Column(String(36), ForeignKey("exams.id"), nullable=False)
    class_id = Column(String(36), ForeignKey("classes.id"), nullable=False)
    created_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    
    # 时间设置
    publish_time = Column(DateTime, nullable=True)   # 发布时间
    due_time = Column(DateTime, nullable=True)       # 截止时间
    
    # 状态和设置
    status = Column(String(20), default=AssignmentStatus.DRAFT.value)
    total_score = Column(Numeric(5, 1), default=100.0)
    passing_score = Column(Numeric(5, 1), default=60.0)
    allow_late_submission = Column(Integer, default=0)  # 是否允许迟交 0=否, 1=是
    max_attempts = Column(Integer, default=1)  # 最大尝试次数
    settings = Column(JSON, nullable=True)  # 其他设置
    
    # 统计字段
    student_count = Column(Integer, default=0)  # 班级学生总数
    submitted_count = Column(Integer, default=0)  # 已提交人数
    graded_count = Column(Integer, default=0)  # 已批改人数
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    exam = relationship("Exam", backref="assignments")
    class_ = relationship("Class", backref="assignments")
    creator = relationship("User", backref="assignments")
    # submissions relationship will be added in Phase 6
    # submissions = relationship("Submission", back_populates="assignment", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Assignment {self.title}>"

    @property
    def is_published(self) -> bool:
        return self.status == AssignmentStatus.PUBLISHED.value

    @property
    def is_closed(self) -> bool:
        return self.status == AssignmentStatus.CLOSED.value

    @property
    def is_overdue(self) -> bool:
        if self.due_time:
            return datetime.utcnow() > self.due_time
        return False


class AssignmentSheet(Base):
    """作业单打印模板（用于拍照批改场景）"""
    __tablename__ = "assignment_sheets"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    assignment_id = Column(String(36), ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False, index=True)
    qr_data = Column(String(500), nullable=True)       # 二维码编码内容（含 assignment_id）
    pdf_path = Column(String(500), nullable=True)      # 生成的 PDF 文件路径
    layout = Column(JSON, nullable=True)               # 题目布局信息（题号、区域坐标）
    page_count = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    assignment = relationship("Assignment", backref="sheets")

    def __repr__(self):
        return f"<AssignmentSheet {self.id} assignment={self.assignment_id}>"
