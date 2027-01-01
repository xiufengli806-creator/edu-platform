"""Learning closed-loop APIs (定稿 §8.8 最小闭环)."""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_student
from app.models.knowledge_point import KnowledgePoint
from app.models.learning_loop import LearningCheckpoint, LearningLoop
from app.models.student import Student
from app.models.user import User
from app.services import policy_service as pol
from app.services.practice_entry import normalize_subject, resolve_practice_entry

router = APIRouter(prefix="/learning-loops", tags=["学习闭环"])


async def _student(db: AsyncSession, user: User) -> Student:
    result = await db.execute(select(Student).where(Student.user_id == user.id))
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return row


async def _subject_from_kp(db: AsyncSession, knowledge_point_id: Optional[str]) -> Optional[str]:
    if not knowledge_point_id:
        return None
    kp = await db.get(KnowledgePoint, knowledge_point_id)
    if not kp or not kp.subject:
        return None
    return normalize_subject(kp.subject)


class CheckpointCreate(BaseModel):
    statement: str = Field(..., min_length=2, max_length=500)
    knowledge_point_id: Optional[str] = None
    subject: Optional[str] = None
    checkpoint_type: str = Field("concept", description="concept|link|fluency|transfer")
    source: Optional[str] = None
    source_ref: Optional[str] = None
    method_id: Optional[str] = None
    method_label: Optional[str] = None


class LoopUpdate(BaseModel):
    status: Optional[str] = None
    method_id: Optional[str] = None
    method_label: Optional[str] = None
    practice_session_id: Optional[str] = None
    retest_session_id: Optional[str] = None
    next_action: Optional[str] = None
    outcome_note: Optional[str] = None
    close_checkpoint: bool = False


def _cp_dict(cp: LearningCheckpoint) -> dict:
    subject = normalize_subject(cp.subject)
    return {
        "id": cp.id,
        "student_id": cp.student_id,
        "knowledge_point_id": cp.knowledge_point_id,
        "subject": subject or cp.subject,
        "checkpoint_type": cp.checkpoint_type,
        "statement": cp.statement,
        "scope_tag": cp.scope_tag,
        "in_exam_scope": cp.in_exam_scope,
        "status": cp.status,
        "source": cp.source,
        "source_ref": cp.source_ref,
        "region_id": cp.region_id,
        "profile_id": cp.profile_id,
        "created_at": cp.created_at.isoformat() if cp.created_at else None,
        "closed_at": cp.closed_at.isoformat() if cp.closed_at else None,
        "practice_entry": resolve_practice_entry(
            subject or cp.subject, cp.knowledge_point_id, purpose="practice"
        ),
        "retest_entry": resolve_practice_entry(
            subject or cp.subject, cp.knowledge_point_id, purpose="retest"
        ),
    }


def _loop_dict(loop: LearningLoop) -> dict:
    return {
        "id": loop.id,
        "checkpoint_id": loop.checkpoint_id,
        "student_id": loop.student_id,
        "status": loop.status,
        "method_id": loop.method_id,
        "method_label": loop.method_label,
        "practice_session_id": loop.practice_session_id,
        "retest_session_id": loop.retest_session_id,
        "next_action": loop.next_action,
        "outcome_note": loop.outcome_note,
        "created_at": loop.created_at.isoformat() if loop.created_at else None,
        "finished_at": loop.finished_at.isoformat() if loop.finished_at else None,
    }


@router.get("/checkpoints")
async def list_checkpoints(
    status: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    student = await _student(db, current_user)
    q = select(LearningCheckpoint).where(LearningCheckpoint.student_id == student.id)
    if status:
        q = q.where(LearningCheckpoint.status == status)
    q = q.order_by(LearningCheckpoint.updated_at.desc()).limit(limit)
    rows = (await db.execute(q)).scalars().all()
    return {"items": [_cp_dict(r) for r in rows]}


@router.get("/practice-entry")
async def get_practice_entry(
    subject: Optional[str] = Query(None),
    knowledge_point_id: Optional[str] = Query(None),
    purpose: str = Query("practice", description="practice|retest"),
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Resolve 对准练 / 短复测 entry path by subject (smoke / CTA helper)."""
    await _student(db, current_user)
    subj = normalize_subject(subject) or await _subject_from_kp(db, knowledge_point_id)
    entry = resolve_practice_entry(subj, knowledge_point_id, purpose=purpose)
    return {"subject": subj, "entry": entry}


@router.post("/checkpoints")
async def create_checkpoint(
    body: CheckpointCreate,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    student = await _student(db, current_user)
    rid = student.region_id or pol.default_region_id()
    yid = student.region_year_id or "2025-2026"
    resolved = pol.resolve_profile_for_grade(rid, getattr(student, "grade", None), yid)
    profile = resolved.get("profile")
    profile_id = resolved.get("profile_id") or (profile.get("profile_id") if profile else None)
    scope_tag = None
    in_scope = 1
    if body.knowledge_point_id and profile_id:
        b = pol.scope_map_for_profile(profile_id).get(body.knowledge_point_id)
        if b:
            scope_tag = b.get("scope_tag")
            in_scope = 0 if scope_tag in ("out_of_exam", "in_curriculum_not_exam") else 1

    subject = normalize_subject(body.subject) or await _subject_from_kp(db, body.knowledge_point_id)

    cp = LearningCheckpoint(
        student_id=student.id,
        knowledge_point_id=body.knowledge_point_id,
        subject=subject,
        checkpoint_type=body.checkpoint_type,
        statement=body.statement.strip(),
        scope_tag=scope_tag,
        in_exam_scope=in_scope,
        status="open",
        source=body.source,
        source_ref=body.source_ref,
        region_id=rid,
        profile_id=profile_id,
    )
    db.add(cp)
    await db.flush()

    loop = LearningLoop(
        checkpoint_id=cp.id,
        student_id=student.id,
        status="active",
        method_id=body.method_id,
        method_label=body.method_label,
    )
    db.add(loop)
    await db.commit()
    await db.refresh(cp)
    await db.refresh(loop)
    return {"checkpoint": _cp_dict(cp), "loop": _loop_dict(loop)}


@router.get("/checkpoints/{checkpoint_id}")
async def get_checkpoint(
    checkpoint_id: str,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    student = await _student(db, current_user)
    cp = await db.get(LearningCheckpoint, checkpoint_id)
    if not cp or cp.student_id != student.id:
        raise HTTPException(status_code=404, detail="Checkpoint not found")
    loops = (
        await db.execute(
            select(LearningLoop)
            .where(LearningLoop.checkpoint_id == cp.id)
            .order_by(LearningLoop.created_at.desc())
        )
    ).scalars().all()
    return {"checkpoint": _cp_dict(cp), "loops": [_loop_dict(x) for x in loops]}


@router.patch("/loops/{loop_id}")
async def update_loop(
    loop_id: str,
    body: LoopUpdate,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    student = await _student(db, current_user)
    loop = await db.get(LearningLoop, loop_id)
    if not loop or loop.student_id != student.id:
        raise HTTPException(status_code=404, detail="Loop not found")

    for field in (
        "status",
        "method_id",
        "method_label",
        "practice_session_id",
        "retest_session_id",
        "next_action",
        "outcome_note",
    ):
        val = getattr(body, field)
        if val is not None:
            setattr(loop, field, val)

    if body.status == "done" or body.close_checkpoint or body.next_action in ("reduce", "switch_checkpoint"):
        if body.status == "done" or body.next_action == "reduce":
            loop.status = "done"
            loop.finished_at = datetime.utcnow()
        if body.close_checkpoint or body.next_action == "reduce":
            cp = await db.get(LearningCheckpoint, loop.checkpoint_id)
            if cp:
                cp.status = "closed"
                cp.closed_at = datetime.utcnow()
        elif body.next_action == "switch_checkpoint":
            cp = await db.get(LearningCheckpoint, loop.checkpoint_id)
            if cp:
                cp.status = "abandoned"
                cp.closed_at = datetime.utcnow()
            loop.status = "done"
            loop.finished_at = datetime.utcnow()
        elif body.next_action == "continue":
            cp = await db.get(LearningCheckpoint, loop.checkpoint_id)
            if cp and cp.status == "open":
                cp.status = "practicing"

    await db.commit()
    await db.refresh(loop)
    cp = await db.get(LearningCheckpoint, loop.checkpoint_id)
    return {"loop": _loop_dict(loop), "checkpoint": _cp_dict(cp) if cp else None}


@router.post("/from-mistake/{mistake_id}")
async def start_from_mistake(
    mistake_id: str,
    body: CheckpointCreate,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """Parallel entry: mistake book → open checkpoint + active loop."""
    body.source = body.source or "mistake"
    body.source_ref = mistake_id
    return await create_checkpoint(body, current_user, db)
