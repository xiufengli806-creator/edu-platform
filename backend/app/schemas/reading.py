"""
阅读闯关模块 Schemas
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class TocItem(BaseModel):
    title: str
    level: int = 2
    anchor: str


class ReadingBookListItem(BaseModel):
    id: str
    title: str
    category: str
    subject: str
    book_format: str = "md"  # md/epub/txt/pdf
    word_count: int
    toc: Optional[List[TocItem]] = None
    # 最近一次闯关的掌握度（正确率百分比 0~100，无记录为 None）
    mastery: Optional[int] = None
    quiz_count: int = 0  # 已完成闯关次数
    question_count: int = 0  # 已生成题目数
    created_at: str


class ReadingBookDetail(BaseModel):
    id: str
    title: str
    category: str
    subject: str
    book_format: str = "md"  # md/epub/txt/pdf
    word_count: int
    content_md: Optional[str] = None  # md/txt 格式才有原文
    toc: Optional[List[TocItem]] = None
    mastery: Optional[int] = None
    created_at: str


class ReadingQuizCreateRequest(BaseModel):
    question_count: int = Field(8, ge=3, le=10, description="题目数量")
    section_title: Optional[str] = Field(None, description="指定章节出题（不填则全书）")


class ReadingQuestionPayload(BaseModel):
    id: str
    question_type: str
    content: Dict[str, Any]
    section_title: Optional[str] = None


class ReadingQuizCreateResponse(BaseModel):
    session_id: str
    book_id: str
    book_title: str
    questions: List[ReadingQuestionPayload]


class SubmitAnswerItem(BaseModel):
    question_id: str
    answer: str


class ReadingQuizSubmitRequest(BaseModel):
    answers: List[SubmitAnswerItem]


class ReadingQuizSubmitResponse(BaseModel):
    session_id: str
    total_count: int
    correct_count: int
    mastery: int  # 总正确率百分比
    mastery_level: str  # 入门/熟练/精通
    details: List[Dict[str, Any]]
    section_stats: Dict[str, Dict[str, Any]]


class ReadingBookStatsResponse(BaseModel):
    book_id: str
    mastery: Optional[int] = None
    mastery_level: Optional[str] = None
    quiz_count: int = 0
    section_stats: Dict[str, Dict[str, Any]] = {}
