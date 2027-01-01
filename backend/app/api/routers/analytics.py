"""
Analytics router for learning reports
"""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.user import User, UserRole
from app.models.class_ import parent_students
from app.models.parent import Parent
from app.models.student import Student
from app.models.teacher import Teacher
from app.services.analytics_service import AnalyticsService
from app.services.daily_learning import get_daily_learning
from app.services.recommendation_service import RecommendationService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/daily-learning")
async def get_home_learning_progress(
    current_user: User = Depends(require_roles([UserRole.STUDENT.value, UserRole.PARENT.value])),
    db: AsyncSession = Depends(get_db),
):
    """The student's own activity, or activity of the parent's bound children."""
    students = select(Student.id, User.id, User.real_name, User.username).join(User, Student.user_id == User.id)
    if current_user.role == UserRole.PARENT.value:
        students = students.join(parent_students, parent_students.c.student_id == Student.id).join(
            Parent, Parent.id == parent_students.c.parent_id,
        ).where(Parent.user_id == current_user.id)
    else:
        students = students.where(Student.user_id == current_user.id)

    rows = await db.execute(students.order_by(User.real_name, User.id))
    return {
        "students": [
            {
                "id": student_id,
                "name": real_name or username,
                "days": await get_daily_learning(db, student_id, user_id),
            }
            for student_id, user_id, real_name, username in rows
        ]
    }


@router.get("/reports/me")
async def get_my_report(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get learning report for current student"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    # Get student profile
    from sqlalchemy import select
    result = await db.execute(
        select(Student).where(Student.user_id == current_user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")

    # Parse dates
    start_dt = datetime.strptime(start_date, "%Y-%m-%d") if start_date else None
    end_dt = datetime.strptime(end_date, "%Y-%m-%d") if end_date else None

    report = await AnalyticsService.get_student_report(
        db, student.id, start_dt, end_dt
    )
    return report


@router.get("/reports/student/{student_id}")
async def get_student_report(
    student_id: str,
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get learning report for a specific student (teacher/parent only)"""
    # Parse dates
    start_dt = datetime.strptime(start_date, "%Y-%m-%d") if start_date else None
    end_dt = datetime.strptime(end_date, "%Y-%m-%d") if end_date else None

    await _check_student_view_access(db, current_user, student_id)

    report = await AnalyticsService.get_student_report(
        db, student_id, start_dt, end_dt
    )
    return report


async def _check_student_view_access(db: AsyncSession, current_user: User, student_id: str) -> None:
    """查看指定学生数据的三级权限校验：超管任意 / 教师限同班 / 家长限绑定孩子"""
    from app.models.parent import Parent
    from app.models.class_ import parent_students, class_students, class_teachers
    from sqlalchemy import exists

    if current_user.role in (UserRole.SUPERADMIN.value, UserRole.ADMIN.value):
        return

    if current_user.role == UserRole.TEACHER.value:
        result = await db.execute(
            select(Teacher).where(Teacher.user_id == current_user.id)
        )
        teacher = result.scalar_one_or_none()
        if not teacher:
            raise HTTPException(status_code=404, detail="Teacher profile not found")
        # 教师只能看自己所带班级里的学生
        in_class = await db.execute(
            select(exists().where(
                (class_teachers.c.teacher_id == teacher.id)
                & (class_teachers.c.class_id == class_students.c.class_id)
                & (class_students.c.student_id == student_id)
            ))
        )
        if not in_class.scalar():
            raise HTTPException(status_code=403, detail="只能查看自己班级学生的数据")
        return

    if current_user.role == UserRole.PARENT.value:
        result = await db.execute(
            select(Parent).where(Parent.user_id == current_user.id)
        )
        parent = result.scalar_one_or_none()
        if not parent:
            raise HTTPException(status_code=404, detail="Parent profile not found")
        is_bound = await db.execute(
            select(exists().where(
                (parent_students.c.parent_id == parent.id)
                & (parent_students.c.student_id == student_id)
            ))
        )
        if not is_bound.scalar():
            raise HTTPException(status_code=403, detail="只能查看自己孩子的数据")
        return

    raise HTTPException(status_code=403, detail="Only teachers and parents can access this endpoint")


@router.get("/diagnoses/student/{student_id}")
async def get_student_diagnoses(
    student_id: str,
    limit: int = Query(30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """学生的 AI 认知诊断报告列表（2C-3：家长/教师可见）

    只读学生端已生成的诊断缓存，不提供生成能力（生成由学生端按需触发，控制 AI 成本）。
    权限：超管任意 / 教师限同班 / 家长限绑定孩子。
    """
    from app.models.cognition import AnswerDiagnosis
    from app.models.question import Question

    await _check_student_view_access(db, current_user, student_id)

    result = await db.execute(
        select(AnswerDiagnosis, Question)
        .join(Question, Question.id == AnswerDiagnosis.question_id)
        .where(AnswerDiagnosis.student_id == student_id)
        .order_by(AnswerDiagnosis.created_at.desc())
        .limit(limit)
    )
    rows = result.all()

    items = []
    for diag, q in rows:
        text = (q.content or {}).get("text", "") if isinstance(q.content, dict) else ""
        items.append({
            "id": diag.id,
            "submission_id": diag.submission_id,
            "question_id": diag.question_id,
            "question_text": text[:120],
            "subject": q.subject,
            "confidence": diag.confidence,
            "is_correct": diag.is_correct,
            "content": diag.content,
            "created_at": diag.created_at.isoformat() if diag.created_at else None,
        })

    return {"items": items, "total": len(items)}


@router.get("/reports/class/{class_id}")
async def get_class_report(
    class_id: str,
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    current_user: User = Depends(require_roles([UserRole.TEACHER.value, UserRole.ADMIN.value])),
    db: AsyncSession = Depends(get_db),
):
    """Get class-level learning report (teacher only)"""
    # Parse dates
    start_dt = datetime.strptime(start_date, "%Y-%m-%d") if start_date else None
    end_dt = datetime.strptime(end_date, "%Y-%m-%d") if end_date else None

    report = await AnalyticsService.get_class_report(
        db, class_id, start_dt, end_dt
    )
    return report


@router.get("/mistakes/summary")
async def get_mistake_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get mistake summary for current student"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    from sqlalchemy import select, func
    from app.models.mistake_record import MistakeRecord

    # Get student profile
    result = await db.execute(
        select(Student).where(Student.user_id == current_user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")

    # Get mistake stats
    total_result = await db.execute(
        select(func.count(MistakeRecord.id)).where(
            MistakeRecord.student_id == student.id
        )
    )
    total = total_result.scalar() or 0

    mastered_result = await db.execute(
        select(func.count(MistakeRecord.id)).where(
            MistakeRecord.student_id == student.id,
            MistakeRecord.mastery_level >= 3
        )
    )
    mastered = mastered_result.scalar() or 0

    return {
        "total": total,
        "mastered": mastered,
        "pending": total - mastered,
        "mastery_rate": round(mastered / total * 100, 1) if total > 0 else 0,
    }


@router.get("/recommendations")
async def get_recommendations(
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations"),
    min_difficulty: Optional[int] = Query(None, ge=1, le=5, description="Minimum difficulty"),
    max_difficulty: Optional[int] = Query(None, ge=1, le=5, description="Maximum difficulty"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get personalized practice recommendations for current student"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    # Get student profile
    result = await db.execute(
        select(Student).where(Student.user_id == current_user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")

    # Build difficulty range
    difficulty_range = None
    if min_difficulty is not None and max_difficulty is not None:
        difficulty_range = (min_difficulty, max_difficulty)

    recommendations = await RecommendationService.get_recommendations(
        db, student.id, limit, difficulty_range
    )
    return recommendations


@router.get("/practice-set")
async def get_practice_set(
    count: int = Query(10, ge=1, le=30, description="Number of questions"),
    knowledge_point_ids: Optional[str] = Query(None, description="Comma-separated knowledge point IDs"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a practice set for specific knowledge points or auto-selected weak points"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    # Get student profile
    result = await db.execute(
        select(Student).where(Student.user_id == current_user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")

    # Parse knowledge point IDs if provided
    kp_ids = None
    if knowledge_point_ids:
        kp_ids = [kid.strip() for kid in knowledge_point_ids.split(",") if kid.strip()]

    practice_set = await RecommendationService.get_practice_set(
        db, student.id, kp_ids, count
    )
    return practice_set


# ============ 知识点档案（认知画像） ============

async def _get_student_or_403(db: AsyncSession, current_user: User) -> Student:
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value, UserRole.ADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    result = await db.execute(
        select(Student).where(Student.user_id == current_user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student


@router.get("/kp-profile")
async def get_kp_profile_list(
    subject: Optional[str] = Query(None, description="学科筛选: EN/ZH/MA"),
    status: Optional[str] = Query(None, description="状态筛选: mastered/false_mastery/fuzzy/blank"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """当前学生的知识点档案列表（掌握状态+统计；展示层含时间衰减）"""
    from app.models.cognition import KnowledgePointMastery
    from app.models.knowledge_point import KnowledgePoint
    from app.services.mastery_service import MasteryService

    student = await _get_student_or_403(db, current_user)

    query = select(KnowledgePointMastery, KnowledgePoint).join(
        KnowledgePoint, KnowledgePoint.id == KnowledgePointMastery.knowledge_point_id
    ).where(KnowledgePointMastery.student_id == student.id)

    if subject:
        query = query.where(KnowledgePoint.subject == subject)

    query = query.order_by(KnowledgePointMastery.updated_at.desc())
    result = await db.execute(query)
    rows = result.all()

    items = []
    status_counts = {"mastered": 0, "false_mastery": 0, "fuzzy": 0, "blank": 0}
    for mastery, kp in rows:
        # 展示层状态（真会超保鲜期降为"该复习"），状态筛选也按展示状态过滤，保证筛选与展示一致
        display, decayed = MasteryService.display_status(mastery)
        if display in status_counts:
            status_counts[display] += 1
        if status and display != status:
            continue
        items.append({
            "knowledge_point_id": kp.id,
            "name": kp.name,
            "subject": kp.subject,
            "dimension": kp.dimension,
            "status": display,
            "decayed": decayed,
            "total_count": mastery.total_count,
            "correct_count": mastery.correct_count,
            "wrong_count": mastery.wrong_count,
            "confident_wrong_count": mastery.confident_wrong_count,
            "unsure_count": mastery.unsure_count,
            "unknown_count": mastery.unknown_count,
            "lucky_guess_count": mastery.lucky_guess_count,
            "updated_at": mastery.updated_at.isoformat() if mastery.updated_at else None,
        })

    return {"items": items, "status_counts": status_counts, "total": len(items)}


@router.get("/kp-profile/{kp_id}")
async def get_kp_profile_detail(
    kp_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """单个知识点档案详情：统计 + 题目作答明细"""
    from sqlalchemy import and_
    from app.models.cognition import KnowledgePointMastery
    from app.models.knowledge_point import KnowledgePoint
    from app.models.question import QuestionKnowledgePoint, Question
    from app.models.submission import AnswerItem, Submission

    student = await _get_student_or_403(db, current_user)

    kp = await db.get(KnowledgePoint, kp_id)
    if not kp:
        raise HTTPException(status_code=404, detail="Knowledge point not found")

    result = await db.execute(
        select(KnowledgePointMastery).where(
            and_(
                KnowledgePointMastery.student_id == student.id,
                KnowledgePointMastery.knowledge_point_id == kp_id,
            )
        )
    )
    mastery = result.scalar_one_or_none()

    # 该知识点下学生做过的题目明细
    q_result = await db.execute(
        select(AnswerItem, Question).join(
            Question, Question.id == AnswerItem.question_id
        ).join(
            QuestionKnowledgePoint,
            QuestionKnowledgePoint.question_id == Question.id,
        ).join(
            Submission, Submission.id == AnswerItem.submission_id
        ).where(
            and_(
                QuestionKnowledgePoint.knowledge_point_id == kp_id,
                Submission.student_id == student.id,
            )
        ).order_by(AnswerItem.created_at.desc()).limit(50)
    )
    q_rows = q_result.all()

    question_items = [{
        "question_id": q.id,
        "submission_id": ai.submission_id,
        "question_type": q.question_type,
        "text": (q.content or {}).get("text", ""),
        "is_correct": ai.is_correct,
        "confidence": ai.confidence,
        "score": float(ai.score) if ai.score is not None else 0.0,
        "max_score": float(ai.max_score) if ai.max_score is not None else 0.0,
        "answered_at": ai.created_at.isoformat() if ai.created_at else None,
    } for ai, q in q_rows]

    mastery_data = None
    if mastery:
        from app.services.mastery_service import MasteryService
        display, decayed = MasteryService.display_status(mastery)
        mastery_data = {
            "status": display,
            "decayed": decayed,
            "total_count": mastery.total_count,
            "correct_count": mastery.correct_count,
            "wrong_count": mastery.wrong_count,
            "confident_wrong_count": mastery.confident_wrong_count,
            "unsure_count": mastery.unsure_count,
            "unknown_count": mastery.unknown_count,
            "lucky_guess_count": mastery.lucky_guess_count,
            "recent_results": mastery.recent_results or [],
            "ai_advice": mastery.ai_advice,
            "updated_at": mastery.updated_at.isoformat() if mastery.updated_at else None,
        }

    return {
        "knowledge_point": {
            "id": kp.id,
            "name": kp.name,
            "subject": kp.subject,
            "dimension": kp.dimension,
            "description": kp.description,
        },
        "mastery": mastery_data,
        "questions": question_items,
    }


@router.post("/kp-profile/{kp_id}/ai-advice")
async def generate_kp_ai_advice(
    kp_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """知识点诊断建议（A3：规则模板生成，不调 LLM；数据未变化时复用缓存）"""
    from sqlalchemy import and_
    from app.models.cognition import KnowledgePointMastery
    from app.models.knowledge_point import KnowledgePoint

    student = await _get_student_or_403(db, current_user)

    kp = await db.get(KnowledgePoint, kp_id)
    if not kp:
        raise HTTPException(status_code=404, detail="Knowledge point not found")

    result = await db.execute(
        select(KnowledgePointMastery).where(
            and_(
                KnowledgePointMastery.student_id == student.id,
                KnowledgePointMastery.knowledge_point_id == kp_id,
            )
        )
    )
    mastery = result.scalar_one_or_none()
    if not mastery or mastery.total_count == 0:
        raise HTTPException(status_code=400, detail="该知识点暂无练习数据，无法生成建议")

    # 数据未变化，直接复用缓存
    if mastery.ai_advice and mastery.advice_stat_version == mastery.total_count:
        return {"advice": mastery.ai_advice, "cached": True}

    # A3 决策 D-13：建议用规则模板生成，可解释、可离线、零成本，且不会出现与数据无关的幻觉文案。
    from app.services.mastery_service import MasteryService

    advice = MasteryService.refresh_advice(mastery)
    await db.commit()

    return {"advice": advice, "cached": False}
