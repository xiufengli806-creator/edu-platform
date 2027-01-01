"""坏题挡在学生端之外（审计 F09 的接线回归）

覆盖三件事：
  1) 老师建题时，缺标准答案的题被挡在入库前
  2) 语法闯关抽题跳过已隔离（status='disabled'）的题
  3) 自动组卷真正应用了科目 + 下架过滤（此前 conditions 建了却没接到查询上）
"""
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.routers.grammar import _find_questions_for_topic
from app.core.database import get_db
from app.core.deps import get_current_user
from app.main import app as fastapi_app
from app.models.question import Question
from app.models.user import User, UserRole
from app.schemas.exam import AutoGenerateRequest
from app.services.exam_service import ExamService

pytestmark = pytest.mark.anyio


async def add_question(sess, **kw) -> Question:
    q = Question(
        id=kw.pop("id", None) or str(uuid.uuid4()),
        subject=kw.pop("subject", "EN"),
        question_type=kw.pop("question_type", "choice"),
        content=kw.pop("content", {"text": "选一个", "options": ["甲", "乙"]}),
        answer=kw.pop("answer", {"correct": "A"}),
        created_by=kw.pop("created_by", "system"),
        **kw,
    )
    async with sess() as db:
        db.add(q)
        await db.commit()
    return q


@pytest.fixture
async def teacher(sess):
    user = User(
        id=uuid.uuid4().hex[:36],
        username=f"t-{uuid.uuid4().hex[:6]}",
        hashed_password="x",
        role=UserRole.TEACHER.value,
        is_active=True,
    )
    async with sess() as db:
        db.add(user)
        await db.commit()
    return user


@pytest.fixture
async def tclient(sess, teacher):
    """带老师登录态的客户端（建题接口只开放给老师）"""

    async def _override_db():
        async with sess() as db:
            yield db

    fastapi_app.dependency_overrides[get_db] = _override_db
    fastapi_app.dependency_overrides[get_current_user] = lambda: teacher
    async with AsyncClient(transport=ASGITransport(app=fastapi_app), base_url="http://test") as c:
        yield c
    fastapi_app.dependency_overrides.clear()


class TestIngressGuard:
    async def test_create_rejects_question_without_answer(self, tclient):
        resp = await tclient.post(
            "/api/v1/questions",
            json={
                "subject": "EN",
                "question_type": "choice",
                "content": {"text": "city 的复数是？", "options": ["citys", "cities"]},
                "answer": {"correct": ""},
            },
        )
        assert resp.status_code == 400
        assert "结构" in resp.text

    async def test_create_accepts_complete_question(self, tclient):
        resp = await tclient.post(
            "/api/v1/questions",
            json={
                "subject": "EN",
                "question_type": "choice",
                "content": {"text": "city 的复数是？", "options": ["citys", "cities"]},
                "answer": {"correct": "B"},
                "analysis": "辅音字母+y 结尾，变 y 为 i 加 -es",
            },
        )
        assert resp.status_code == 201, resp.text


class TestServingPaths:
    @pytest.mark.parametrize("isolated_status", ["disabled", "pending"])
    async def test_grammar_challenge_skips_isolated(self, sess, isolated_status):
        good = await add_question(
            sess,
            content={"text": "选正确的一项", "options": ["citys", "cities"],
                     "grammar_topic_codes": ["noun_audit_x"]},
            answer={"correct": "B"},
        )
        isolated = await add_question(
            sess,
            content={"text": "已隔离的题", "options": ["citys", "cities"],
                     "grammar_topic_codes": ["noun_audit_x"]},
            answer={"correct": "B"}, status=isolated_status,
            disabled_reason="结构异常-缺少标准答案",
        )
        async with sess() as db:
            picked = await _find_questions_for_topic(db, "noun_audit_x", 5)
        assert [q.id for q in picked] == [good.id]
        assert isolated.id not in [q.id for q in picked]

    async def test_auto_generate_applies_subject_and_disabled_filter(self, sess, student):
        _user, sid = student
        good = await add_question(sess, subject="EN", created_by=sid)
        await add_question(sess, subject="EN", created_by=sid, status="disabled",
                           disabled_reason="结构异常-缺少标准答案")
        await add_question(sess, subject="EN", created_by=sid, status="pending")
        await add_question(sess, subject="MA", created_by=sid)

        async with sess() as db:
            exam = await ExamService.auto_generate(
                db,
                AutoGenerateRequest(title="F09 组卷校验", subject="EN",
                                    choice_count=5, fill_blank_count=0, short_answer_count=0),
                created_by=sid,
            )
            ids = [q.question_id for q in exam.questions]
        assert ids == [good.id]
