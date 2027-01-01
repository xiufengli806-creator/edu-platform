"""
Answer Sheet models for demo answer recognition and scoring
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, Numeric, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


class AnswerSheetStatus(str):
    """Answer sheet status"""
    PENDING = "pending"          # 待处理
    PROCESSING = "processing"    # OCR识别中
    COMPLETED = "completed"      # 已完成
    FAILED = "failed"            # 失败


class AnswerSheet(Base):
    """答题卡模型 - 用于拍照上传答题判分Demo"""
    __tablename__ = "answer_sheets"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # 关联信息
    exam_id = Column(String(36), ForeignKey("exams.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # 图片信息
    image_url = Column(Text, nullable=False)  # 上传的答题卡图片URL
    image_path = Column(String(500), nullable=True)  # 本地存储路径
    
    # OCR配置
    ocr_provider = Column(String(50), default="aliyun")  # OCR服务商: aliyun/baidu/tencent/hehe
    
    # OCR结果
    ocr_raw_result = Column(JSON, nullable=True)  # OCR原始返回结果
    ocr_confidence = Column(Numeric(3, 2), nullable=True)  # OCR整体置信度 0.00-1.00
    
    # 解析后的答案
    parsed_answers = Column(JSON, nullable=True)  # 解析后的答案数据
    
    # 得分信息
    total_score = Column(Numeric(5, 1), default=0)  # 总得分
    total_questions = Column(Integer, default=0)  # 总题数
    correct_count = Column(Integer, default=0)  # 正确题数
    wrong_count = Column(Integer, default=0)  # 错误题数
    
    # 状态
    status = Column(String(20), default=AnswerSheetStatus.PENDING, index=True)
    error_message = Column(Text, nullable=True)  # 错误信息
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    processed_at = Column(DateTime, nullable=True)  # 处理完成时间
    
    # Relationships
    exam = relationship("Exam", backref="answer_sheets")
    student = relationship("User", backref="answer_sheets")
    answer_items = relationship("AnswerSheetItem", back_populates="answer_sheet", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<AnswerSheet {self.id}: exam={self.exam_id} status={self.status}>"


class AnswerSheetItem(Base):
    """答题项模型 - 每道题的答题情况"""
    __tablename__ = "answer_sheet_items"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    
    # 关联答题卡
    answer_sheet_id = Column(String(36), ForeignKey("answer_sheets.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # 题目信息
    question_number = Column(Integer, nullable=False)  # 题号
    exam_question_id = Column(String(36), ForeignKey("exam_questions.id", ondelete="SET NULL"), nullable=True)
    
    # 答案信息
    student_answer = Column(String(100), nullable=True)  # 学生答案（选择题：A/B/C/D）
    correct_answer = Column(String(100), nullable=True)  # 标准答案
    
    # OCR识别信息
    ocr_text = Column(Text, nullable=True)  # OCR识别的原始文本
    ocr_confidence = Column(Numeric(3, 2), nullable=True)  # 该题识别置信度
    
    # 判分结果
    is_correct = Column(Boolean, default=False)  # 是否正确
    score = Column(Numeric(5, 1), default=0)  # 该题得分
    max_score = Column(Numeric(5, 1), default=0)  # 该题满分
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    answer_sheet = relationship("AnswerSheet", back_populates="answer_items")
    exam_question = relationship("ExamQuestion", backref="answer_sheet_items")
    
    def __repr__(self):
        return f"<AnswerItem {self.question_number}: student={self.student_answer} correct={self.correct_answer}>"
