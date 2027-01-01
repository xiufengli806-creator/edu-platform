"""
Answer Sheet Schemas for Demo API
"""
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from pydantic import BaseModel, Field
from decimal import Decimal


# ============ Answer Sheet Schemas ============

class AnswerSheetCreate(BaseModel):
    """创建答题卡"""
    exam_id: str = Field(..., description="试卷ID")
    student_id: Optional[str] = Field(None, description="学生ID（可选）")
    ocr_provider: str = Field("aliyun", description="OCR服务商")


class AnswerSheetResponse(BaseModel):
    """答题卡响应"""
    id: str
    exam_id: str
    student_id: Optional[str] = None
    image_url: str
    ocr_provider: str
    ocr_confidence: Optional[float] = None
    total_score: Decimal = Decimal("0")
    total_questions: int = 0
    correct_count: int = 0
    wrong_count: int = 0
    status: str
    error_message: Optional[str] = None
    created_at: str
    processed_at: Optional[str] = None
    
    model_config = {"from_attributes": True}


class AnswerSheetListResponse(BaseModel):
    """答题卡列表响应"""
    items: List[AnswerSheetResponse]
    total: int
    page: int
    page_size: int
    pages: int


# ============ Answer Item Schemas ============

class AnswerItemResponse(BaseModel):
    """答题项响应"""
    id: str
    question_number: int
    student_answer: str
    correct_answer: str
    is_correct: bool
    score: Decimal
    max_score: Decimal
    ocr_confidence: Optional[float] = None
    
    model_config = {"from_attributes": True}


# ============ OCR Result Schemas ============

class OCRAnswerItemResponse(BaseModel):
    """OCR识别的答案项"""
    question_number: int
    answer: str
    confidence: float
    raw_text: str


class OCRResultResponse(BaseModel):
    """OCR识别结果响应"""
    success: bool
    answers: List[OCRAnswerItemResponse]
    overall_confidence: float
    error_message: Optional[str] = None


# ============ Scoring Result Schemas ============

class ScoringResultResponse(BaseModel):
    """得分结果响应"""
    answer_sheet_id: str
    total_score: Decimal
    total_questions: int
    correct_count: int
    wrong_count: int
    accuracy: float = Field(..., description="正确率")
    items: List[AnswerItemResponse]


# ============ Exam Info Schemas ============

class ExamInfoResponse(BaseModel):
    """试卷信息响应（用于选择）"""
    id: str
    title: str
    subject: str
    grade: Optional[int] = None
    total_score: Decimal
    question_count: int
    
    model_config = {"from_attributes": True}


class ExamListResponse(BaseModel):
    """试卷列表响应"""
    items: List[ExamInfoResponse]
    total: int


# ============ OCR Provider Schemas ============

class OCRProviderResponse(BaseModel):
    """OCR服务商响应"""
    provider: str
    name: str
    available: bool
    description: str


class OCRProviderListResponse(BaseModel):
    """OCR服务商列表响应"""
    providers: List[OCRProviderResponse]
