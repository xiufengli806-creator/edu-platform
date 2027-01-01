"""
HTTP Scraper Adapter
Implements web scraping using HTTP requests with httpx and BeautifulSoup
"""
import asyncio
import time
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin, urlparse, parse_qs, urlencode

import httpx
from bs4 import BeautifulSoup

from app.scraper_services.interfaces import (
    IScraperService,
    ScrapeContext,
    ScrapeResult,
    ScraperType,
)
from app.core.config import settings


class HTTPScraperAdapter(IScraperService):
    """HTTP爬虫适配器
    
    使用httpx进行异步HTTP请求，BeautifulSoup解析HTML
    支持请求限速、重试、代理等配置
    """
    
    # 默认请求头
    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
    }
    
    def __init__(
        self,
        timeout: int = 30,
        max_retries: int = 3,
        delay: float = 1.0,
        proxy: Optional[str] = None,
    ):
        """初始化HTTP爬虫适配器
        
        Args:
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
            delay: 请求间隔时间（秒）
            proxy: 代理地址
        """
        self.timeout = timeout
        self.max_retries = max_retries
        self.delay = delay
        self.proxy = proxy
        self._last_request_time = 0.0
    
    async def _create_client(self) -> httpx.AsyncClient:
        """创建HTTP客户端"""
        headers = {**self.DEFAULT_HEADERS}
        
        client_kwargs = {
            "timeout": httpx.Timeout(self.timeout),
            "headers": headers,
            "follow_redirects": True,
        }
        
        if self.proxy:
            client_kwargs["proxies"] = {"http://": self.proxy, "https://": self.proxy}
        
        return httpx.AsyncClient(**client_kwargs)
    
    async def _rate_limit(self):
        """请求限速"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.delay:
            await asyncio.sleep(self.delay - elapsed)
        self._last_request_time = time.time()
    
    async def _fetch_with_retry(
        self,
        client: httpx.AsyncClient,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        cookies: Optional[Dict[str, str]] = None,
    ) -> tuple[int, str, float]:
        """带重试的请求
        
        Returns:
            tuple: (status_code, content, response_time_ms)
        """
        last_error = None
        
        for attempt in range(self.max_retries):
            try:
                await self._rate_limit()
                
                start_time = time.time()
                response = await client.get(
                    url,
                    headers=headers,
                    cookies=cookies,
                )
                response_time = (time.time() - start_time) * 1000
                
                return response.status_code, response.text, response_time
                
            except httpx.TimeoutException as e:
                last_error = f"Timeout: {str(e)}"
            except httpx.NetworkError as e:
                last_error = f"Network error: {str(e)}"
            except Exception as e:
                last_error = f"Error: {str(e)}"
            
            if attempt < self.max_retries - 1:
                await asyncio.sleep(self.delay * (attempt + 1))
        
        raise RuntimeError(f"Failed after {self.max_retries} retries: {last_error}")
    
    async def scrape(self, context: ScrapeContext) -> ScrapeResult:
        """爬取单个页面
        
        Args:
            context: 爬取上下文
            
        Returns:
            ScrapeResult: 爬取结果
        """
        result = ScrapeResult(url=context.target_url)
        
        try:
            async with await self._create_client() as client:
                # 合并请求头和cookies
                headers = {**context.headers}
                cookies = context.cookies or {}
                
                status_code, content, response_time = await self._fetch_with_retry(
                    client, context.target_url, headers, cookies
                )
                
                result.response_status = status_code
                result.response_time = response_time
                result.raw_content = content
                
                if status_code == 200:
                    result.success = True
                    # 提取页面标题
                    soup = BeautifulSoup(content, "html.parser")
                    title_tag = soup.find("title")
                    result.page_title = title_tag.get_text(strip=True) if title_tag else None
                    
                    # 提取内容项
                    if context.selectors:
                        result.extracted_items = await self.extract_content(
                            content, context.selectors
                        )
                else:
                    result.success = False
                    result.error_message = f"HTTP {status_code}"
                    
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
            # 无分页，只爬取单页
            result = await self.scrape(context)
            return [result]
        
        if context.pagination_type == "url":
            results = await self._scrape_url_pagination(context)
        elif context.pagination_type == "click":
            # URL分页不支持click类型，回退到单页
            result = await self.scrape(context)
            results = [result]
        else:
            result = await self.scrape(context)
            results = [result]
        
        return results
    
    async def _scrape_url_pagination(
        self, 
        context: ScrapeContext
    ) -> List[ScrapeResult]:
        """URL参数分页爬取"""
        results = []
        parsed_url = urlparse(context.target_url)
        base_url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"
        existing_params = dict(parse_qs(parsed_url.query))
        
        for page in range(context.start_page, context.start_page + context.max_pages):
            # 构建分页URL
            params = existing_params.copy()
            params[context.page_param] = [str(page)]
            page_url = f"{base_url}?{urlencode(params, doseq=True)}"
            
            # 创建页面上下文
            page_context = ScrapeContext(
                task_id=context.task_id,
                task_type=context.task_type,
                target_url=page_url,
                source_site=context.source_site,
                scraper_type=context.scraper_type,
                config=context.config,
                headers=context.headers,
                cookies=context.cookies,
                timeout=context.timeout,
                delay=context.delay,
                max_retries=context.max_retries,
                selectors=context.selectors,
            )
            
            result = await self.scrape(page_context)
            results.append(result)
            
            # 如果没有提取到内容，可能已到最后一页
            if not result.extracted_items and page > context.start_page:
                break
            
            # 检查是否成功
            if not result.success:
                break
        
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
        soup = BeautifulSoup(html, "html.parser")
        items = []
        
        # 获取列表容器
        list_selector = selectors.get("question_list") or selectors.get("list")
        if list_selector:
            containers = soup.select(list_selector)
        else:
            containers = [soup]
        
        for container in containers:
            item = {}
            
            # 提取题干
            if selectors.get("question_text"):
                elem = container.select_one(selectors["question_text"])
                item["text"] = elem.get_text(strip=True) if elem else None
            
            # 提取选项
            if selectors.get("options"):
                elems = container.select(selectors["options"])
                item["options"] = [e.get_text(strip=True) for e in elems] if elems else []
            
            # 提取答案
            if selectors.get("answer"):
                elem = container.select_one(selectors["answer"])
                item["answer"] = elem.get_text(strip=True) if elem else None
            
            # 提取解析
            if selectors.get("analysis"):
                elem = container.select_one(selectors["analysis"])
                item["analysis"] = elem.get_text(strip=True) if elem else None
            
            # 提取知识点标题
            if selectors.get("knowledge_title"):
                elem = container.select_one(selectors["knowledge_title"])
                item["title"] = elem.get_text(strip=True) if elem else None
            
            # 提取知识点内容
            if selectors.get("knowledge_content"):
                elem = container.select_one(selectors["knowledge_content"])
                item["content"] = elem.get_text(strip=True) if elem else None
            
            # 如果有有效内容，添加到结果
            if any(v for v in item.values() if v):
                items.append(item)
        
        return items
    
    async def health_check(self) -> bool:
        """健康检查
        
        Returns:
            bool: 服务是否可用
        """
        try:
            async with await self._create_client() as client:
                response = await client.get("https://httpbin.org/status/200")
                return response.status_code == 200
        except Exception:
            return False


class HTTPScraperFactory:
    """HTTP爬虫工厂"""
    
    @staticmethod
    def create(
        timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
        delay: Optional[float] = None,
        proxy: Optional[str] = None,
    ) -> HTTPScraperAdapter:
        """创建HTTP爬虫适配器
        
        使用配置文件的默认值
        """
        return HTTPScraperAdapter(
            timeout=timeout or getattr(settings, "SCRAPER_TIMEOUT", 30),
            max_retries=max_retries or getattr(settings, "SCRAPER_MAX_RETRIES", 3),
            delay=delay or getattr(settings, "SCRAPER_REQUEST_DELAY", 1.0),
            proxy=proxy,
        )
