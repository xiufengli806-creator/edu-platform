"""
小学英语语法模块数据模型

三大板块：词性篇 → 句子篇 → 时态篇
- GrammarTopic: 语法知识点（树形结构，大类→子知识点）
- GrammarProgress: 学生学习进度
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, Boolean, DateTime, ForeignKey, Float
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class GrammarTopic(Base):
    """语法知识点（树形结构）

    层级设计：
      Level 1: 板块（词性篇/句子篇/时态篇）  code 如 "part_of_speech"
      Level 2: 大类（名词/动词/...）          code 如 "noun"
      Level 3: 子知识点（可数名词/复数变化...）  code 如 "noun_countable"

    sections 结构（AI 讲解内容）:
    [
      {"type": "rule", "title": "规则说明", "content": "..."},
      {"type": "example", "title": "例句", "content": "..."},
      {"type": "tip", "title": "记忆口诀", "content": "..."},
      {"type": "mistake", "title": "常见错误", "content": "..."},
    ]
    """
    __tablename__ = "grammar_topics"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    code = Column(String(50), nullable=False, unique=True, index=True)
    parent_code = Column(String(50), nullable=True, index=True)  # 父节点 code
    board = Column(String(30), nullable=False, index=True)  # 所属板块: part_of_speech / sentence / tense
    name = Column(String(100), nullable=False)
    name_en = Column(String(100), nullable=True)  # 英文名
    level = Column(Integer, default=1)  # 层级: 1=板块 2=大类 3=子知识点
    sort_order = Column(Integer, default=0)
    description = Column(Text, nullable=True)  # 一句话描述
    sections = Column(JSON, nullable=True)  # AI 讲解内容（子知识点才有）
    explanation_generated = Column(Boolean, default=False)  # AI 讲解是否已生成
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<GrammarTopic {self.code} {self.name}>"


class GrammarProgress(Base):
    """学生语法学习进度

    status: not_started / learning / mastered
    """
    __tablename__ = "grammar_progress"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_code = Column(String(50), nullable=False, index=True)
    status = Column(String(20), default="not_started")  # not_started/learning/mastered
    practice_count = Column(Integer, default=0)  # 练习次数
    correct_count = Column(Integer, default=0)  # 答对总数
    last_practice_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<GrammarProgress student={self.student_id} topic={self.topic_code} status={self.status}>"
