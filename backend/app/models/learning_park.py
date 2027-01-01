"""
知识乐园（通用 学→练→闯 框架）数据模型
- ParkDomain: 知识域（蒙学乐园/历史乐园/科学启蒙...）
- ParkUnit: 内容单元（结构化知识块 sections）
- ParkUnitQuestion: 单元-题目关联（复用 questions 表）
- ParkLevel: 域级大关卡
- ParkLevelSession: 闯关会话
- ParkLearnProgress: 单元学习进度
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, Boolean, DateTime, ForeignKey, Float
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class ParkDomain(Base):
    """知识域（一个乐园主题）

    code: mengxue/history/science 等唯一标识
    icon: 前端展示的 emoji 或图标名
    """
    __tablename__ = "park_domains"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    code = Column(String(50), nullable=False, unique=True, index=True)
    name = Column(String(100), nullable=False)
    icon = Column(String(50), nullable=True)
    description = Column(String(500), nullable=True)
    sort_order = Column(Integer, default=0)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<ParkDomain {self.code} {self.name}>"


class ParkUnit(Base):
    """内容单元（一个可学习的知识单元）

    sections 结构: [{type, title, content}]
      type: intro(介绍) / background(背景讲解) / original(原文诵读) /
            translation(白话意思) / insight(道理赏析) / fun_fact(你知道吗) /
            table(表格一览) / knowledge(知识讲解)
    source_type: preset(预置md导入) / ai_generated(AI生成)
    group_name: 所属分组（如 三字经/千字文），用于前端分组展示
    """
    __tablename__ = "park_units"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    domain_id = Column(String(36), ForeignKey("park_domains.id", ondelete="CASCADE"), nullable=False, index=True)
    group_name = Column(String(100), nullable=True)
    title = Column(String(200), nullable=False)
    subtitle = Column(String(300), nullable=True)
    sort_order = Column(Integer, default=0)
    sections = Column(JSON, nullable=True)
    source_path = Column(String(500), nullable=True, index=True)  # 来源文件路径（用于 upsert）
    source_type = Column(String(20), default="preset")  # preset/ai_generated
    word_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<ParkUnit {self.title} domain={self.domain_id}>"


class ParkUnitQuestion(Base):
    """单元-题目关联表（题目归属到内容单元）"""
    __tablename__ = "park_unit_questions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    unit_id = Column(String(36), ForeignKey("park_units.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_source = Column(String(20), default="ai")  # ai/manual
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<ParkUnitQuestion unit={self.unit_id} question={self.question_id}>"


class ParkLevel(Base):
    """域级大关卡（每个知识域一条闯关主线）

    unit_ids: 本关覆盖的内容单元ID列表（有序）
    pass_rate: 过关所需正确率 0-1
    """
    __tablename__ = "park_levels"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    domain_id = Column(String(36), ForeignKey("park_domains.id", ondelete="CASCADE"), nullable=False, index=True)
    level_no = Column(Integer, nullable=False)
    title = Column(String(200), nullable=False)
    unit_ids = Column(JSON, nullable=False)  # 本关覆盖的内容单元ID列表
    question_count = Column(Integer, default=8)
    pass_rate = Column(Float, default=0.6)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<ParkLevel domain={self.domain_id} no={self.level_no}>"


class ParkLevelSession(Base):
    """闯关会话

    status: in_progress -> submitted
    details 逐题结构: [{question_id, question_text, question_type, student_answer, correct_answer, analysis, is_correct}]
    """
    __tablename__ = "park_level_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    level_id = Column(String(36), ForeignKey("park_levels.id", ondelete="CASCADE"), nullable=False, index=True)
    question_ids = Column(JSON, nullable=False)  # 本次闯关题目ID列表（有序）
    status = Column(String(20), default="in_progress")
    total_count = Column(Integer, default=0)
    correct_count = Column(Integer, default=0)
    stars = Column(Integer, default=0)  # 0-3 星
    passed = Column(Boolean, default=False)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    submitted_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<ParkLevelSession {self.id} level={self.level_id} stars={self.stars}>"


class ParkLearnProgress(Base):
    """单元学习进度"""
    __tablename__ = "park_learn_progress"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    unit_id = Column(String(36), ForeignKey("park_units.id", ondelete="CASCADE"), nullable=False, index=True)
    finished = Column(Boolean, default=False)  # 是否学完
    quiz_done = Column(Boolean, default=False)  # 是否完成练习
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<ParkLearnProgress student={self.student_id} unit={self.unit_id}>"
