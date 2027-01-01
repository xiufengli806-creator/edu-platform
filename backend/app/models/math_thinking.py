"""数学思维馆学习进度。"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint

from app.models.base import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


class MathThinkingProgress(Base):
    """每个账号一份数学思维学习状态。"""

    __tablename__ = "math_thinking_progress"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    completed_lesson_ids = Column(JSON, nullable=False, default=list)
    attempts = Column(JSON, nullable=False, default=dict)
    hint_uses = Column(JSON, nullable=False, default=dict)
    card_course_records = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )


class MathThinkingCardCourseVersion(Base):
    """8卡课程内容版本：草稿、发布与回退都保留可审计快照。"""

    __tablename__ = "math_thinking_card_course_versions"
    __table_args__ = (
        UniqueConstraint("course_id", "version", name="uq_math_thinking_card_course_version"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    course_id = Column(String(80), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="draft", index=True)
    content = Column(JSON, nullable=False, default=dict)
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    published_at = Column(DateTime, nullable=True)

