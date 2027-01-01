"""Exercise the performance feedback and revision endpoints against isolated SQLite data."""
import asyncio

import httpx
import pytest
from fastapi import FastAPI, Request
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.routers.submissions import router
from app.core.database import get_db
from app.core.deps import get_current_student, get_current_teacher, get_current_user
from app.models import Base, Student, User
from app.models.assignment import Assignment
from app.models.exam import Exam, ExamQuestion
from sqlalchemy import select
from app.models.question import Question, QuestionKnowledgePoint
from app.models.knowledge_point import KnowledgePoint
from app.models.submission import AnswerItem, Submission
from app.services.knowledge_atlas_service import get_atlas


@pytest.mark.parametrize(
    "code, prompt, original, excerpt, revised_text, revised_excerpt, criteria",
    [
        ("ZH-FDF021AA", "写一件事", "我们想了一个办法。", "一个办法",
         "我用硬纸板把尺子一点一点拨出来。", "硬纸板", ["sequence", "detail", "revision"]),
        ("ZH-ATLAS-2011-1B-O03", "模拟打电话并记录对话", "我说明天带剪刀。", "明天带剪刀",
         "我先介绍自己，再问对方能否带剪刀，最后确认由谁带。", "确认由谁带",
         ["delivery", "meaning_or_response", "retry"]),
        ("ZH-2B0D4B3D", "朗读静夜思并记录停顿", "我在举头后停顿。", "举头后",
         "我把举头望明月读成完整的一句，句末停顿。", "句末停顿",
         ["delivery", "meaning_or_response", "retry"]),
    ],
)
def test_revision_roundtrip_and_ownership(
    tmp_path, code, prompt, original, excerpt, revised_text, revised_excerpt, criteria
):
    async def run():
        engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'essays.db'}")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            async with sessions() as db:
                for name, role in (("owner", "teacher"), ("other", "teacher"), ("writer", "student"), ("peer", "student")):
                    db.add(User(id=name, username=name, role=role, hashed_password="fixture"))
                db.add_all([
                    Student(id="s", user_id="writer"), Student(id="p", user_id="peer"),
                    Assignment(id="a", title="习作", exam_id="exam", class_id="class", created_by="owner"),
                    Question(id="q", subject="ZH", question_type="essay", content={"text": prompt}, answer={}, created_by="owner", source="atlas:zh-oral-performance-review"),
                    KnowledgePoint(id="kp", subject="ZH", name="把事情写清楚", code=code),
                    QuestionKnowledgePoint(question_id="q", knowledge_point_id="kp"),
                    Exam(id="exam", title="习作", subject="ZH", created_by="owner"),
                    ExamQuestion(id="eq", exam_id="exam", question_id="q", score=10),
                    Submission(id="sub", assignment_id="a", student_id="s", status="draft"),
                ])
                await db.commit()

            app = FastAPI()
            app.include_router(router)

            async def session():
                async with sessions() as db:
                    yield db

            async def identity(request: Request):
                async with sessions() as db:
                    return await db.get(User, request.headers["x-fixture-user"])

            app.dependency_overrides.update({
                get_db: session, get_current_student: identity, get_current_teacher: identity, get_current_user: identity,
            })
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                async def post(path, user, **data):
                    return await client.post(f"/submissions/sub/{path}", headers={"x-fixture-user": user}, json=data)

                submitted = await post("submit", "writer", answers=[{"question_id": "q", "answer": original}])
                assert submitted.status_code == 200, submitted.text
                assert submitted.json()["status"] == "submitted"
                assert submitted.json()["graded_at"] is None
                assert "is_correct" not in submitted.json()["questions"][0]
                async with sessions() as db:
                    item = (await db.execute(select(AnswerItem))).scalar_one()
                    assert item.student_answer == original
                    assert item.score is None and item.is_correct is None and item.auto_graded == 0
                    assignment = await db.get(Assignment, "a")
                    assert assignment.submitted_count == 1 and assignment.graded_count == 0

                assert (await post("essay-feedback", "other", excerpt=excerpt, comment="补充细节")).status_code == 404
                feedback = await post("essay-feedback", "owner", excerpt=excerpt, comment="说明这一步是怎样做的")
                assert feedback.status_code == 200, feedback.text
                original_feedback = feedback.json()["teacher_comment"]
                revised = {"text": revised_text, "feedback": original_feedback}
                assert (await post("essay-revision", "peer", **revised)).status_code == 404
                assert (await post("essay-revision", "writer", text=revised["text"], feedback="旧反馈")).status_code == 409
                response = await post("essay-revision", "writer", **revised)
                assert response.status_code == 200, response.text
                assert (await post("essay-revision", "writer", **revised)).status_code == 409
                assert (await post("essay-feedback", "owner", excerpt=excerpt, comment="覆盖初稿意见")).status_code == 409
                assert (await post("essay-feedback", "owner", revision=True, excerpt=excerpt, comment="串稿")).status_code == 422
                response = await post("essay-feedback", "owner", revision=True, excerpt=revised_excerpt, comment="这次调整已经看得出来")
                assert response.status_code == 200, response.text
                path = "/submissions/essay-reviews/a"
                assert (await client.get(path, headers={"x-fixture-user": "other"})).json() == []
                review = (await client.get(path, headers={"x-fixture-user": "owner"})).json()[0]
                assert [item["id"] for item in review["criteria"]] == criteria
                assert review["answer"] == original
                assert review["feedback"] == original_feedback
                assert review["revision"]["text"] == revised["text"]
                assert "这次调整已经看得出来" in review["revision"]["feedback"]
                student_view = await client.get("/submissions/sub", headers={"x-fixture-user": "writer"})
                assert student_view.status_code == 200, student_view.text
                assert student_view.json()["teacher_comment"] == original_feedback
                assert student_view.json()["answers"][0]["essay_revision"] == review["revision"]
                assert (await client.get("/submissions/sub", headers={"x-fixture-user": "peer"})).status_code == 403
                async with sessions() as db:
                    for user, personal, expected in (
                        ("writer", True, {"status": "revision_reviewed", "submission_id": "sub"}),
                        ("writer", False, None),
                        ("peer", True, None),
                    ):
                        atlas = await get_atlas(db, "ZH", user, include_mastery=personal)
                        node = next(node for node in atlas["nodes"] if node["code"] == code)
                        assert node.get("performance_progress") == expected

        finally:
            await engine.dispose()

    asyncio.run(run())
