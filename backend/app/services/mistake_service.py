"""
Mistake service for managing student mistake records
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.mistake_record import MistakeRecord
from app.models.question import Question, QuestionTag
from app.models.student import Student
from app.models.knowledge_point import KnowledgePoint


class MistakeService:
    """Service for mistake record operations"""
    
    @staticmethod
    async def get_student_mistakes(
        db: AsyncSession,
        student_id: str,
        subject: Optional[str] = None,
        mastery_level: Optional[int] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[List[Dict[str, Any]], int]:
        """Get mistake records for a student with filters"""
        # Build base query
        query = (
            select(MistakeRecord)
            .options(
                selectinload(MistakeRecord.question),
            )
            .where(MistakeRecord.student_id == student_id)
        )
        count_query = (
            select(func.count(MistakeRecord.id))
            .where(MistakeRecord.student_id == student_id)
        )
        
        # Apply subject filter
        if subject:
            query = query.join(Question, MistakeRecord.question_id == Question.id)
            count_query = count_query.join(Question, MistakeRecord.question_id == Question.id)
            query = query.where(Question.subject == subject)
            count_query = count_query.where(Question.subject == subject)
        
        # Apply mastery level filter
        if mastery_level is not None:
            query = query.where(MistakeRecord.mastery_level == mastery_level)
            count_query = count_query.where(MistakeRecord.mastery_level == mastery_level)
        
        # Get total count
        total = await db.scalar(count_query) or 0
        
        # Get paginated results
        offset = (page - 1) * page_size
        query = query.order_by(MistakeRecord.created_at.desc()).offset(offset).limit(page_size)
        result = await db.execute(query)
        records = result.scalars().all()
        
        # Build response with question details
        mistakes = []
        for record in records:
            question = record.question
            mistakes.append({
                "id": record.id,
                "question_id": record.question_id,
                "question_type": question.question_type if question else None,
                "question_content": question.content if question else None,
                "wrong_answer": record.wrong_answer,
                "correct_answer": record.correct_answer,
                "confidence": record.confidence,
                "entry_reason": record.entry_reason or "wrong",
                "mastery_level": record.mastery_level,
                "review_count": record.review_count,
                "correct_count": record.correct_count,
                "first_wrong_at": record.first_wrong_at,
                "last_review_at": record.last_review_at,
                "notes": record.notes,
                "is_mastered": record.is_mastered,
                "created_at": record.created_at,
            })
        
        return mistakes, total
    
    @staticmethod
    async def get_mistake_by_id(
        db: AsyncSession,
        mistake_id: str,
    ) -> Optional[MistakeRecord]:
        """Get mistake record by ID"""
        result = await db.execute(
            select(MistakeRecord)
            .options(
                selectinload(MistakeRecord.question),
            )
            .where(MistakeRecord.id == mistake_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def update_notes(
        db: AsyncSession,
        mistake: MistakeRecord,
        notes: str,
    ) -> MistakeRecord:
        """Update notes for a mistake record"""
        mistake.notes = notes
        mistake.updated_at = datetime.utcnow()
        await db.flush()
        return mistake
    
    @staticmethod
    async def mark_review(
        db: AsyncSession,
        mistake: MistakeRecord,
        is_correct: bool,
    ) -> MistakeRecord:
        """Mark a review attempt for a mistake"""
        if is_correct:
            mistake.mark_correct()
        else:
            mistake.mark_wrong()
        
        await db.flush()
        return mistake
    
    @staticmethod
    async def get_mistake_statistics(
        db: AsyncSession,
        student_id: str,
    ) -> Dict[str, Any]:
        """Get mistake statistics for a student"""
        # Total mistakes
        total = await db.scalar(
            select(func.count(MistakeRecord.id))
            .where(MistakeRecord.student_id == student_id)
        ) or 0
        
        # By mastery level
        by_mastery = {}
        for level in range(6):
            count = await db.scalar(
                select(func.count(MistakeRecord.id))
                .where(
                    and_(
                        MistakeRecord.student_id == student_id,
                        MistakeRecord.mastery_level == level,
                    )
                )
            ) or 0
            by_mastery[str(level)] = count
        
        # By subject
        by_subject_result = await db.execute(
            select(Question.subject, func.count(MistakeRecord.id))
            .join(Question, MistakeRecord.question_id == Question.id)
            .where(MistakeRecord.student_id == student_id)
            .group_by(Question.subject)
        )
        by_subject = {row[0]: row[1] for row in by_subject_result.fetchall()}
        
        # Mastered count
        mastered = await db.scalar(
            select(func.count(MistakeRecord.id))
            .where(
                and_(
                    MistakeRecord.student_id == student_id,
                    MistakeRecord.mastery_level >= 3,
                )
            )
        ) or 0
        
        return {
            "total": total,
            "mastered": mastered,
            "not_mastered": total - mastered,
            "by_mastery": by_mastery,
            "by_subject": by_subject,
        }
    
    @staticmethod
    async def get_similar_questions(
        db: AsyncSession,
        mistake_id: str,
        limit: int = 5,
    ) -> List[Question]:
        """Get similar questions for a mistake (same knowledge points)"""
        mistake = await db.execute(
            select(MistakeRecord)
            .options(selectinload(MistakeRecord.question))
            .where(MistakeRecord.id == mistake_id)
        )
        mistake = mistake.scalar_one_or_none()
        
        if not mistake or not mistake.question:
            return []
        
        # Get knowledge points for the question
        kp_result = await db.execute(
            select(QuestionTag.knowledge_point_id)
            .where(QuestionTag.question_id == mistake.question_id)
        )
        kp_ids = [row[0] for row in kp_result.fetchall()]
        
        if not kp_ids:
            return []
        
        # Find questions with same knowledge points
        similar_result = await db.execute(
            select(Question)
            .join(QuestionTag, Question.id == QuestionTag.question_id)
            .where(
                and_(
                    QuestionTag.knowledge_point_id.in_(kp_ids),
                    Question.id != mistake.question_id,
                )
            )
            .distinct()
            .limit(limit)
        )
        
        return list(similar_result.scalars().all())
    
    @staticmethod
    async def delete_mistake(
        db: AsyncSession,
        mistake: MistakeRecord,
    ) -> None:
        """Delete a mistake record"""
        await db.delete(mistake)
        await db.flush()
