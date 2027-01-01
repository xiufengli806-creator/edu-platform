"""
Mistake record schemas
"""
from typing import Optional, List, Any, Dict
from datetime import datetime
from pydantic import BaseModel


class MistakeResponse(BaseModel):
    """Mistake record response"""
    id: str
    question_id: str
    question_type: Optional[str] = None
    question_content: Optional[Dict[str, Any]] = None
    wrong_answer: Optional[str] = None
    correct_answer: Optional[str] = None
    confidence: Optional[str] = None  # 作答时自信度: sure/unsure/unknown
    entry_reason: Optional[str] = "wrong"  # 入本原因: wrong=答错, lucky_guess=蒙对
    mastery_level: int
    review_count: int
    correct_count: int
    first_wrong_at: Optional[datetime] = None
    last_review_at: Optional[datetime] = None
    notes: Optional[str] = None
    is_mastered: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class MistakeListResponse(BaseModel):
    """List of mistake records"""
    items: List[MistakeResponse]
    total: int
    page: int
    page_size: int
    pages: int


class MistakeStatistics(BaseModel):
    """Mistake statistics response"""
    total: int
    mastered: int
    not_mastered: int
    by_mastery: Dict[str, int]
    by_subject: Dict[str, int]


class MistakeUpdate(BaseModel):
    """Schema for updating a mistake record"""
    notes: Optional[str] = None


class ReviewSubmit(BaseModel):
    """Schema for submitting a review"""
    is_correct: bool
