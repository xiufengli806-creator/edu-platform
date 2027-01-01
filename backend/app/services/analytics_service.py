"""
Analytics Service for learning reports and statistics
"""
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from decimal import Decimal
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.submission import Submission, SubmissionStatus
from app.models.mistake_record import MistakeRecord
from app.models.question import Question
from app.models.assignment import Assignment
from app.models.class_ import Class, class_students
from app.models.student import Student
from app.models.parent import Parent
from app.models.knowledge_point import KnowledgePoint


class AnalyticsService:
    """Service for learning analytics and reports"""

    @staticmethod
    async def get_student_report(
        db: AsyncSession,
        student_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Get comprehensive learning report for a student"""
        if not start_date:
            start_date = datetime.utcnow() - timedelta(days=30)
        if not end_date:
            end_date = datetime.utcnow()

        # Get submissions in date range
        submissions_result = await db.execute(
            select(Submission).where(
                and_(
                    Submission.student_id == student_id,
                    Submission.submitted_at >= start_date,
                    Submission.submitted_at <= end_date,
                    Submission.status == SubmissionStatus.GRADED.value,
                )
            )
        )
        submissions = submissions_result.scalars().all()

        # Calculate basic stats
        total_assignments = len(submissions)
        total_score = sum(float(s.total_score or 0) for s in submissions)
        avg_score = total_score / total_assignments if total_assignments > 0 else 0

        # Get mistake records
        mistakes_result = await db.execute(
            select(MistakeRecord).where(MistakeRecord.student_id == student_id)
        )
        mistakes = mistakes_result.scalars().all()

        total_mistakes = len(mistakes)
        mastered_mistakes = len([m for m in mistakes if m.mastery_level >= 3])

        # Calculate knowledge point mastery
        kp_mastery = await AnalyticsService._calculate_knowledge_mastery(db, student_id)

        # Calculate score trend (by week)
        score_trend = await AnalyticsService._calculate_score_trend(db, student_id, start_date, end_date)

        # Get recent submissions
        recent_result = await db.execute(
            select(Submission)
            .where(Submission.student_id == student_id)
            .order_by(Submission.submitted_at.desc())
            .limit(5)
        )
        recent_submissions = recent_result.scalars().all()

        return {
            "summary": {
                "total_assignments": total_assignments,
                "average_score": round(avg_score, 1),
                "total_mistakes": total_mistakes,
                "mastered_mistakes": mastered_mistakes,
                "mastery_rate": round(mastered_mistakes / total_mistakes * 100, 1) if total_mistakes > 0 else 0,
            },
            "knowledge_mastery": kp_mastery,
            "score_trend": score_trend,
            "recent_submissions": [
                {
                    "id": s.id,
                    "assignment_id": s.assignment_id,
                    "score": float(s.total_score or 0),
                    "submitted_at": s.submitted_at.isoformat() if s.submitted_at else None,
                }
                for s in recent_submissions
            ],
        }

    @staticmethod
    async def _calculate_knowledge_mastery(
        db: AsyncSession, student_id: str
    ) -> List[Dict[str, Any]]:
        """Calculate mastery level for each knowledge point"""
        from app.models.question import QuestionTag
        
        # Get all mistakes with question and knowledge point info
        result = await db.execute(
            select(MistakeRecord, Question, QuestionTag)
            .join(Question, MistakeRecord.question_id == Question.id)
            .join(QuestionTag, QuestionTag.question_id == Question.id)
            .where(MistakeRecord.student_id == student_id)
        )
        rows = result.all()

        # Group by knowledge point
        kp_stats: Dict[str, Dict] = {}
        for mistake, question, qtag in rows:
            kp_id = qtag.knowledge_point_id
            if not kp_id:
                continue
            
            if kp_id not in kp_stats:
                kp_stats[kp_id] = {
                    "knowledge_point_id": kp_id,
                    "total_questions": 0,
                    "wrong_count": 0,
                    "mastered_count": 0,
                    "avg_mastery_level": 0,
                    "mastery_levels": [],
                }
            
            kp_stats[kp_id]["total_questions"] += 1
            kp_stats[kp_id]["wrong_count"] += 1
            if mistake.mastery_level >= 3:
                kp_stats[kp_id]["mastered_count"] += 1
            kp_stats[kp_id]["mastery_levels"].append(mistake.mastery_level)

        # Get knowledge point names
        kp_ids = list(kp_stats.keys())
        if kp_ids:
            kp_result = await db.execute(
                select(KnowledgePoint).where(KnowledgePoint.id.in_(kp_ids))
            )
            knowledge_points = {kp.id: kp.name for kp in kp_result.scalars().all()}

        # Calculate final stats
        result_list = []
        for kp_id, stats in kp_stats.items():
            avg_mastery = sum(stats["mastery_levels"]) / len(stats["mastery_levels"]) if stats["mastery_levels"] else 0
            result_list.append({
                "knowledge_point_id": kp_id,
                "knowledge_point_name": knowledge_points.get(kp_id, "未知"),
                "total_questions": stats["total_questions"],
                "wrong_count": stats["wrong_count"],
                "mastered_count": stats["mastered_count"],
                "mastery_level": round(avg_mastery, 1),
                "mastery_rate": round(stats["mastered_count"] / stats["wrong_count"] * 100, 1) if stats["wrong_count"] > 0 else 0,
            })

        # Sort by mastery level (lowest first - need most attention)
        result_list.sort(key=lambda x: x["mastery_level"])
        return result_list[:10]  # Return top 10 weakest

    @staticmethod
    async def _calculate_score_trend(
        db: AsyncSession,
        student_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> List[Dict[str, Any]]:
        """Calculate score trend over time"""
        # Get submissions grouped by week
        result = await db.execute(
            select(Submission)
            .where(
                and_(
                    Submission.student_id == student_id,
                    Submission.submitted_at >= start_date,
                    Submission.submitted_at <= end_date,
                    Submission.status == SubmissionStatus.GRADED.value,
                )
            )
            .order_by(Submission.submitted_at)
        )
        submissions = result.scalars().all()

        # Group by week
        weekly_scores: Dict[str, List[float]] = {}
        for s in submissions:
            if not s.submitted_at:
                continue
            week_start = s.submitted_at - timedelta(days=s.submitted_at.weekday())
            week_key = week_start.strftime("%Y-%m-%d")
            if week_key not in weekly_scores:
                weekly_scores[week_key] = []
            weekly_scores[week_key].append(float(s.total_score or 0))

        # Calculate weekly averages
        trend = []
        for week, scores in sorted(weekly_scores.items()):
            trend.append({
                "week": week,
                "average_score": round(sum(scores) / len(scores), 1),
                "assignment_count": len(scores),
            })

        return trend

    @staticmethod
    async def get_class_report(
        db: AsyncSession,
        class_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Get class-level learning report for teachers"""
        if not start_date:
            start_date = datetime.utcnow() - timedelta(days=30)
        if not end_date:
            end_date = datetime.utcnow()

        # Get class students（eager load user：异步下懒加载 student.user 会报 MissingGreenlet）
        from sqlalchemy.orm import selectinload
        students_result = await db.execute(
            select(Student)
            .options(selectinload(Student.user))
            .select_from(class_students)
            .join(Student, class_students.c.student_id == Student.id)
            .where(class_students.c.class_id == class_id)
        )
        students = students_result.scalars().all()
        student_ids = [s.id for s in students]

        if not student_ids:
            return {
                "class_info": {"id": class_id},
                "summary": {
                    "total_students": 0,
                    "average_score": 0,
                    "submission_rate": 0,
                },
                "student_rankings": [],
                "knowledge_analysis": [],
            }

        # Get all submissions for class students
        submissions_result = await db.execute(
            select(Submission).where(
                and_(
                    Submission.student_id.in_(student_ids),
                    Submission.submitted_at >= start_date,
                    Submission.submitted_at <= end_date,
                    Submission.status == SubmissionStatus.GRADED.value,
                )
            )
        )
        submissions = submissions_result.scalars().all()

        # Calculate class average
        total_score = sum(float(s.total_score or 0) for s in submissions)
        avg_score = total_score / len(submissions) if submissions else 0

        # Calculate per-student stats
        student_stats: Dict[str, Dict] = {}
        for s in submissions:
            if s.student_id not in student_stats:
                student_stats[s.student_id] = {"scores": [], "submissions": 0}
            student_stats[s.student_id]["scores"].append(float(s.total_score or 0))
            student_stats[s.student_id]["submissions"] += 1

        # Build student rankings
        rankings = []
        for student in students:
            stats = student_stats.get(student.id, {"scores": [], "submissions": 0})
            avg = sum(stats["scores"]) / len(stats["scores"]) if stats["scores"] else 0
            rankings.append({
                "student_id": student.id,
                "student_name": student.user.real_name if student.user else student.student_id,
                "average_score": round(avg, 1),
                "submission_count": stats["submissions"],
            })

        # Sort by average score
        rankings.sort(key=lambda x: x["average_score"], reverse=True)

        # Get class info
        class_result = await db.execute(select(Class).where(Class.id == class_id))
        class_obj = class_result.scalar_one_or_none()

        return {
            "class_info": {
                "id": class_id,
                "name": class_obj.name if class_obj else "未知班级",
            },
            "summary": {
                "total_students": len(students),
                "average_score": round(avg_score, 1),
                "total_submissions": len(submissions),
                "submission_rate": round(len(student_stats) / len(students) * 100, 1) if students else 0,
            },
            "student_rankings": rankings,
        }

    @staticmethod
    async def get_parent_children(
        db: AsyncSession, parent_id: str
    ) -> List[Dict[str, Any]]:
        """Get all children linked to a parent"""
        # Use a single query to get student info with user data
        from sqlalchemy import func
        from app.models.user import User
        
        result = await db.execute(
            select(
                Student.id,
                Student.user_id,
                User.real_name,
                User.username,
                func.count(MistakeRecord.id).label('mistake_count')
            )
            .select_from(Student)
            .join(Parent, Student.parents)
            .join(User, Student.user_id == User.id)
            .outerjoin(MistakeRecord, MistakeRecord.student_id == Student.id)
            .where(Parent.id == parent_id)
            .group_by(Student.id, Student.user_id, User.real_name, User.username)
        )
        rows = result.all()

        children = []
        for row in rows:
            children.append({
                "student_id": row.id,
                "name": row.real_name or row.username,
                "username": row.username,
                "total_mistakes": row.mistake_count,
                "recent_submissions": 0,  # Skip for simplicity
            })

        return children

    @staticmethod
    async def bind_child(
        db: AsyncSession, parent_id: str, student_username: str
    ) -> Dict[str, Any]:
        """Bind a student to a parent by student username"""
        from app.models.user import User
        from sqlalchemy.orm import selectinload

        # Find student by username
        user_result = await db.execute(
            select(User).where(User.username == student_username)
        )
        user = user_result.scalar_one_or_none()

        if not user:
            return {"success": False, "message": "用户不存在"}

        # Get student profile
        student_result = await db.execute(
            select(Student).where(Student.user_id == user.id)
        )
        student = student_result.scalar_one_or_none()

        if not student:
            return {"success": False, "message": "该用户不是学生"}

        # Get parent with students loaded
        parent_result = await db.execute(
            select(Parent)
            .options(selectinload(Parent.students))
            .where(Parent.id == parent_id)
        )
        parent = parent_result.scalar_one_or_none()

        if not parent:
            return {"success": False, "message": "家长账户不存在"}

        # Check if already bound
        student_ids = [s.id for s in parent.students]
        if student.id in student_ids:
            return {"success": False, "message": "该学生已绑定"}

        # Bind
        parent.students.append(student)
        await db.commit()

        return {
            "success": True,
            "message": "绑定成功",
            "student": {
                "student_id": student.id,
                "name": user.real_name or user.username,
            },
        }
