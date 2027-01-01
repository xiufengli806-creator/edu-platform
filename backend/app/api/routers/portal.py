"""
Portal API router - 门户页面数据接口
"""
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import APIResponse
from app.core.deps import get_current_user
from app.models.user import User
from app.models.question import Question
from app.models.knowledge_point import KnowledgePoint
from app.models.textbook import Textbook
from app.models.class_ import Class, class_students
from app.models.assignment import Assignment
from app.models.submission import Submission, SubmissionStatus
from app.models.student import Student

router = APIRouter(prefix="/portal", tags=["portal"])


@router.get("/stats")
async def get_portal_stats(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """
    获取门户统计数据
    根据用户角色返回不同的统计信息
    """
    role = current_user.role
    stats = {}

    if role in ["admin", "superadmin"]:
        # 管理员：全局统计
        user_count = await session.execute(select(func.count(User.id)))
        stats["user_count"] = user_count.scalar() or 0

        class_count = await session.execute(select(func.count(Class.id)))
        stats["class_count"] = class_count.scalar() or 0

        question_count = await session.execute(select(func.count(Question.id)))
        stats["question_count"] = question_count.scalar() or 0

        knowledge_count = await session.execute(select(func.count(KnowledgePoint.id)))
        stats["knowledge_count"] = knowledge_count.scalar() or 0

        textbook_count = await session.execute(select(func.count(Textbook.id)))
        stats["textbook_count"] = textbook_count.scalar() or 0

        # 今日活跃用户（简化：今日有创建记录的用户）
        today_active = await session.execute(
            select(func.count(User.id)).where(
                func.date(User.created_at) == func.date("now")
            )
        )
        stats["today_active"] = today_active.scalar() or 0

    elif role == "teacher":
        # 教师：教学相关统计
        question_count = await session.execute(select(func.count(Question.id)))
        stats["question_count"] = question_count.scalar() or 0

        class_count = await session.execute(select(func.count(Class.id)))
        stats["class_count"] = class_count.scalar() or 0

        assignment_count = await session.execute(select(func.count(Assignment.id)))
        stats["assignment_count"] = assignment_count.scalar() or 0

        # 待批改作业数
        pending_submissions = await session.execute(
            select(func.count(Submission.id)).where(Submission.status == "submitted")
        )
        stats["pending_submissions"] = pending_submissions.scalar() or 0

    elif role == "student":
        # 学生：学习相关统计（与 /submissions/my-assignments 口径一致）
        student_result = await session.execute(
            select(Student).where(Student.user_id == current_user.id)
        )
        student = student_result.scalar_one_or_none()

        pending = 0
        completed = 0
        if student:
            # 待完成 = 所在班级已发布且尚无提交记录的作业
            class_ids_result = await session.execute(
                select(class_students.c.class_id).where(class_students.c.student_id == student.id)
            )
            class_ids = [row[0] for row in class_ids_result.fetchall()]
            if class_ids:
                submitted_assignment_ids = (
                    select(Submission.assignment_id)
                    .where(Submission.student_id == student.id)
                    .scalar_subquery()
                )
                pending_count = await session.execute(
                    select(func.count(Assignment.id)).where(
                        Assignment.class_id.in_(class_ids),
                        Assignment.status == "published",
                        Assignment.id.notin_(submitted_assignment_ids),
                    )
                )
                pending = pending_count.scalar() or 0

            # 已完成 = 已提交/已批改的提交数（排除进行中草稿）
            completed_result = await session.execute(
                select(func.count(Submission.id)).where(
                    Submission.student_id == student.id,
                    Submission.status.in_([SubmissionStatus.SUBMITTED.value, SubmissionStatus.GRADED.value]),
                )
            )
            completed = completed_result.scalar() or 0

        stats["pending_assignments"] = pending
        stats["completed_submissions"] = completed

    elif role == "parent":
        # 家长：孩子学习统计
        stats["bound_students"] = 0  # 需要查询家长绑定的学生数

    return APIResponse.success(data=stats)


@router.get("/activities")
async def get_recent_activities(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """
    获取最近活动列表
    """
    activities = []

    def to_iso(value):
        """created_at 在各模型中有 DateTime 与字符串两种存法，统一转 ISO 字符串"""
        if not value:
            return None
        return value.isoformat() if hasattr(value, "isoformat") else str(value)

    # 最近创建的用户
    recent_users = await session.execute(
        select(User).order_by(User.created_at.desc()).limit(5)
    )
    for user in recent_users.scalars().all():
        activities.append({
            "type": "user_created",
            "title": f"新用户注册: {user.real_name or user.username}",
            "description": f"角色: {user.role}",
            "time": to_iso(user.created_at),
        })

    # 最近创建的题目
    recent_questions = await session.execute(
        select(Question).order_by(Question.created_at.desc()).limit(5)
    )
    for question in recent_questions.scalars().all():
        activities.append({
            "type": "question_created",
            "title": f"新题目录入",
            "description": f"题目类型: {getattr(question, 'question_type', '未知')}",
            "time": to_iso(question.created_at),
        })

    # 按时间排序，取最新的10条
    activities.sort(key=lambda x: x.get("time") or "", reverse=True)
    activities = activities[:10]

    return APIResponse.success(data=activities)
