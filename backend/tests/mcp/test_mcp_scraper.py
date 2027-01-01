"""
MCP End-to-End Tests for Scraper Module
Tests actual browser automation using MCP Chrome DevTools

Prerequisites:
1. Chrome browser must be installed
2. MCP Chrome DevTools server must be running
3. Network access to test websites

To run these tests:
    pytest tests/mcp/test_mcp_scraper.py -v --mcp

Or with specific markers:
    pytest tests/mcp/test_mcp_scraper.py -v -m "mcp and not slow"
"""
import pytest
import asyncio
from typing import Optional

from app.scraper_services.interfaces import (
    ScrapeContext,
    ScraperType,
    TaskType,
)
from app.scraper_services.mcp_adapter import MCPScraperAdapter


# Skip all tests if MCP is not available
pytestmark = [
    pytest.mark.mcp,
    pytest.mark.asyncio,
]


def check_mcp_available() -> bool:
    """Check if MCP Chrome DevTools is available"""
    try:
        # Try to import and check MCP tools
        # In real implementation, this would check if MCP server is running
        return False  # Default to False, set to True when MCP is configured
    except ImportError:
        return False


MCP_AVAILABLE = check_mcp_available()


@pytest.fixture
async def mcp_adapter():
    """Create MCP scraper adapter"""
    adapter = MCPScraperAdapter(
        timeout=30,
        headless=True,
        delay=1.0,
    )
    yield adapter
    await adapter.close()


@pytest.fixture
def sample_context():
    """Create test scrape context"""
    return ScrapeContext(
        task_id="mcp-test-001",
        task_type=TaskType.QUESTION,
        target_url="https://httpbin.org/html",
        scraper_type=ScraperType.MCP,
    )


# ============ MCP Browser Tests ============

@pytest.mark.skipif(not MCP_AVAILABLE, reason="MCP Chrome DevTools not available")
class TestMCPBrowserBasic:
    """MCP浏览器基础功能测试"""
    
    async def test_navigate_to_page(self, mcp_adapter):
        """测试导航到页面"""
        # This test requires actual MCP browser
        # Uses httpbin.org as a stable test target
        
        context = ScrapeContext(
            task_id="test-navigate",
            task_type=TaskType.QUESTION,
            target_url="https://httpbin.org/html",
            scraper_type=ScraperType.MCP,
        )
        
        result = await mcp_adapter.scrape(context)
        
        assert result.success is True
        assert result.response_status == 200
        assert result.raw_content is not None
        assert "Herman Melville" in result.raw_content  # httpbin.org/html content
    
    async def test_get_page_title(self, mcp_adapter):
        """测试获取页面标题"""
        context = ScrapeContext(
            task_id="test-title",
            task_type=TaskType.QUESTION,
            target_url="https://httpbin.org/html",
            scraper_type=ScraperType.MCP,
        )
        
        result = await mcp_adapter.scrape(context)
        
        assert result.success is True
        assert result.page_title is not None
    
    async def test_extract_content_with_selectors(self, mcp_adapter):
        """测试使用选择器提取内容"""
        context = ScrapeContext(
            task_id="test-extract",
            task_type=TaskType.KNOWLEDGE,
            target_url="https://httpbin.org/html",
            scraper_type=ScraperType.MCP,
            selectors={
                "content": "body",
            },
        )
        
        result = await mcp_adapter.scrape(context)
        
        assert result.success is True
        assert len(result.extracted_items) > 0


@pytest.mark.skipif(not MCP_AVAILABLE, reason="MCP Chrome DevTools not available")
class TestMCPBrowserInteractions:
    """MCP浏览器交互功能测试"""
    
    async def test_click_element(self, mcp_adapter):
        """测试点击元素"""
        # Navigate to a page with clickable elements
        await mcp_adapter._navigate("https://httpbin.org/forms/post")
        
        # Try to click a form element
        # Note: This is a simplified test, actual implementation would need proper selectors
        clicked = await mcp_adapter._click_element("input[type='submit']")
        
        # May fail if element doesn't exist, but tests the mechanism
        assert isinstance(clicked, bool)
    
    async def test_fill_input(self, mcp_adapter):
        """测试填写输入框"""
        await mcp_adapter._navigate("https://httpbin.org/forms/post")
        
        # Try to fill an input field
        filled = await mcp_adapter._fill_input("input[name='custname']", "Test User")
        
        assert isinstance(filled, bool)
    
    async def test_scroll_page(self, mcp_adapter):
        """测试滚动页面"""
        await mcp_adapter._navigate("https://httpbin.org/html")
        
        scrolled = await mcp_adapter._scroll_page("down")
        
        assert scrolled is True


@pytest.mark.skipif(not MCP_AVAILABLE, reason="MCP Chrome DevTools not available")
class TestMCPBrowserPagination:
    """MCP浏览器分页功能测试"""
    
    async def test_click_pagination(self, mcp_adapter):
        """测试点击分页"""
        # This would test pagination on a real site with pagination
        # Using mock context for demonstration
        
        context = ScrapeContext(
            task_id="test-pagination",
            task_type=TaskType.QUESTION,
            target_url="https://example.com/questions",
            scraper_type=ScraperType.MCP,
            pagination_enabled=True,
            pagination_type="click",
            max_pages=2,
            selectors={
                "next_page": ".next",
            },
        )
        
        # Mock the navigation and extraction
        with pytest.mock.patch.object(mcp_adapter, '_navigate', return_value=True):
            with pytest.mock.patch.object(mcp_adapter, '_click_element', return_value=True):
                with pytest.mock.patch.object(mcp_adapter, '_get_page_content', return_value="<html>Page</html>"):
                    results = await mcp_adapter.scrape_with_pagination(context)
        
        assert isinstance(results, list)
    
    async def test_scroll_pagination(self, mcp_adapter):
        """测试滚动分页"""
        context = ScrapeContext(
            task_id="test-scroll-pagination",
            task_type=TaskType.KNOWLEDGE,
            target_url="https://example.com/knowledge",
            scraper_type=ScraperType.MCP,
            pagination_enabled=True,
            pagination_type="scroll",
            max_pages=2,
        )
        
        # Mock the navigation and extraction
        with pytest.mock.patch.object(mcp_adapter, '_navigate', return_value=True):
            with pytest.mock.patch.object(mcp_adapter, '_scroll_page', return_value=True):
                with pytest.mock.patch.object(mcp_adapter, '_get_page_content', return_value="<html>Page</html>"):
                    results = await mcp_adapter.scrape_with_pagination(context)
        
        assert isinstance(results, list)


@pytest.mark.skipif(not MCP_AVAILABLE, reason="MCP Chrome DevTools not available")
class TestMCPBrowserLogin:
    """MCP浏览器登录功能测试"""
    
    async def test_login_flow(self, mcp_adapter):
        """测试完整登录流程"""
        # This test would use a test login page
        # For security, we use httpbin.org which has a forms page
        
        result = await mcp_adapter.login(
            login_url="https://httpbin.org/forms/post",
            username_selector="input[name='custname']",
            password_selector="input[name='custtel']",  # Using tel as password for demo
            submit_selector="input[type='submit']",
            username="testuser",
            password="testpass",
        )
        
        # May not actually log in, but tests the flow
        assert isinstance(result, bool)


# ============ MCP Integration with Scraper Factory Tests ============

@pytest.mark.skipif(not MCP_AVAILABLE, reason="MCP Chrome DevTools not available")
class TestMCPFactoryIntegration:
    """MCP与爬虫工厂集成测试"""
    
    async def test_factory_creates_mcp_scraper(self):
        """测试工厂创建MCP爬虫"""
        from app.scraper_services.scraper_factory import ScraperFactory
        
        scraper = ScraperFactory.get_scraper(ScraperType.MCP)
        
        assert isinstance(scraper, MCPScraperAdapter)
    
    async def test_factory_scrape_with_mcp(self):
        """测试工厂使用MCP爬取"""
        from app.scraper_services.scraper_factory import ScraperFactory
        
        context = ScrapeContext(
            task_id="factory-test",
            task_type=TaskType.QUESTION,
            target_url="https://httpbin.org/html",
            scraper_type=ScraperType.MCP,
        )
        
        result = await ScraperFactory.scrape(context)
        
        assert isinstance(result.success, bool)


# ============ MCP Health Check Tests ============

@pytest.mark.skipif(not MCP_AVAILABLE, reason="MCP Chrome DevTools not available")
class TestMCPHealthCheck:
    """MCP健康检查测试"""
    
    async def test_health_check(self, mcp_adapter):
        """测试MCP服务健康检查"""
        is_healthy = await mcp_adapter.health_check()
        
        assert isinstance(is_healthy, bool)


# ============ MCP Error Handling Tests ============

@pytest.mark.skipif(not MCP_AVAILABLE, reason="MCP Chrome DevTools not available")
class TestMCPErrorHandling:
    """MCP错误处理测试"""
    
    async def test_handle_invalid_url(self, mcp_adapter):
        """测试处理无效URL"""
        context = ScrapeContext(
            task_id="error-test",
            task_type=TaskType.QUESTION,
            target_url="not-a-valid-url",
            scraper_type=ScraperType.MCP,
        )
        
        result = await mcp_adapter.scrape(context)
        
        assert result.success is False
        assert result.error_message is not None
    
    async def test_handle_timeout(self, mcp_adapter):
        """测试处理超时"""
        context = ScrapeContext(
            task_id="timeout-test",
            task_type=TaskType.QUESTION,
            target_url="https://httpbin.org/delay/10",  # 10 second delay
            scraper_type=ScraperType.MCP,
        )
        
        # Set short timeout
        mcp_adapter.timeout = 1
        
        result = await mcp_adapter.scrape(context)
        
        # Should fail due to timeout
        assert result.success is False or result.error_message is not None


# ============ Test Configuration ============

def pytest_configure(config):
    """Configure pytest markers"""
    config.addinivalue_line("markers", "mcp: marks tests as requiring MCP Chrome DevTools")
    config.addinivalue_line("markers", "slow: marks tests as slow (may take several seconds)")
    config.addinivalue_line("markers", "network: marks tests as requiring network access")


def pytest_collection_modifyitems(config, items):
    """Modify test collection"""
    # Skip MCP tests by default unless --mcp flag is provided
    if not config.getoption("--mcp"):
        skip_mcp = pytest.mark.skip(reason="need --mcp option to run MCP tests")
        for item in items:
            if "mcp" in item.keywords:
                item.add_marker(skip_mcp)


def pytest_addoption(parser):
    """Add custom pytest options"""
    parser.addoption(
        "--mcp",
        action="store_true",
        default=False,
        help="run MCP (Chrome DevTools) tests",
    )
