"""
Scraper Service Interfaces (Port)
Defines abstract interfaces for web scraping and content parsing
"""
from typing import Protocol, List, Optional, Any, Dict
from dataclasses import dataclass, field
from enum import Enum


class ScraperType(str, Enum):
    """爬虫类型"""
    HTTP = "http"
    MCP = "mcp"


class TaskType(str, Enum):
    """任务类型"""
    QUESTION = "question"
    KNOWLEDGE = "knowledge"


class ScrapeStatus(str, Enum):
    """爬取状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ScrapeContext:
    """爬取上下文
    
    包含爬取任务的所有配置信息
    """
    task_id: str
    task_type: TaskType
    target_url: str
    source_site: Optional[str] = None
    scraper_type: ScraperType = ScraperType.HTTP
    config: Dict[str, Any] = field(default_factory=dict)
    
    # 请求配置
    headers: Dict[str, str] = field(default_factory=dict)
    cookies: Dict[str, str] = field(default_factory=dict)
    timeout: int = 30
    delay: float = 1.0
    max_retries: int = 3
    
    # 选择器配置
    selectors: Dict[str, str] = field(default_factory=dict)
    
    # 分页配置
    pagination_enabled: bool = False
    pagination_type: str = "url"  # url/click/scroll
    page_param: str = "page"
    start_page: int = 1
    max_pages: int = 10


@dataclass
class ScrapeResult:
    """爬取结果
    
    单个页面的爬取结果
    """
    url: str
    success: bool = True
    raw_content: Optional[str] = None
    extracted_items: List[Dict[str, Any]] = field(default_factory=list)
    error_message: Optional[str] = None
    
    # 元数据
    page_title: Optional[str] = None
    response_status: int = 0
    response_time: float = 0.0  # 毫秒


@dataclass
class ParsedQuestion:
    """解析后的试题"""
    question_type: str  # choice/fill_blank/short_answer/essay
    content: Dict[str, Any]  # 题干、选项等
    answer: Dict[str, Any]  # 正确答案、解析
    analysis: Optional[str] = None
    knowledge_point_codes: List[str] = field(default_factory=list)
    difficulty: Optional[int] = None
    confidence: float = 0.0


@dataclass
class ParsedKnowledge:
    """解析后的知识点"""
    name: str
    description: Optional[str] = None
    code: Optional[str] = None
    dimension: Optional[str] = None
    content_sections: List[Dict[str, Any]] = field(default_factory=list)
    related_kp_codes: List[str] = field(default_factory=list)
    confidence: float = 0.0


class IScraperService(Protocol):
    """爬虫服务抽象接口 (Port)
    
    定义爬虫服务必须实现的方法
    """
    
    async def scrape(self, context: ScrapeContext) -> ScrapeResult:
        """爬取单个页面
        
        Args:
            context: 爬取上下文
            
        Returns:
            ScrapeResult: 爬取结果
        """
        ...
    
    async def scrape_with_pagination(
        self, 
        context: ScrapeContext
    ) -> List[ScrapeResult]:
        """爬取多个页面（支持分页）
        
        Args:
            context: 爬取上下文（需配置分页参数）
            
        Returns:
            List[ScrapeResult]: 所有页面的爬取结果列表
        """
        ...
    
    async def extract_content(
        self,
        html: str,
        selectors: Dict[str, str]
    ) -> List[Dict[str, Any]]:
        """从HTML中提取内容
        
        Args:
            html: HTML内容
            selectors: CSS选择器配置
            
        Returns:
            List[Dict]: 提取的内容项列表
        """
        ...
    
    async def health_check(self) -> bool:
        """健康检查
        
        Returns:
            bool: 服务是否可用
        """
        ...


class IContentParser(Protocol):
    """内容解析抽象接口 (Port)
    
    定义内容解析服务必须实现的方法
    """
    
    async def parse_questions(
        self,
        raw_content: str,
        url: str
    ) -> List[ParsedQuestion]:
        """解析试题内容
        
        Args:
            raw_content: 原始内容（HTML或文本）
            url: 来源URL（用于上下文）
            
        Returns:
            List[ParsedQuestion]: 解析后的试题列表
        """
        ...
    
    async def parse_knowledge(
        self,
        raw_content: str,
        url: str
    ) -> ParsedKnowledge:
        """解析知识点内容
        
        Args:
            raw_content: 原始内容（HTML或文本）
            url: 来源URL
            
        Returns:
            ParsedKnowledge: 解析后的知识点
        """
        ...
    
    async def match_knowledge_points(
        self,
        text: str,
        knowledge_point_codes: List[str]
    ) -> List[Dict[str, Any]]:
        """匹配知识点
        
        Args:
            text: 待匹配文本
            knowledge_point_codes: 候选知识点编码列表
            
        Returns:
            List[Dict]: 匹配结果，包含知识点ID和匹配度
        """
        ...
    
    async def estimate_difficulty(self, question: ParsedQuestion) -> int:
        """评估试题难度
        
        Args:
            question: 解析后的试题
            
        Returns:
            int: 难度等级 1-5
        """
        ...
