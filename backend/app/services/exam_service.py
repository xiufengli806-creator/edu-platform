"""
Exam service for test paper management
"""
from typing import List, Optional, Tuple
from decimal import Decimal
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.exam import Exam, ExamQuestion, ExamStatus
from app.models.question import Question
from app.schemas.exam import (
    ExamCreate,
    ExamUpdate,
    ExamQuestionCreate,
    AutoGenerateRequest,
)


class ExamService:
    """Service for exam operations"""
    
    @staticmethod
    async def get_list(
        db: AsyncSession,
        page: int = 1,
        page_size: int = 10,
        subject: Optional[str] = None,
        grade: Optional[int] = None,
        status: Optional[str] = None,
        created_by: Optional[str] = None,
    ) -> Tuple[List[dict], int]:
        """Get exam list with pagination and filters"""
        # Build subquery for question count
        question_count_subq = (
            select(func.count(ExamQuestion.id).label('question_count'))
            .where(ExamQuestion.exam_id == Exam.id)
            .correlate(Exam)
            .scalar_subquery()
        )
        
        query = select(
            Exam,
            question_count_subq.label('question_count')
        )
        count_query = select(func.count(Exam.id))
        
        # Apply filters
        conditions = []
        if subject:
            conditions.append(Exam.subject == subject)
        if grade is not None:
            conditions.append(Exam.grade == grade)
        if status:
            conditions.append(Exam.status == status)
        if created_by:
            conditions.append(Exam.created_by == created_by)
        
        if conditions:
            query = query.where(and_(*conditions))
            count_query = count_query.where(and_(*conditions))
        
        # Get total count
        total = await db.scalar(count_query) or 0
        
        # Get paginated results
        offset = (page - 1) * page_size
        query = query.order_by(Exam.created_at.desc()).offset(offset).limit(page_size)
        result = await db.execute(query)
        rows = result.all()
        
        # Convert to list of dicts with question_count
        exams = []
        for row in rows:
            exam = row[0]
            exam._question_count = row[1] or 0
            exams.append(exam)
        
        return exams, total
    
    @staticmethod
    async def get_by_id(db: AsyncSession, exam_id: str) -> Optional[Exam]:
        """Get exam by ID with questions"""
        result = await db.execute(
            select(Exam)
            .options(selectinload(Exam.questions).selectinload(ExamQuestion.question))
            .where(Exam.id == exam_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(
        db: AsyncSession,
        data: ExamCreate,
        created_by: str,
    ) -> Exam:
        """Create a new exam"""
        exam = Exam(
            title=data.title,
            subject=data.subject,
            grade=data.grade,
            duration=data.duration,
            total_score=data.total_score,
            description=data.description,
            settings=data.settings,
            created_by=created_by,
        )
        db.add(exam)
        await db.flush()
        
        # Add questions
        if data.questions:
            for idx, q in enumerate(data.questions):
                eq = ExamQuestion(
                    exam_id=exam.id,
                    question_id=q.question_id,
                    score=q.score,
                    order_num=q.order_num or (idx + 1),
                )
                db.add(eq)
        
        await db.flush()
        
        # Reload with relationships
        result = await db.execute(
            select(Exam)
            .options(selectinload(Exam.questions).selectinload(ExamQuestion.question))
            .where(Exam.id == exam.id)
        )
        return result.scalar_one()
    
    @staticmethod
    async def update(
        db: AsyncSession,
        exam: Exam,
        data: ExamUpdate,
    ) -> Exam:
        """Update exam"""
        update_data = data.model_dump(exclude_unset=True, exclude={"questions"})
        
        for field, value in update_data.items():
            setattr(exam, field, value)
        
        # Update questions if provided
        if data.questions is not None:
            # Delete existing questions
            existing = (await db.execute(
                select(ExamQuestion).where(ExamQuestion.exam_id == exam.id)
            )).scalars().all()
            for eq in existing:
                await db.delete(eq)
            
            # Add new questions
            for idx, q in enumerate(data.questions):
                eq = ExamQuestion(
                    exam_id=exam.id,
                    question_id=q.question_id,
                    score=q.score,
                    order_num=q.order_num or (idx + 1),
                )
                db.add(eq)
        
        await db.flush()
        
        # Reload with relationships
        result = await db.execute(
            select(Exam)
            .options(selectinload(Exam.questions).selectinload(ExamQuestion.question))
            .where(Exam.id == exam.id)
        )
        return result.scalar_one()
    
    @staticmethod
    async def delete(db: AsyncSession, exam: Exam) -> None:
        """Delete exam"""
        await db.delete(exam)
        await db.flush()
    
    @staticmethod
    async def auto_generate(
        db: AsyncSession,
        data: AutoGenerateRequest,
        created_by: str,
    ) -> Exam:
        """Auto-generate exam based on criteria"""
        # Build base query for questions
        base_query = select(Question)
        conditions = [
            Question.subject == data.subject,
            # 已下架（含结构异常隔离）的题不进卷（审计 F09）
            or_(Question.status.is_(None), Question.status == "active"),
        ]
        
        if data.grade is not None:
            conditions.append(Question.grade == data.grade)
        
        if data.knowledge_point_ids:
            from app.models.question import QuestionTag
            base_query = base_query.join(QuestionTag).where(
                QuestionTag.knowledge_point_id.in_(data.knowledge_point_ids)
            )

        # conditions 必须落到查询上，否则科目/年级/下架过滤都形同虚设（审计 F09）
        base_query = base_query.where(and_(*conditions))
        
        # Select questions by type
        selected_questions = []
        total_score = Decimal("0")
        order_num = 1
        
        # Choice questions
        if data.choice_count > 0:
            query = base_query.where(
                Question.question_type == "choice"
            ).order_by(func.random()).limit(data.choice_count)
            result = await db.execute(query)
            for q in result.scalars().all():
                selected_questions.append({
                    "question_id": q.id,
                    "score": data.choice_score,
                    "order_num": order_num,
                })
                total_score += data.choice_score
                order_num += 1
        
        # Fill blank questions
        if data.fill_blank_count > 0:
            query = base_query.where(
                Question.question_type == "fill_blank"
            ).order_by(func.random()).limit(data.fill_blank_count)
            result = await db.execute(query)
            for q in result.scalars().all():
                selected_questions.append({
                    "question_id": q.id,
                    "score": data.fill_blank_score,
                    "order_num": order_num,
                })
                total_score += data.fill_blank_score
                order_num += 1
        
        # Short answer questions
        if data.short_answer_count > 0:
            query = base_query.where(
                Question.question_type == "short_answer"
            ).order_by(func.random()).limit(data.short_answer_count)
            result = await db.execute(query)
            for q in result.scalars().all():
                selected_questions.append({
                    "question_id": q.id,
                    "score": data.short_answer_score,
                    "order_num": order_num,
                })
                total_score += data.short_answer_score
                order_num += 1
        
        # Create exam
        exam_create = ExamCreate(
            title=data.title,
            subject=data.subject,
            grade=data.grade,
            duration=data.duration,
            total_score=total_score,
            questions=[ExamQuestionCreate(**q) for q in selected_questions],
        )
        
        return await ExamService.create(db, exam_create, created_by)
    
    @staticmethod
    async def add_question(
        db: AsyncSession,
        exam_id: str,
        question_id: str,
        score: Decimal = Decimal("10.0"),
    ) -> ExamQuestion:
        """Add a question to exam"""
        # Get max order_num
        result = await db.execute(
            select(func.max(ExamQuestion.order_num)).where(ExamQuestion.exam_id == exam_id)
        )
        max_order = result.scalar() or 0
        
        eq = ExamQuestion(
            exam_id=exam_id,
            question_id=question_id,
            score=score,
            order_num=max_order + 1,
        )
        db.add(eq)
        await db.flush()
        return eq
    
    @staticmethod
    async def remove_question(db: AsyncSession, exam_id: str, question_id: str) -> None:
        """Remove a question from exam"""
        result = await db.execute(
            select(ExamQuestion).where(
                ExamQuestion.exam_id == exam_id,
                ExamQuestion.question_id == question_id,
            )
        )
        eq = result.scalar_one_or_none()
        if eq:
            await db.delete(eq)
            await db.flush()
    
    @staticmethod
    async def reorder_questions(
        db: AsyncSession,
        exam_id: str,
        question_ids: List[str],
    ) -> None:
        """Reorder questions in exam"""
        for idx, qid in enumerate(question_ids):
            result = await db.execute(
                select(ExamQuestion).where(
                    ExamQuestion.exam_id == exam_id,
                    ExamQuestion.question_id == qid,
                )
            )
            eq = result.scalar_one_or_none()
            if eq:
                eq.order_num = idx + 1
        
        await db.flush()
