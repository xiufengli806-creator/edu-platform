"""
英语听写（Dictation）数据模型
学生听写会话：选知识点 → 逐词/句听写 → 提交判分 → 结果统计
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Float
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class DictationSession(Base):
    """听写会话

    mode: word=单词听写 / sentence=句子听写
    status: in_progress -> submitted

    items 结构（单词模式）: [{
        knowledge_point_id, item_index,
        word, phonetic, meaning,
        student_answer, is_correct(0/1),
        attempts, hint_used(0/1)
    }]

    items 结构（句子模式）: [{
        knowledge_point_id, item_index,
        text, meaning, words: [{word, phonetic, pos, meaning_cn, role}],
        student_answer, is_correct(0/1),
        word_results: [{word, student_answer, is_correct}],
        attempts, hint_used(0/1)
    }]
    """
    __tablename__ = "dictation_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    mode = Column(String(20), nullable=False, default="word")  # word / sentence
    knowledge_point_ids = Column(JSON, nullable=False)  # 本次听写的知识点ID列表
    total_count = Column(Integer, default=0)
    correct_count = Column(Integer, default=0)
    accuracy = Column(Float, default=0.0)
    duration_seconds = Column(Integer, default=0)  # 听写用时（秒）
    status = Column(String(20), default="in_progress")  # in_progress / submitted
    items = Column(JSON, nullable=True)  # 逐题作答明细
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    submitted_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<DictationSession {self.id} mode={self.mode} status={self.status}>"
