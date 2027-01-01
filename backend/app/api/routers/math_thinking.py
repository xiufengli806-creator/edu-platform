"""数学思维馆账号进度同步 API。"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_admin, get_current_user
from app.models.math_thinking import MathThinkingCardCourseVersion, MathThinkingProgress
from app.models.user import User


router = APIRouter(prefix="/math-thinking", tags=["math-thinking"])

COURSE_REQUIRED_FIELDS = {
    "id", "kind", "title", "subtitle", "duration", "colors", "intro",
    "method", "representations", "example", "diagnosis", "retell", "evidence",
}


class ProgressPayload(BaseModel):
    completedLessonIds: list[str] = Field(default_factory=list)
    attempts: dict[str, int] = Field(default_factory=dict)
    hintUses: dict[str, int] = Field(default_factory=dict)
    cardCourseRecords: dict[str, dict] = Field(default_factory=dict)
    updatedAt: str | None = None


class ProgressResponse(ProgressPayload):
    syncedAt: str


class CardCoursePayload(BaseModel):
    content: dict


class CardCourseVersionResponse(BaseModel):
    id: str
    courseId: str
    version: int
    status: str
    content: dict
    updatedAt: str
    publishedAt: str | None = None


def _validate_course(content: dict) -> None:
    if content.get("format") == "study-v1":
        required = {
            "id", "title", "subtitle", "grade", "estimatedMinutes", "goals",
            "explanation", "distinctions", "method", "example", "levels",
            "questions", "mistakeLabels",
        }
        missing = sorted(required - set(content))
        if missing:
            raise HTTPException(status_code=422, detail=f"方法课缺少字段：{', '.join(missing)}")
        if not isinstance(content.get("id"), str) or not content["id"].strip():
            raise HTTPException(status_code=422, detail="课程 id 不能为空")
        if len(content.get("explanation", [])) < 1:
            raise HTTPException(status_code=422, detail="方法课至少需要1段知识讲解")
        if len(content.get("example", {}).get("steps", [])) < 1:
            raise HTTPException(status_code=422, detail="例题至少需要1个讲解步骤")
        questions = content.get("questions", [])
        if len(questions) < 4:
            raise HTTPException(status_code=422, detail="方法课至少需要4道练习题")
        levels = {item.get("id") for item in content.get("levels", []) if isinstance(item, dict)}
        if len(levels) < 1 or any(question.get("level") not in levels for question in questions):
            raise HTTPException(status_code=422, detail="每道练习题必须属于已配置的层级")
        for question in questions:
            if not question.get("id") or not str(question.get("answer", "")).strip():
                raise HTTPException(status_code=422, detail="每道练习题必须有 id 和答案")
            if question.get("type") == "choice" and len(question.get("options", [])) < 2:
                raise HTTPException(status_code=422, detail="选择题至少需要2个选项")
        return
    missing = sorted(COURSE_REQUIRED_FIELDS - set(content))
    if missing:
        raise HTTPException(status_code=422, detail=f"课程缺少字段：{', '.join(missing)}")
    if not isinstance(content.get("id"), str) or not content["id"].strip():
        raise HTTPException(status_code=422, detail="课程 id 不能为空")
    if len(content.get("method", [])) != 3 or len(content.get("representations", [])) != 3:
        raise HTTPException(status_code=422, detail="方法卡和建模卡都必须恰好包含3项")
    if len(content.get("evidence", [])) != 5:
        raise HTTPException(status_code=422, detail="学习证据必须恰好包含5项")
    for key in ("intro", "diagnosis", "retell"):
        options = content.get(key, {}).get("options", [])
        if len(options) < 2 or sum(bool(option.get("correct")) for option in options) != 1:
            raise HTTPException(status_code=422, detail=f"{key} 必须有至少2个选项且仅1个正确答案")


def _course_version_response(item: MathThinkingCardCourseVersion) -> CardCourseVersionResponse:
    return CardCourseVersionResponse(
        id=item.id,
        courseId=item.course_id,
        version=item.version,
        status=item.status,
        content=item.content,
        updatedAt=item.updated_at.isoformat() + "Z",
        publishedAt=item.published_at.isoformat() + "Z" if item.published_at else None,
    )


@router.get("/card-courses", response_model=list[CardCourseVersionResponse])
async def list_published_card_courses(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[CardCourseVersionResponse]:
    result = await db.execute(
        select(MathThinkingCardCourseVersion)
        .where(MathThinkingCardCourseVersion.status == "published")
        .order_by(MathThinkingCardCourseVersion.course_id, MathThinkingCardCourseVersion.version.desc())
    )
    latest: dict[str, MathThinkingCardCourseVersion] = {}
    for item in result.scalars().all():
        latest.setdefault(item.course_id, item)
    return [_course_version_response(item) for item in latest.values()]


@router.get("/card-courses/admin", response_model=list[CardCourseVersionResponse])
async def list_card_course_versions(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> list[CardCourseVersionResponse]:
    result = await db.execute(
        select(MathThinkingCardCourseVersion)
        .order_by(MathThinkingCardCourseVersion.course_id, MathThinkingCardCourseVersion.version.desc())
    )
    return [_course_version_response(item) for item in result.scalars().all()]


@router.post("/card-courses/drafts", response_model=CardCourseVersionResponse)
async def save_card_course_draft(
    payload: CardCoursePayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
) -> CardCourseVersionResponse:
    _validate_course(payload.content)
    course_id = payload.content["id"]
    result = await db.execute(
        select(MathThinkingCardCourseVersion)
        .where(MathThinkingCardCourseVersion.course_id == course_id)
        .order_by(MathThinkingCardCourseVersion.version.desc())
    )
    versions = result.scalars().all()
    latest = versions[0] if versions else None
    if latest and latest.status == "draft":
        latest.content = payload.content
        latest.updated_at = datetime.utcnow()
        item = latest
    else:
        item = MathThinkingCardCourseVersion(
            course_id=course_id,
            version=(latest.version + 1) if latest else 1,
            status="draft",
            content=payload.content,
            created_by=str(current_user.id),
        )
        db.add(item)
    await db.flush()
    return _course_version_response(item)


@router.post("/card-courses/{course_id}/publish", response_model=CardCourseVersionResponse)
async def publish_card_course(
    course_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> CardCourseVersionResponse:
    result = await db.execute(
        select(MathThinkingCardCourseVersion)
        .where(MathThinkingCardCourseVersion.course_id == course_id)
        .order_by(MathThinkingCardCourseVersion.version.desc())
    )
    versions = result.scalars().all()
    if not versions or versions[0].status != "draft":
        raise HTTPException(status_code=404, detail="没有可发布的最新草稿")
    _validate_course(versions[0].content)
    now = datetime.utcnow()
    for item in versions:
        if item.status == "published":
            item.status = "archived"
    versions[0].status = "published"
    versions[0].published_at = now
    versions[0].updated_at = now
    await db.flush()
    return _course_version_response(versions[0])


@router.post("/card-courses/{course_id}/rollback/{version}", response_model=CardCourseVersionResponse)
async def rollback_card_course(
    course_id: str,
    version: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
) -> CardCourseVersionResponse:
    result = await db.execute(
        select(MathThinkingCardCourseVersion)
        .where(MathThinkingCardCourseVersion.course_id == course_id)
        .order_by(MathThinkingCardCourseVersion.version.desc())
    )
    versions = result.scalars().all()
    source = next((item for item in versions if item.version == version), None)
    if source is None:
        raise HTTPException(status_code=404, detail="找不到指定历史版本")
    for item in versions:
        if item.status == "published":
            item.status = "archived"
    now = datetime.utcnow()
    restored = MathThinkingCardCourseVersion(
        course_id=course_id,
        version=(versions[0].version + 1) if versions else 1,
        status="published",
        content=source.content,
        created_by=str(current_user.id),
        published_at=now,
    )
    db.add(restored)
    await db.flush()
    return _course_version_response(restored)


def _merge_ordered_ids(server_ids: list[str], client_ids: list[str]) -> list[str]:
    return list(dict.fromkeys([*server_ids, *client_ids]))


def _merge_counts(server: dict[str, int], client: dict[str, int]) -> dict[str, int]:
    keys = set(server) | set(client)
    return {
        key: max(0, int(server.get(key, 0)), int(client.get(key, 0)))
        for key in keys
    }


def _timestamp(value: object) -> str:
    return value if isinstance(value, str) else ""


def _merge_study_record(server: dict | None, client: dict | None) -> dict | None:
    if not server and not client:
        return None
    server = server or {}
    client = client or {}
    newest = client if _timestamp(client.get("updatedAt")) >= _timestamp(server.get("updatedAt")) else server
    server_attempts = server.get("practiceAttempts") if isinstance(server.get("practiceAttempts"), dict) else {}
    client_attempts = client.get("practiceAttempts") if isinstance(client.get("practiceAttempts"), dict) else {}
    attempts: dict[str, dict] = {}
    for question_id in set(server_attempts) | set(client_attempts):
        left = server_attempts.get(question_id) or {}
        right = client_attempts.get(question_id) or {}
        latest = right if _timestamp(right.get("updatedAt")) >= _timestamp(left.get("updatedAt")) else left
        attempts[question_id] = {
            **latest,
            "correct": bool(left.get("correct") or right.get("correct")),
            "attempts": max(int(left.get("attempts", 0)), int(right.get("attempts", 0))),
            "hintUsed": bool(left.get("hintUsed") or right.get("hintUsed")),
            "durationSeconds": max(
                int(left.get("durationSeconds", 0)), int(right.get("durationSeconds", 0))
            ),
        }
    return {
        **newest,
        "explanationProgress": max(
            int(server.get("explanationProgress", 0)), int(client.get("explanationProgress", 0))
        ),
        "exampleProgress": max(
            int(server.get("exampleProgress", 0)), int(client.get("exampleProgress", 0))
        ),
        "practiceAttempts": attempts,
        "completedLevels": _merge_ordered_ids(
            server.get("completedLevels", []), client.get("completedLevels", [])
        ),
        "startedAt": min(
            filter(None, [_timestamp(server.get("startedAt")), _timestamp(client.get("startedAt"))]),
            default="",
        ),
        "updatedAt": max(_timestamp(server.get("updatedAt")), _timestamp(client.get("updatedAt"))),
        "completedAt": server.get("completedAt") or client.get("completedAt"),
    }


def _merge_card_record(server: dict | None, client: dict | None) -> dict:
    server = server or {}
    client = client or {}
    newest = client if _timestamp(client.get("updatedAt")) >= _timestamp(server.get("updatedAt")) else server
    server_choices = server.get("choices") if isinstance(server.get("choices"), dict) else {}
    client_choices = client.get("choices") if isinstance(client.get("choices"), dict) else {}
    newest_choices = client_choices if newest is client else server_choices
    completed = _merge_ordered_ids(server.get("completedCardIds", []), client.get("completedCardIds", []))
    completed = sorted({int(item) for item in completed if isinstance(item, int) and 0 <= item < 8})
    return {
        "completedCardIds": completed,
        "cardVisits": _merge_counts(server.get("cardVisits", {}), client.get("cardVisits", {})),
        "interactionCounts": _merge_counts(
            server.get("interactionCounts", {}), client.get("interactionCounts", {})
        ),
        "choices": newest_choices,
        "mistakeTags": _merge_ordered_ids(server.get("mistakeTags", []), client.get("mistakeTags", [])),
        "evidenceIds": _merge_ordered_ids(server.get("evidenceIds", []), client.get("evidenceIds", [])),
        "retellPassed": bool(server.get("retellPassed") or client.get("retellPassed")),
        "startedAt": min(filter(None, [_timestamp(server.get("startedAt")), _timestamp(client.get("startedAt"))]), default=""),
        "updatedAt": max(_timestamp(server.get("updatedAt")), _timestamp(client.get("updatedAt"))),
        "completedAt": server.get("completedAt") or client.get("completedAt"),
        "study": _merge_study_record(server.get("study"), client.get("study")),
    }


def _merge_card_courses(server: dict | None, client: dict | None) -> dict:
    server = server or {}
    client = client or {}
    return {
        course_id: _merge_card_record(server.get(course_id), client.get(course_id))
        for course_id in set(server) | set(client)
    }


def merge_progress(
    server_completed: list[str] | None,
    server_attempts: dict[str, int] | None,
    server_hint_uses: dict[str, int] | None,
    client: ProgressPayload,
    server_card_courses: dict | None = None,
) -> tuple[list[str], dict[str, int], dict[str, int], dict]:
    """幂等合并本机和云端进度，适合离线重试与多设备同步。"""
    return (
        _merge_ordered_ids(server_completed or [], client.completedLessonIds),
        _merge_counts(server_attempts or {}, client.attempts),
        _merge_counts(server_hint_uses or {}, client.hintUses),
        _merge_card_courses(server_card_courses, client.cardCourseRecords),
    )


def _response(progress: MathThinkingProgress | None) -> ProgressResponse:
    now = datetime.utcnow()
    if progress is None:
        return ProgressResponse(syncedAt=now.isoformat() + "Z")
    updated_at = progress.updated_at or now
    return ProgressResponse(
        completedLessonIds=progress.completed_lesson_ids or [],
        attempts=progress.attempts or {},
        hintUses=progress.hint_uses or {},
        cardCourseRecords=progress.card_course_records or {},
        updatedAt=updated_at.isoformat() + "Z",
        syncedAt=now.isoformat() + "Z",
    )


@router.get("/progress", response_model=ProgressResponse)
async def get_progress(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProgressResponse:
    result = await db.execute(
        select(MathThinkingProgress).where(
            MathThinkingProgress.user_id == str(current_user.id)
        )
    )
    return _response(result.scalar_one_or_none())


@router.put("/progress", response_model=ProgressResponse)
async def sync_progress(
    payload: ProgressPayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProgressResponse:
    result = await db.execute(
        select(MathThinkingProgress).where(
            MathThinkingProgress.user_id == str(current_user.id)
        )
    )
    progress = result.scalar_one_or_none()
    if progress is None:
        progress = MathThinkingProgress(user_id=str(current_user.id))
        db.add(progress)

    completed, attempts, hint_uses, card_course_records = merge_progress(
        progress.completed_lesson_ids,
        progress.attempts,
        progress.hint_uses,
        payload,
        progress.card_course_records,
    )
    progress.completed_lesson_ids = completed
    progress.attempts = attempts
    progress.hint_uses = hint_uses
    progress.card_course_records = card_course_records
    progress.updated_at = datetime.utcnow()
    await db.flush()
    return _response(progress)

