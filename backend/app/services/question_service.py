"""
Question service - v1.1.0 升级
支持主辅知识点、权重、多维度筛选
"""
from typing import List, Optional, Tuple
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.question import Question, QuestionTag, QuestionKnowledgePoint
from app.models.knowledge_point import KnowledgePoint, KnowledgePointPrerequisite
from app.services.number_grading import loads_dict
from app.schemas.question import (
    QuestionCreate,
    QuestionUpdate,
    KnowledgePointCreate,
    KnowledgePointFilter,
    QuestionKnowledgePointCreate,
)


class QuestionService:
    """Service for question operations"""
    
    @staticmethod
    async def get_list(
        db: AsyncSession,
        page: int = 1,
        page_size: int = 10,
        subject: Optional[str] = None,
        grade: Optional[int] = None,
        question_type: Optional[str] = None,
        difficulty: Optional[int] = None,
        knowledge_point_id: Optional[str] = None,
        keyword: Optional[str] = None,
        only_active: bool = False,
    ) -> Tuple[List[Question], int]:
        """Get question list with pagination and filters"""
        query = (
            select(Question)
            .options(
                selectinload(Question.tags).selectinload(QuestionTag.knowledge_point),
                selectinload(Question.knowledge_points).selectinload(QuestionKnowledgePoint.knowledge_point)
            )
        )
        count_query = select(func.count(Question.id))
        
        # Apply filters
        conditions = []
        if only_active:
            conditions.append(or_(Question.status.is_(None), Question.status == "active"))
        if subject:
            conditions.append(Question.subject == subject)
        if grade is not None:
            conditions.append(Question.grade == grade)
        if question_type:
            conditions.append(Question.question_type == question_type)
        if difficulty is not None:
            conditions.append(Question.difficulty == difficulty)
        if knowledge_point_id:
            # 知识点关联统一走 question_knowledge_points（模型注释：该表替代旧 question_tags），
            # 否则讲解页/画像按知识点抽题会落空（旧表仅剩历史 EN 数据）
            query = query.join(
                QuestionKnowledgePoint,
                QuestionKnowledgePoint.question_id == Question.id,
            ).where(QuestionKnowledgePoint.knowledge_point_id == knowledge_point_id)
            count_query = count_query.join(
                QuestionKnowledgePoint,
                QuestionKnowledgePoint.question_id == Question.id,
            ).where(QuestionKnowledgePoint.knowledge_point_id == knowledge_point_id)
        
        if conditions:
            query = query.where(and_(*conditions))
            count_query = count_query.where(and_(*conditions))
        
        # Get total count
        total = await db.scalar(count_query) or 0
        
        # Get paginated results
        offset = (page - 1) * page_size
        query = query.order_by(Question.created_at.desc()).offset(offset).limit(page_size)
        result = await db.execute(query)
        questions = list(result.scalars().all())
        
        return questions, total
    
    @staticmethod
    async def get_by_id(db: AsyncSession, question_id: str) -> Optional[Question]:
        """Get question by ID"""
        result = await db.execute(
            select(Question)
            .options(
                selectinload(Question.tags).selectinload(QuestionTag.knowledge_point),
                selectinload(Question.knowledge_points).selectinload(QuestionKnowledgePoint.knowledge_point)
            )
            .where(Question.id == question_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(
        db: AsyncSession,
        data: QuestionCreate,
        created_by: str,
    ) -> Question:
        """Create a new question - v1.1.0 升级支持主辅知识点"""
        answer = data.answer.model_dump()
        explanation = answer.get("explanation") or data.analysis
        answer["explanation"] = explanation
        question = Question(
            subject=data.subject,
            grade=data.grade,
            question_type=data.question_type,
            difficulty=data.difficulty,
            content=data.content.model_dump(),
            answer=answer,
            analysis=explanation,
            source="manual",
            status="pending",
            created_by=created_by,
        )
        db.add(question)
        await db.flush()
        
        # Add knowledge points (新接口优先)
        if data.knowledge_points:
            # 使用新的知识点关联方式
            for kp_data in data.knowledge_points:
                qkp = QuestionKnowledgePoint(
                    question_id=question.id,
                    knowledge_point_id=kp_data.knowledge_point_id,
                    is_primary=kp_data.is_primary,
                    weight=kp_data.weight,
                    cognitive_level=kp_data.cognitive_level,
                )
                db.add(qkp)
        elif data.knowledge_point_ids:
            # 兼容旧接口
            for kp_id in data.knowledge_point_ids:
                tag = QuestionTag(
                    question_id=question.id,
                    knowledge_point_id=kp_id,
                )
                db.add(tag)
                # 同时创建新的关联记录
                qkp = QuestionKnowledgePoint(
                    question_id=question.id,
                    knowledge_point_id=kp_id,
                    is_primary=True,
                    weight=5,
                )
                db.add(qkp)
        
        await db.flush()
        
        # Reload with relationships
        result = await db.execute(
            select(Question)
            .options(
                selectinload(Question.tags).selectinload(QuestionTag.knowledge_point),
                selectinload(Question.knowledge_points).selectinload(QuestionKnowledgePoint.knowledge_point)
            )
            .where(Question.id == question.id)
        )
        return result.scalar_one()
    
    @staticmethod
    async def update(
        db: AsyncSession,
        question: Question,
        data: QuestionUpdate,
    ) -> Question:
        """Update question - v1.1.0 升级支持主辅知识点"""
        update_data = data.model_dump(exclude_unset=True, exclude={"knowledge_point_ids", "knowledge_points"})
        
        # Handle content and answer serialization
        if "content" in update_data and update_data["content"]:
            update_data["content"] = {**loads_dict(question.content), **update_data["content"]}
        if "answer" in update_data and update_data["answer"]:
            update_data["answer"] = {**loads_dict(question.answer), **update_data["answer"]}
        
        old_answer = loads_dict(question.answer)
        canonical_answer = update_data.get("answer", old_answer)
        explanation_changed = "answer" in update_data and canonical_answer.get("explanation") != old_answer.get("explanation")
        analysis_changed = "analysis" in update_data and update_data["analysis"] != question.analysis
        if explanation_changed or analysis_changed:
            explanation = canonical_answer.get("explanation") if explanation_changed else update_data["analysis"]
            update_data["answer"] = {**canonical_answer, "explanation": explanation}
            update_data["analysis"] = explanation
        if "answer" in update_data or "analysis" in update_data:
            content = dict(update_data.get("content") or loads_dict(question.content))
            if "answer" in content:
                content["answer"] = update_data.get("answer", old_answer).get("correct")
            if "explanation" in content:
                content["explanation"] = update_data.get("analysis", question.analysis)
            update_data["content"] = content

        for field, value in update_data.items():
            setattr(question, field, value)
        
        if data.model_fields_set:
            question.status = "pending"
            content = dict(loads_dict(question.content))
            content.pop("quality_review", None)
            question.content = content

        # Update knowledge points (新接口优先)
        if data.knowledge_points is not None:
            # Delete existing QuestionKnowledgePoint records
            existing_qkps = (await db.execute(
                select(QuestionKnowledgePoint).where(QuestionKnowledgePoint.question_id == question.id)
            )).scalars().all()
            for qkp in existing_qkps:
                await db.delete(qkp)
            
            # Add new QuestionKnowledgePoint records
            for kp_data in data.knowledge_points:
                qkp = QuestionKnowledgePoint(
                    question_id=question.id,
                    knowledge_point_id=kp_data.knowledge_point_id,
                    is_primary=kp_data.is_primary,
                    weight=kp_data.weight,
                    cognitive_level=kp_data.cognitive_level,
                )
                db.add(qkp)
        elif data.knowledge_point_ids is not None:
            # 兼容旧接口
            # Delete existing tags
            existing_tags = (await db.execute(
                select(QuestionTag).where(QuestionTag.question_id == question.id)
            )).scalars().all()
            for tag in existing_tags:
                await db.delete(tag)
            
            # Delete existing QuestionKnowledgePoint records
            existing_qkps = (await db.execute(
                select(QuestionKnowledgePoint).where(QuestionKnowledgePoint.question_id == question.id)
            )).scalars().all()
            for qkp in existing_qkps:
                await db.delete(qkp)
            
            # Add new tags and QuestionKnowledgePoint records
            for kp_id in data.knowledge_point_ids:
                tag = QuestionTag(
                    question_id=question.id,
                    knowledge_point_id=kp_id,
                )
                db.add(tag)
                qkp = QuestionKnowledgePoint(
                    question_id=question.id,
                    knowledge_point_id=kp_id,
                    is_primary=True,
                    weight=5,
                )
                db.add(qkp)
        
        await db.flush()
        
        # Reload with relationships
        result = await db.execute(
            select(Question)
            .options(
                selectinload(Question.tags).selectinload(QuestionTag.knowledge_point),
                selectinload(Question.knowledge_points).selectinload(QuestionKnowledgePoint.knowledge_point)
            )
            .where(Question.id == question.id)
        )
        return result.scalar_one()
    
    @staticmethod
    async def delete(db: AsyncSession, question: Question) -> None:
        """Delete question"""
        await db.delete(question)
        await db.flush()


class KnowledgePointService:
    """Service for knowledge point operations - v1.1.0 升级"""
    
    @staticmethod
    async def get_chapter_sources(db: AsyncSession, kp_id: str) -> List[dict]:
        """获取知识点所属的章节来源 - v1.1.0 新增"""
        from app.models.textbook import Chapter, Textbook, ChapterKnowledgePoint
        
        result = await db.execute(
            select(ChapterKnowledgePoint, Chapter, Textbook)
            .join(Chapter, ChapterKnowledgePoint.chapter_id == Chapter.id)
            .join(Textbook, Chapter.textbook_id == Textbook.id)
            .where(ChapterKnowledgePoint.knowledge_point_id == kp_id)
            .order_by(ChapterKnowledgePoint.order_index)
        )
        
        sources = []
        for row in result.all():
            ckp, chapter, textbook = row
            sources.append({
                "chapter_id": chapter.id,
                "chapter_code": chapter.chapter_code,
                "chapter_title": chapter.title,
                "textbook_id": textbook.id,
                "textbook_name": textbook.name,
                "is_core": ckp.is_core or False,
                "order_index": ckp.order_index,
            })
        return sources
    
    @staticmethod
    async def get_chapter_sources_batch(db: AsyncSession, kp_ids: List[str]) -> dict:
        """批量获取多个知识点的章节来源 - v1.1.0 新增
        SQLite 有 SQL 变量数量限制(默认999)，需要分批查询。
        """
        from app.models.textbook import Chapter, Textbook, ChapterKnowledgePoint
        
        if not kp_ids:
            return {}
        
        # 分批查询，每批最多 500 个 ID（留余量给 JOIN 条件）
        BATCH_SIZE = 500
        sources_map = {}
        
        for i in range(0, len(kp_ids), BATCH_SIZE):
            batch_ids = kp_ids[i:i + BATCH_SIZE]
            result = await db.execute(
                select(ChapterKnowledgePoint, Chapter, Textbook)
                .join(Chapter, ChapterKnowledgePoint.chapter_id == Chapter.id)
                .join(Textbook, Chapter.textbook_id == Textbook.id)
                .where(ChapterKnowledgePoint.knowledge_point_id.in_(batch_ids))
                .order_by(ChapterKnowledgePoint.knowledge_point_id, ChapterKnowledgePoint.order_index)
            )
            
            for row in result.all():
                ckp, chapter, textbook = row
                kp_id = ckp.knowledge_point_id
                if kp_id not in sources_map:
                    sources_map[kp_id] = []
                sources_map[kp_id].append({
                    "chapter_id": chapter.id,
                    "chapter_code": chapter.chapter_code,
                    "chapter_title": chapter.title,
                    "textbook_id": textbook.id,
                    "textbook_name": textbook.name,
                    "is_core": ckp.is_core or False,
                    "order_index": ckp.order_index,
                })
        return sources_map
    
    @staticmethod
    async def get_list(
        db: AsyncSession,
        subject: Optional[str] = None,
        grade: Optional[int] = None,
        dimension: Optional[str] = None,
        curriculum: Optional[str] = None,
        level: Optional[str] = None,
        unit: Optional[str] = None,
        parent_id: Optional[str] = None,
        keyword: Optional[str] = None,
    ) -> List[KnowledgePoint]:
        """Get knowledge points by filters - v1.1.0 升级支持多维度筛选"""
        query = select(KnowledgePoint)
        
        # 基础筛选
        if subject:
            query = query.where(KnowledgePoint.subject == subject)
        if grade is not None:
            query = query.where(KnowledgePoint.grade == grade)
        
        # v1.1.0 新增筛选
        if dimension:
            query = query.where(KnowledgePoint.dimension == dimension)
        if curriculum:
            query = query.where(KnowledgePoint.curriculum == curriculum)
        if level:
            query = query.where(KnowledgePoint.level == level)
        if unit:
            query = query.where(KnowledgePoint.unit == unit)
        if parent_id is not None:
            if parent_id == "":
                # 查询根节点
                query = query.where(KnowledgePoint.parent_id.is_(None))
            else:
                query = query.where(KnowledgePoint.parent_id == parent_id)
        if keyword:
            query = query.where(
                or_(
                    KnowledgePoint.name.ilike(f"%{keyword}%"),
                    KnowledgePoint.code.ilike(f"%{keyword}%"),
                    KnowledgePoint.description.ilike(f"%{keyword}%")
                )
            )
        
        query = query.order_by(KnowledgePoint.code, KnowledgePoint.name)
        result = await db.execute(query)
        return list(result.scalars().all())
    
    @staticmethod
    async def get_tree(
        db: AsyncSession,
        subject: Optional[str] = None,
        grade: Optional[int] = None,
        dimension: Optional[str] = None,
        curriculum: Optional[str] = None,
        level: Optional[str] = None,
    ) -> List[dict]:
        """Get knowledge points as tree structure - v1.1.0 升级"""
        points = await KnowledgePointService.get_list(
            db, subject, grade, dimension, curriculum, level
        )
        
        # 批量获取章节来源
        kp_ids = [p.id for p in points]
        sources_map = await KnowledgePointService.get_chapter_sources_batch(db, kp_ids)
        
        # Build tree with v1.1.0 fields
        point_map = {
            p.id: {
                "id": p.id,
                "subject": p.subject,
                "grade": p.grade,
                "name": p.name,
                "code": p.code,
                "dimension": p.dimension,
                "curriculum": p.curriculum,
                "level": p.level,
                "stage": p.stage,
                "unit": p.unit,
                "description": p.description,
                "chapter_sources": sources_map.get(p.id, []),
                "children": []
            } for p in points
        }
        roots = []
        
        for p in points:
            node = point_map[p.id]
            if p.parent_id and p.parent_id in point_map:
                point_map[p.parent_id]["children"].append(node)
            else:
                roots.append(node)
        
        return roots
    
    @staticmethod
    async def get_by_id(db: AsyncSession, kp_id: str) -> Optional[KnowledgePoint]:
        """Get knowledge point by ID"""
        result = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.id == kp_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_by_code(db: AsyncSession, code: str) -> Optional[KnowledgePoint]:
        """Get knowledge point by code - v1.1.0 新增"""
        result = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.code == code)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(db: AsyncSession, data: KnowledgePointCreate) -> KnowledgePoint:
        """Create a new knowledge point - v1.1.0 升级"""
        kp = KnowledgePoint(
            subject=data.subject,
            grade=data.grade,
            name=data.name,
            parent_id=data.parent_id,
            code=data.code,
            dimension=data.dimension,
            curriculum=data.curriculum,
            level=data.level,
            stage=data.stage or 1,
            unit=data.unit,
            description=data.description,
            content_items=data.content_items,
        )
        db.add(kp)
        await db.flush()
        return kp
    
    @staticmethod
    async def update(
        db: AsyncSession,
        kp: KnowledgePoint,
        data: "KnowledgePointUpdate",
    ) -> KnowledgePoint:
        """Update knowledge point - v1.1.0 新增"""
        from app.schemas.question import KnowledgePointUpdate as KPUpdate
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(kp, field, value)
        await db.flush()
        return kp
    
    @staticmethod
    async def delete(db: AsyncSession, kp: KnowledgePoint) -> None:
        """Delete knowledge point"""
        await db.delete(kp)
        await db.flush()
    
    @staticmethod
    async def get_dimensions(db: AsyncSession, subject: Optional[str] = None) -> List[str]:
        """获取所有可用的维度列表 - v1.1.0 新增"""
        query = select(KnowledgePoint.dimension).distinct().where(KnowledgePoint.dimension.isnot(None))
        if subject:
            query = query.where(KnowledgePoint.subject == subject)
        result = await db.execute(query)
        return [r for r in result.scalars().all() if r]
    
    @staticmethod
    async def get_curriculums(db: AsyncSession, subject: Optional[str] = None) -> List[str]:
        """获取所有可用的教材体系列表 - v1.1.0 新增"""
        query = select(KnowledgePoint.curriculum).distinct().where(KnowledgePoint.curriculum.isnot(None))
        if subject:
            query = query.where(KnowledgePoint.subject == subject)
        result = await db.execute(query)
        return [r for r in result.scalars().all() if r]
    
    @staticmethod
    async def get_levels(db: AsyncSession, curriculum: Optional[str] = None) -> List[str]:
        """获取所有可用的级别列表 - v1.1.0 新增"""
        query = select(KnowledgePoint.level).distinct().where(KnowledgePoint.level.isnot(None))
        if curriculum:
            query = query.where(KnowledgePoint.curriculum == curriculum)
        result = await db.execute(query)
        return [r for r in result.scalars().all() if r]
    
    @staticmethod
    async def get_prerequisites(db: AsyncSession, kp_id: str) -> List[KnowledgePoint]:
        """获取知识点的前置知识点列表 - v1.1.0 新增"""
        result = await db.execute(
            select(KnowledgePoint)
            .join(KnowledgePointPrerequisite, KnowledgePoint.id == KnowledgePointPrerequisite.prerequisite_kp_id)
            .where(KnowledgePointPrerequisite.kp_id == kp_id)
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def add_prerequisite(db: AsyncSession, kp_id: str, prerequisite_kp_id: str) -> KnowledgePointPrerequisite:
        """添加知识点前置关系 - v1.1.0 新增"""
        prereq = KnowledgePointPrerequisite(
            kp_id=kp_id,
            prerequisite_kp_id=prerequisite_kp_id,
        )
        db.add(prereq)
        await db.flush()
        return prereq
