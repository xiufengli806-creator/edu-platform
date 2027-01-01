"""
Scraper schemas for web crawling and content parsing
"""
from typing import Optional, List, Any, Literal
from datetime import datetime
from pydantic import BaseModel, Field


# ============ Scraper Site Schemas ============

class ScraperSiteBase(BaseModel):
    """站点配置基础"""
    name: str = Field(..., description="站点名称")
    domain: str = Field(..., description="域名")
    site_type: Optional[str] = Field(None, description="站点类型: question/knowledge/both")
    scraper_type: str = Field("http", description="爬虫类型: http/mcp")
    description: Optional[str] = Field(None, description="站点描述")


class ScraperSiteCreate(ScraperSiteBase):
    """创建站点配置"""
    config: Optional[dict] = Field(None, description="站点特定配置(选择器、分页规则等)")
    headers: Optional[dict] = Field(None, description="自定义请求头")
    cookies: Optional[dict] = Field(None, description="登录态cookies")
    enabled: bool = Field(True, description="是否启用")


class ScraperSiteUpdate(BaseModel):
    """更新站点配置"""
    name: Optional[str] = None
    site_type: Optional[str] = None
    scraper_type: Optional[str] = None
    config: Optional[dict] = None
    headers: Optional[dict] = None
    cookies: Optional[dict] = None
    enabled: Optional[bool] = None
    description: Optional[str] = None


class ScraperSiteResponse(ScraperSiteBase):
    """站点配置响应"""
    id: str
    config: Optional[dict] = None
    headers: Optional[dict] = None
    enabled: bool = True
    last_scraped_at: Optional[str] = None
    created_at: str
    updated_at: str
    
    model_config = {"from_attributes": True}


# ============ Scrape Task Schemas ============

class ScrapeTaskBase(BaseModel):
    """爬取任务基础"""
    task_type: Literal["question", "knowledge"] = Field(..., description="任务类型: question/knowledge")
    target_url: str = Field(..., description="目标URL")
    source_site: Optional[str] = Field(None, description="来源站点标识")
    scraper_type: Literal["http", "mcp"] = Field("http", description="爬虫类型: http/mcp")


class ScrapeTaskCreate(ScrapeTaskBase):
    """创建爬取任务"""
    config: Optional[dict] = Field(None, description="爬取配置(选择器、分页等)")


class ScrapeTaskUpdate(BaseModel):
    """更新爬取任务"""
    status: Optional[str] = Field(None, description="任务状态")
    result_count: Optional[int] = None
    error_message: Optional[str] = None
    completed_at: Optional[str] = None


class ScrapeTaskResponse(ScrapeTaskBase):
    """爬取任务响应"""
    id: str
    status: str = "pending"
    config: Optional[dict] = None
    result_count: int = 0
    error_message: Optional[str] = None
    created_by: Optional[str] = None
    created_at: str
    completed_at: Optional[str] = None
    
    model_config = {"from_attributes": True}


class ScrapeTaskListResponse(BaseModel):
    """爬取任务列表响应"""
    items: List[ScrapeTaskResponse]
    total: int
    page: int
    page_size: int
    pages: int


class ScrapeTaskQueryParams(BaseModel):
    """爬取任务查询参数"""
    page: int = 1
    page_size: int = 10
    task_type: Optional[str] = None
    status: Optional[str] = None
    source_site: Optional[str] = None


# ============ Scrape Result Schemas ============

class ScrapeResultBase(BaseModel):
    """爬取结果基础"""
    task_id: str = Field(..., description="关联任务ID")
    source_url: Optional[str] = Field(None, description="来源URL")


class ScrapeResultCreate(ScrapeResultBase):
    """创建爬取结果"""
    raw_content: Optional[str] = Field(None, description="原始HTML/文本")
    parsed_data: Optional[dict] = Field(None, description="解析后的结构化数据")
    target_type: Optional[str] = Field(None, description="目标类型: question/knowledge_point")
    ai_confidence: Optional[float] = Field(None, ge=0, le=1, description="AI解析置信度")


class ScrapeResultResponse(ScrapeResultBase):
    """爬取结果响应"""
    id: str
    raw_content: Optional[str] = None
    parsed_data: Optional[dict] = None
    target_type: Optional[str] = None
    target_id: Optional[str] = None
    ai_confidence: Optional[float] = None
    status: str = "pending"
    review_note: Optional[str] = None
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[str] = None
    created_at: str
    
    model_config = {"from_attributes": True}


class ScrapeResultListResponse(BaseModel):
    """爬取结果列表响应"""
    items: List[ScrapeResultResponse]
    total: int
    page: int
    page_size: int
    pages: int


class ScrapeResultQueryParams(BaseModel):
    """爬取结果查询参数"""
    page: int = 1
    page_size: int = 10
    task_id: Optional[str] = None
    status: Optional[str] = None
    target_type: Optional[str] = None


class ScrapeResultReview(BaseModel):
    """审核爬取结果"""
    approved: bool = Field(..., description="是否通过审核")
    review_note: Optional[str] = Field(None, description="审核备注")


# ============ Parsed Content Schemas ============

class ParsedQuestionContent(BaseModel):
    """AI解析后的试题内容"""
    question_type: str = Field(..., description="题型: choice/fill_blank/short_answer/essay")
    content: dict = Field(..., description="题目内容")
    answer: dict = Field(..., description="答案")
    analysis: Optional[str] = Field(None, description="解析")
    knowledge_point_codes: List[str] = Field(default_factory=list, description="AI识别的知识点编码")
    difficulty: Optional[int] = Field(None, ge=1, le=5, description="AI评估的难度")
    confidence: float = Field(..., ge=0, le=1, description="解析置信度")


class ParsedKnowledgeContent(BaseModel):
    """AI解析后的知识点内容"""
    name: str = Field(..., description="知识点名称")
    code: Optional[str] = Field(None, description="知识点编码")
    description: Optional[str] = Field(None, description="知识点描述")
    dimension: Optional[str] = Field(None, description="维度: grammar/vocabulary/topic等")
    content_sections: List[dict] = Field(default_factory=list, description="讲解内容分段")
    related_kp_codes: List[str] = Field(default_factory=list, description="相关知识点编码")
    confidence: float = Field(..., ge=0, le=1, description="解析置信度")


class ScrapePreviewResponse(BaseModel):
    """爬取预览响应"""
    url: str
    title: Optional[str] = None
    content_preview: str = Field(..., description="内容预览(前500字符)")
    suggested_type: Optional[str] = Field(None, description="建议的任务类型")
    suggested_selectors: Optional[dict] = Field(None, description="建议的选择器")


# ============ Scraper Config Schemas ============

class SiteSelectorConfig(BaseModel):
    """站点选择器配置"""
    question_list: Optional[str] = Field(None, description="题目列表选择器")
    question_item: Optional[str] = Field(None, description="单个题目选择器")
    question_text: Optional[str] = Field(None, description="题干选择器")
    options: Optional[str] = Field(None, description="选项选择器")
    answer: Optional[str] = Field(None, description="答案选择器")
    analysis: Optional[str] = Field(None, description="解析选择器")
    knowledge_title: Optional[str] = Field(None, description="知识点标题选择器")
    knowledge_content: Optional[str] = Field(None, description="知识点内容选择器")
    pagination: Optional[str] = Field(None, description="分页选择器")
    next_page: Optional[str] = Field(None, description="下一页选择器")


class SitePaginationConfig(BaseModel):
    """站点分页配置"""
    type: str = Field("url", description="分页类型: url/click/scroll")
    page_param: Optional[str] = Field(None, description="页码参数名")
    start_page: int = Field(1, description="起始页码")
    max_pages: int = Field(10, description="最大爬取页数")
    delay: float = Field(1.0, description="请求间隔(秒)")
