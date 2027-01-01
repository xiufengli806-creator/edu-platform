import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.deps import get_db
from app.main import app
from app.models.base import Base


from app.models.scraper import ScrapeTask, ScrapeResult, ScraperSite


# Test database URL
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db():
    # Create tables
    Base.metadata.create_all(bind=engine)
    yield TestingSessionLocal()
    # Drop tables
    Base.metadata.drop_all(bind=engine)


# ============ Scraper Test Fixtures ============

@pytest.fixture
def sample_scrape_task(db):
    """Create a sample scrape task for testing"""
    from datetime import datetime
    task = ScrapeTask(
        id="test-task-001",
        task_type="question",
        target_url="https://example.com/questions",
        source_site="example",
        scraper_type="http",
        status="pending",
        config={"selectors": {"question": ".question"}},
        created_at=datetime.utcnow().isoformat(),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@pytest.fixture
def sample_scrape_result(db, sample_scrape_task):
    """Create a sample scrape result for testing"""
    from datetime import datetime
    result = ScrapeResult(
        id="test-result-001",
        task_id=sample_scrape_task.id,
        source_url="https://example.com/questions/1",
        raw_content="<html>Test content</html>",
        parsed_data={"question": "What is 2+2?", "answer": "4"},
        target_type="question",
        ai_confidence=0.85,
        status="pending",
        created_at=datetime.utcnow().isoformat(),
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


@pytest.fixture
def sample_scraper_site(db):
    """Create a sample scraper site for testing"""
    from datetime import datetime
    site = ScraperSite(
        id="test-site-001",
        name="Test Site",
        domain="test.com",
        site_type="question",
        scraper_type="http",
        config={"selectors": {"question": ".q"}},
        enabled=True,
        created_at=datetime.utcnow().isoformat(),
        updated_at=datetime.utcnow().isoformat(),
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


@pytest.fixture
def mock_http_scraper():
    """Create a mock HTTP scraper for testing"""
    from unittest.mock import AsyncMock
    from app.scraper_services.http_adapter import HTTPScraperAdapter
    
    scraper = AsyncMock(spec=HTTPScraperAdapter)
    scraper.scrape = AsyncMock(return_value=AsyncMock(
        success=True,
        raw_content="<html>Mock content</html>",
        page_title="Mock Title",
        response_status=200,
        extracted_items=[],
    ))
    return scraper


@pytest.fixture
def mock_mcp_scraper():
    """Create a mock MCP scraper for testing"""
    from unittest.mock import AsyncMock
    from app.scraper_services.mcp_adapter import MCPScraperAdapter
    
    scraper = AsyncMock(spec=MCPScraperAdapter)
    scraper.scrape = AsyncMock(return_value=AsyncMock(
        success=True,
        raw_content="<html>Mock MCP content</html>",
        page_title="Mock MCP Title",
        response_status=200,
        extracted_items=[],
    ))
    return scraper


@pytest.fixture
def mock_ai_parser():
    """Create a mock AI parser for testing"""
    from unittest.mock import AsyncMock
    from app.scraper_services.ai_parser import AIContentParser
    
    parser = AsyncMock(spec=AIContentParser)
    parser.parse_questions = AsyncMock(return_value=[
        AsyncMock(
            question_type="choice",
            content={"text": "What is 2+2?", "options": ["3", "4", "5"]},
            answer={"correct": "B"},
            confidence=0.9,
        )
    ])
    parser.parse_knowledge = AsyncMock(return_value=AsyncMock(
        name="Test Knowledge",
        description="Test description",
        confidence=0.85,
    ))
    return parser


@pytest.fixture(scope="function")
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    from httpx import AsyncClient
    from starlette.testclient import TestClient

    with TestClient(app) as c:
        yield c
