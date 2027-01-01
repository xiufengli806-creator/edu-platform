"""
Learning closed-loop models (学习发展框架 §8)

Checkpoint = 可验证卡点；LearningLoop = 一次「定卡点→练法→练习→复测→下一步」记录。
"""
import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import relationship

from app.models.base import Base


class LearningCheckpoint(Base):
    """A verifiable learning bottleneck tied to a knowledge point (or edge)."""

    __tablename__ = "learning_checkpoints"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    knowledge_point_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="SET NULL"), nullable=True, index=True)
    subject = Column(String(20), nullable=True)
    # concept / link / fluency / transfer
    checkpoint_type = Column(String(20), nullable=False, default="concept")
    statement = Column(Text, nullable=False)  # 学生可验证的卡点表述
    scope_tag = Column(String(40), nullable=True)  # required / elective / unknown …
    in_exam_scope = Column(Integer, default=1)  # 1=本考区主路径相关
    # open / practicing / retesting / closed / abandoned
    status = Column(String(20), nullable=False, default="open", index=True)
    source = Column(String(40), nullable=True)  # practice_review / assignment / mistake / profile
    source_ref = Column(String(64), nullable=True)  # session_id / mistake_id / submission_id
    region_id = Column(String(50), nullable=True)
    profile_id = Column(String(80), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    closed_at = Column(DateTime, nullable=True)

    loops = relationship("LearningLoop", back_populates="checkpoint", cascade="all, delete-orphan")


class LearningLoop(Base):
    """One pass through the closed loop for a checkpoint."""

    __tablename__ = "learning_loops"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    checkpoint_id = Column(
        String(36), ForeignKey("learning_checkpoints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    # active / waiting_retest / done
    status = Column(String(20), nullable=False, default="active", index=True)
    method_id = Column(String(80), nullable=True)  # learning method catalog id
    method_label = Column(String(200), nullable=True)
    practice_session_id = Column(String(36), nullable=True)
    retest_session_id = Column(String(36), nullable=True)
    # continue / switch_checkpoint / reduce
    next_action = Column(String(40), nullable=True)
    outcome_note = Column(Text, nullable=True)  # 回写画像的一条具体判断
    evidence = Column(JSON, nullable=True)  # optional structured evidence
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)

    checkpoint = relationship("LearningCheckpoint", back_populates="loops")
