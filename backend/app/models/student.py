"""
Student model
"""
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Integer, Text
from sqlalchemy.orm import relationship

from app.models.base import Base


class Student(Base):
    """Student profile model"""
    __tablename__ = "students"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey("users.id"), unique=True, nullable=False)
    grade = Column(Integer, nullable=True)  # 年级 (1-12)
    student_number = Column(String(50), nullable=True)  # 学号
    school = Column(String(100), nullable=True)  # 学校
    # 考区绑定（学习发展框架 §7）：默认辽源主路径
    region_id = Column(String(50), nullable=True, index=True)  # e.g. cn-jl-liaoyuan
    region_year_id = Column(String(20), nullable=True)  # e.g. 2025-2026
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="student_profile")
    classes = relationship("Class", secondary="class_students", back_populates="students")
    parents = relationship("Parent", secondary="parent_students", back_populates="students")
    # mistakes = relationship("Mistake", back_populates="student", cascade="all, delete-orphan")
    # submissions = relationship("Submission", back_populates="student", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Student {self.user_id}>"
