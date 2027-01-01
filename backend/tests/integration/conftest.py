"""
词书相关的异步测试夹具

说明：仓库原有的 tests/conftest.py 用同步 Session 覆盖 get_db，异步接口跑不通（存量失败）。
这里给词书用例单独一套可用夹具：
  - 内存 SQLite（StaticPool 让同一连接跨语句可见）
  - httpx.AsyncClient + ASGITransport（不走 lifespan，绝不碰 backend/ai_learning.db）
  - 覆盖 get_db / get_current_user
"""
import json
import logging
import uuid
from datetime import datetime
from typing import Dict, List, Optional

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  # 全量模型注册进 Base.metadata
from app.core.database import get_db
from app.core.deps import get_current_user
from app.main import app as fastapi_app
from app.models.base import Base
from app.models.knowledge_point import KnowledgePoint
from app.models.user import User, UserRole
from app.models.vocab_book import VocabBook
from app.models.vocab_catalog import VocabEntry, VocabSeriesCatalog, VocabSeriesChapter
from app.models.vocab_series import VocabSeriesPlan
from app.services.vocab_catalog import seed_catalog

MEM_URL = "sqlite+aiosqlite:///:memory:"

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def _quiet_logs():
    """app.main 把 root logger 设成 DEBUG，建表/SQL 日志会淹没测试输出"""
    root = logging.getLogger()
    prev = root.level
    root.setLevel(logging.WARNING)
    yield
    root.setLevel(prev)


def error_message(response) -> str:
    """应用的 HTTPException 被统一成 {success:false, error:{code,message}} 信封"""
    body = response.json()
    return str(body.get("error", {}).get("message") or body.get("detail") or body)


@pytest.fixture
async def engine():
    eng = create_async_engine(
        MEM_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def sess(engine):
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture
async def student(sess):
    """一个学生账号（含 User 与 Student 档案），返回 (user, student_id)"""
    user = User(
        id=uuid.uuid4().hex[:36],
        username=f"vocab-{uuid.uuid4().hex[:6]}",
        hashed_password="x",
        role=UserRole.STUDENT.value,
        is_active=True,
    )
    sid = uuid.uuid4().hex[:36]
    from app.models.student import Student

    async with sess() as db:
        db.add(user)
        db.add(Student(id=sid, user_id=user.id, grade=3))
        await db.commit()
    return user, sid


@pytest.fixture
async def client(sess, student):
    """带登录态的 API 客户端"""
    user, _sid = student

    async def _override_db():
        async with sess() as db:
            yield db

    fastapi_app.dependency_overrides[get_db] = _override_db
    fastapi_app.dependency_overrides[get_current_user] = lambda: user
    async with AsyncClient(transport=ASGITransport(app=fastapi_app), base_url="http://test") as c:
        yield c
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
async def seeded(sess):
    """目录播种（powerup / scene 两本 legacy）"""
    async with sess() as db:
        await seed_catalog(db)
    return True


# ---------------- legacy 两本书的最小存量内容 ----------------

PU_ITEMS: List[Dict] = [
    {"text": "apple", "meaning": "苹果", "phonetic": "/ˈæpl/", "phrases": [{"phrase": "an apple", "meaning": "一个苹果"}]},
    {"text": "run", "meaning": "跑", "phonetic": "/rʌn/"},
    {"text": "I like apples", "meaning": "我喜欢苹果"},
]

SCENE_ITEMS: List[Dict] = [
    {"text": "cat", "meaning": "猫", "phonetic": "/kæt/"},
    {"text": "dog", "meaning": "狗", "phonetic": "/dɒɡ/"},
]


async def add_powerup_content(sess, level: str = "PU0", items: Optional[List[Dict]] = None) -> str:
    """写一条 EN/vocabulary 的知识点（PU 册的数据源），返回 knowledge_point_id"""
    kp = KnowledgePoint(
        id=uuid.uuid4().hex[:36],
        subject="EN",
        dimension="vocabulary",
        level=level,
        unit="U1",
        name=f"{level} 词汇",
        content_items=items if items is not None else PU_ITEMS,
    )
    async with sess() as db:
        db.add(kp)
        await db.commit()
    return kp.id


async def add_scene_book(sess, topic: str = "animals", name: str = "动物王国",
                         items: Optional[List[Dict]] = None) -> str:
    book = VocabBook(
        id=uuid.uuid4().hex[:36],
        name=name,
        topic=topic,
        category="nature",
        emoji="🐾",
        difficulty=1,
        description="测试用场景词书",
        content_items=json.dumps(items if items is not None else SCENE_ITEMS, ensure_ascii=False),
        word_count=len(items) if items is not None else len(SCENE_ITEMS),
    )
    async with sess() as db:
        db.add(book)
        await db.commit()
    return book.id


# ---------------- normalized 新词书内容 ----------------

async def add_normalized_series(sess, key: str = "primary", status: str = "published",
                                 chapters: int = 2, entries_per_chapter: int = 3) -> Dict:
    """直接建目录/分册/词条（等价导入器产物），返回 {catalog_id, chapter_ids, entry_ids}"""
    cat = VocabSeriesCatalog(
        id=uuid.uuid4().hex[:36],
        key=key,
        name=f"{key} 词书",
        description="测试词书",
        icon="📗",
        cover_theme="amber",
        source_type="normalized",
        sort_order=99,
        status=status,
        content_version="v0.1",
        source_name="测试词表",
        source_version="v0.1-test",
    )
    chapter_ids: List[str] = []
    entry_ids: List[str] = []
    gi = 0
    async with sess() as db:
        db.add(cat)
        for c in range(1, chapters + 1):
            ch = VocabSeriesChapter(
                id=uuid.uuid4().hex[:36],
                series_id=cat.id,
                code=f"c{c}",
                name=f"第 {c} 册",
                sort_order=c,
                difficulty=1,
                status="published",
                source_ref=f"c{c}",
            )
            db.add(ch)
            await db.flush()
            chapter_ids.append(ch.id)
            for e in range(1, entries_per_chapter + 1):
                gi += 1
                en = VocabEntry(
                    id=uuid.uuid4().hex[:36],
                    chapter_id=ch.id,
                    word=f"w{c}{e}",
                    normalized_word=f"w{c}{e}",
                    type="word",
                    phonetic="/x/",
                    meaning=f"第 {c} 册第 {e} 个",
                    sentences=[{"en": f"This is w{c}{e}.", "zh": "这是测试词。"}],
                    sort_order=e,
                    source_ref=f"TST:c{c}:{e:03d}",
                    content_version="v0.1",
                    batch_id=f"{key}-c{c}-b01",
                    status="published",
                )
                db.add(en)
                entry_ids.append(en.id)
        await db.commit()
    return {"catalog_id": cat.id, "chapter_ids": chapter_ids, "entry_ids": entry_ids,
            "total": gi, "created_at": datetime.utcnow().isoformat()}


async def add_entries(sess, chapter_id: str, items: List, start_order: int = 10,
                      code: str = "c1", status: str = "published") -> List[str]:
    """往已有分册追加词条（干扰项/多词性场景用），返回 entry_id 列表"""
    ids: List[str] = []
    async with sess() as db:
        for i, (word, meaning, etype) in enumerate(items):
            order = start_order + i
            en = VocabEntry(
                id=uuid.uuid4().hex[:36],
                chapter_id=chapter_id,
                word=word,
                normalized_word=word.lower(),
                type=etype,
                phonetic="/x/",
                meaning=meaning,
                sort_order=order,
                source_ref=f"TST:{code}:{order:03d}",
                status=status,
            )
            db.add(en)
            ids.append(en.id)
        await db.commit()
    return ids


async def set_entry_status(sess, entry_ids: List[str], status: str) -> None:
    """模拟内容变更（词条下架/复活）后的可见性"""
    async with sess() as db:
        for eid in entry_ids:
            row = await db.get(VocabEntry, eid)
            row.status = status
        await db.commit()


async def add_plan(sess, student_id: str, series_key: str, daily_words: int = 2,
                   completed_words: int = 0, total_words: int = 6,
                   last_chapter_id: Optional[str] = None) -> str:
    plan = VocabSeriesPlan(
        id=uuid.uuid4().hex[:36],
        student_id=student_id,
        series_key=series_key,
        daily_words=daily_words,
        total_words=total_words,
        completed_words=completed_words,
        last_chapter_id=last_chapter_id,
    )
    async with sess() as db:
        db.add(plan)
        await db.commit()
    return plan.id
