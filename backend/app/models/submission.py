"""
Submission model for student assignment submissions
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, Numeric, Enum, Float
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base
import enum


class SubmissionStatus(str, enum.Enum):
    DRAFT = "draft"          # 草稿（保存未提交）
    SUBMITTED = "submitted"  # 已提交
    GRADED = "graded"        # 已批改


class Submission(Base):
    """Student submission for an assignment"""
    __tablename__ = "submissions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    assignment_id = Column(String(36), ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # 状态和得分
    status = Column(String(20), default=SubmissionStatus.DRAFT.value)
    total_score = Column(Numeric(5, 1), default=0.0)  # 总得分
    attempt = Column(Integer, default=1)  # 第几次尝试
    
    # 答案和批改结果
    answers = Column(JSON, nullable=True)  # 学生答案，格式: [{"question_id": "xxx", "answer": "xxx"}, ...]
    grading_result = Column(JSON, nullable=True)  # 批改结果，格式: [{"question_id": "xxx", "score": 2, "correct": true, "feedback": "..."}, ...]
    
    # 时间记录
    started_at = Column(DateTime, default=datetime.utcnow)  # 开始答题时间
    submitted_at = Column(DateTime, nullable=True)  # 提交时间
    graded_at = Column(DateTime, nullable=True)  # 批改时间
    
    # 其他信息
    time_spent = Column(Integer, default=0)  # 答题耗时（秒）
    teacher_comment = Column(Text, nullable=True)  # 教师评语
    
    # 拍照批改相关
    photo_urls = Column(JSON, nullable=True)           # 上传照片URL列表
    ocr_result = Column(JSON, nullable=True)            # OCR原始识别结果
    ocr_confidence = Column(Float, nullable=True)       # 整体识别置信度 0.0-1.0
    is_photo_submission = Column(Integer, default=0)    # 是否拍照提交 0=否 1=是
    confirmed_answers = Column(JSON, nullable=True)     # 学生确认后的答案（可能修改OCR结果）
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    assignment = relationship("Assignment", backref="submissions")
    student = relationship("Student", backref="submissions")

    def __repr__(self):
        return f"<Submission {self.id}: assignment={self.assignment_id} student={self.student_id}>"

    @property
    def is_submitted(self) -> bool:
        return self.status in [SubmissionStatus.SUBMITTED.value, SubmissionStatus.GRADED.value]

    @property
    def is_graded(self) -> bool:
        return self.status == SubmissionStatus.GRADED.value


class AnswerItem(Base):
    """Individual answer item for each question (for detailed tracking)"""
    __tablename__ = "answer_items"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    submission_id = Column(String(36), ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    exam_question_id = Column(String(36), ForeignKey("exam_questions.id", ondelete="CASCADE"), nullable=True)
    
    # 答案和得分
    student_answer = Column(JSON, nullable=True)  # 学生答案
    correct_answer = Column(JSON, nullable=True)  # 正确答案（快照）
    max_score = Column(Numeric(5, 1), default=0.0)  # 该题满分
    score = Column(Numeric(5, 1), default=0.0)  # 得分
    is_correct = Column(Integer, default=0)  # 是否正确 0=错误, 1=正确, 2=部分正确
    
    # 自动批改信息
    auto_graded = Column(Integer, default=0)  # 是否自动批改 0=否, 1=是
    feedback = Column(Text, nullable=True)  # 反馈信息
    
    # 自信度标记（学生作答时的自我认知）
    confidence = Column(String(10), nullable=True)  # sure=确认会, unsure=模棱两可, unknown=不会; null=未标记(视为sure)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    submission = relationship("Submission", backref="answer_items")
    question = relationship("Question", backref="answer_items")

    def __repr__(self):
        return f"<AnswerItem submission={self.submission_id} question={self.question_id}>"
