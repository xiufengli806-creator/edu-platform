"""
Class model and association tables
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Integer, Text, Table
from sqlalchemy.orm import relationship

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


# Association table: class_students
class_students = Table(
    'class_students',
    Base.metadata,
    Column('class_id', String(36), ForeignKey('classes.id', ondelete='CASCADE'), primary_key=True),
    Column('student_id', String(36), ForeignKey('students.id', ondelete='CASCADE'), primary_key=True),
)

# Association table: class_teachers
class_teachers = Table(
    'class_teachers',
    Base.metadata,
    Column('class_id', String(36), ForeignKey('classes.id', ondelete='CASCADE'), primary_key=True),
    Column('teacher_id', String(36), ForeignKey('teachers.id', ondelete='CASCADE'), primary_key=True),
)

# Association table: parent_students
parent_students = Table(
    'parent_students',
    Base.metadata,
    Column('parent_id', String(36), ForeignKey('parents.id', ondelete='CASCADE'), primary_key=True),
    Column('student_id', String(36), ForeignKey('students.id', ondelete='CASCADE'), primary_key=True),
)


class Class(Base):
    """Class model"""
    __tablename__ = "classes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(100), nullable=False)  # 班级名称
    grade = Column(Integer, nullable=True)  # 年级
    description = Column(Text, nullable=True)  # 班级描述
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    students = relationship("Student", secondary=class_students, back_populates="classes")
    teachers = relationship("Teacher", secondary=class_teachers, back_populates="classes")

    def __repr__(self):
        return f"<Class {self.name}>"
