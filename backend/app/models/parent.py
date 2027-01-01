"""
Parent model
"""
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship

from app.models.base import Base


class Parent(Base):
    """Parent profile model"""
    __tablename__ = "parents"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey("users.id"), unique=True, nullable=False)
    occupation = Column(String(100), nullable=True)  # 职业
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="parent_profile")
    students = relationship("Student", secondary="parent_students", back_populates="parents")

    def __repr__(self):
        return f"<Parent {self.user_id}>"
