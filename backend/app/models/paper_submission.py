"""
PaperSubmission model - 学生上传的试卷（用于OCR识别+题库入库）
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship

from app.models.base import Base


class PaperSubmission(Base):
    """学生上传的试卷（用于OCR识别+题库入库）"""
    __tablename__ = "paper_submissions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String(36), ForeignKey("students.id"), nullable=False, index=True)

    # 试卷基本信息
    photo_urls = Column(JSON, nullable=True)          # 照片URL列表
    subject = Column(String(20), nullable=True)       # 学科（MA/ZH/EN）
    grade = Column(Integer, nullable=True)            # 年级
    title = Column(String(200), nullable=True)        # 试卷标题

    # OCR 结果
    ocr_text = Column(Text, nullable=True)            # OCR 全文文本
    ocr_structured = Column(JSON, nullable=True)      # 阿里云结构化切题结果

    # 大模型生成的题目列表（待老师校对）
    ai_questions = Column(JSON, nullable=True)        # [{question_text, options, ai_answer, ai_analysis, question_type, ...}]
    ai_review_status = Column(String(20), default="pending")  # pending/processing/reviewed/completed

    # 老师校对结果
    reviewed_questions = Column(JSON, nullable=True)  # 老师校对后的题目列表
    import_status = Column(String(20), default="pending")  # pending/importing/completed

    # 关联
    reviewed_by_teacher = Column(String(36), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    reviewed_at = Column(DateTime, nullable=True)

    # Relationships
    student = relationship("Student", backref="paper_submissions")
    reviewer = relationship("User", foreign_keys=[reviewed_by_teacher])

    def __repr__(self):
        return f"<PaperSubmission {self.id}: {self.title or 'untitled'}>"
