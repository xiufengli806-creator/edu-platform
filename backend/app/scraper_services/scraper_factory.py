"""
Scraper Factory
Factory for creating appropriate scraper adapter based on task type
"""
from typing import Optional

from app.scraper_services.interfaces import (
    IScraperService,
    ScrapeContext,
    ScraperType,
)
from app.scraper_services.http_adapter import HTTPScraperAdapter, HTTPScraperFactory
from app.scraper_services.mcp_adapter import MCPScraperAdapter, MCPScraperFactory


class ScraperFactory:
    """爬虫工厂
    
    根据任务类型创建合适的爬虫适配器
    """
    
    _http_scraper: Optional[HTTPScraperAdapter] = None
    _mcp_scraper = None  # 将在阶段3实现
    
    @classmethod
    def get_scraper(cls, scraper_type: ScraperType) -> IScraperService:
        """获取爬虫适配器
        
        Args:
            scraper_type: 爬虫类型
            
        Returns:
            IScraperService: 爬虫适配器实例
        """
        if scraper_type == ScraperType.HTTP:
            if cls._http_scraper is None:
                cls._http_scraper = HTTPScraperFactory.create()
            return cls._http_scraper
        
        elif scraper_type == ScraperType.MCP:
            if cls._mcp_scraper is None:
                cls._mcp_scraper = MCPScraperFactory.create()
            return cls._mcp_scraper
        
        raise ValueError(f"Unknown scraper type: {scraper_type}")
    
    @classmethod
    def get_scraper_for_context(cls, context: ScrapeContext) -> IScraperService:
        """根据上下文获取合适的爬虫适配器
        
        Args:
            context: 爬取上下文
            
        Returns:
            IScraperService: 爬虫适配器实例
        """
        return cls.get_scraper(context.scraper_type)
    
    @classmethod
    async def scrape(cls, context: ScrapeContext) -> "ScrapeResult":
        """执行爬取任务
        
        Args:
            context: 爬取上下文
            
        Returns:
            ScrapeResult: 爬取结果
        """
        scraper = cls.get_scraper_for_context(context)
        return await scraper.scrape(context)
    
    @classmethod
    async def scrape_with_pagination(
        cls, 
        context: ScrapeContext
    ) -> list:
        """执行分页爬取任务
        
        Args:
            context: 爬取上下文
            
        Returns:
            List[ScrapeResult]: 爬取结果列表
        """
        scraper = cls.get_scraper_for_context(context)
        return await scraper.scrape_with_pagination(context)
    
    @classmethod
    def reset(cls):
        """重置爬虫实例（用于测试）"""
        cls._http_scraper = None
        cls._mcp_scraper = None
