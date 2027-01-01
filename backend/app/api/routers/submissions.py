"""
Submissions API router
"""
import os
import json
import io
import wave
import tempfile
from pathlib import Path
import uuid
from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select, update
from pydantic import BaseModel, Field

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_student, get_current_teacher
from app.models import User, Student
from app.models.submission import Submission, SubmissionStatus
from app.schemas.submission import (
    SubmissionCreate,
    SubmissionSubmit,
    SubmissionResponse,
    SubmissionDetailResponse,
    SubmissionListResponse,
    StudentSubmissionSummary,
)
from app.services.submission_service import SubmissionService
from app.services.assignment_service import AssignmentService

router = APIRouter(prefix="/submissions", tags=["submissions"])


ORAL_TASK_SOURCES = frozenset({"atlas:zh-oral-performance-review", "atlas:en-oral-performance-review"})
ARTIFACT_TASK_SOURCES = frozenset({"atlas:zh-performance-review", "atlas:ma-construction-review"})


class EssayFeedbackRequest(BaseModel):
    revision: bool = False
    excerpt: str = Field(min_length=1, max_length=1000)
    comment: str = Field(min_length=1, max_length=2000)


@router.get("/essay-reviews/{assignment_id}")
async def list_essay_reviews(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    from app.models.assignment import Assignment
    from app.models.submission import AnswerItem
    from app.models.knowledge_point import KnowledgePoint
    from app.models.question import Question, QuestionKnowledgePoint

    rows = (await db.execute(
        select(Submission.id, func.coalesce(User.real_name, User.username), AnswerItem.student_answer, Submission.teacher_comment, Submission.answers, Question.source, Question.analysis, Question.id)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .join(Student, Student.id == Submission.student_id)
        .join(User, User.id == Student.user_id)
        .join(AnswerItem, AnswerItem.submission_id == Submission.id)
        .join(Question, Question.id == AnswerItem.question_id)
        .where(
            Assignment.id == assignment_id,
            Assignment.created_by == current_user.id,
            Submission.status == SubmissionStatus.SUBMITTED.value,
            Question.question_type == "essay",
        )
        .order_by(Submission.submitted_at, Submission.id)
    )).all()
    rubric_directory = Path(__file__).resolve().parents[3] / "data/knowledge-atlas/evaluation"
    rubrics = {}
    for path in sorted(rubric_directory.glob("*.json")):
        rubric = json.loads(path.read_text(encoding="utf-8"))
        rubrics[rubric["knowledge_point_code"]] = rubric["criteria"]

    question_ids = {row[-1] for row in rows}
    criteria_by_question = {}
    if question_ids and rubrics:
        matches = (await db.execute(
            select(QuestionKnowledgePoint.question_id, KnowledgePoint.code)
            .join(KnowledgePoint, KnowledgePoint.id == QuestionKnowledgePoint.knowledge_point_id)
            .where(
                QuestionKnowledgePoint.question_id.in_(question_ids),
                QuestionKnowledgePoint.is_primary.is_(True),
                KnowledgePoint.code.in_(rubrics),
            )
        )).all()
        matched_codes = {}
        for question_id, code in matches:
            matched_codes.setdefault(question_id, set()).add(code)
        criteria_by_question = {
            question_id: rubrics[next(iter(codes))]
            for question_id, codes in matched_codes.items() if len(codes) == 1
        }
    by_submission = {}
    for submission_id, name, answer, feedback, answers, source, analysis, question_id in rows:
        criteria = criteria_by_question.get(question_id, [])
        if source in {"atlas:en-capability-practice", "atlas:en-oral-performance-review", "atlas:ma-exam-counterpart"}:
            criteria = [{"id": "task-check", "label": "作答检查", "look_for": analysis}] if analysis else []
        by_submission.setdefault(submission_id, []).append({
            "id": submission_id, "student_name": name, "answer": answer, "feedback": feedback,
            "criteria": criteria,
            "oral_recording_enabled": source in ORAL_TASK_SOURCES,
            "artifact_attachment_enabled": source in ARTIFACT_TASK_SOURCES,
            "revision": next((a["essay_revision"] for a in answers or [] if a.get("essay_revision")), None),
        })
    return [
        items[0] for items in by_submission.values()
        if len(items) == 1 and isinstance(items[0]["answer"], str)
    ]


@router.post("/{submission_id}/essay-feedback")
async def leave_essay_feedback(
    submission_id: str,
    data: EssayFeedbackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Record assignment-owner feedback on a submitted performance task."""
    from app.models.assignment import Assignment
    from app.models.submission import AnswerItem
    from app.models.question import Question

    result = await db.execute(
        select(Submission)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .where(Submission.id == submission_id, Assignment.created_by == current_user.id)
    )
    submission = result.scalar_one_or_none()
    if submission is None:
        raise HTTPException(status_code=404, detail="作业提交不存在")
    if submission.status != SubmissionStatus.SUBMITTED.value:
        raise HTTPException(status_code=409, detail="当前提交不在待批阅状态")

    essays = (await db.execute(
        select(AnswerItem)
        .join(Question, Question.id == AnswerItem.question_id)
        .where(AnswerItem.submission_id == submission.id, Question.question_type == "essay")
    )).scalars().all()
    excerpt, comment = data.excerpt.strip(), data.comment.strip()
    if not excerpt or not comment:
        raise HTTPException(status_code=422, detail="请填写作答片段和批阅意见")
    if len(essays) != 1 or not isinstance(essays[0].student_answer, str):
        raise HTTPException(status_code=409, detail="此入口适用于单项表现任务")
    answers = [dict(answer) for answer in submission.answers or []]
    essay = next((answer for answer in answers if answer.get("question_id") == essays[0].question_id), {})
    revision = essay.get("essay_revision")
    if data.revision and not revision:
        raise HTTPException(status_code=409, detail="学生尚未提交修改稿")
    if revision and not data.revision:
        raise HTTPException(status_code=409, detail="学生已提交修改稿，初稿反馈已归档")
    body = revision["text"] if data.revision else essays[0].student_answer
    if excerpt not in body:
        raise HTTPException(status_code=422, detail="选取的片段须出现在当前稿件中")

    feedback = f"原文：{excerpt}\n修改意见：{comment}"
    changes = {"teacher_comment": feedback}
    if data.revision:
        essay["essay_revision"] = {**revision, "feedback": feedback}
        changes = {"answers": answers}
    result = await db.execute(
        update(Submission).where(
            Submission.id == submission_id,
            Submission.updated_at == submission.updated_at,
            Submission.status == SubmissionStatus.SUBMITTED.value,
        ).values(**changes, updated_at=datetime.utcnow())
    )
    if result.rowcount != 1:
        raise HTTPException(status_code=409, detail="提交记录已更新，请刷新后再试")
    await db.commit()
    return {"teacher_comment": feedback, "revision": data.revision}


class EssayRevisionRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    feedback: str = Field(min_length=1, max_length=3100)


@router.post("/{submission_id}/essay-revision")
async def submit_essay_revision(
    submission_id: str,
    data: EssayRevisionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    from app.models.question import Question
    from app.models.submission import AnswerItem

    student = await get_student_from_user(db, current_user)
    submission = (await db.execute(select(Submission).where(
        Submission.id == submission_id, Submission.student_id == student.id,
    ))).scalar_one_or_none()
    if submission is None:
        raise HTTPException(status_code=404, detail="作业提交不存在")
    if submission.status != SubmissionStatus.SUBMITTED.value or submission.teacher_comment != data.feedback:
        raise HTTPException(status_code=409, detail="请刷新并查看当前教师反馈")
    question_ids = (await db.execute(
        select(AnswerItem.question_id).join(Question, Question.id == AnswerItem.question_id)
        .where(AnswerItem.submission_id == submission_id, Question.question_type == "essay")
    )).scalars().all()
    answers = [dict(answer) for answer in submission.answers or []]
    essay_answers = [answer for answer in answers if answer.get("question_id") in question_ids]
    if len(question_ids) != 1 or len(essay_answers) != 1:
        raise HTTPException(status_code=409, detail="此入口适用于单项表现任务")
    essay = essay_answers[0]
    if essay.get("essay_revision"):
        raise HTTPException(status_code=409, detail="已提交修改稿")
    text = data.text.strip()
    if not text or text == str(essay.get("answer", "")).strip():
        raise HTTPException(status_code=422, detail="请填写修改后的作文")
    now = datetime.utcnow()
    revision = {"text": text, "submitted_at": now.isoformat() + "Z"}
    essay["essay_revision"] = revision
    result = await db.execute(update(Submission).where(
        Submission.id == submission_id,
        Submission.updated_at == submission.updated_at,
        Submission.status == SubmissionStatus.SUBMITTED.value,
    ).values(answers=answers, updated_at=now))
    if result.rowcount != 1:
        raise HTTPException(status_code=409, detail="提交记录已更新，请刷新后再试")
    await db.commit()
    return revision


async def get_student_from_user(db: AsyncSession, user: User) -> Student:
    """Get student profile from user"""
    from sqlalchemy import select
    result = await db.execute(
        select(Student).where(Student.user_id == user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student


async def performance_submission_record(db: AsyncSession, submission_id: str, sources: frozenset[str]):
    from app.models.assignment import Assignment
    from app.models.question import Question
    from app.models.submission import AnswerItem

    rows = (await db.execute(
        select(Submission, Student.user_id, Assignment.created_by, AnswerItem.question_id, Question.source)
        .join(Student, Student.id == Submission.student_id)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .join(AnswerItem, AnswerItem.submission_id == Submission.id)
        .join(Question, Question.id == AnswerItem.question_id)
        .where(
            Submission.id == submission_id,
            Submission.status == SubmissionStatus.SUBMITTED.value,
            Question.question_type == "essay",
        )
    )).all()
    if len(rows) != 1 or rows[0].source not in sources:
        raise HTTPException(status_code=404, detail="表现任务提交不存在")
    return rows[0]


def oral_recording_path(submission_id: str, revision: bool) -> Path:
    root = Path(os.environ.get("ATLAS_RECORDING_DIR") or Path(__file__).resolve().parents[3] / "private_recordings")
    # The canonical UUID guarantees a file name under the private directory.
    try:
        recording_id = uuid.UUID(submission_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="录音不存在") from None
    return root / f"{recording_id}{'-revision' if revision else ''}.wav"


def write_private_submission_file(path: Path, data: bytes, duplicate_error: str) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent) as temporary:
        temporary.write(data)
        temporary.flush()
        try:
            os.link(temporary.name, path)
        except FileExistsError:
            raise HTTPException(status_code=409, detail=duplicate_error) from None


@router.post("/{submission_id}/oral-recording", status_code=201)
async def upload_oral_recording(
    submission_id: str,
    file: UploadFile = File(...),
    revision: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    submission, owner, _, question_id, _ = await performance_submission_record(db, submission_id, ORAL_TASK_SOURCES)
    if owner != current_user.id:
        raise HTTPException(status_code=404, detail="朗读或口语提交不存在")
    answer = next((item for item in submission.answers or [] if item.get("question_id") == question_id), {})
    if revision and not answer.get("essay_revision", {}).get("text"):
        raise HTTPException(status_code=409, detail="请先提交再次练习记录")
    max_size = 8 * 1024 * 1024
    data = await file.read(max_size + 1)
    if len(data) > max_size:
        raise HTTPException(status_code=413, detail="录音不得超过 8 MB")
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            frames = wav.getnframes()
            if not 0 < frames <= 180 * wav.getframerate():
                raise ValueError("invalid duration")
            if len(wav.readframes(frames)) != frames * wav.getnchannels() * wav.getsampwidth():
                raise ValueError("incomplete recording")
    except (wave.Error, EOFError, ValueError):
        raise HTTPException(status_code=422, detail="请上传不超过 3 分钟的有效 WAV 录音") from None
    path = oral_recording_path(submission_id, revision)
    write_private_submission_file(path, data, "这一稿已上传录音")
    return {"revision": revision}


@router.get("/{submission_id}/oral-recording")
async def get_oral_recording(
    submission_id: str,
    revision: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _, owner, teacher, _, _ = await performance_submission_record(db, submission_id, ORAL_TASK_SOURCES)
    if current_user.id not in (owner, teacher):
        raise HTTPException(status_code=404, detail="录音不存在")
    path = oral_recording_path(submission_id, revision)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="录音不存在")
    return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "private, no-store"})


def artifact_path(submission_id: str, revision: bool) -> Path:
    root = Path(os.environ.get("ATLAS_ARTIFACT_DIR") or Path(__file__).resolve().parents[3] / "private_artifacts")
    try:
        artifact_id = uuid.UUID(submission_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="作品附件不存在") from None
    return root / f"{artifact_id}{'-revision' if revision else ''}.file"


def artifact_type(header: bytes) -> tuple[str, str]:
    if header.startswith(b"%PDF-"):
        return "application/pdf", "pdf"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    raise HTTPException(status_code=422, detail="请使用 PDF、PNG 或 JPEG 文件")


@router.post("/{submission_id}/artifact", status_code=201)
async def upload_artifact(
    submission_id: str,
    file: UploadFile = File(...),
    revision: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    submission, owner, _, question_id, _ = await performance_submission_record(db, submission_id, ARTIFACT_TASK_SOURCES)
    if owner != current_user.id:
        raise HTTPException(status_code=404, detail="作品附件不存在")
    answer = next((item for item in submission.answers or [] if item.get("question_id") == question_id), {})
    if revision and not answer.get("essay_revision", {}).get("text"):
        raise HTTPException(status_code=409, detail="请先提交修改稿")
    max_size = 10 * 1024 * 1024
    data = await file.read(max_size + 1)
    if len(data) > max_size:
        raise HTTPException(status_code=413, detail="作品附件不得超过 10 MB")
    artifact_type(data)
    write_private_submission_file(artifact_path(submission_id, revision), data, "这一稿已上传作品附件")
    return {"revision": revision}


@router.get("/{submission_id}/artifact")
async def get_artifact(
    submission_id: str,
    revision: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _, owner, teacher, _, _ = await performance_submission_record(db, submission_id, ARTIFACT_TASK_SOURCES)
    if current_user.id not in (owner, teacher):
        raise HTTPException(status_code=404, detail="作品附件不存在")
    path = artifact_path(submission_id, revision)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="作品附件不存在")
    with path.open("rb") as artifact:
        media_type, extension = artifact_type(artifact.read(8))
    return FileResponse(
        path, media_type=media_type, filename=f"{'revision' if revision else 'original'}.{extension}",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/my-assignments", response_model=list)
async def get_my_assignments(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    """Get assignments for the current student with submission status"""
    student = await get_student_from_user(db, current_user)
    
    # Get assignments from student's classes
    from sqlalchemy import select
    from app.models.assignment import Assignment
    from app.models.class_ import class_students
    
    # Get student's classes
    class_ids_result = await db.execute(
        select(class_students.c.class_id).where(
            class_students.c.student_id == student.id
        )
    )
    class_ids = [row[0] for row in class_ids_result.fetchall()]
    
    if not class_ids:
        return []
    
    # Get published assignments for these classes
    assignments_result = await db.execute(
        select(Assignment)
        .where(Assignment.class_id.in_(class_ids))
        .where(Assignment.status == "published")
        .order_by(Assignment.created_at.desc())
    )
    assignments = assignments_result.scalars().all()
    
    # Get submission status for each assignment
    result = []
    for assignment in assignments:
        # Check for existing submission
        submission_result = await db.execute(
            select(Submission).where(
                Submission.assignment_id == assignment.id,
                Submission.student_id == student.id,
            ).order_by(Submission.created_at.desc())
        )
        submission = submission_result.scalar_one_or_none()
        
        if submission:
            if submission.status == SubmissionStatus.GRADED.value:
                status_str = "graded"
            elif submission.status == SubmissionStatus.SUBMITTED.value:
                status_str = "submitted"
            else:
                status_str = "in_progress"
            
            result.append({
                "assignment_id": assignment.id,
                "assignment_title": assignment.title,
                "status": status_str,
                "submission_id": submission.id,
                "score": float(submission.total_score) if submission.total_score else None,
                "max_score": float(assignment.total_score) if assignment.total_score else None,
                "submitted_at": submission.submitted_at,
                "due_time": assignment.due_time,
                "is_late": False,  # TODO: Check if late
            })
        else:
            result.append({
                "assignment_id": assignment.id,
                "assignment_title": assignment.title,
                "status": "not_started",
                "submission_id": None,
                "score": None,
                "max_score": float(assignment.total_score) if assignment.total_score else None,
                "submitted_at": None,
                "due_time": assignment.due_time,
                "is_late": False,
            })
    
    return result


@router.get("/{submission_id}", response_model=SubmissionDetailResponse)
async def get_submission(
    submission_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get submission details by ID"""
    submission = await SubmissionService.get_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    
    # Check permission
    student = await get_student_from_user(db, current_user)
    if submission.student_id != student.id and current_user.role != "teacher":
        raise HTTPException(status_code=403, detail="Not authorized")
    
    assignment = submission.assignment
    exam = assignment.exam if assignment else None
    
    # Build questions list with student answers
    questions = []
    if exam and hasattr(exam, 'questions'):
        answer_map = {}
        confidence_map = {}
        if submission.answers:
            for ans in submission.answers:
                answer_map[ans.get("question_id")] = ans.get("answer")
                confidence_map[ans.get("question_id")] = ans.get("confidence")
        
        grading_map = {}
        if submission.grading_result:
            for g in submission.grading_result:
                grading_map[g.get("question_id")] = g
        
        for eq in exam.questions:
            q = eq.question
            q_data = {
                "id": q.id,
                "order_num": eq.order_num,
                "question_type": q.question_type,
                "oral_recording_enabled": q.source in ORAL_TASK_SOURCES,
                "artifact_attachment_enabled": q.source in ARTIFACT_TASK_SOURCES,
                "content": q.content,
                "max_score": float(eq.score),
                "student_answer": answer_map.get(q.id),
                "correct_answer": q.answer,
                "confidence": confidence_map.get(q.id),
            }
            if q.id in grading_map:
                q_data["score"] = grading_map[q.id].get("score")
                q_data["is_correct"] = grading_map[q.id].get("is_correct")
                q_data["feedback"] = grading_map[q.id].get("feedback")
                q_data["confidence"] = grading_map[q.id].get("confidence") or confidence_map.get(q.id)
            questions.append(q_data)
    
    return SubmissionDetailResponse(
        id=submission.id,
        assignment_id=submission.assignment_id,
        assignment_title=assignment.title if assignment else "",
        student_id=submission.student_id,
        student_name=(submission.student.user.real_name or submission.student.user.username) if submission.student and submission.student.user else "",
        status=submission.status,
        total_score=float(submission.total_score) if submission.total_score else 0.0,
        max_score=float(assignment.total_score) if assignment and assignment.total_score else 0.0,
        attempt=submission.attempt,
        answers=submission.answers,
        grading_result=submission.grading_result,
        started_at=submission.started_at,
        submitted_at=submission.submitted_at,
        graded_at=submission.graded_at,
        time_spent=submission.time_spent or 0,
        teacher_comment=submission.teacher_comment,
        exam_title=exam.title if exam else "",
        exam_subject=exam.subject if exam else None,
        exam_duration=exam.duration if exam else None,
        questions=questions,
        created_at=submission.created_at,
        updated_at=submission.updated_at,
    )


@router.post("/start/{assignment_id}", response_model=SubmissionResponse)
async def start_submission(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    """Start a new submission for an assignment"""
    student = await get_student_from_user(db, current_user)
    
    try:
        submission = await SubmissionService.get_or_create_draft(
            db, assignment_id, student.id
        )
        await db.commit()
        
        return SubmissionResponse(
            id=submission.id,
            assignment_id=submission.assignment_id,
            student_id=submission.student_id,
            status=submission.status,
            total_score=float(submission.total_score) if submission.total_score else 0.0,
            attempt=submission.attempt,
            answers=submission.answers,
            grading_result=submission.grading_result,
            started_at=submission.started_at,
            submitted_at=submission.submitted_at,
            graded_at=submission.graded_at,
            time_spent=submission.time_spent or 0,
            teacher_comment=submission.teacher_comment,
            created_at=submission.created_at,
            updated_at=submission.updated_at,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{submission_id}/save", response_model=SubmissionResponse)
async def save_answers(
    submission_id: str,
    data: SubmissionSubmit,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    """Save answers without submitting"""
    submission = await SubmissionService.get_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    
    student = await get_student_from_user(db, current_user)
    if submission.student_id != student.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    if submission.status != SubmissionStatus.DRAFT.value:
        raise HTTPException(status_code=400, detail="Cannot modify submitted assignment")
    
    # Convert answers to dict format
    answers = [{"question_id": a.question_id, "answer": a.answer, "confidence": a.confidence} for a in data.answers]
    
    submission = await SubmissionService.save_answers(db, submission, answers)
    await db.commit()
    
    return SubmissionResponse(
        id=submission.id,
        assignment_id=submission.assignment_id,
        student_id=submission.student_id,
        status=submission.status,
        total_score=float(submission.total_score) if submission.total_score else 0.0,
        attempt=submission.attempt,
        answers=submission.answers,
        grading_result=submission.grading_result,
        started_at=submission.started_at,
        submitted_at=submission.submitted_at,
        graded_at=submission.graded_at,
        time_spent=submission.time_spent or 0,
        teacher_comment=submission.teacher_comment,
        created_at=submission.created_at,
        updated_at=submission.updated_at,
    )


@router.post("/{submission_id}/submit", response_model=SubmissionDetailResponse)
async def submit_assignment(
    submission_id: str,
    data: SubmissionSubmit,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    """Submit the assignment for grading"""
    submission = await SubmissionService.get_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    
    student = await get_student_from_user(db, current_user)
    if submission.student_id != student.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    if submission.status != SubmissionStatus.DRAFT.value:
        raise HTTPException(status_code=400, detail="Already submitted")
    
    # Convert answers to dict format
    answers = [{"question_id": a.question_id, "answer": a.answer, "confidence": a.confidence} for a in data.answers]
    
    try:
        submission = await SubmissionService.submit(db, submission, answers)
        await db.commit()
        
        # Reload with relationships
        submission = await SubmissionService.get_by_id(db, submission_id)
        assignment = submission.assignment
        exam = assignment.exam if assignment else None
        
        # Build questions list
        questions = []
        if exam and hasattr(exam, 'questions'):
            grading_map = {}
            if submission.grading_result:
                for g in submission.grading_result:
                    grading_map[g.get("question_id")] = g
            
            for eq in exam.questions:
                q = eq.question
                q_data = {
                    "id": q.id,
                    "order_num": eq.order_num,
                    "question_type": q.question_type,
                    "oral_recording_enabled": q.source in ORAL_TASK_SOURCES,
                    "artifact_attachment_enabled": q.source in ARTIFACT_TASK_SOURCES,
                    "content": q.content,
                    "max_score": float(eq.score),
                    "student_answer": None,
                    "correct_answer": q.answer,
                }
                if submission.answers:
                    for ans in submission.answers:
                        if ans.get("question_id") == q.id:
                            q_data["student_answer"] = ans.get("answer")
                            q_data["confidence"] = ans.get("confidence")
                            break
                if q.id in grading_map:
                    q_data["score"] = grading_map[q.id].get("score")
                    q_data["is_correct"] = grading_map[q.id].get("is_correct")
                    q_data["feedback"] = grading_map[q.id].get("feedback")
                    q_data["confidence"] = grading_map[q.id].get("confidence") or q_data.get("confidence")
                questions.append(q_data)
        
        return SubmissionDetailResponse(
            id=submission.id,
            assignment_id=submission.assignment_id,
            assignment_title=assignment.title if assignment else "",
            student_id=submission.student_id,
            student_name=(submission.student.user.real_name or submission.student.user.username) if submission.student and submission.student.user else "",
            status=submission.status,
            total_score=float(submission.total_score) if submission.total_score else 0.0,
            max_score=float(assignment.total_score) if assignment and assignment.total_score else 0.0,
            attempt=submission.attempt,
            answers=submission.answers,
            grading_result=submission.grading_result,
            started_at=submission.started_at,
            submitted_at=submission.submitted_at,
            graded_at=submission.graded_at,
            time_spent=submission.time_spent or 0,
            teacher_comment=submission.teacher_comment,
            exam_title=exam.title if exam else "",
            exam_subject=exam.subject if exam else None,
            exam_duration=exam.duration if exam else None,
            questions=questions,
            created_at=submission.created_at,
            updated_at=submission.updated_at,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============ AI认知诊断 ============

# 自信度 × 对错 的诊断指令（六格矩阵）
_DIAGNOSIS_INSTRUCTIONS = {
    ("sure", 1): "学生确认掌握且答对了。请简要确认其掌握情况即可，认知诊断部分简短肯定，不必展开。",
    ("sure", 0): "学生自认为掌握但答错了，这是最危险的『假会』信号！请重点分析：学生可能把哪些概念记混了？其答案暴露出什么认知偏差？如何纠偏？认知诊断部分要写透。",
    ("unsure", 1): "学生模棱两可但答对了，可能是半懂或运气。请指出该题的关键判断点，建议再做同类题验证是否真正掌握。",
    ("unsure", 0): "学生模棱两可且答错了，属于知识模糊区。请定位具体的薄弱点，给出重点复习方向。",
    ("unknown", 1): "学生自己标记『不会』但答对了，属于蒙对。掌握度视为未掌握。请从头讲解该知识点的基本概念，建议从知识点讲解学起。",
    ("unknown", 0): "学生标记『不会』且答错了，属于知识空白区。请从最基础的概念讲起，给出循序渐进的学习路径建议。",
}


def _get_diagnosis_instruction(confidence: Optional[str], is_correct: int) -> str:
    conf = confidence if confidence in ("sure", "unsure", "unknown") else "sure"
    correct = 1 if is_correct == 1 else 0
    return _DIAGNOSIS_INSTRUCTIONS.get((conf, correct), _DIAGNOSIS_INSTRUCTIONS[("sure", 0)])


_CONFIDENCE_LABELS = {"sure": "确认会", "unsure": "模棱两可", "unknown": "不会/瞎蒙", None: "未标记(视为确认会)"}


async def _call_ai_for_diagnosis(prompt: str) -> dict:
    """调用AI生成诊断报告，返回解析后的JSON"""
    from app.core.config import settings
    import httpx
    import re
    import json

    if not settings.AI_API_KEY:
        raise ValueError("AI_API_KEY 未配置")

    async with httpx.AsyncClient(timeout=90.0) as client:
        response = await client.post(
            f"{settings.AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": [
                    {"role": "system", "content": "你是一位耐心细致的小学学科辅导专家，擅长根据学生的作答情况和自我认知状态做个性化诊断。请严格按照JSON格式输出。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.5,
                "max_tokens": 2000,
            }
        )
        if response.status_code != 200:
            raise ValueError(f"AI API 调用失败: {response.status_code}")
        result = response.json()
        ai_content = result["choices"][0]["message"]["content"]

    json_match = re.search(r'```json\s*([\s\S]*?)\s*```', ai_content)
    json_str = json_match.group(1) if json_match else ai_content
    json_str = json_str.strip()
    if json_str.startswith('```'):
        json_str = re.sub(r'^```\w*\n?', '', json_str)
        json_str = re.sub(r'\n?```$', '', json_str)
    return json.loads(json_str)


def _build_diagnosis_prompt(
    question,
    student_answer,
    confidence: Optional[str],
    is_correct: int,
    kp_infos: list,
) -> str:
    """构建认知诊断提示词"""
    import json as _json

    content = question.content or {}
    q_text = content.get("text", "")
    options = content.get("options", [])
    correct_answer = (question.answer or {}).get("correct", "")
    conf_label = _CONFIDENCE_LABELS.get(confidence, "未标记")
    result_label = "答对" if is_correct == 1 else ("部分正确" if is_correct == 2 else "答错")
    instruction = _get_diagnosis_instruction(confidence, is_correct)

    kp_desc = "\n".join([
        f"- {kp.name}" + (f": {kp.description}" if kp.description else "")
        for kp in kp_infos
    ]) or "（无关联知识点信息）"

    p = f"""# 任务
你需要针对一名小学生的一道题作答情况，生成个性化的认知诊断报告。

# 题目信息
- 题型: {question.question_type}
- 题目: {q_text}
"""
    if options:
        p += f"- 选项: {_json.dumps(options, ensure_ascii=False)}\n"
    p += f"""- 正确答案: {correct_answer}
- 参考解析: {question.analysis or '无'}

# 涉及知识点
{kp_desc}

# 学生作答情况
- 学生答案: {student_answer if student_answer is not None else '未作答'}
- 批改结果: {result_label}
- 学生答题时的自我认知: {conf_label}

# 诊断要求
{instruction}

# 输出格式
请严格按以下JSON格式输出，只输出JSON:
```json
{{
  "reading_guide": "读题指导: 题干的重点和关键条件是什么, 容易忽略什么",
  "solution_ideas": "解题思路: 可能的几种思路, 哪种最优, 为什么",
  "knowledge_points": ["涉及的知识点名称"],
  "standard_process": "标准解题过程: 一步一步地写",
  "cognitive_diagnosis": "认知诊断: 结合学生的自信度和答案做针对性分析(本报告核心)",
  "suggestions": "后续建议: 注意事项、薄弱知识点、复习建议",
  "add_to_mistakes": true
}}
```
add_to_mistakes 表示是否建议将本题纳入错题本重点复习。
"""
    return p


@router.get("/{submission_id}/questions/{question_id}/diagnosis")
async def get_diagnosis(
    submission_id: str,
    question_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取已缓存的AI认知诊断报告（无缓存时返回 exists=false）"""
    from sqlalchemy import select, and_
    from app.models.cognition import AnswerDiagnosis

    result = await db.execute(
        select(AnswerDiagnosis).where(
            and_(
                AnswerDiagnosis.submission_id == submission_id,
                AnswerDiagnosis.question_id == question_id,
            )
        )
    )
    diag = result.scalar_one_or_none()
    if not diag:
        return {"exists": False, "content": None}
    return {
        "exists": True,
        "content": diag.content,
        "confidence": diag.confidence,
        "is_correct": diag.is_correct,
        "created_at": diag.created_at.isoformat() if diag.created_at else None,
    }


@router.post("/{submission_id}/questions/{question_id}/diagnosis")
async def generate_diagnosis(
    submission_id: str,
    question_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """按需生成AI认知诊断报告（有缓存直接返回缓存）"""
    from sqlalchemy import select, and_
    from app.models.cognition import AnswerDiagnosis
    from app.models.question import Question, QuestionKnowledgePoint
    from app.models.knowledge_point import KnowledgePoint

    # 1. 查缓存
    result = await db.execute(
        select(AnswerDiagnosis).where(
            and_(
                AnswerDiagnosis.submission_id == submission_id,
                AnswerDiagnosis.question_id == question_id,
            )
        )
    )
    diag = result.scalar_one_or_none()
    if diag and diag.content:
        return {"exists": True, "content": diag.content, "cached": True}

    # 2. 获取提交记录与该题作答情况
    submission = await SubmissionService.get_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    student = await get_student_from_user(db, current_user)
    if submission.student_id != student.id and current_user.role not in ("teacher", "admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Not authorized")

    question = await db.get(Question, question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    # 学生答案与自信度
    student_answer = None
    confidence = None
    for ans in (submission.answers or []):
        if ans.get("question_id") == question_id:
            student_answer = ans.get("answer")
            confidence = ans.get("confidence")
            break

    is_correct = 0
    for g in (submission.grading_result or []):
        if g.get("question_id") == question_id:
            is_correct = g.get("is_correct", 0)
            if confidence is None:
                confidence = g.get("confidence")
            break

    # 3. 关联知识点
    kp_result = await db.execute(
        select(KnowledgePoint).join(
            QuestionKnowledgePoint,
            QuestionKnowledgePoint.knowledge_point_id == KnowledgePoint.id,
        ).where(QuestionKnowledgePoint.question_id == question_id)
    )
    kp_infos = list(kp_result.scalars().all())

    # 4. 调AI生成诊断
    prompt = _build_diagnosis_prompt(question, student_answer, confidence, is_correct, kp_infos)
    try:
        content = await _call_ai_for_diagnosis(prompt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI诊断生成失败: {str(e)}")

    # 5. 写缓存
    if diag:
        diag.content = content
        diag.confidence = confidence
        diag.is_correct = is_correct
    else:
        diag = AnswerDiagnosis(
            submission_id=submission_id,
            question_id=question_id,
            student_id=submission.student_id,
            confidence=confidence,
            is_correct=is_correct,
            content=content,
        )
        db.add(diag)
    await db.commit()

    return {"exists": True, "content": content, "cached": False}


# ============ 拍照批改：照片上传 + OCR 提交 ============

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "uploads")
HOMEWORK_PHOTOS_DIR = os.path.join(UPLOAD_DIR, "homework-photos")


@router.post("/{submission_id}/upload-photos")
async def upload_homework_photos(
    submission_id: str,
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """上传作业照片（支持多张）"""
    student = await get_student_from_user(db, current_user)
    submission = await SubmissionService.get_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="提交记录不存在")
    if submission.student_id != student.id:
        raise HTTPException(status_code=403, detail="无权操作")

    os.makedirs(HOMEWORK_PHOTOS_DIR, exist_ok=True)

    photo_urls = []
    for f in files:
        if not f.filename:
            continue
        ext = os.path.splitext(f.filename)[1].lower() or ".jpg"
        save_name = f"{uuid.uuid4().hex[:12]}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{ext}"
        save_path = os.path.join(HOMEWORK_PHOTOS_DIR, save_name)

        content = await f.read()
        with open(save_path, "wb") as out:
            out.write(content)

        photo_urls.append(f"/uploads/homework-photos/{save_name}")

    # 更新 submission 的 photo_urls
    existing = submission.photo_urls or []
    submission.photo_urls = existing + photo_urls
    submission.is_photo_submission = 1
    await db.commit()

    return {
        "success": True,
        "uploaded": len(photo_urls),
        "photo_urls": submission.photo_urls,
    }


@router.post("/{submission_id}/ocr-recognize")
async def ocr_recognize(
    submission_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """对已上传的照片进行 OCR 识别，返回识别结果（不提交）"""
    student = await get_student_from_user(db, current_user)
    submission = await SubmissionService.get_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="提交记录不存在")
    if submission.student_id != student.id:
        raise HTTPException(status_code=403, detail="无权操作")
    if not submission.photo_urls:
        raise HTTPException(status_code=400, detail="请先上传作业照片")

    # 调用 OCR 服务
    from app.services.homework_ocr_service import HomeworkOCRService
    ocr_service = HomeworkOCRService()

    try:
        result = await ocr_service.recognize_homework(
            photo_urls=submission.photo_urls,
            assignment_id=submission.assignment_id,
            db=db,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR识别失败: {str(e)}")

    # 保存 OCR 结果
    submission.ocr_result = result.get("answers", [])
    submission.ocr_confidence = result.get("overall_confidence", 0)
    await db.commit()

    return result


@router.post("/{submission_id}/ocr-submit")
async def ocr_submit(
    submission_id: str,
    data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """学生确认/修正 OCR 识别结果后提交批改"""
    student = await get_student_from_user(db, current_user)
    submission = await SubmissionService.get_by_id(db, submission_id)
    if not submission:
        raise HTTPException(status_code=404, detail="提交记录不存在")
    if submission.student_id != student.id:
        raise HTTPException(status_code=403, detail="无权操作")

    # 学生确认后的答案
    confirmed_answers = data.get("confirmed_answers", data.get("answers", []))
    if not confirmed_answers:
        raise HTTPException(status_code=400, detail="答案不能为空")

    # 保存确认的答案
    submission.confirmed_answers = confirmed_answers

    # 调用现有批改逻辑
    try:
        submission = await SubmissionService.submit(db, submission, confirmed_answers)
        await db.commit()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"批改失败: {str(e)}")

    # 返回批改结果
    return {
        "success": True,
        "submission_id": submission.id,
        "status": submission.status,
        "total_score": float(submission.total_score) if submission.total_score else 0,
        "grading_result": submission.grading_result,
    }


@router.post("/bind-by-qr")
async def bind_by_qr_code(
    data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """通过扫描二维码绑定作业，创建提交记录"""
    import json as json_mod
    qr_data = data.get("qr_data", "")
    if not qr_data:
        raise HTTPException(status_code=400, detail="二维码数据为空")

    # 解析二维码内容
    try:
        qr_info = json_mod.loads(qr_data)
        assignment_id = qr_info.get("assignment_id")
    except Exception:
        # 尝试直接作为 assignment_id
        assignment_id = qr_data

    if not assignment_id:
        raise HTTPException(status_code=400, detail="二维码内容无效")

    # 查询作业
    from app.models.assignment import Assignment as AssignmentModel
    result = await db.execute(
        select(AssignmentModel).where(AssignmentModel.id == assignment_id)
    )
    assignment = result.scalar_one_or_none()
    if not assignment:
        raise HTTPException(status_code=404, detail="作业不存在")
    if assignment.status != "published":
        raise HTTPException(status_code=400, detail="作业未发布或已结束")

    # 获取学生
    student = await get_student_from_user(db, current_user)

    # 检查是否已有提交记录
    existing = await db.execute(
        select(Submission).where(
            Submission.assignment_id == assignment_id,
            Submission.student_id == student.id,
        )
    )
    sub = existing.scalar_one_or_none()
    if sub:
        return {"assignment_id": assignment_id, "submission_id": sub.id}

    # 创建新提交
    submission = Submission(
        assignment_id=assignment_id,
        student_id=student.id,
        is_photo_submission=1,
    )
    db.add(submission)
    await db.commit()

    return {"assignment_id": assignment_id, "submission_id": submission.id}
