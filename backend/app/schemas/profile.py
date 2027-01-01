"""
Student, Teacher, Parent schemas
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# ============ Student Schemas ============
class StudentBase(BaseModel):
    """Base student schema"""
    grade: Optional[int] = Field(None, ge=1, le=12, description="年级")
    student_number: Optional[str] = Field(None, max_length=50, description="学号")
    school: Optional[str] = Field(None, max_length=100, description="学校")
    region_id: Optional[str] = Field(None, max_length=50, description="考区 ID")
    region_year_id: Optional[str] = Field(None, max_length=20, description="考区生效学年")


class StudentCreate(StudentBase):
    """Student creation schema"""
    user_id: str = Field(..., description="关联用户ID")


class StudentUpdate(BaseModel):
    """Student update schema"""
    grade: Optional[int] = Field(None, ge=1, le=12)
    student_number: Optional[str] = Field(None, max_length=50)
    school: Optional[str] = Field(None, max_length=100)
    region_id: Optional[str] = Field(None, max_length=50)
    region_year_id: Optional[str] = Field(None, max_length=20)


class StudentResponse(StudentBase):
    """Student response schema"""
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============ Teacher Schemas ============
class TeacherBase(BaseModel):
    """Base teacher schema"""
    employee_number: Optional[str] = Field(None, max_length=50, description="工号")
    school: Optional[str] = Field(None, max_length=100, description="学校")
    subjects: Optional[str] = Field(None, max_length=255, description="教授科目")
    bio: Optional[str] = Field(None, description="简介")


class TeacherCreate(TeacherBase):
    """Teacher creation schema"""
    user_id: str = Field(..., description="关联用户ID")


class TeacherUpdate(BaseModel):
    """Teacher update schema"""
    employee_number: Optional[str] = Field(None, max_length=50)
    school: Optional[str] = Field(None, max_length=100)
    subjects: Optional[str] = Field(None, max_length=255)
    bio: Optional[str] = None


class TeacherResponse(TeacherBase):
    """Teacher response schema"""
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============ Parent Schemas ============
class ParentBase(BaseModel):
    """Base parent schema"""
    occupation: Optional[str] = Field(None, max_length=100, description="职业")


class ParentCreate(ParentBase):
    """Parent creation schema"""
    user_id: str = Field(..., description="关联用户ID")
    student_ids: Optional[List[str]] = Field(None, description="关联学生ID列表")


class ParentUpdate(BaseModel):
    """Parent update schema"""
    occupation: Optional[str] = Field(None, max_length=100)


class ParentResponse(ParentBase):
    """Parent response schema"""
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
