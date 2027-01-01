"""
英语听力（Listening）练习数据模型
学生选点（题型/能力）→ 抽题组卷（按 group_id 整组、共享音频）→ 作答提交 → 判分统计
"""
import uuid
from datetime import datetime

from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Float
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class ListeningSession(Base):
    """听力练习会话

    status: in_progress -> submitted

    items 结构（按音频分组，组内可含多题）: [{
        "group_index": 0,
        "group_id": "listen_g001" | None,   # 单题组为 None
        "audio_text": "...",                 # 听力原文（提交后回显）
        "audio_plays": 2,
        "questions": [{
            "q_index": 0,
            "question_id": "...",
            "question_type": "choice|judgment|fill_blank",
            "text": "题干",
            "options": {"A": "...", ...},    # 仅 choice
            "images": [],
            "sub_type": "listen_dialogue",
            "kp_code": "LST-QT-dialogue",
            # 提交后回填：student_answer / is_correct / correct / explanation / audio_text
        }]
    }]
    """
    __tablename__ = "listening_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    level = Column(String(20), nullable=True)          # 预留：PU 级别（当前树不分级别）
    kp_ids = Column(JSON, nullable=False)              # 本次选中的听力知识点 id 列表
    total_count = Column(Integer, default=0)           # 题目总数
    correct_count = Column(Integer, default=0)
    accuracy = Column(Float, default=0.0)
    duration_seconds = Column(Integer, default=0)
    status = Column(String(20), default="in_progress")  # in_progress / submitted
    items = Column(JSON, nullable=True)                 # 逐题/逐组明细
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    submitted_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<ListeningSession {self.id} status={self.status} total={self.total_count}>"
