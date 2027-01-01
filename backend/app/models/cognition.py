"""
Cognition models: AI diagnosis cache and knowledge point mastery profile
认知诊断相关模型：AI诊断缓存表、学生知识点掌握状态表
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


class AnswerDiagnosis(Base):
    """AI认知诊断报告缓存表

    按 提交记录+题目 维度缓存AI生成的诊断报告，避免重复调用AI
    """
    __tablename__ = "answer_diagnoses"
    __table_args__ = (
        UniqueConstraint("submission_id", "question_id", name="uq_diag_submission_question"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    submission_id = Column(String(36), ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)

    # 生成时的作答快照（用于判断诊断的上下文）
    confidence = Column(String(10), nullable=True)  # sure/hesitant/unsure/unknown; null=未标记
    is_correct = Column(Integer, default=0)  # 0=错误, 1=正确, 2=部分正确

    # AI诊断报告内容（JSON结构：reading_guide/solution_ideas/knowledge_points/standard_process/cognitive_diagnosis/suggestions）
    content = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    submission = relationship("Submission", backref="diagnoses")
    question = relationship("Question", backref="diagnoses")

    def __repr__(self):
        return f"<AnswerDiagnosis submission={self.submission_id} question={self.question_id}>"


class KnowledgePointMastery(Base):
    """学生×知识点掌握状态表

    综合"对错 + 自信度"两个维度维护每个知识点的真实掌握状态
    状态: mastered=真会, false_mastery=假会, fuzzy=模糊, blank=空白
    """
    __tablename__ = "kp_mastery"
    __table_args__ = (
        UniqueConstraint("student_id", "knowledge_point_id", name="uq_mastery_student_kp"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    knowledge_point_id = Column(String(36), ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False, index=True)

    # 掌握状态
    status = Column(String(20), default="blank")  # mastered/false_mastery/fuzzy/blank

    # 统计数据
    total_count = Column(Integer, default=0)           # 累计做题数
    correct_count = Column(Integer, default=0)         # 答对数
    wrong_count = Column(Integer, default=0)           # 答错数
    confident_wrong_count = Column(Integer, default=0) # "确认会但答错"次数（假会信号）
    unsure_count = Column(Integer, default=0)          # 标记"模棱两可"次数
    unknown_count = Column(Integer, default=0)         # 标记"不会"次数
    lucky_guess_count = Column(Integer, default=0)     # "不会但蒙对"次数

    # 最近表现（用于趋势判断）
    recent_results = Column(JSON, nullable=True)  # 最近若干次作答: [{"correct": 1, "confidence": "sure", "at": "..."}]

    # AI学习建议缓存
    ai_advice = Column(Text, nullable=True)         # AI生成的学习建议
    advice_stat_version = Column(Integer, default=0)  # 生成建议时的total_count，用于判断数据是否已变化

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    student = relationship("Student", backref="kp_masteries")
    knowledge_point = relationship("KnowledgePoint", backref="masteries")

    def __repr__(self):
        return f"<KnowledgePointMastery student={self.student_id} kp={self.knowledge_point_id} status={self.status}>"
