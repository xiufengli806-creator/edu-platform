"""
知识蒸馏数据模型

将B站等视频平台的教育内容蒸馏为结构化知识：
- DistillTask: 蒸馏任务（单个/多个/合集）
- DistillResult: 单个视频的蒸馏结果
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, Boolean, DateTime, Float
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class DistillTask(Base):
    """知识蒸馏任务
    
    source_type: single(单个视频) / batch(多个视频) / collection(B站合集)
    target_module: 内容写入的目标模块
      - grammar: 语法知识点 → grammar_topics.sections
      - explanation: 知识讲解 → knowledge_explanations
      - reading: 阅读材料
      - vocab: 词汇内容
    status: pending / fetching / transcribing / distilling / review / completed / failed
    """
    __tablename__ = "distill_tasks"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(200), nullable=False)
    source_type = Column(String(20), nullable=False, default="single")  # single / batch / collection
    source_urls = Column(JSON, nullable=True)  # ["https://www.bilibili.com/video/BVxxx"]
    target_module = Column(String(30), nullable=False, default="grammar")  # grammar / explanation / reading / vocab
    target_mapping = Column(JSON, nullable=True)  # 知识点映射配置
    distill_prompt = Column(Text, nullable=True)  # AI 蒸馏提示词
    status = Column(String(20), nullable=False, default="pending")
    progress = Column(Integer, default=0)  # 0-100
    total_videos = Column(Integer, default=0)  # 总视频数
    completed_videos = Column(Integer, default=0)  # 已完成视频数
    error_message = Column(Text, nullable=True)
    created_by = Column(String(36), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<DistillTask {self.title} [{self.status}]>"


class DistillResult(Base):
    """单个视频的蒸馏结果
    
    review_status: pending / approved / rejected / edited
    """
    __tablename__ = "distill_results"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(36), nullable=False, index=True)  # 所属任务
    video_url = Column(String(500), nullable=True)  # 视频URL
    video_title = Column(String(300), nullable=True)  # 视频标题
    video_duration = Column(Integer, nullable=True)  # 视频时长(秒)
    raw_transcript = Column(Text, nullable=True)  # ASR 转写原始文稿
    structured_content = Column(JSON, nullable=True)  # AI 结构化后的内容
    target_code = Column(String(100), nullable=True)  # 映射到的知识点 code
    target_name = Column(String(200), nullable=True)  # 映射到的知识点名称
    review_status = Column(String(20), nullable=False, default="pending")
    review_note = Column(Text, nullable=True)  # 审核备注
    reviewed_by = Column(String(36), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<DistillResult {self.video_title} [{self.review_status}]>"
