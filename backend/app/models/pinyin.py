"""拼音小课堂：课程进度、专项错题与跟读评测记录。"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint

from app.models.base import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


class PinyinChallengeProgress(Base):
    __tablename__ = "pinyin_challenge_progress"

    student_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    scope = Column(String(1200), primary_key=True)
    character_id = Column(String(36), ForeignKey("grade_characters.id", ondelete="CASCADE"), primary_key=True)
    passed = Column(Boolean, nullable=False)


class PinyinLessonProgress(Base):
    __tablename__ = "pinyin_lesson_progress"
    __table_args__ = (UniqueConstraint("student_id", "lesson_id", name="uq_pinyin_progress_student_lesson"),)

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    lesson_id = Column(String(50), nullable=False)
    current_item = Column(Integer, default=0)
    completed = Column(Boolean, default=False)
    best_score = Column(Integer, default=0)
    attempt_count = Column(Integer, default=0)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class PinyinMistake(Base):
    __tablename__ = "pinyin_mistakes"
    __table_args__ = (
        UniqueConstraint("student_id", "character", "correct_pinyin", name="uq_pinyin_mistake_target"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    character = Column(String(20), nullable=False)
    correct_pinyin = Column(String(30), nullable=False)
    last_wrong_pinyin = Column(String(30), nullable=True)
    mistake_count = Column(Integer, default=1)
    review_count = Column(Integer, default=0)
    correct_streak = Column(Integer, default=0)
    mastered = Column(Boolean, default=False)
    lesson_id = Column(String(50), nullable=True)
    first_wrong_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_wrong_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_review_at = Column(DateTime, nullable=True)
    next_review_at = Column(DateTime, nullable=True, index=True)
    review_level = Column(Integer, default=0)


class PinyinReadingAttempt(Base):
    __tablename__ = "pinyin_reading_attempts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    lesson_id = Column(String(50), nullable=False)
    item_symbol = Column(String(30), nullable=False)
    target_text = Column(String(50), nullable=False)
    recognized_text = Column(Text, nullable=True)
    score = Column(Integer, default=0)  # 目标内容识别匹配度
    # 已废弃（F16）：识别文本无法支撑声母/韵母/声调的分项诊断，新数据不再写入，仅作历史兼容。
    initial_score = Column(Integer, default=0)
    final_score = Column(Integer, default=0)
    tone_score = Column(Integer, default=0)
    passed = Column(Boolean, default=False)
    feedback = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class PinyinLessonContent(Base):
    """可由管理端维护的课程内容；content 保存版本化 JSON。"""

    __tablename__ = "pinyin_lesson_contents"

    id = Column(String(50), primary_key=True)
    sort_order = Column(Integer, default=0, nullable=False)
    content = Column(Text, nullable=False)
    version = Column(Integer, default=1, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class PinyinDailyActivity(Base):
    __tablename__ = "pinyin_daily_activities"
    __table_args__ = (UniqueConstraint("student_id", "activity_date", name="uq_pinyin_daily_student_date"),)

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_date = Column(Date, nullable=False, index=True)
    lesson_steps = Column(Integer, default=0)
    quiz_questions = Column(Integer, default=0)
    reading_attempts = Column(Integer, default=0)
    points = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
