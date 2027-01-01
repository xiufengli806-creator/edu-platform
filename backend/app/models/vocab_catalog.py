"""
通用词书目录与词条数据模型

背单词从"两本硬编码词书"扩为"目录驱动的 N 本词书"后，新增四张表：
- VocabSeriesCatalog: 词书目录（哪本书、什么来源、什么封面、是否发布）
- VocabSeriesChapter: 词书内的分册（册数不固定，由内容侧 manifest 决定）
- VocabEntry:       词条（富字段按 content-contract 分层落库）
- VocabEntryRecord: 学生 × 词条 的掌握记录（按稳定 entry_id，不再依赖数组下标）

PowerUP 与场景词书的存量数据不搬迁，继续走 legacy 适配器读原有表；
本表只服务 source_type='normalized' 的新词书。
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Index, UniqueConstraint, Text
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class VocabSeriesCatalog(Base):
    """词书目录（取代 api 里的 SERIES 硬编码常量）"""
    __tablename__ = "vocab_series_catalog"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    key = Column(String(50), nullable=False, unique=True)        # powerup / scene / primary / junior ...
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    icon = Column(String(10), nullable=True)                     # 展示用 emoji
    cover_theme = Column(String(20), nullable=False, default="slate")  # green/blue/amber/purple/pink/indigo/teal/rose/slate
    source_type = Column(String(20), nullable=False, default="normalized")  # normalized / powerup_legacy / scene_legacy
    sort_order = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="draft")  # draft / published / archived
    content_version = Column(String(20), nullable=True)          # 内容变更后前端据此刷新
    source_name = Column(String(100), nullable=True)             # 词表来源名称（新课标 / 剑桥官方词表 …）
    source_version = Column(String(50), nullable=True)           # 来源版本
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<VocabSeriesCatalog {self.key} status={self.status} sort={self.sort_order}>"


class VocabSeriesChapter(Base):
    """词书分册（一本词书若干册，顺序由 sort_order 决定）"""
    __tablename__ = "vocab_series_chapters"
    __table_args__ = (
        UniqueConstraint("series_id", "code", name="uq_vocab_series_chapter_code"),
        Index("ix_vocab_series_chapter_series_sort", "series_id", "sort_order"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    series_id = Column(String(36), ForeignKey("vocab_series_catalog.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(50), nullable=False)                    # g1a / j7 / k-school …
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    difficulty = Column(Integer, nullable=True)                  # 1~3，与 legacy 册口径一致
    status = Column(String(20), nullable=False, default="draft")  # draft / published / archived
    source_ref = Column(String(100), nullable=True)              # 对应内容侧 02-plan 的分册标识
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<VocabSeriesChapter {self.code} series={self.series_id} sort={self.sort_order}>"


class VocabEntry(Base):
    """通用词条（富字段为 JSON，按 content-contract 的分层深度落库）

    注意：不对 word 建唯一约束——同一词在不同分册/不同词性下允许重复出现，
    幂等定位依赖 (chapter_id, source_ref) 与 (chapter_id, normalized_word, type)。
    """
    __tablename__ = "vocab_entries"
    __table_args__ = (
        UniqueConstraint("chapter_id", "source_ref", name="uq_vocab_entry_source_ref"),
        Index("ix_vocab_entry_chapter_sort", "chapter_id", "sort_order"),
        Index("ix_vocab_entry_normalized_word", "normalized_word"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    chapter_id = Column(String(36), ForeignKey("vocab_series_chapters.id", ondelete="CASCADE"), nullable=False, index=True)
    word = Column(String(120), nullable=False)
    normalized_word = Column(String(120), nullable=False)        # 小写、去空格后的比对键
    type = Column(String(20), nullable=False, default="word")    # word / phrase / sentence
    phonetic = Column(String(120), nullable=True)
    meaning = Column(Text, nullable=True)

    phonics = Column(JSON, nullable=True)
    pos_info = Column(JSON, nullable=True)
    phrases = Column(JSON, nullable=True)
    sentences = Column(JSON, nullable=True)
    word_family = Column(JSON, nullable=True)
    confusion_pairs = Column(JSON, nullable=True)
    word_parts = Column(JSON, nullable=True)
    tags = Column(JSON, nullable=True)

    memory_tip = Column(Text, nullable=True)
    difficulty = Column(Integer, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)
    content_hash = Column(String(64), nullable=True)             # 单条内容哈希，用于变更检测
    source_ref = Column(String(100), nullable=True)              # <来源缩写>:<册>:<序号>
    content_version = Column(String(20), nullable=True)
    batch_id = Column(String(60), nullable=True)                 # 导入批次，便于整批回滚/追溯
    status = Column(String(20), nullable=False, default="draft")  # draft / published / archived
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<VocabEntry {self.word} chapter={self.chapter_id} sort={self.sort_order}>"


class VocabEntryRecord(Base):
    """通用词书逐词掌握记录

    mastery_level 四档（沿用现有口径）:
      instant   = 秒答
      hint1     = 提示后会
      hint2plus = 多次提示
      unknown   = 不会
    """
    __tablename__ = "vocab_entry_records"
    __table_args__ = (
        UniqueConstraint("student_id", "entry_id", name="uq_vocab_entry_record"),
        Index("ix_vocab_entry_record_next_review", "next_review_at"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    entry_id = Column(String(36), ForeignKey("vocab_entries.id", ondelete="CASCADE"), nullable=False, index=True)
    word = Column(String(120), nullable=True)                    # 冗余存储，便于查询展示

    mastery_level = Column(String(20), default="unknown")
    learn_count = Column(Integer, default=0)
    streak = Column(Integer, default=0)

    last_learned_at = Column(DateTime, nullable=True)
    next_review_at = Column(DateTime, nullable=True, index=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<VocabEntryRecord {self.word} entry={self.entry_id} level={self.mastery_level}>"
