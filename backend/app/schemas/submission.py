"""
Submission schemas for API validation
"""
from typing import Optional, List, Any, Dict
from datetime import datetime
from pydantic import BaseModel, Field


class AnswerSubmit(BaseModel):
    """Single answer submission"""
    question_id: str
    answer: Any  # Can be string, list, or dict depending on question type
    confidence: Optional[str] = None  # 自信度标记: sure=确认会, unsure=模棱两可, unknown=不会; None=未标记


class SubmissionCreate(BaseModel):
    """Schema for creating a submission"""
    assignment_id: str
    answers: List[AnswerSubmit] = []


class SubmissionUpdate(BaseModel):
    """Schema for updating a submission"""
    answers: List[AnswerSubmit] = []


class SubmissionSubmit(BaseModel):
    """Schema for submitting a submission"""
    answers: List[AnswerSubmit]


class GradingResultItem(BaseModel):
    """Single question grading result"""
    question_id: str
    score: float
    max_score: float
    is_correct: int  # 0=wrong, 1=correct, 2=partial
    feedback: Optional[str] = None
    confidence: Optional[str] = None  # 作答时的自信度标记


class SubmissionResponse(BaseModel):
    """Submission response schema"""
    id: str
    assignment_id: str
    student_id: str
    status: str
    total_score: float
    attempt: int
    answers: Optional[List[Dict[str, Any]]] = None
    grading_result: Optional[List[Dict[str, Any]]] = None
    started_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    graded_at: Optional[datetime] = None
    time_spent: int
    teacher_comment: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class SubmissionDetailResponse(BaseModel):
    """Detailed submission response with exam and student info"""
    id: str
    assignment_id: str
    assignment_title: str
    student_id: str
    student_name: str
    status: str
    total_score: float
    max_score: float
    attempt: int
    answers: Optional[List[Dict[str, Any]]] = None
    grading_result: Optional[List[Dict[str, Any]]] = None
    started_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    graded_at: Optional[datetime] = None
    time_spent: int
    teacher_comment: Optional[str] = None
    
    # Exam info
    exam_title: str
    exam_subject: Optional[str] = None
    exam_duration: Optional[int] = None
    
    # Questions with answers
    questions: List[Dict[str, Any]] = []
    
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class SubmissionListResponse(BaseModel):
    """List of submissions response"""
    items: List[SubmissionResponse]
    total: int
    page: int
    page_size: int
    pages: int


class StudentSubmissionSummary(BaseModel):
    """Summary of student's submission for an assignment"""
    assignment_id: str
    assignment_title: str
    status: str  # not_started, in_progress, submitted, graded
    submission_id: Optional[str] = None
    score: Optional[float] = None
    max_score: Optional[float] = None
    submitted_at: Optional[datetime] = None
    due_time: Optional[datetime] = None
    is_late: bool = False


class AnswerItemResponse(BaseModel):
    """Answer item response"""
    id: str
    question_id: str
    student_answer: Any
    correct_answer: Any
    max_score: float
    score: float
    is_correct: int
    auto_graded: int
    feedback: Optional[str] = None
    confidence: Optional[str] = None  # 作答时的自信度标记
    
    class Config:
        from_attributes = True
