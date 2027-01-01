"""
Scraper models for web crawling and content parsing
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, ForeignKey, JSON, Boolean, Numeric
from sqlalchemy.orm import relationship

from app.models.base import Base


class ScrapeTask(Base):
    """爬虫任务表
    
    用于管理爬取任务的创建、执行和状态跟踪
    """
    
    __tablename__ = "scrape_tasks"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_type = Column(String(20), nullable=False, index=True)  # question/knowledge
    target_url = Column(Text, nullable=False)
    source_site = Column(String(100), nullable=True, index=True)  # 来源网站标识
    scraper_type = Column(String(20), default="http")  # http/mcp
    status = Column(String(20), default="pending", index=True)  # pending/running/completed/failed
    config = Column(JSON, nullable=True)  # 爬取配置（选择器、分页等）
    result_count = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    created_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    completed_at = Column(String(30), nullable=True)
    
    # Relationships
    creator = relationship("User", backref="scrape_tasks")
    results = relationship("ScrapeResult", back_populates="task", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<ScrapeTask {self.id}: {self.task_type} - {self.status}>"


class ScrapeResult(Base):
    """爬取结果表
    
    存储爬取的原始内容和解析后的结构化数据
    """
    
    __tablename__ = "scrape_results"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String(36), ForeignKey("scrape_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    source_url = Column(Text, nullable=True)  # 来源URL
    raw_content = Column(Text, nullable=True)  # 原始HTML/文本
    parsed_data = Column(JSON, nullable=True)  # 解析后的结构化数据
    target_type = Column(String(20), nullable=True)  # question/knowledge_point
    target_id = Column(String(36), nullable=True, index=True)  # 关联的question/knowledge_point ID
    ai_confidence = Column(Numeric(3, 2), nullable=True)  # AI解析置信度 0.00-1.00
    status = Column(String(20), default="pending", index=True)  # pending/reviewed/approved/rejected
    review_note = Column(Text, nullable=True)  # 审核备注
    reviewed_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(String(30), nullable=True)
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    
    # Relationships
    task = relationship("ScrapeTask", back_populates="results")
    reviewer = relationship("User", backref="reviewed_results")
    
    def __repr__(self):
        return f"<ScrapeResult {self.id}: {self.status}>"


class ScraperSite(Base):
    """爬虫站点配置表
    
    预定义的站点配置，包含选择器和解析规则
    """
    
    __tablename__ = "scraper_sites"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(100), nullable=False)  # 站点名称
    domain = Column(String(100), nullable=False, unique=True)  # 域名
    site_type = Column(String(20), nullable=True)  # question/knowledge/both
    scraper_type = Column(String(20), default="http")  # http/mcp
    config = Column(JSON, nullable=True)  # 站点特定配置（选择器、分页规则等）
    headers = Column(JSON, nullable=True)  # 自定义请求头
    cookies = Column(JSON, nullable=True)  # 登录态cookies
    enabled = Column(Boolean, default=True)
    description = Column(Text, nullable=True)
    last_scraped_at = Column(String(30), nullable=True)
    created_at = Column(String(30), default=lambda: datetime.utcnow().isoformat())
    updated_at = Column(String(30), default=lambda: datetime.utcnow().isoformat(), onupdate=lambda: datetime.utcnow().isoformat())
    
    def __repr__(self):
        return f"<ScraperSite {self.name}: {self.domain}>"
