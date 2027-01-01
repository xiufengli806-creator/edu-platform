"""
Teacher model
"""
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship

from app.models.base import Base


class Teacher(Base):
    """Teacher profile model"""
    __tablename__ = "teachers"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey("users.id"), unique=True, nullable=False)
    employee_number = Column(String(50), nullable=True)  # 工号
    school = Column(String(100), nullable=True)  # 学校
    subjects = Column(String(255), nullable=True)  # 教授科目 (JSON array)
    bio = Column(Text, nullable=True)  # 简介
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="teacher_profile")
    classes = relationship("Class", secondary="class_teachers", back_populates="teachers")

    def __repr__(self):
        return f"<Teacher {self.user_id}>"
