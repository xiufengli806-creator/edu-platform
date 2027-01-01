"""
随手练（Phase 3A）数据模型
轻量练习会话：谁、何时、练了哪些题、复盘是否完成
参考 StoryQuizRecord 的轻量模式：题目本体在题库，会话只存引用与逐题结果
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class PracticeSession(Base):
    """随手练会话

    status 流转: in_progress(答题中) -> submitted(已提交待复盘) -> reviewed(复盘完成)
    details 逐题结构: [{
        question_id, student_answer, correct_answer, is_correct(0/1),
        confidence(sure/unsure/unknown|null), signal(normal/lucky_guess/confident_wrong),
        diagnosis(JSON|null)  # 按需AI错因诊断缓存
    }]
    """
    __tablename__ = "practice_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    subject = Column(String(20), default="EN")  # 本期固定英语
    knowledge_point_ids = Column(JSON, nullable=False)  # 本次练习针对的知识点ID列表
    question_ids = Column(JSON, nullable=False)  # 本次练习的题目ID列表（有序）
    status = Column(String(20), default="in_progress")  # in_progress/submitted/reviewed
    total_count = Column(Integer, default=0)  # 题目总数
    correct_count = Column(Integer, default=0)  # 答对数
    details = Column(JSON, nullable=True)  # 逐题作答明细（提交后写入）
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    submitted_at = Column(DateTime, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<PracticeSession {self.id} student={self.student_id} status={self.status}>"
