"""
Recommendation Service for personalized practice recommendations

v2.0 - 假会优先推荐策略 (2A-3)
- 优先推荐"假会"(false_mastery)知识点的题——学生自己意识不到的问题最需要外部干预
- 其次推荐"模糊"(fuzzy)知识点的题
- 结合前置关系链路，推荐根源薄弱点的练习
"""
from typing import List, Dict, Any, Optional
from sqlalchemy import select, and_, not_, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mistake_record import MistakeRecord
from app.models.question import Question, QuestionTag
from app.models.submission import Submission, SubmissionStatus
from app.models.knowledge_point import KnowledgePoint, KnowledgePointPrerequisite
from app.models.cognition import KnowledgePointMastery
from app.models.student import Student
from app.models.learning_loop import LearningCheckpoint
from app.services import policy_service as pol


# 掌握状态权重：假会最需关注，其次模糊，然后空白
MASTERY_PRIORITY = {
    "false_mastery": 100,  # 假会：最优先，学生自己意识不到的问题
    "fuzzy": 50,           # 模糊：不太确定
    "blank": 10,           # 空白：还没学过但可能是前置知识薄弱
    "mastered": 0,         # 真会：不需要推荐
}

# 推荐理由文案
REASON_TEMPLATES = {
    "false_mastery": "这个知识点你之前答错过但以为对了，需要再巩固一下",
    "fuzzy": "这个知识点你不太确定，多练几道就清楚了",
    "blank_prerequisite": "这是「{target_name}」的前置知识，先打好基础",
    "weak_area": "这是你的薄弱知识点，针对性练习",
}


class RecommendationService:
    """Service for generating personalized practice recommendations"""

    @staticmethod
    async def get_recommendations(
        db: AsyncSession,
        student_id: str,
        limit: int = 10,
        difficulty_range: Optional[tuple] = None,
    ) -> Dict[str, Any]:
        """
        Get personalized practice recommendations based on mastery status.
        
        Algorithm (v2.0 假会优先):
        1. 从 kp_mastery 表获取学生掌握状态
        2. 按优先级排序：假会 > 模糊 > 空白（含前置关系薄弱）
        3. 为每个薄弱知识点推荐题目
        4. 附带推荐理由
        
        Args:
            db: Database session
            student_id: Student ID
            limit: Maximum number of recommendations
            difficulty_range: Optional tuple (min_difficulty, max_difficulty)
        
        Returns:
            Dict with recommendations and weak knowledge points
        """
        # Step 1: Get weak knowledge points with mastery status
        weak_points = await RecommendationService._get_weak_knowledge_points_v2(db, student_id)

        # Step 1b: 未关闭卡点优先 + 本考区 scope 过滤
        open_cp_ids = await RecommendationService._open_checkpoint_kp_ids(db, student_id)
        profile_id = await RecommendationService._student_profile_id(db, student_id)
        if open_cp_ids:
            for wp in weak_points:
                if wp["knowledge_point_id"] in open_cp_ids:
                    wp["priority_score"] += 200
                    wp["reason"] = "你有一个未关闭的卡点对准这个知识点，优先练这里"
                    wp["reason_type"] = "open_checkpoint"
            weak_points.sort(key=lambda x: x["priority_score"], reverse=True)
        if profile_id:
            weak_points = [
                wp for wp in weak_points
                if pol.is_main_path_kp(wp["knowledge_point_id"], profile_id, allow_unknown=True)
            ]
        
        if not weak_points:
            return {
                "recommendations": [],
                "weak_knowledge_points": [],
                "message": "暂无薄弱知识点，继续保持！",
                "profile_id": profile_id,
            }
        
        # Step 2: Get questions already answered (to exclude)
        answered_question_ids = await RecommendationService._get_answered_questions(db, student_id)
        
        # Step 3: Get recommended questions for each weak point
        recommendations = []
        seen_questions = set()
        
        for wp in weak_points[:8]:  # Focus on top 8 weakest points
            questions = await RecommendationService._get_questions_for_knowledge_point(
                db,
                wp["knowledge_point_id"],
                exclude_ids=answered_question_ids | seen_questions,
                difficulty_range=difficulty_range,
                limit=2  # Max 2 questions per knowledge point
            )
            
            for q in questions:
                seen_questions.add(q["id"])
                recommendations.append({
                    **q,
                    "reason": wp["reason"],
                    "reason_type": wp["status"],  # false_mastery/fuzzy/blank_prerequisite
                    "mastery_status": wp["status"],
                    "priority_score": wp["priority_score"],
                    "knowledge_point_name": wp["knowledge_point_name"],
                })
                
                if len(recommendations) >= limit:
                    break
            
            if len(recommendations) >= limit:
                break
        
        return {
            "recommendations": recommendations,
            "weak_knowledge_points": [
                {
                    "knowledge_point_id": wp["knowledge_point_id"],
                    "knowledge_point_name": wp["knowledge_point_name"],
                    "status": wp["status"],
                    "priority_score": wp["priority_score"],
                    "reason": wp["reason"],
                }
                for wp in weak_points
            ],
            "total_recommended": len(recommendations),
            "profile_id": profile_id,
            "open_checkpoint_kp_ids": list(open_cp_ids),
        }

    @staticmethod
    async def _student_profile_id(db: AsyncSession, student_id: str) -> Optional[str]:
        row = (
            await db.execute(select(Student).where(Student.id == student_id))
        ).scalar_one_or_none()
        if not row:
            return None
        rid = row.region_id or pol.default_region_id()
        yid = row.region_year_id or pol.default_year_id()
        resolved = pol.resolve_profile_for_grade(rid, grade=row.grade, year_id=yid)
        return resolved.get("profile_id")

    @staticmethod
    async def _open_checkpoint_kp_ids(db: AsyncSession, student_id: str) -> set:
        rows = (
            await db.execute(
                select(LearningCheckpoint.knowledge_point_id).where(
                    and_(
                        LearningCheckpoint.student_id == student_id,
                        LearningCheckpoint.status.in_(["open", "practicing", "retesting"]),
                        LearningCheckpoint.knowledge_point_id.isnot(None),
                    )
                )
            )
        ).all()
        return {r[0] for r in rows if r[0]}

    @staticmethod
    async def _get_weak_knowledge_points_v2(
        db: AsyncSession, student_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get knowledge points where student has low mastery, using v2.0 假会优先策略.
        
        优先级:
        1. false_mastery (假会) - 最优先，学生自己意识不到的问题
        2. fuzzy (模糊) - 其次
        3. blank with prerequisite weakness - 前置知识薄弱
        """
        # 获取学生的掌握状态记录
        mastery_result = await db.execute(
            select(
                KnowledgePointMastery.knowledge_point_id,
                KnowledgePointMastery.status,
                KnowledgePointMastery.wrong_count,
                KnowledgePointMastery.confident_wrong_count,
                KnowledgePointMastery.total_count,
                KnowledgePoint.name.label("knowledge_point_name"),
            )
            .join(KnowledgePoint, KnowledgePoint.id == KnowledgePointMastery.knowledge_point_id)
            .where(
                and_(
                    KnowledgePointMastery.student_id == student_id,
                    KnowledgePointMastery.status.in_(["false_mastery", "fuzzy"]),
                )
            )
        )
        
        weak_points = []
        for row in mastery_result.all():
            status = row.status
            priority_score = MASTERY_PRIORITY.get(status, 0)
            
            # 假会额外加权：自信地错越多，优先级越高
            if status == "false_mastery" and row.confident_wrong_count:
                priority_score += row.confident_wrong_count * 10
            
            reason = REASON_TEMPLATES.get(status, REASON_TEMPLATES["weak_area"])
            
            weak_points.append({
                "knowledge_point_id": row.knowledge_point_id,
                "knowledge_point_name": row.knowledge_point_name,
                "status": status,
                "wrong_count": row.wrong_count or 0,
                "priority_score": priority_score,
                "reason": reason,
            })
        
        # 按优先级排序
        weak_points.sort(key=lambda x: x["priority_score"], reverse=True)
        
        # 补充：检查前置关系薄弱的知识点
        # 如果某个知识点是空白，但它的前置知识有假会/模糊，也需要推荐
        prerequisite_weak = await RecommendationService._find_prerequisite_weakness(
            db, student_id, existing_kp_ids=[wp["knowledge_point_id"] for wp in weak_points]
        )
        weak_points.extend(prerequisite_weak)
        
        return weak_points[:15]  # 最多返回15个候选

    @staticmethod
    async def _find_prerequisite_weakness(
        db: AsyncSession, student_id: str, existing_kp_ids: List[str]
    ) -> List[Dict[str, Any]]:
        """
        查找前置关系薄弱的知识点：
        如果知识点A是空白，但它的前置知识点B是假会/模糊，则推荐A时说明原因。
        """
        if not existing_kp_ids:
            return []
        
        # 获取学生所有掌握状态
        all_mastery = await db.execute(
            select(
                KnowledgePointMastery.knowledge_point_id,
                KnowledgePointMastery.status,
            ).where(KnowledgePointMastery.student_id == student_id)
        )
        mastery_map = {row.knowledge_point_id: row.status for row in all_mastery.all()}
        
        # 获取知识点的前置关系
        prereq_result = await db.execute(
            select(
                KnowledgePointPrerequisite.kp_id,
                KnowledgePointPrerequisite.prerequisite_kp_id,
                KnowledgePoint.name.label("kp_name"),
            )
            .join(KnowledgePoint, KnowledgePoint.id == KnowledgePointPrerequisite.kp_id)
            .where(
                and_(
                    KnowledgePointPrerequisite.kp_id.notin_(existing_kp_ids),
                    KnowledgePointPrerequisite.prerequisite_kp_id.in_(existing_kp_ids),
                )
            )
        )
        
        prerequisite_weak = []
        seen_kp_ids = set(existing_kp_ids)
        
        for row in prereq_result.all():
            kp_id = row.kp_id
            if kp_id in seen_kp_ids:
                continue
            
            # 检查这个知识点本身的状态
            kp_status = mastery_map.get(kp_id, "blank")
            if kp_status in ["false_mastery", "fuzzy"]:
                continue  # 已经在弱列表里了
            
            # 它的前置知识有问题，推荐这个知识点
            prereq_status = mastery_map.get(row.prerequisite_kp_id, "blank")
            if prereq_status in ["false_mastery", "fuzzy"]:
                seen_kp_ids.add(kp_id)
                prerequisite_weak.append({
                    "knowledge_point_id": kp_id,
                    "knowledge_point_name": row.kp_name,
                    "status": "blank_prerequisite",
                    "wrong_count": 0,
                    "priority_score": 30,  # 低于假会/模糊，但仍需关注
                    "reason": REASON_TEMPLATES["blank_prerequisite"].format(target_name=row.kp_name),
                })
        
        return prerequisite_weak

    @staticmethod
    async def _get_weak_knowledge_points(
        db: AsyncSession, student_id: str
    ) -> List[Dict[str, Any]]:
        """
        [Deprecated] 旧版：从错题记录获取薄弱知识点
        保留用于向后兼容
        """
        result = await db.execute(
            select(
                QuestionTag.knowledge_point_id,
                KnowledgePoint.name.label("knowledge_point_name"),
                func.count(MistakeRecord.id).label("wrong_count"),
                func.avg(MistakeRecord.mastery_level).label("avg_mastery"),
            )
            .join(Question, MistakeRecord.question_id == Question.id)
            .join(QuestionTag, QuestionTag.question_id == Question.id)
            .join(KnowledgePoint, KnowledgePoint.id == QuestionTag.knowledge_point_id)
            .where(MistakeRecord.student_id == student_id)
            .where(MistakeRecord.mastery_level < 3)
            .group_by(QuestionTag.knowledge_point_id, KnowledgePoint.name)
            .order_by(func.avg(MistakeRecord.mastery_level).asc())
        )
        
        rows = result.all()
        return [
            {
                "knowledge_point_id": row.knowledge_point_id,
                "knowledge_point_name": row.knowledge_point_name,
                "wrong_count": row.wrong_count,
                "mastery_level": round(float(row.avg_mastery), 1) if row.avg_mastery else 0,
                "status": "weak",
                "priority_score": 10,
                "reason": "这是你的薄弱知识点，针对性练习",
            }
            for row in rows
        ]

    @staticmethod
    async def _get_answered_questions(
        db: AsyncSession, student_id: str
    ) -> set:
        """Get IDs of questions the student has already answered"""
        result = await db.execute(
            select(Submission.answers).where(
                and_(
                    Submission.student_id == student_id,
                    Submission.status == SubmissionStatus.GRADED.value,
                )
            )
        )
        
        answered_ids = set()
        for row in result.scalars().all():
            if row and isinstance(row, dict):
                answered_ids.update(row.keys())
        
        return answered_ids

    @staticmethod
    async def _get_questions_for_knowledge_point(
        db: AsyncSession,
        knowledge_point_id: str,
        exclude_ids: set,
        difficulty_range: Optional[tuple] = None,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Get questions for a specific knowledge point"""
        query = (
            select(Question)
            .join(QuestionTag, QuestionTag.question_id == Question.id)
            .where(QuestionTag.knowledge_point_id == knowledge_point_id)
        )
        
        if exclude_ids:
            query = query.where(not_(Question.id.in_(exclude_ids)))
        
        if difficulty_range:
            min_diff, max_diff = difficulty_range
            query = query.where(
                and_(
                    Question.difficulty >= min_diff,
                    Question.difficulty <= max_diff,
                )
            )
        
        query = query.order_by(Question.difficulty.asc()).limit(limit)
        
        result = await db.execute(query)
        questions = result.scalars().all()
        
        return [
            {
                "id": q.id,
                "question_type": q.question_type,
                "difficulty": q.difficulty,
                "subject": q.subject,
                "content": q.content,
            }
            for q in questions
        ]

    @staticmethod
    async def get_practice_set(
        db: AsyncSession,
        student_id: str,
        knowledge_point_ids: Optional[List[str]] = None,
        count: int = 10,
    ) -> Dict[str, Any]:
        """
        Generate a practice set for specific knowledge points or auto-selected weak points.
        """
        if not knowledge_point_ids:
            weak_points = await RecommendationService._get_weak_knowledge_points_v2(db, student_id)
            knowledge_point_ids = [wp["knowledge_point_id"] for wp in weak_points[:5]]
        
        if not knowledge_point_ids:
            return {
                "questions": [],
                "message": "没有找到可练习的题目"
            }
        
        answered_ids = await RecommendationService._get_answered_questions(db, student_id)
        
        query = (
            select(Question, KnowledgePoint.name.label("kp_name"))
            .join(QuestionTag, QuestionTag.question_id == Question.id)
            .join(KnowledgePoint, KnowledgePoint.id == QuestionTag.knowledge_point_id)
            .where(QuestionTag.knowledge_point_id.in_(knowledge_point_ids))
        )
        
        if answered_ids:
            query = query.where(not_(Question.id.in_(answered_ids)))
        
        query = query.order_by(func.random()).limit(count)
        
        result = await db.execute(query)
        rows = result.all()
        
        questions = [
            {
                "id": row.Question.id,
                "question_type": row.Question.question_type,
                "difficulty": row.Question.difficulty,
                "subject": row.Question.subject,
                "content": row.Question.content,
                "knowledge_point": row.kp_name,
            }
            for row in rows
        ]
        
        return {
            "questions": questions,
            "total": len(questions),
        }
