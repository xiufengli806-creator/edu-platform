"""
Assignment schemas for API validation
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from decimal import Decimal


# Assignment schemas
class AssignmentBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    exam_id: str
    class_id: str
    publish_time: Optional[datetime] = None
    due_time: Optional[datetime] = None
    passing_score: Optional[Decimal] = Field(default=Decimal("60.0"), ge=0, le=100)
    allow_late_submission: Optional[int] = Field(default=0, ge=0, le=1)
    max_attempts: Optional[int] = Field(default=1, ge=1, le=10)
    settings: Optional[dict] = None


class AssignmentCreate(AssignmentBase):
    pass


class AssignmentUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    publish_time: Optional[datetime] = None
    due_time: Optional[datetime] = None
    passing_score: Optional[Decimal] = Field(None, ge=0, le=100)
    allow_late_submission: Optional[int] = Field(None, ge=0, le=1)
    max_attempts: Optional[int] = Field(None, ge=1, le=10)
    settings: Optional[dict] = None


class AssignmentResponse(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    exam_id: str
    class_id: str
    created_by: str
    publish_time: Optional[datetime] = None
    due_time: Optional[datetime] = None
    status: str
    total_score: Decimal
    passing_score: Decimal
    allow_late_submission: int
    max_attempts: int
    student_count: int
    submitted_count: int
    graded_count: int
    created_at: datetime
    updated_at: datetime
    
    # Related data
    exam_title: Optional[str] = None
    class_name: Optional[str] = None

    class Config:
        from_attributes = True


class AssignmentDetailResponse(AssignmentResponse):
    """Assignment with full details including exam questions"""
    exam: Optional[dict] = None
    class_info: Optional[dict] = None


class AssignmentListResponse(BaseModel):
    items: List[AssignmentResponse]
    total: int
    page: int
    page_size: int
    pages: int


# Statistics schemas
class AssignmentStatistics(BaseModel):
    assignment_id: str
    title: str
    total_students: int
    submitted_count: int
    graded_count: int
    not_submitted_count: int
    submission_rate: float
    status: str


class StudentSubmissionStatus(BaseModel):
    id: str
    name: str
    student_number: str
    status: str  # not_submitted, submitted, graded
    score: Optional[Decimal] = None
    submitted_at: Optional[datetime] = None


class StudentListResponse(BaseModel):
    items: List[StudentSubmissionStatus]
    total: int
