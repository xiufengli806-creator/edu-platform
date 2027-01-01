"""
Unit tests for scraper services module
Tests HTTP adapter, MCP adapter, AI parser, and factory
"""
import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
import asyncio

from app.scraper_services.interfaces import (
    ScrapeContext,
    ScrapeResult,
    ScraperType,
    TaskType,
)
from app.scraper_services.http_adapter import HTTPScraperAdapter
from app.scraper_services.mcp_adapter import MCPScraperAdapter
from app.scraper_services.ai_parser import AIContentParser, MockContentParser
from app.scraper_services.scraper_factory import ScraperFactory


# ============ HTTP Scraper Adapter Tests ============

class TestHTTPScraperAdapter:
    """HTTP爬虫适配器单元测试"""
    
    @pytest.fixture
    def http_adapter(self):
        """创建HTTP适配器实例"""
        return HTTPScraperAdapter(
            timeout=10,
            max_retries=2,
            delay=0.1,
        )
    
    @pytest.fixture
    def sample_context(self):
        """创建测试上下文"""
        return ScrapeContext(
            task_id="test-task-001",
            task_type=TaskType.QUESTION,
            target_url="https://example.com/questions",
            scraper_type=ScraperType.HTTP,
        )
    
    @pytest.mark.asyncio
    async def test_scrape_success(self, http_adapter, sample_context):
        """测试成功爬取"""
        # Mock httpx client
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = "<html><head><title>Test Page</title></head><body><h1>Test</h1></body></html>"
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(return_value=mock_response)
        
        with patch("app.scraper_services.http_adapter.httpx.AsyncClient", return_value=mock_client):
            result = await http_adapter.scrape(sample_context)
        
        assert result.success is True
        assert result.response_status == 200
        assert result.page_title == "Test Page"
    
    @pytest.mark.asyncio
    async def test_scrape_failure(self, http_adapter, sample_context):
        """测试爬取失败"""
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(side_effect=Exception("Connection error"))
        
        with patch("app.scraper_services.http_adapter.httpx.AsyncClient", return_value=mock_client):
            result = await http_adapter.scrape(sample_context)
        
        assert result.success is False
        assert "Connection error" in result.error_message
    
    @pytest.mark.asyncio
    async def test_extract_content(self, http_adapter):
        """测试内容提取"""
        html = """
        <html>
            <body>
                <div class="question-list">
                    <div class="question-item">
                        <div class="question-text">What is 2+2?</div>
                        <div class="options">A. 3</div>
                        <div class="options">B. 4</div>
                        <div class="answer">B</div>
                    </div>
                </div>
            </body>
        </html>
        """
        
        selectors = {
            "question_list": ".question-list",
            "question_text": ".question-text",
            "options": ".options",
            "answer": ".answer",
        }
        
        items = await http_adapter.extract_content(html, selectors)
        
        assert len(items) == 1
        assert items[0]["text"] == "What is 2+2?"
        assert items[0]["answer"] == "B"
    
    @pytest.mark.asyncio
    async def test_rate_limit(self, http_adapter):
        """测试请求限速"""
        start_time = asyncio.get_event_loop().time()
        await http_adapter._rate_limit()
        await http_adapter._rate_limit()
        elapsed = asyncio.get_event_loop().time() - start_time
        
        # 两次请求间隔应至少为delay
        assert elapsed >= http_adapter.delay


# ============ MCP Scraper Adapter Tests ============

class TestMCPScraperAdapter:
    """MCP爬虫适配器单元测试"""
    
    @pytest.fixture
    def mcp_adapter(self):
        """创建MCP适配器实例"""
        return MCPScraperAdapter(
            timeout=30,
            headless=True,
            delay=0.1,
        )
    
    @pytest.fixture
    def sample_context(self):
        """创建测试上下文"""
        return ScrapeContext(
            task_id="test-task-002",
            task_type=TaskType.KNOWLEDGE,
            target_url="https://example.com/knowledge",
            scraper_type=ScraperType.MCP,
        )
    
    @pytest.mark.asyncio
    async def test_scrape_mock(self, mcp_adapter, sample_context):
        """测试MCP爬取（模拟）"""
        # 由于MCP工具需要实际浏览器，这里使用mock
        with patch.object(mcp_adapter, '_navigate', return_value=True):
            with patch.object(mcp_adapter, '_get_page_content', return_value="<html>Mock content</html>"):
                with patch.object(mcp_adapter, '_get_page_title', return_value="Mock Title"):
                    result = await mcp_adapter.scrape(sample_context)
        
        assert result.success is True
        assert result.raw_content == "<html>Mock content</html>"
        assert result.page_title == "Mock Title"
    
    @pytest.mark.asyncio
    async def test_login(self, mcp_adapter):
        """测试登录功能"""
        with patch.object(mcp_adapter, '_navigate', return_value=True):
            with patch.object(mcp_adapter, '_fill_input', return_value=True):
                with patch.object(mcp_adapter, '_click_element', return_value=True):
                    result = await mcp_adapter.login(
                        login_url="https://example.com/login",
                        username_selector="#username",
                        password_selector="#password",
                        submit_selector="#submit",
                        username="testuser",
                        password="testpass",
                    )
        
        assert result is True


# ============ AI Parser Tests ============

class TestAIContentParser:
    """AI内容解析器单元测试"""
    
    @pytest.fixture
    def ai_parser(self):
        """创建AI解析器实例"""
        return AIContentParser(
            api_key="",
            model="gpt-4",
        )
    
    @pytest.mark.asyncio
    async def test_parse_questions_mock(self, ai_parser):
        """测试试题解析（模拟）"""
        raw_content = """
        1. What is 2+2?
        A. 3
        B. 4
        C. 5
        D. 6
        Answer: B
        """
        
        result = await ai_parser.parse_questions(raw_content, "https://example.com")
        
        # 由于API Key为空，返回模拟数据
        assert len(result) >= 1
        assert result[0].question_type == "choice"
        assert result[0].confidence > 0
    
    @pytest.mark.asyncio
    async def test_parse_knowledge_mock(self, ai_parser):
        """测试知识点解析（模拟）"""
        raw_content = "This is a knowledge point about English grammar."
        
        result = await ai_parser.parse_knowledge(raw_content, "https://example.com")
        
        # 由于API Key为空，返回模拟数据
        assert result.name is not None
        assert result.confidence > 0
    
    def test_clean_html(self, ai_parser):
        """测试HTML清理"""
        html = """
        <html>
            <script>alert('test');</script>
            <body>
                <p>Hello World</p>
            </body>
        </html>
        """
        
        text = ai_parser._clean_html(html)
        
        assert "<script>" not in text
        assert "<html>" not in text
        assert "Hello World" in text
    
    def test_split_questions(self, ai_parser):
        """测试试题分割"""
        text = """
        1. First question?
        A. Option A
        B. Option B
        2. Second question?
        A. Option C
        B. Option D
        """
        
        questions = ai_parser._split_questions(text)
        
        assert len(questions) >= 1
    
    def test_parse_json_response(self, ai_parser):
        """测试JSON响应解析"""
        # 测试标准JSON
        response1 = '{"key": "value"}'
        result1 = ai_parser._parse_json_response(response1)
        assert result1 == {"key": "value"}
        
        # 测试带代码块的JSON
        response2 = '```json\n{"key": "value"}\n```'
        result2 = ai_parser._parse_json_response(response2)
        assert result2 == {"key": "value"}
        
        # 测试无效JSON
        response3 = "invalid json"
        result3 = ai_parser._parse_json_response(response3)
        assert result3 is None


# ============ Mock Parser Tests ============

class TestMockContentParser:
    """模拟内容解析器单元测试"""
    
    @pytest.fixture
    def mock_parser(self):
        """创建模拟解析器实例"""
        return MockContentParser()
    
    @pytest.mark.asyncio
    async def test_parse_questions(self, mock_parser):
        """测试模拟试题解析"""
        result = await mock_parser.parse_questions("any content", "https://example.com")
        
        assert len(result) == 1
        assert result[0].question_type == "choice"
        assert result[0].confidence == 0.8
    
    @pytest.mark.asyncio
    async def test_parse_knowledge(self, mock_parser):
        """测试模拟知识点解析"""
        result = await mock_parser.parse_knowledge("any content", "https://example.com")
        
        assert result.name == "示例知识点"
        assert result.confidence == 0.8


# ============ Scraper Factory Tests ============

class TestScraperFactory:
    """爬虫工厂单元测试"""
    
    def setup_method(self):
        """每个测试前重置工厂"""
        ScraperFactory.reset()
    
    def test_get_http_scraper(self):
        """测试获取HTTP爬虫"""
        scraper = ScraperFactory.get_scraper(ScraperType.HTTP)
        
        assert isinstance(scraper, HTTPScraperAdapter)
    
    def test_get_mcp_scraper(self):
        """测试获取MCP爬虫"""
        scraper = ScraperFactory.get_scraper(ScraperType.MCP)
        
        assert isinstance(scraper, MCPScraperAdapter)
    
    def test_get_scraper_for_context(self):
        """测试根据上下文获取爬虫"""
        context = ScrapeContext(
            task_id="test",
            task_type=TaskType.QUESTION,
            target_url="https://example.com",
            scraper_type=ScraperType.HTTP,
        )
        
        scraper = ScraperFactory.get_scraper_for_context(context)
        
        assert isinstance(scraper, HTTPScraperAdapter)
    
    def test_scraper_singleton(self):
        """测试爬虫单例模式"""
        scraper1 = ScraperFactory.get_scraper(ScraperType.HTTP)
        scraper2 = ScraperFactory.get_scraper(ScraperType.HTTP)
        
        assert scraper1 is scraper2
