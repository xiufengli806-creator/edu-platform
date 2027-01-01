"""
AI Assistant Task Model
智能内容处理助手任务模型
"""
import uuid
import enum
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Enum, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.models.base import Base, CommonMixin


class TaskType(str, enum.Enum):
    """任务类型"""
    DOCUMENT_ORGANIZE = "document_organize"      # 文档整理
    KNOWLEDGE_STRUCTURE = "knowledge_structure"  # 知识梳理
    CONTENT_GENERATE = "content_generate"        # 内容生成
    CUSTOM = "custom"                            # 自定义


class TaskStatus(str, enum.Enum):
    """任务状态"""
    PENDING = "pending"          # 待处理
    PROCESSING = "processing"    # 处理中
    PREVIEW = "preview"          # 等待用户确认
    CONFIRMED = "confirmed"      # 已确认
    EXPORTED = "exported"        # 已导出
    FAILED = "failed"            # 失败


class AITask(Base, CommonMixin):
    """AI处理任务"""
    __tablename__ = "ai_tasks"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    
    # 任务信息
    command = Column(Text, nullable=False)  # 用户输入的原始命令
    task_type = Column(Enum(TaskType), default=TaskType.CUSTOM)
    status = Column(Enum(TaskStatus), default=TaskStatus.PENDING)
    
    # 解析后的意图
    intent_summary = Column(Text, nullable=True)  # 意图摘要
    keywords = Column(JSON, default=list)         # 关键词列表
    output_structure = Column(String(50), default="文章")  # 输出结构：表格/时间线/列表/文章
    
    # 数据源
    file_ids = Column(JSON, default=list)         # 上传的文件ID列表
    urls = Column(JSON, default=list)             # 网页URL列表
    enable_web_fetch = Column(String(10), default="false")  # 是否启用网页爬取
    
    # 处理结果
    source_content = Column(Text, nullable=True)  # 收集的源内容
    result_content = Column(Text, nullable=True)  # AI生成的结果(Markdown)
    error_message = Column(Text, nullable=True)   # 错误信息
    
    # 导出信息
    export_format = Column(String(20), nullable=True)  # 导出格式：word/pdf
    export_path = Column(String(255), nullable=True)   # 导出文件路径
    
    # 时间戳
    processed_at = Column(DateTime, nullable=True)  # 处理完成时间
    exported_at = Column(DateTime, nullable=True)   # 导出时间
    
    # 关系
    # user = relationship("User", back_populates="ai_tasks")
    
    def __repr__(self):
        return f"<AITask {self.id} - {self.task_type} - {self.status}>"
