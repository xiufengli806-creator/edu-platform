"""
Class schemas
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class ClassBase(BaseModel):
    """Base class schema"""
    name: str = Field(..., min_length=1, max_length=100, description="班级名称")
    grade: Optional[int] = Field(None, ge=1, le=12, description="年级")
    description: Optional[str] = Field(None, description="班级描述")


class ClassCreate(ClassBase):
    """Class creation schema"""
    pass


class ClassUpdate(BaseModel):
    """Class update schema"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    grade: Optional[int] = Field(None, ge=1, le=12)
    description: Optional[str] = None


class ClassResponse(ClassBase):
    """Class response schema"""
    id: str
    created_at: datetime
    updated_at: datetime
    student_count: int = 0
    teacher_count: int = 0

    class Config:
        from_attributes = True


class ClassDetail(ClassResponse):
    """Class detail with students and teachers"""
    students: List["StudentBrief"] = []
    teachers: List["TeacherBrief"] = []


class StudentBrief(BaseModel):
    """Brief student info"""
    id: str
    user_id: str
    username: str
    real_name: Optional[str] = None
    grade: Optional[int] = None
    student_number: Optional[str] = None


class TeacherBrief(BaseModel):
    """Brief teacher info"""
    id: str
    user_id: str
    username: str
    real_name: Optional[str] = None
    subjects: Optional[str] = None


class ClassAddStudents(BaseModel):
    """Add students to class"""
    student_ids: List[str] = Field(..., min_length=1)


class ClassAddTeachers(BaseModel):
    """Add teachers to class"""
    teacher_ids: List[str] = Field(..., min_length=1)


# Update forward references
ClassDetail.model_rebuild()
