"""
MCP Scraper Adapter
Implements web scraping using MCP Chrome DevTools for browser automation
"""
import asyncio
import time
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse

from app.scraper_services.interfaces import (
    IScraperService,
    ScrapeContext,
    ScrapeResult,
    ScraperType,
)
from app.core.config import settings


class MCPScraperAdapter(IScraperService):
    """MCP浏览器爬虫适配器
    
    使用MCP Chrome DevTools工具进行浏览器自动化爬取
    支持JS渲染页面、登录态保持、复杂交互
    """
    
    def __init__(
        self,
        timeout: int = 60,
        headless: bool = True,
        delay: float = 1.0,
    ):
        """初始化MCP爬虫适配器
        
        Args:
            timeout: 页面加载超时时间（秒）
            headless: 是否使用无头模式
            delay: 操作间隔时间（秒）
        """
        self.timeout = timeout
        self.headless = headless
        self.delay = delay
        self._page_id = None
    
    async def _ensure_browser(self) -> int:
        """确保浏览器已启动，返回页面ID"""
        # 使用MCP工具检查浏览器状态
        # 这里返回一个模拟的页面ID
        # 实际实现中需要调用MCP chrome-devtools工具
        if self._page_id is None:
            # 在实际使用中，这里会调用 mcp_chrome-devtools_list_pages
            # 或 mcp_chrome-devtools_new_page 来获取/创建页面
            self._page_id = 1  # 模拟页面ID
        return self._page_id
    
    async def _navigate(self, url: str) -> bool:
        """导航到指定URL
        
        Args:
            url: 目标URL
            
        Returns:
            bool: 是否成功
        """
        # 实际实现中会调用 MCP chrome-devtools 工具
        # mcp_chrome-devtools_navigate_page(type="url", url=url)
        # 这里返回模拟结果
        await asyncio.sleep(self.delay)
        return True
    
    async def _get_page_content(self) -> str:
        """获取页面内容
        
        Returns:
            str: 页面HTML内容
        """
        # 实际实现中会调用 MCP chrome-devtools 工具
        # mcp_chrome-devtools_take_snapshot() 或 evaluate_script
        return "<html><body>Mock content</body></html>"
    
    async def _get_page_title(self) -> str:
        """获取页面标题"""
        # 实际实现中会调用 MCP chrome-devtools 工具
        return "Mock Page Title"
    
    async def _click_element(self, selector: str) -> bool:
        """点击元素
        
        Args:
            selector: CSS选择器
            
        Returns:
            bool: 是否成功
        """
        # 实际实现中会调用 mcp_chrome-devtools_click
        await asyncio.sleep(self.delay)
        return True
    
    async def _fill_input(self, selector: str, value: str) -> bool:
        """填写输入框
        
        Args:
            selector: CSS选择器
            value: 填写的值
            
        Returns:
            bool: 是否成功
        """
        # 实际实现中会调用 mcp_chrome-devtools_fill
        await asyncio.sleep(self.delay)
        return True
    
    async def _scroll_page(self, direction: str = "down") -> bool:
        """滚动页面
        
        Args:
            direction: 滚动方向 (up/down)
            
        Returns:
            bool: 是否成功
        """
        # 实际实现中会调用 mcp_chrome-devtools_evaluate_script
        await asyncio.sleep(self.delay)
        return True
    
    async def _wait_for_selector(self, selector: str, timeout: int = 10) -> bool:
        """等待元素出现
        
        Args:
            selector: CSS选择器
            timeout: 超时时间（秒）
            
        Returns:
            bool: 是否找到元素
        """
        # 实际实现中会调用 mcp_chrome-devtools_wait_for
        await asyncio.sleep(min(1, timeout))
        return True
    
    async def scrape(self, context: ScrapeContext) -> ScrapeResult:
        """爬取单个页面
        
        Args:
            context: 爬取上下文
            
        Returns:
            ScrapeResult: 爬取结果
        """
        result = ScrapeResult(url=context.target_url)
        
        try:
            start_time = time.time()
            
            # 确保浏览器已启动
            await self._ensure_browser()
            
            # 导航到目标URL
            success = await self._navigate(context.target_url)
            if not success:
                result.success = False
                result.error_message = "Failed to navigate to URL"
                return result
            
            # 等待页面加载
            await asyncio.sleep(self.delay)
            
            # 获取页面内容
            result.raw_content = await self._get_page_content()
            result.page_title = await self._get_page_title()
            result.response_status = 200
            result.response_time = (time.time() - start_time) * 1000
            
            # 提取内容项
            if context.selectors:
                result.extracted_items = await self.extract_content(
                    result.raw_content, context.selectors
                )
            
            result.success = True
            
        except Exception as e:
            result.success = False
            result.error_message = str(e)
        
        return result
    
    async def scrape_with_pagination(
        self, 
        context: ScrapeContext
    ) -> List[ScrapeResult]:
        """爬取多个页面（支持分页）
        
        Args:
            context: 爬取上下文
            
        Returns:
            List[ScrapeResult]: 所有页面的爬取结果列表
        """
        results = []
        
        if not context.pagination_enabled:
            result = await self.scrape(context)
            return [result]
        
        if context.pagination_type == "click":
            results = await self._scrape_click_pagination(context)
        elif context.pagination_type == "scroll":
            results = await self._scrape_scroll_pagination(context)
        else:
            # 默认使用URL分页
            result = await self.scrape(context)
            results = [result]
        
        return results
    
    async def _scrape_click_pagination(
        self, 
        context: ScrapeContext
    ) -> List[ScrapeResult]:
        """点击分页爬取"""
        results = []
        next_selector = context.selectors.get("next_page", ".next-page")
        
        for page in range(context.max_pages):
            # 爬取当前页
            result = await self.scrape(context)
            results.append(result)
            
            if not result.success or not result.extracted_items:
                break
            
            # 点击下一页
            clicked = await self._click_element(next_selector)
            if not clicked:
                break
            
            await asyncio.sleep(self.delay)
        
        return results
    
    async def _scrape_scroll_pagination(
        self, 
        context: ScrapeContext
    ) -> List[ScrapeResult]:
        """滚动分页爬取"""
        results = []
        seen_items = set()
        
        for _ in range(context.max_pages):
            # 爬取当前可见内容
            result = await self.scrape(context)
            
            # 过滤已见内容
            new_items = []
            for item in result.extracted_items:
                item_key = str(item)  # 简单去重
                if item_key not in seen_items:
                    seen_items.add(item_key)
                    new_items.append(item)
            
            if not new_items:
                break
            
            result.extracted_items = new_items
            results.append(result)
            
            # 滚动加载更多
            await self._scroll_page("down")
            await asyncio.sleep(self.delay)
        
        return results
    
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
        # 实际实现中会使用 mcp_chrome-devtools_evaluate_script 执行JS提取
        # 或使用 mcp_chrome-devtools_take_snapshot 获取页面快照后解析
        
        # 这里返回模拟数据
        items = []
        
        # 模拟提取逻辑
        if selectors.get("question_item"):
            items.append({
                "text": "示例题目内容",
                "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
                "answer": "A",
            })
        
        return items
    
    async def health_check(self) -> bool:
        """健康检查
        
        Returns:
            bool: 服务是否可用
        """
        try:
            # 检查MCP浏览器是否可用
            # 实际实现中会调用 mcp_chrome-devtools_list_pages
            return True
        except Exception:
            return False
    
    async def login(
        self,
        login_url: str,
        username_selector: str,
        password_selector: str,
        submit_selector: str,
        username: str,
        password: str,
    ) -> bool:
        """执行登录操作
        
        Args:
            login_url: 登录页面URL
            username_selector: 用户名输入框选择器
            password_selector: 密码输入框选择器
            submit_selector: 提交按钮选择器
            username: 用户名
            password: 密码
            
        Returns:
            bool: 是否登录成功
        """
        try:
            # 导航到登录页
            await self._navigate(login_url)
            await asyncio.sleep(self.delay)
            
            # 填写用户名
            await self._fill_input(username_selector, username)
            
            # 填写密码
            await self._fill_input(password_selector, password)
            
            # 点击提交
            await self._click_element(submit_selector)
            
            # 等待登录完成
            await asyncio.sleep(2)
            
            return True
            
        except Exception:
            return False
    
    async def close(self):
        """关闭浏览器"""
        # 实际实现中会调用 mcp_chrome-devtools_close_page
        self._page_id = None


class MCPScraperFactory:
    """MCP爬虫工厂"""
    
    @staticmethod
    def create(
        timeout: Optional[int] = None,
        headless: Optional[bool] = None,
        delay: Optional[float] = None,
    ) -> MCPScraperAdapter:
        """创建MCP爬虫适配器
        
        使用配置文件的默认值
        """
        return MCPScraperAdapter(
            timeout=timeout or getattr(settings, "MCP_BROWSER_TIMEOUT", 60),
            headless=headless if headless is not None else getattr(settings, "MCP_BROWSER_HEADLESS", True),
            delay=delay or getattr(settings, "SCRAPER_REQUEST_DELAY", 1.0),
        )
