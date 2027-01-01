"""
AI Assistant Schemas
智能内容处理助手数据模型
"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field
from app.models.ai_assistant import TaskType, TaskStatus


# ============ 请求模型 ============

class CreateTaskRequest(BaseModel):
    """创建任务请求"""
    command: str = Field(..., description="用户自然语言命令")
    file_ids: Optional[List[str]] = Field(default=None, description="上传的文件ID列表")
    urls: Optional[List[str]] = Field(default=None, description="网页URL列表")
    enable_web_fetch: bool = Field(default=False, description="是否启用网页爬取")
    output_format: str = Field(default="markdown", description="输出格式")
    # 新增字段
    enable_smart_search: bool = Field(default=False, description="是否启用AI智能搜索")
    document_content: Optional[str] = Field(default=None, description="上传文档的内容")
    direct_input: Optional[str] = Field(default=None, description="用户直接输入的内容")


class ConfirmTaskRequest(BaseModel):
    """确认任务请求"""
    modified_content: Optional[str] = Field(default=None, description="用户修改后的内容")


class FetchUrlRequest(BaseModel):
    """获取网页请求"""
    url: str = Field(..., description="要获取的URL")


class FetchMultipleRequest(BaseModel):
    """批量获取网页请求"""
    urls: List[str] = Field(..., description="URL列表")


# ============ 响应模型 ============

class IntentInfo(BaseModel):
    """意图信息"""
    task_type: TaskType
    keywords: List[str]
    output_structure: str
    search_queries: List[str]
    file_processing: List[str]
    intent_summary: str


class TaskResponse(BaseModel):
    """任务响应"""
    id: str
    status: TaskStatus
    task_type: TaskType
    command: str
    intent_summary: Optional[str] = None
    keywords: List[str] = []
    output_structure: str = "文章"
    data_sources: List[str] = []
    preview_content: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    processed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TaskListResponse(BaseModel):
    """任务列表响应"""
    items: List[TaskResponse]
    total: int
    page: int
    page_size: int
    pages: int


class WebFetchResult(BaseModel):
    """网页获取结果"""
    url: str
    title: Optional[str] = None
    content: Optional[str] = None
    markdown: Optional[str] = None
    error: Optional[str] = None


class ExportResponse(BaseModel):
    """导出响应"""
    task_id: str
    format: str
    file_path: str
    download_url: str
