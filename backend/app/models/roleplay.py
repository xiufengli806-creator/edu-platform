"""
课文角色扮演（Phase 3D）数据模型
学生 × 课文 × 角色 的角色扮演记录：逐句评测结果、录音文件引用
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class RoleplayRecord(Base):
    """角色扮演会话记录

    sentence_results JSON 格式：
    [
        {
            "line_index": 0,
            "role": "tom",
            "en": "Hi Amy! This is my sister.",
            "asr_text": "hi amy this is my sister",
            "word_results": [
                {"word": "hi", "status": "correct"},
                {"word": "sister", "status": "wrong", "recognized_as": "six"}
            ],
            "score": 0.67,
            "recording_file": "roleplay/uuid/line_0.wav",
            "attempts": 1
        }
    ]
    """
    __tablename__ = "roleplay_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    knowledge_point_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False, index=True)

    role_id = Column(String(50), nullable=False)  # 学生扮演的角色 ID
    difficulty = Column(String(20), default="read")  # read / hint / blind

    sentence_results = Column(JSON, default=list)  # 逐句评测结果
    recordings_dir = Column(String(200), nullable=True)  # 录音文件目录（相对 uploads/）
    total_score = Column(Float, nullable=True)  # 总得分（0-1）
    wrong_words = Column(JSON, default=list)  # 错词汇总（流回词卡）

    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<RoleplayRecord {self.knowledge_point_id} student={self.student_id} score={self.total_score}>"
