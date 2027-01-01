"""
Knowledge Explanation service - 知识讲解服务
支持讲解内容管理、学习追踪
"""
from typing import List, Optional, Tuple
from datetime import datetime
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.explanation import KnowledgeExplanation, ExplanationLearningRecord
from app.models.knowledge_point import KnowledgePoint
from app.models.question import QuestionKnowledgePoint
from app.schemas.explanation import (
    ExplanationCreate,
    ExplanationUpdate,
    ExplanationFilter,
    LearningRecordUpdate,
)


class ExplanationService:
    """Service for knowledge explanation operations"""
    
    @staticmethod
    async def get_list(
        db: AsyncSession,
        page: int = 1,
        page_size: int = 10,
        subject: Optional[str] = None,
        dimension: Optional[str] = None,
        curriculum: Optional[str] = None,
        level: Optional[str] = None,
        knowledge_point_id: Optional[str] = None,
        keyword: Optional[str] = None,
        has_content: Optional[bool] = None,
    ) -> Tuple[List[KnowledgeExplanation], int]:
        """Get explanation list with pagination and filters"""
        query = (
            select(KnowledgeExplanation)
            .options(selectinload(KnowledgeExplanation.knowledge_point))
        )
        count_query = select(func.count(KnowledgeExplanation.id))
        
        # Join with knowledge_points for filtering
        query = query.join(KnowledgePoint)
        count_query = count_query.join(KnowledgePoint)
        
        # Apply filters
        conditions = []
        if subject:
            conditions.append(KnowledgePoint.subject == subject)
        if dimension:
            conditions.append(KnowledgePoint.dimension == dimension)
        if curriculum:
            conditions.append(KnowledgePoint.curriculum == curriculum)
        if level:
            conditions.append(KnowledgePoint.level == level)
        if knowledge_point_id:
            conditions.append(KnowledgeExplanation.knowledge_point_id == knowledge_point_id)
        if keyword:
            conditions.append(
                or_(
                    KnowledgeExplanation.title.ilike(f"%{keyword}%"),
                    KnowledgeExplanation.summary.ilike(f"%{keyword}%"),
                    KnowledgePoint.name.ilike(f"%{keyword}%"),
                )
            )
        if has_content is not None:
            if has_content:
                conditions.append(KnowledgeExplanation.content.isnot(None))
            else:
                conditions.append(KnowledgeExplanation.content.is_(None))
        
        if conditions:
            query = query.where(and_(*conditions))
            count_query = count_query.where(and_(*conditions))
        
        # Get total count
        total = await db.scalar(count_query) or 0
        
        # Get paginated results
        offset = (page - 1) * page_size
        query = query.order_by(KnowledgeExplanation.created_at.desc()).offset(offset).limit(page_size)
        result = await db.execute(query)
        explanations = list(result.scalars().all())
        
        return explanations, total
    
    @staticmethod
    async def get_by_id(db: AsyncSession, explanation_id: str) -> Optional[KnowledgeExplanation]:
        """Get explanation by ID"""
        result = await db.execute(
            select(KnowledgeExplanation)
            .options(selectinload(KnowledgeExplanation.knowledge_point))
            .where(KnowledgeExplanation.id == explanation_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_by_knowledge_point_id(
        db: AsyncSession, 
        knowledge_point_id: str
    ) -> Optional[KnowledgeExplanation]:
        """Get explanation by knowledge point ID (one-to-one)"""
        result = await db.execute(
            select(KnowledgeExplanation)
            .options(selectinload(KnowledgeExplanation.knowledge_point))
            .where(KnowledgeExplanation.knowledge_point_id == knowledge_point_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(
        db: AsyncSession,
        data: ExplanationCreate,
        created_by: str,
    ) -> KnowledgeExplanation:
        """Create a new explanation"""
        # Check if explanation already exists for this knowledge point
        existing = await ExplanationService.get_by_knowledge_point_id(db, data.knowledge_point_id)
        if existing:
            raise ValueError(f"知识点 {data.knowledge_point_id} 已有关联讲解")
        
        explanation = KnowledgeExplanation(
            knowledge_point_id=data.knowledge_point_id,
            title=data.title,
            summary=data.summary,
            content=data.content,
            examples=data.examples.model_dump() if data.examples else None,
            key_points=data.key_points.model_dump() if data.key_points else None,
            sections=data.sections.model_dump() if data.sections else None,
            estimated_time=data.estimated_time,
            ai_generated=data.ai_generated,
            created_by=created_by,
        )
        db.add(explanation)
        await db.flush()
        
        # Load the relationship
        await db.refresh(explanation, ["knowledge_point"])
        
        return explanation
    
    @staticmethod
    async def update(
        db: AsyncSession,
        explanation: KnowledgeExplanation,
        data: ExplanationUpdate,
    ) -> KnowledgeExplanation:
        """Update an explanation"""
        update_data = data.model_dump(exclude_unset=True)
        
        # Handle JSON fields
        if "examples" in update_data and update_data["examples"]:
            update_data["examples"] = [e.model_dump() if hasattr(e, 'model_dump') else e for e in update_data["examples"]]
        if "key_points" in update_data and update_data["key_points"]:
            update_data["key_points"] = [k.model_dump() if hasattr(k, 'model_dump') else k for k in update_data["key_points"]]
        if "sections" in update_data and update_data["sections"]:
            update_data["sections"] = [s.model_dump() if hasattr(s, 'model_dump') else s for s in update_data["sections"]]
        
        for field, value in update_data.items():
            setattr(explanation, field, value)
        
        explanation.updated_at = datetime.utcnow().isoformat()
        await db.flush()
        await db.refresh(explanation, ["knowledge_point"])
        
        return explanation
    
    @staticmethod
    async def delete(db: AsyncSession, explanation: KnowledgeExplanation) -> None:
        """Delete an explanation"""
        await db.delete(explanation)
        await db.flush()
    
    @staticmethod
    async def increment_view_count(db: AsyncSession, explanation: KnowledgeExplanation) -> None:
        """Increment view count"""
        explanation.view_count += 1
        await db.flush()
    
    @staticmethod
    async def update_question_count(db: AsyncSession, explanation: KnowledgeExplanation) -> int:
        """Update question count based on associated questions"""
        count = await db.scalar(
            select(func.count(QuestionKnowledgePoint.id))
            .where(QuestionKnowledgePoint.knowledge_point_id == explanation.knowledge_point_id)
        ) or 0
        
        explanation.question_count = count
        await db.flush()
        return count


class LearningRecordService:
    """Service for explanation learning records"""
    
    # 完成学习所需的最低进度水位（与 ExplanationLearningRecord.update_progress 的判定保持一致）
    LEARNED_PROGRESS_FLOOR = 90
    
    @staticmethod
    async def get_or_create(
        db: AsyncSession,
        user_id: str,
        explanation_id: str,
    ) -> ExplanationLearningRecord:
        """Get or create learning record for user and explanation"""
        result = await db.execute(
            select(ExplanationLearningRecord)
            .where(
                and_(
                    ExplanationLearningRecord.user_id == user_id,
                    ExplanationLearningRecord.explanation_id == explanation_id,
                )
            )
        )
        record = result.scalar_one_or_none()
        
        if not record:
            record = ExplanationLearningRecord(
                user_id=user_id,
                explanation_id=explanation_id,
            )
            db.add(record)
            await db.flush()
        
        return record
    
    @staticmethod
    async def update_progress(
        db: AsyncSession,
        record: ExplanationLearningRecord,
        data: LearningRecordUpdate,
    ) -> ExplanationLearningRecord:
        """Update learning progress"""
        record.update_progress(data.progress, data.time_spent)
        if data.last_position is not None:
            record.last_position = data.last_position
        record.updated_at = datetime.utcnow().isoformat()
        await db.flush()
        return record
    
    @staticmethod
    async def mark_learned(
        db: AsyncSession,
        user_id: str,
        explanation_id: str,
        time_increment: int = 0,
    ) -> ExplanationLearningRecord:
        """把讲解标记为「已学过」，不依赖页面滚动位置

        口径：学生在本讲解下完成一次有效作答即视为学过，因此进度直接顶到完成线，
        由 update_progress 统一转入 completed 并写入 completed_at。
        已完成的记录只累加时长，不重写完成时间。
        """
        record = await LearningRecordService.get_or_create(db, user_id, explanation_id)
        if record.status == "completed":
            record.time_spent = (record.time_spent or 0) + time_increment
        else:
            record.update_progress(LearningRecordService.LEARNED_PROGRESS_FLOOR, time_increment)
        record.updated_at = datetime.utcnow().isoformat()
        await db.flush()
        return record
    
    @staticmethod
    async def get_user_stats(
        db: AsyncSession,
        user_id: str,
        subject: Optional[str] = None,
    ) -> dict:
        """Get user's learning progress statistics"""
        # Base query for total explanations
        total_query = select(func.count(KnowledgeExplanation.id))
        if subject:
            total_query = total_query.join(KnowledgePoint).where(KnowledgePoint.subject == subject)
        
        total_explanations = await db.scalar(total_query) or 0
        
        # Query for records
        records_query = (
            select(ExplanationLearningRecord)
            .join(KnowledgeExplanation)
            .join(KnowledgePoint)
            .where(ExplanationLearningRecord.user_id == user_id)
        )
        if subject:
            records_query = records_query.where(KnowledgePoint.subject == subject)
        
        result = await db.execute(records_query)
        records = list(result.scalars().all())
        
        # Calculate stats
        completed_count = sum(1 for r in records if r.status == "completed")
        learning_count = sum(1 for r in records if r.status == "learning")
        not_started_count = total_explanations - len(records)
        total_time_spent = sum(r.time_spent for r in records)
        completion_rate = (completed_count / total_explanations * 100) if total_explanations > 0 else 0
        
        return {
            "total_explanations": total_explanations,
            "completed_count": completed_count,
            "learning_count": learning_count,
            "not_started_count": not_started_count,
            "total_time_spent": total_time_spent,
            "completion_rate": round(completion_rate, 2),
        }
    
    @staticmethod
    async def get_user_records(
        db: AsyncSession,
        user_id: str,
        status: Optional[str] = None,
    ) -> List[ExplanationLearningRecord]:
        """Get all learning records for a user"""
        query = (
            select(ExplanationLearningRecord)
            .options(
                selectinload(ExplanationLearningRecord.explanation).selectinload(
                    KnowledgeExplanation.knowledge_point
                )
            )
            .where(ExplanationLearningRecord.user_id == user_id)
        )
        
        if status:
            query = query.where(ExplanationLearningRecord.status == status)
        
        result = await db.execute(query)
        return list(result.scalars().all())
