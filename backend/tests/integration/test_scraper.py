"""
Integration tests for scraper API endpoints.
Tests CRUD operations for scrape tasks, results, and sites.
"""
import pytest
from datetime import datetime

from app.main import app
from app.core.security import get_password_hash
from app.core.database import get_db
from app.models.user import User, UserRole
from app.models.scraper import ScrapeTask, ScrapeResult, ScraperSite
from app.models.base import Base
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db():
    """Create test database session"""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db):
    """Create test client with database override"""
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    from starlette.testclient import TestClient
    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.fixture
def admin_user(db):
    """Create an admin user"""
    user = User(
        id="admin-001",
        username="admin",
        email="admin@example.com",
        hashed_password=get_password_hash("admin123"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def teacher_user(db):
    """Create a teacher user"""
    user = User(
        id="teacher-001",
        username="teacher",
        email="teacher@example.com",
        hashed_password=get_password_hash("teacher123"),
        role=UserRole.TEACHER,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def auth_headers(client, admin_user):
    """Get authentication headers for admin user"""
    response = client.post(
        "/api/v1/auth/login",
        data={"username": "admin", "password": "admin123"}
    )
    token = response.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_task(db, admin_user):
    """Create a sample scrape task"""
    task = ScrapeTask(
        id="task-001",
        task_type="question",
        target_url="https://example.com/questions",
        source_site="example",
        scraper_type="http",
        status="pending",
        config={"selectors": {"question": ".question"}},
        created_by=admin_user.id,
        created_at=datetime.utcnow().isoformat(),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@pytest.fixture
def sample_result(db, sample_task):
    """Create a sample scrape result"""
    result = ScrapeResult(
        id="result-001",
        task_id=sample_task.id,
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
def sample_site(db):
    """Create a sample scraper site"""
    site = ScraperSite(
        id="site-001",
        name="Example Site",
        domain="example.com",
        site_type="question",
        scraper_type="http",
        config={"selectors": {"question": ".question"}},
        enabled=True,
        created_at=datetime.utcnow().isoformat(),
        updated_at=datetime.utcnow().isoformat(),
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


# ============ Task API Tests ============

class TestScrapeTaskAPI:
    """爬虫任务API集成测试"""
    
    def test_list_tasks(self, client, auth_headers, sample_task):
        """测试获取任务列表"""
        response = client.get("/api/v1/scraper/tasks", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["total"] >= 1
        assert len(data["items"]) >= 1
        assert data["items"][0]["id"] == sample_task.id
    
    def test_list_tasks_with_filter(self, client, auth_headers, sample_task):
        """测试带过滤条件的任务列表"""
        response = client.get(
            "/api/v1/scraper/tasks?task_type=question&status=pending",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert all(item["task_type"] == "question" for item in data["items"])
    
    def test_get_task(self, client, auth_headers, sample_task):
        """测试获取单个任务"""
        response = client.get(
            f"/api/v1/scraper/tasks/{sample_task.id}",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["id"] == sample_task.id
        assert data["target_url"] == sample_task.target_url
    
    def test_get_task_not_found(self, client, auth_headers):
        """测试获取不存在的任务"""
        response = client.get(
            "/api/v1/scraper/tasks/non-existent-id",
            headers=auth_headers
        )
        
        assert response.status_code == 404
    
    def test_create_task(self, client, auth_headers):
        """测试创建任务"""
        task_data = {
            "task_type": "knowledge",
            "target_url": "https://example.com/knowledge",
            "scraper_type": "mcp",
            "source_site": "example",
            "config": {"selectors": {"title": "h1"}},
        }
        
        response = client.post(
            "/api/v1/scraper/tasks",
            json=task_data,
            headers=auth_headers
        )
        
        assert response.status_code == 201
        data = response.json()["data"]
        assert data["task_type"] == "knowledge"
        assert data["target_url"] == "https://example.com/knowledge"
        assert data["status"] == "pending"
    
    def test_create_task_unauthorized(self, client, teacher_user):
        """测试未授权创建任务"""
        # Login as teacher
        login_response = client.post(
            "/api/v1/auth/login",
            data={"username": "teacher", "password": "teacher123"}
        )
        token = login_response.json()["data"]["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        task_data = {
            "task_type": "question",
            "target_url": "https://example.com/questions",
        }
        
        response = client.post(
            "/api/v1/scraper/tasks",
            json=task_data,
            headers=headers
        )
        
        # Teacher should not have permission to create tasks
        assert response.status_code == 403 or response.status_code == 401
    
    def test_run_task(self, client, auth_headers, sample_task):
        """测试执行任务"""
        response = client.post(
            f"/api/v1/scraper/tasks/{sample_task.id}/run",
            headers=auth_headers
        )
        
        # Should return 200 even if task is already running or completed
        # because it uses background tasks
        assert response.status_code in [200, 400]
    
    def test_delete_task(self, client, auth_headers, sample_task):
        """测试删除任务"""
        response = client.delete(
            f"/api/v1/scraper/tasks/{sample_task.id}",
            headers=auth_headers
        )
        
        assert response.status_code == 204
        
        # Verify deletion
        get_response = client.get(
            f"/api/v1/scraper/tasks/{sample_task.id}",
            headers=auth_headers
        )
        assert get_response.status_code == 404


# ============ Result API Tests ============

class TestScrapeResultAPI:
    """爬取结果API集成测试"""
    
    def test_list_results(self, client, auth_headers, sample_result):
        """测试获取结果列表"""
        response = client.get("/api/v1/scraper/results", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["total"] >= 1
    
    def test_list_results_with_filter(self, client, auth_headers, sample_result):
        """测试带过滤条件的结果列表"""
        response = client.get(
            f"/api/v1/scraper/results?task_id={sample_result.task_id}",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert all(item["task_id"] == sample_result.task_id for item in data["items"])
    
    def test_get_result(self, client, auth_headers, sample_result):
        """测试获取单个结果"""
        response = client.get(
            f"/api/v1/scraper/results/{sample_result.id}",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["id"] == sample_result.id
        assert data["ai_confidence"] == 0.85
    
    def test_approve_result(self, client, auth_headers, sample_result):
        """测试审核通过结果"""
        response = client.post(
            f"/api/v1/scraper/results/{sample_result.id}/approve",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["status"] == "approved"
    
    def test_reject_result(self, client, auth_headers, sample_result):
        """测试审核拒绝结果"""
        reject_data = {
            "approved": False,
            "review_note": "Incorrect answer",
        }
        
        response = client.post(
            f"/api/v1/scraper/results/{sample_result.id}/reject",
            json=reject_data,
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["status"] == "rejected"
        assert data["review_note"] == "Incorrect answer"


# ============ Site API Tests ============

class TestScraperSiteAPI:
    """爬虫站点API集成测试"""
    
    def test_list_sites(self, client, auth_headers, sample_site):
        """测试获取站点列表"""
        response = client.get("/api/v1/scraper/sites", headers=auth_headers)
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert len(data) >= 1
        assert any(site["id"] == sample_site.id for site in data)
    
    def test_list_sites_with_filter(self, client, auth_headers, sample_site):
        """测试带过滤条件的站点列表"""
        response = client.get(
            "/api/v1/scraper/sites?enabled=true",
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert all(site["enabled"] for site in data)
    
    def test_create_site(self, client, auth_headers):
        """测试创建站点"""
        site_data = {
            "name": "New Site",
            "domain": "newsite.com",
            "site_type": "both",
            "scraper_type": "http",
            "config": {"selectors": {"question": ".q"}},
            "enabled": True,
        }
        
        response = client.post(
            "/api/v1/scraper/sites",
            json=site_data,
            headers=auth_headers
        )
        
        assert response.status_code == 201
        data = response.json()["data"]
        assert data["name"] == "New Site"
        assert data["domain"] == "newsite.com"
    
    def test_update_site(self, client, auth_headers, sample_site):
        """测试更新站点"""
        update_data = {
            "name": "Updated Site",
            "enabled": False,
        }
        
        response = client.patch(
            f"/api/v1/scraper/sites/{sample_site.id}",
            json=update_data,
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["name"] == "Updated Site"
        assert data["enabled"] is False
    
    def test_delete_site(self, client, auth_headers, sample_site):
        """测试删除站点"""
        response = client.delete(
            f"/api/v1/scraper/sites/{sample_site.id}",
            headers=auth_headers
        )
        
        assert response.status_code == 204
        
        # Verify deletion
        list_response = client.get("/api/v1/scraper/sites", headers=auth_headers)
        data = list_response.json()["data"]
        assert not any(site["id"] == sample_site.id for site in data)


# ============ Preview API Tests ============

class TestScraperPreviewAPI:
    """爬虫预览API集成测试"""
    
    def test_preview_url(self, client, auth_headers):
        """测试预览URL（使用mock）"""
        # This test uses mock data since we can't actually scrape in tests
        with pytest.skip("Requires actual HTTP request or mock"):
            response = client.post(
                "/api/v1/scraper/preview?url=https://httpbin.org/html",
                headers=auth_headers
            )
            
            assert response.status_code == 200
            data = response.json()["data"]
            assert "content_preview" in data
