"""
Exam schemas for API validation
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from decimal import Decimal


# Exam Question schemas
class ExamQuestionBase(BaseModel):
    question_id: str
    score: Decimal = Field(default=Decimal("10.0"), ge=0, le=100)


class ExamQuestionCreate(ExamQuestionBase):
    order_num: Optional[int] = None


class ExamQuestionResponse(ExamQuestionBase):
    id: str
    exam_id: str
    order_num: int
    created_at: datetime

    class Config:
        from_attributes = True


class QuestionInExam(BaseModel):
    """Question details within an exam"""
    id: str
    subject: str
    question_type: str
    difficulty: int
    content: dict
    score: Decimal
    order_num: int


# Exam schemas
class ExamBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    subject: str = Field(..., min_length=1, max_length=50)
    grade: Optional[int] = Field(None, ge=1, le=12)
    duration: int = Field(default=60, ge=1, le=300)
    total_score: Decimal = Field(default=Decimal("100.0"))
    description: Optional[str] = None
    settings: Optional[dict] = None


class ExamCreate(ExamBase):
    questions: List[ExamQuestionCreate] = []


class ExamUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    subject: Optional[str] = None
    grade: Optional[int] = None
    duration: Optional[int] = None
    total_score: Optional[Decimal] = None
    status: Optional[str] = None
    description: Optional[str] = None
    settings: Optional[dict] = None
    questions: Optional[List[ExamQuestionCreate]] = None


class ExamResponse(ExamBase):
    id: str
    status: str
    created_by: str
    created_at: datetime
    updated_at: datetime
    question_count: int = 0

    class Config:
        from_attributes = True


class ExamDetailResponse(ExamResponse):
    """Exam with full question details"""
    questions: List[QuestionInExam] = []


class ExamListResponse(BaseModel):
    items: List[ExamResponse]
    total: int
    page: int
    page_size: int
    pages: int


# Auto-generate exam schemas
class AutoGenerateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    subject: str
    grade: Optional[int] = None
    duration: int = Field(default=60, ge=1, le=300)
    
    # Question distribution
    choice_count: int = Field(default=10, ge=0, le=50)
    choice_score: Decimal = Field(default=Decimal("2.0"))
    fill_blank_count: int = Field(default=5, ge=0, le=30)
    fill_blank_score: Decimal = Field(default=Decimal("4.0"))
    short_answer_count: int = Field(default=2, ge=0, le=10)
    short_answer_score: Decimal = Field(default=Decimal("10.0"))
    
    # Difficulty distribution (sum should be 100)
    easy_percent: int = Field(default=30, ge=0, le=100)
    medium_percent: int = Field(default=50, ge=0, le=100)
    hard_percent: int = Field(default=20, ge=0, le=100)
    
    # Knowledge points filter
    knowledge_point_ids: Optional[List[str]] = None


class AutoGenerateResponse(ExamResponse):
    """Response for auto-generated exam"""
    pass
