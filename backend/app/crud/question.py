"""
Question CRUD operations
"""
from typing import Optional, List, Tuple
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.question import Question, QuestionTag
from app.models.knowledge_point import KnowledgePoint


async def create_question(
    session: AsyncSession,
    subject: str,
    question_type: str,
    content: dict,
    answer: dict,
    created_by: str,
    grade: Optional[int] = None,
    difficulty: int = 3,
    analysis: Optional[str] = None,
    source: str = "manual",
) -> Question:
    """Create a new question"""
    question = Question(
        subject=subject,
        grade=grade,
        question_type=question_type,
        difficulty=difficulty,
        content=content,
        answer=answer,
        analysis=analysis,
        source=source,
        created_by=created_by,
    )
    session.add(question)
    await session.flush()
    return question


async def get_question_by_id(session: AsyncSession, question_id: str) -> Optional[Question]:
    """Get question by ID with knowledge points"""
    result = await session.execute(
        select(Question)
        .options(selectinload(Question.tags).selectinload(QuestionTag.knowledge_point))
        .where(Question.id == question_id)
    )
    return result.scalar_one_or_none()


async def get_questions_paginated(
    session: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    subject: Optional[str] = None,
    grade: Optional[int] = None,
    question_type: Optional[str] = None,
    difficulty: Optional[int] = None,
    knowledge_point_id: Optional[str] = None,
    keyword: Optional[str] = None,
    created_by: Optional[str] = None,
) -> Tuple[List[Question], int]:
    """Get paginated questions with filters"""
    query = select(Question).options(selectinload(Question.tags).selectinload(QuestionTag.knowledge_point))
    
    # Apply filters
    conditions = []
    if subject:
        conditions.append(Question.subject == subject)
    if grade is not None:
        conditions.append(Question.grade == grade)
    if question_type:
        conditions.append(Question.question_type == question_type)
    if difficulty is not None:
        conditions.append(Question.difficulty == difficulty)
    if created_by:
        conditions.append(Question.created_by == created_by)
    if knowledge_point_id:
        # Join with question_tags
        query = query.join(QuestionTag, Question.id == QuestionTag.question_id)
        conditions.append(QuestionTag.knowledge_point_id == knowledge_point_id)
    if keyword:
        # Search in content JSON text field
        conditions.append(Question.content["text"].astext.ilike(f"%{keyword}%"))
    
    if conditions:
        query = query.where(and_(*conditions))
    
    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = await session.scalar(count_query) or 0
    
    # Paginate
    query = query.order_by(Question.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    
    result = await session.execute(query)
    questions = list(result.scalars().all())
    
    return questions, total


async def update_question(
    session: AsyncSession,
    question: Question,
    **kwargs,
) -> Question:
    """Update question fields"""
    for key, value in kwargs.items():
        if value is not None and hasattr(question, key):
            setattr(question, key, value)
    await session.flush()
    return question


async def delete_question(session: AsyncSession, question_id: str) -> bool:
    """Delete question by ID"""
    question = await get_question_by_id(session, question_id)
    if not question:
        return False
    await session.delete(question)
    return True


async def add_knowledge_point_to_question(
    session: AsyncSession,
    question_id: str,
    knowledge_point_id: str,
) -> Optional[QuestionTag]:
    """Add knowledge point to question"""
    # Check if already exists
    result = await session.execute(
        select(QuestionTag).where(
            and_(
                QuestionTag.question_id == question_id,
                QuestionTag.knowledge_point_id == knowledge_point_id,
            )
        )
    )
    if result.scalar_one_or_none():
        return None
    
    tag = QuestionTag(question_id=question_id, knowledge_point_id=knowledge_point_id)
    session.add(tag)
    await session.flush()
    return tag


async def remove_knowledge_point_from_question(
    session: AsyncSession,
    question_id: str,
    knowledge_point_id: str,
) -> bool:
    """Remove knowledge point from question"""
    result = await session.execute(
        select(QuestionTag).where(
            and_(
                QuestionTag.question_id == question_id,
                QuestionTag.knowledge_point_id == knowledge_point_id,
            )
        )
    )
    tag = result.scalar_one_or_none()
    if not tag:
        return False
    await session.delete(tag)
    return True


async def set_question_knowledge_points(
    session: AsyncSession,
    question_id: str,
    knowledge_point_ids: List[str],
) -> None:
    """Set knowledge points for question (replace all)"""
    # Remove existing
    result = await session.execute(
        select(QuestionTag).where(QuestionTag.question_id == question_id)
    )
    for tag in result.scalars().all():
        await session.delete(tag)
    
    # Add new
    for kp_id in knowledge_point_ids:
        tag = QuestionTag(question_id=question_id, knowledge_point_id=kp_id)
        session.add(tag)
    
    await session.flush()


# ============ Knowledge Point CRUD ============

async def create_knowledge_point(
    session: AsyncSession,
    subject: str,
    name: str,
    grade: Optional[int] = None,
    parent_id: Optional[str] = None,
) -> KnowledgePoint:
    """Create a new knowledge point"""
    kp = KnowledgePoint(
        subject=subject,
        grade=grade,
        name=name,
        parent_id=parent_id,
    )
    session.add(kp)
    await session.flush()
    return kp


async def get_knowledge_point_by_id(session: AsyncSession, kp_id: str) -> Optional[KnowledgePoint]:
    """Get knowledge point by ID"""
    result = await session.execute(
        select(KnowledgePoint).where(KnowledgePoint.id == kp_id)
    )
    return result.scalar_one_or_none()


async def get_knowledge_points_by_subject(
    session: AsyncSession,
    subject: str,
    grade: Optional[int] = None,
) -> List[KnowledgePoint]:
    """Get knowledge points by subject and optionally grade"""
    query = select(KnowledgePoint).where(KnowledgePoint.subject == subject)
    if grade is not None:
        query = query.where(KnowledgePoint.grade == grade)
    query = query.order_by(KnowledgePoint.name)
    result = await session.execute(query)
    return list(result.scalars().all())


async def get_all_knowledge_points(session: AsyncSession) -> List[KnowledgePoint]:
    """Get all knowledge points"""
    result = await session.execute(select(KnowledgePoint).order_by(KnowledgePoint.subject, KnowledgePoint.name))
    return list(result.scalars().all())


async def update_knowledge_point(
    session: AsyncSession,
    kp: KnowledgePoint,
    **kwargs,
) -> KnowledgePoint:
    """Update knowledge point fields"""
    for key, value in kwargs.items():
        if value is not None and hasattr(kp, key):
            setattr(kp, value)
    await session.flush()
    return kp


async def delete_knowledge_point(session: AsyncSession, kp_id: str) -> bool:
    """Delete knowledge point by ID"""
    kp = await get_knowledge_point_by_id(session, kp_id)
    if not kp:
        return False
    await session.delete(kp)
    return True
