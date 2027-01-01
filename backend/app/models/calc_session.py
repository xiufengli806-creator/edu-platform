"""
口算天天练数据模型
轻量会话：记录每日口算练习的题目、作答结果、用时
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Float
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class CalcSession(Base):
    """口算练习会话

    status 流转: in_progress(答题中) -> completed(已完成)
    questions: 生成的口算题目列表 [{expression, answer, student_answer, is_correct, time_seconds}]
    """
    __tablename__ = "calc_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    grade = Column(Integer, nullable=False)  # 年级 1-6
    question_count = Column(Integer, default=20)  # 题目数量
    total_time_seconds = Column(Float, nullable=True)  # 总用时（秒）
    correct_count = Column(Integer, default=0)  # 答对数
    accuracy = Column(Float, default=0.0)  # 正确率 0-100
    status = Column(String(20), default="in_progress")  # in_progress/completed
    questions = Column(JSON, nullable=True)  # 题目详情
    date_str = Column(String(10), nullable=True, index=True)  # 练习日期 YYYY-MM-DD
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<CalcSession {self.id} student={self.student_id} grade={self.grade} accuracy={self.accuracy}>"
