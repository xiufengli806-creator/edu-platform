"""
Assignments API router
"""
import os
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_teacher
from app.models import User
from app.models.assignment import Assignment, AssignmentSheet
from app.models.exam import Exam, ExamQuestion
from app.models.submission import Submission
from app.models.question import Question
from app.schemas.assignment import (
    AssignmentCreate,
    AssignmentUpdate,
    AssignmentResponse,
    AssignmentDetailResponse,
    AssignmentListResponse,
    AssignmentStatistics,
    StudentListResponse,
)
from app.services.assignment_service import AssignmentService

router = APIRouter(prefix="/assignments", tags=["assignments"])


def _assignment_to_response(assignment: Assignment) -> dict:
    """Convert assignment model to response dict"""
    return {
        "id": str(assignment.id),
        "title": assignment.title,
        "description": assignment.description,
        "exam_id": str(assignment.exam_id),
        "class_id": str(assignment.class_id),
        "created_by": str(assignment.created_by),
        "publish_time": assignment.publish_time,
        "due_time": assignment.due_time,
        "status": assignment.status,
        "total_score": assignment.total_score,
        "passing_score": assignment.passing_score,
        "allow_late_submission": assignment.allow_late_submission,
        "max_attempts": assignment.max_attempts,
        "student_count": assignment.student_count,
        "submitted_count": assignment.submitted_count,
        "graded_count": assignment.graded_count,
        "created_at": assignment.created_at,
        "updated_at": assignment.updated_at,
        "exam_title": assignment.exam.title if assignment.exam else None,
        "class_name": assignment.class_.name if assignment.class_ else None,
    }


def _assignment_to_detail_response(assignment: Assignment) -> dict:
    """Convert assignment model to detail response dict"""
    response = _assignment_to_response(assignment)
    
    # Add exam details
    if assignment.exam:
        exam = assignment.exam
        questions = []
        if hasattr(exam, 'questions') and exam.questions:
            for eq in exam.questions:
                if eq.question:
                    questions.append({
                        "id": str(eq.question.id),
                        "subject": eq.question.subject,
                        "question_type": eq.question.question_type,
                        "difficulty": eq.question.difficulty,
                        "content": eq.question.content,
                        "score": eq.score,
                        "order_num": eq.order_num,
                    })
        response["exam"] = {
            "id": str(exam.id),
            "title": exam.title,
            "subject": exam.subject,
            "grade": exam.grade,
            "duration": exam.duration,
            "total_score": exam.total_score,
            "questions": questions,
        }
    
    # Add class details
    if assignment.class_:
        response["class_info"] = {
            "id": str(assignment.class_.id),
            "name": assignment.class_.name,
            "grade": assignment.class_.grade,
        }
    
    return response


@router.get("", response_model=AssignmentListResponse)
async def list_assignments(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: Optional[str] = None,
    class_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List assignments with pagination and filters"""
    # Teachers see only their own assignments
    created_by = None
    if current_user.role == "teacher":
        created_by = current_user.id
    
    assignments, total = await AssignmentService.get_list(
        db,
        page=page,
        page_size=page_size,
        status=status,
        class_id=class_id,
        created_by=created_by,
    )
    
    items = [_assignment_to_response(a) for a in assignments]
    
    return AssignmentListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.get("/{assignment_id}", response_model=AssignmentDetailResponse)
async def get_assignment(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get assignment by ID with details"""
    assignment = await AssignmentService.get_by_id(db, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    return _assignment_to_detail_response(assignment)


@router.post("", response_model=AssignmentDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_assignment(
    data: AssignmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Create a new assignment (teacher only)"""
    try:
        assignment = await AssignmentService.create(db, data, current_user.id)
        await db.commit()
        return _assignment_to_detail_response(assignment)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{assignment_id}", response_model=AssignmentDetailResponse)
async def update_assignment(
    assignment_id: str,
    data: AssignmentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Update assignment (teacher only)"""
    assignment = await AssignmentService.get_by_id(db, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    
    if assignment.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to update this assignment")
    
    updated = await AssignmentService.update(db, assignment, data)
    await db.commit()
    return _assignment_to_detail_response(updated)


@router.delete("/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_assignment(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Delete assignment (teacher only)"""
    assignment = await AssignmentService.get_by_id(db, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    
    if assignment.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to delete this assignment")
    
    await AssignmentService.delete(db, assignment)
    await db.commit()


@router.post("/{assignment_id}/publish", response_model=AssignmentResponse)
async def publish_assignment(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Publish assignment (teacher only)"""
    assignment = await AssignmentService.get_by_id(db, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    
    if assignment.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to publish this assignment")
    
    try:
        updated = await AssignmentService.publish(db, assignment)
        await db.commit()
        return _assignment_to_response(updated)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{assignment_id}/close", response_model=AssignmentResponse)
async def close_assignment(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Close assignment (teacher only)"""
    assignment = await AssignmentService.get_by_id(db, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    
    if assignment.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to close this assignment")
    
    try:
        updated = await AssignmentService.close(db, assignment)
        await db.commit()
        return _assignment_to_response(updated)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{assignment_id}/statistics", response_model=AssignmentStatistics)
async def get_assignment_statistics(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get assignment statistics"""
    try:
        stats = await AssignmentService.get_statistics(db, assignment_id)
        return stats
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{assignment_id}/students", response_model=StudentListResponse)
async def get_assignment_students(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get list of students with submission status"""
    try:
        students = await AssignmentService.get_student_list(db, assignment_id)
        return StudentListResponse(
            items=students,
            total=len(students),
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ============ 拍照批改：作业单 PDF 生成 ============

@router.post("/{assignment_id}/generate-sheet")
async def generate_assignment_sheet(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """生成作业单 PDF（含二维码、题号、答题区域）"""
    # 查询作业及关联试卷
    result = await db.execute(
        select(Assignment)
        .options(
            selectinload(Assignment.exam).selectinload(Exam.questions).selectinload(ExamQuestion.question),
            selectinload(Assignment.class_),
        )
        .where(Assignment.id == assignment_id)
    )
    assignment = result.scalar_one_or_none()
    if not assignment:
        raise HTTPException(status_code=404, detail="作业不存在")
    if not assignment.exam or not assignment.exam.questions:
        raise HTTPException(status_code=400, detail="作业没有关联的题目")

    # 构建题目列表
    questions = []
    for eq in sorted(assignment.exam.questions, key=lambda x: x.order_num):
        q = eq.question
        if not q:
            continue
        questions.append({
            "question_id": q.id,
            "order": eq.order_num,
            "question_type": q.question_type,
            "content": q.content,
            "score": float(eq.score),
        })

    # 生成 PDF
    from app.services.sheet_pdf_service import generate_assignment_sheet as gen_sheet
    sheet_info = gen_sheet(
        assignment_id=assignment_id,
        title=assignment.title,
        class_name=assignment.class_.name if assignment.class_ else "",
        subject=assignment.exam.subject if assignment.exam else "",
        due_time=assignment.due_time.isoformat() if assignment.due_time else None,
        questions=questions,
    )

    # 保存到数据库
    sheet = AssignmentSheet(
        assignment_id=assignment_id,
        qr_data=sheet_info["qr_data"],
        pdf_path=sheet_info["pdf_path"],
        layout=sheet_info["layout"],
        page_count=sheet_info["page_count"],
    )
    db.add(sheet)
    await db.commit()

    return {
        "success": True,
        "sheet_id": sheet.id,
        "pdf_url": f"/uploads/sheets/{sheet_info['filename']}",
        "qr_data": sheet_info["qr_data"],
        "page_count": sheet_info["page_count"],
    }


@router.get("/{assignment_id}/download-sheet")
async def download_assignment_sheet(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """下载作业单 PDF"""
    # 查找最新的作业单
    result = await db.execute(
        select(AssignmentSheet)
        .where(AssignmentSheet.assignment_id == assignment_id)
        .order_by(AssignmentSheet.created_at.desc())
    )
    sheet = result.scalars.first()
    if not sheet or not sheet.pdf_path or not os.path.exists(sheet.pdf_path):
        raise HTTPException(status_code=404, detail="作业单不存在，请先生成")

    return FileResponse(
        path=sheet.pdf_path,
        media_type="application/pdf",
        filename=f"作业单_{assignment_id[:8]}.pdf",
    )


# ============ 拍照批改：班级报告 ============

@router.get("/{assignment_id}/class-report")
async def get_class_report(
    assignment_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取班级作业报告（提交率、平均分、高频错题）"""
    # 查询作业
    result = await db.execute(
        select(Assignment)
        .options(
            selectinload(Assignment.exam).selectinload(Exam.questions).selectinload(ExamQuestion.question),
        )
        .where(Assignment.id == assignment_id)
    )
    assignment = result.scalar_one_or_none()
    if not assignment:
        raise HTTPException(status_code=404, detail="作业不存在")

    # 查询提交情况
    sub_result = await db.execute(
        select(Submission).where(Submission.assignment_id == assignment_id)
    )
    submissions = sub_result.scalars.all()

    total_students = assignment.student_count or 1
    submitted = len([s for s in submissions if s.status in ("submitted", "graded")])
    graded = len([s for s in submissions if s.status == "graded"])

    # 平均分
    scores = [float(s.total_score) for s in submissions if s.total_score]
    avg_score = sum(scores) / len(scores) if scores else 0

    # 高频错题统计
    wrong_counts = {}  # question_id -> count
    for sub in submissions:
        if sub.grading_result:
            for item in sub.grading_result:
                qid = item.get("question_id")
                if qid and not item.get("correct", item.get("is_correct", 1)):
                    wrong_counts[qid] = wrong_counts.get(qid, 0) + 1

    # 排序取 TOP 10
    top_wrong = sorted(wrong_counts.items(), key=lambda x: x[1], reverse=True)[:10]

    # 构建错题详情
    question_map = {}
    if assignment.exam and assignment.exam.questions:
        for eq in assignment.exam.questions:
            if eq.question:
                question_map[eq.question.id] = {
                    "question_id": eq.question.id,
                    "order": eq.order_num,
                    "question_type": eq.question.question_type,
                    "content": eq.question.content,
                    "score": float(eq.score),
                }

    wrong_details = []
    for qid, count in top_wrong:
        q_info = question_map.get(qid, {})
        wrong_details.append({
            "question_id": qid,
            "wrong_count": count,
            "wrong_rate": round(count / submitted * 100, 1) if submitted > 0 else 0,
            **q_info,
        })

    return {
        "assignment_id": assignment_id,
        "title": assignment.title,
        "total_students": total_students,
        "submitted_count": submitted,
        "graded_count": graded,
        "submission_rate": round(submitted / total_students * 100, 1),
        "avg_score": round(avg_score, 1),
        "max_score": float(assignment.total_score) if assignment.total_score else 100,
        "top_wrong_questions": wrong_details,
    }
