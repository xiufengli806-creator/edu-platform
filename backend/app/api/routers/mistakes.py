"""
Mistakes API router
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_student
from app.models import User, Student
from app.models.mistake_record import MistakeRecord
from app.schemas.mistake import (
    MistakeResponse,
    MistakeListResponse,
    MistakeStatistics,
    MistakeUpdate,
    ReviewSubmit,
)
from app.services.mistake_service import MistakeService

router = APIRouter(prefix="/mistakes", tags=["mistakes"])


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


@router.get("", response_model=MistakeListResponse)
async def list_mistakes(
    subject: Optional[str] = None,
    mastery_level: Optional[int] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    """Get student's mistake records"""
    student = await get_student_from_user(db, current_user)
    
    mistakes, total = await MistakeService.get_student_mistakes(
        db,
        student_id=student.id,
        subject=subject,
        mastery_level=mastery_level,
        page=page,
        page_size=page_size,
    )
    
    items = [MistakeResponse(**m) for m in mistakes]
    
    return MistakeListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.get("/statistics", response_model=MistakeStatistics)
async def get_statistics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    """Get mistake statistics for current student"""
    student = await get_student_from_user(db, current_user)
    
    stats = await MistakeService.get_mistake_statistics(db, student.id)
    return MistakeStatistics(**stats)


@router.get("/{mistake_id}", response_model=MistakeResponse)
async def get_mistake(
    mistake_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get mistake record by ID"""
    mistake = await MistakeService.get_mistake_by_id(db, mistake_id)
    if not mistake:
        raise HTTPException(status_code=404, detail="Mistake record not found")
    
    # Check permission
    if current_user.role == "student":
        student = await get_student_from_user(db, current_user)
        if mistake.student_id != student.id:
            raise HTTPException(status_code=403, detail="Not authorized")
    
    question = mistake.question
    return MistakeResponse(
        id=mistake.id,
        question_id=mistake.question_id,
        question_type=question.question_type if question else None,
        question_content=question.content if question else None,
        wrong_answer=mistake.wrong_answer,
        correct_answer=mistake.correct_answer,
        confidence=mistake.confidence,
        entry_reason=mistake.entry_reason or "wrong",
        mastery_level=mistake.mastery_level,
        review_count=mistake.review_count,
        correct_count=mistake.correct_count,
        first_wrong_at=mistake.first_wrong_at,
        last_review_at=mistake.last_review_at,
        notes=mistake.notes,
        is_mastered=mistake.is_mastered,
        created_at=mistake.created_at,
    )


@router.patch("/{mistake_id}", response_model=MistakeResponse)
async def update_mistake(
    mistake_id: str,
    data: MistakeUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    """Update mistake notes"""
    mistake = await MistakeService.get_mistake_by_id(db, mistake_id)
    if not mistake:
        raise HTTPException(status_code=404, detail="Mistake record not found")
    
    student = await get_student_from_user(db, current_user)
    if mistake.student_id != student.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    if data.notes is not None:
        mistake = await MistakeService.update_notes(db, mistake, data.notes)
    
    await db.commit()
    
    question = mistake.question
    return MistakeResponse(
        id=mistake.id,
        question_id=mistake.question_id,
        question_type=question.question_type if question else None,
        question_content=question.content if question else None,
        wrong_answer=mistake.wrong_answer,
        correct_answer=mistake.correct_answer,
        confidence=mistake.confidence,
        entry_reason=mistake.entry_reason or "wrong",
        mastery_level=mistake.mastery_level,
        review_count=mistake.review_count,
        correct_count=mistake.correct_count,
        first_wrong_at=mistake.first_wrong_at,
        last_review_at=mistake.last_review_at,
        notes=mistake.notes,
        is_mastered=mistake.is_mastered,
        created_at=mistake.created_at,
    )


@router.post("/{mistake_id}/review", response_model=MistakeResponse)
async def submit_review(
    mistake_id: str,
    data: ReviewSubmit,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    """Submit a review attempt for a mistake"""
    mistake = await MistakeService.get_mistake_by_id(db, mistake_id)
    if not mistake:
        raise HTTPException(status_code=404, detail="Mistake record not found")
    
    student = await get_student_from_user(db, current_user)
    if mistake.student_id != student.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    mistake = await MistakeService.mark_review(db, mistake, data.is_correct)
    await db.commit()
    
    question = mistake.question
    return MistakeResponse(
        id=mistake.id,
        question_id=mistake.question_id,
        question_type=question.question_type if question else None,
        question_content=question.content if question else None,
        wrong_answer=mistake.wrong_answer,
        correct_answer=mistake.correct_answer,
        confidence=mistake.confidence,
        entry_reason=mistake.entry_reason or "wrong",
        mastery_level=mistake.mastery_level,
        review_count=mistake.review_count,
        correct_count=mistake.correct_count,
        first_wrong_at=mistake.first_wrong_at,
        last_review_at=mistake.last_review_at,
        notes=mistake.notes,
        is_mastered=mistake.is_mastered,
        created_at=mistake.created_at,
    )


@router.delete("/{mistake_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mistake(
    mistake_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_student),
):
    """Delete a mistake record"""
    mistake = await MistakeService.get_mistake_by_id(db, mistake_id)
    if not mistake:
        raise HTTPException(status_code=404, detail="Mistake record not found")
    
    student = await get_student_from_user(db, current_user)
    if mistake.student_id != student.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    await MistakeService.delete_mistake(db, mistake)
    await db.commit()


@router.get("/{mistake_id}/similar", response_model=list)
async def get_similar_questions(
    mistake_id: str,
    limit: int = Query(5, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get similar questions for a mistake"""
    questions = await MistakeService.get_similar_questions(db, mistake_id, limit)
    
    return [
        {
            "id": q.id,
            "subject": q.subject,
            "question_type": q.question_type,
            "difficulty": q.difficulty,
            "content": q.content,
        }
        for q in questions
    ]
